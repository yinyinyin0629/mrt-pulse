"""Global LSTM: for each station and target day, read the past L days of hourly log-ridership
(plus each past day's calendar flags) and the target day's known features (calendar + day-ahead
forecast weather), and predict all service hours of the target day at once.

Same protocol as the tree models: fit on train -> score val; fit on train+val -> score test.
"""
import time
import numpy as np
import pandas as pd
import torch
from torch import nn

from common import load, evaluate, save, OUT
from dataset import HOURS

L = 28
torch.manual_seed(0); np.random.seed(0)
torch.set_num_threads(max(1, torch.get_num_threads()))

DAY_FEATS = ["is_workday", "is_makeup_workday", "holiday_block_len", "holiday_block_pos", "pre_long_holiday",
             "post_long_holiday", "typhoon_off", "typhoon_day_idx", "typhoon_p1", "sea_warning",
             "land_warning", "nye", "labor_day", "weekday_off", "cny", "chuxi", "long_weekend", "zhongyuan",
             "vac_mismatch", "warn_gust", "fc_precip_day", "fc_wet_hours_day", "fc_precip_max_hour"]


def tensors(g):
    """Return per-station arrays: Y[s, day, hour] (log1p), day features F[s, day, f], dates."""
    stations = list(g.o.cat.categories) if hasattr(g.o, "cat") else sorted(g.o.unique())
    dates = np.sort(g.date.unique())
    di = {d: i for i, d in enumerate(dates)}
    si = {s: i for i, s in enumerate(stations)}
    hi = {h: i for i, h in enumerate(HOURS)}
    Y = np.full((len(stations), len(dates), len(HOURS)), np.nan, np.float32)
    Y[g.o.map(si).values, g.date.map(di).values, g.hour.map(hi).values] = g.y.values
    feats = [c for c in DAY_FEATS if c in g.columns]
    day = g.groupby(["o", "date"], observed=True)[feats].max().reset_index()
    F = np.zeros((len(stations), len(dates), len(feats) + 7 + 1), np.float32)
    s_idx, d_idx = day.o.map(si).values, day.date.map(di).values
    F[s_idx, d_idx, :len(feats)] = day[feats].fillna(0).values
    dow = pd.DatetimeIndex(dates).weekday
    F[:, np.arange(len(dates)), len(feats) + dow] = 1
    if "holiday_type" in g:
        hol = g.groupby("date").holiday_type.first().astype(str).reindex(dates).fillna("none").values != "none"
        F[:, :, -1] = hol
    # hourly forecast rain for the target day (per station via its zone)
    R = np.zeros((len(stations), len(dates), len(HOURS)), np.float32)
    if "fc_precip_mm" in g:
        R[g.o.map(si).values, g.date.map(di).values, g.hour.map(hi).values] = g.fc_precip_mm.fillna(0).values
    # day-type-matched clean baseline for the target day (Sunday baseline on weekday off-days, etc.)
    B = np.full_like(Y, np.nan)
    if "base_adj" in g:
        B[g.o.map(si).values, g.date.map(di).values, g.hour.map(hi).values] = np.log1p(g.base_adj.values)
    return stations, dates, Y, F, R, B


class Net(nn.Module):
    def __init__(self, n_st, n_h, n_f, hid=128):
        super().__init__()
        self.emb = nn.Embedding(n_st, 16)
        self.lstm = nn.LSTM(n_h + n_f, hid, num_layers=2, batch_first=True, dropout=0.1)
        self.head = nn.Sequential(nn.Linear(hid + 16 + n_f + n_h + n_h, 256), nn.ReLU(), nn.Linear(256, n_h))

    def forward(self, st, seq, tf, tr, base):
        _, (h, _) = self.lstm(seq)
        z = torch.cat([h[-1], self.emb(st), tf, tr, base], 1)
        return base + self.head(z)          # predict a correction to the station-hour profile


def samples(Y, F, R, mu, day_ids):
    S, H = Y.shape[0], Y.shape[2]
    out = []
    for s in range(S):
        for d in day_ids:
            if d < L:
                continue
            past = Y[s, d - L:d]
            if np.isnan(Y[s, d]).any() or np.isnan(past).mean() > 0.25:
                continue
            out.append((s, d))
    return np.array(out)


def batch(idx, Y, F, R, mu, B):
    s, d = idx[:, 0], idx[:, 1]
    rng = d[:, None] - L + np.arange(L)[None, :]
    past = np.nan_to_num(Y[s[:, None], rng] - mu[s][:, None, :])            # (B, L, H) deviations
    seq = np.concatenate([past, F[s[:, None], rng]], 2)
    base = np.where(np.isnan(B[s, d]), mu[s], B[s, d]).astype(np.float32)  # start from the clean baseline
    return (torch.tensor(s), torch.tensor(seq), torch.tensor(F[s, d]), torch.tensor(R[s, d] / 5.0),
            torch.tensor(base), torch.tensor(Y[s, d]))


def fit_score(Y, F, R, B, dates, fit_end, score_mask, epochs=15):
    fit_days = np.where(dates <= np.datetime64(fit_end))[0]
    mu = np.nanmean(Y[:, fit_days], axis=1).astype(np.float32)               # station-hour mean log
    mu = np.nan_to_num(mu)
    tr = samples(Y, F, R, mu, fit_days)
    sc = samples(Y, F, R, mu, np.where(score_mask)[0])
    net = Net(Y.shape[0], Y.shape[2], F.shape[2])
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    for ep in range(epochs):
        t0 = time.time(); net.train(); np.random.shuffle(tr); tot = 0
        for i in range(0, len(tr), 512):
            st, seq, tf, trn, base, y = batch(tr[i:i + 512], Y, F, R, mu, B)
            loss = nn.functional.mse_loss(net(st, seq, tf, trn, base), y)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step()
            tot += loss.item() * len(y)
        sched.step()
        print(f"    epoch {ep + 1}: train mse {tot / len(tr):.4f} ({time.time() - t0:.0f}s)", flush=True)
    net.eval(); preds = []
    with torch.no_grad():
        for i in range(0, len(sc), 2048):
            st, seq, tf, trn, base, _ = batch(sc[i:i + 2048], Y, F, R, mu, B)
            preds.append(net(st, seq, tf, trn, base).numpy())
    return sc, np.concatenate(preds)


def main():
    g, _ = load(("base", "cal", "wx"))
    stations, dates, Y, F, R, B = tensors(g)
    print(f"stations {len(stations)}  days {len(dates)}  day-features {F.shape[2]}", flush=True)
    results = {}
    for stage, fit_end, lo, hi in [("val", "2025-12-31", "2026-01-01", "2026-06-30"),
                                   ("test", "2026-06-30", "2026-07-01", "2026-10-31")]:
        print(f"== {stage}", flush=True)
        mask = (dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi))
        sc, P = fit_score(Y, F, R, B, dates, fit_end, mask)
        rows = pd.DataFrame({"o": np.repeat([stations[s] for s in sc[:, 0]], len(HOURS)),
                             "date": np.repeat(dates[sc[:, 1]], len(HOURS)),
                             "hour": np.tile(HOURS, len(sc)),
                             "lstm": np.clip(np.expm1(P.ravel()), 0, None)})
        part = g[(g.date >= lo) & (g.date <= hi)].copy()
        part["o"] = part.o.astype(str)
        out = part.merge(rows, on=["o", "date", "hour"], how="inner")
        results[stage] = evaluate(out, ["lstm"])
        print(f"  coverage {len(out):,}/{len(part):,} rows  WAPE {results[stage]['lstm']['station_hour_wape']}"
              f"  {results[stage]['lstm']['by_day_type']}", flush=True)
        if stage == "test":
            out[["o", "date", "hour", "n", "lstm"]].to_pickle(OUT / "test_preds_lstm.pkl")
    save("metrics_lstm.json", results)


if __name__ == "__main__":
    main()
