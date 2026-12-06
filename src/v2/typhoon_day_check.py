"""Day-level checks on the typhoon day-offs (network totals, no model table needed).
Part 1: does OBSERVED rain explain typhoon day-off ridership better than the day-ahead FORECAST?
Mirrors typhoon_v2's day regression: log(actual / Sunday baseline) = a + b*log1p(rain_day), volume-weighted, ridge.
Run from the repo root: python src/v2/typhoon_day_check.py
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "src" / "v2"))
from dataset import station_zones  # noqa: E402

e = pd.read_csv(ROOT / "data/processed/entries.csv", parse_dates=["date"])
cal = pd.read_csv(ROOT / "data/external/calendar/calendar_daily.csv", parse_dates=["date"]).set_index("date")
w = pd.read_csv(ROOT / "data/external/weather/weather_hourly.csv", parse_dates=["datetime"])

tot = e.groupby("date").n.sum()
c = cal.reindex(tot.index)
special = (c.holiday_name.fillna("") != "") | (c.typhoon_off_tpe.fillna(0) > 0) | (c.typhoon_off_ntpc.fillna(0) > 0)
clean = tot[~special]

# zone weights = share of entries per weather zone (same zone mapping as dataset.py)
zones = station_zones(sorted(e.o.unique()))
zw = e.assign(zone=e.o.map(zones)).groupby("zone").n.sum()
zw = zw / zw.sum()

w["date"], w["hour"] = w.datetime.dt.normalize(), w.datetime.dt.hour
wd = w[w.hour.between(6, 23)].groupby(["zone", "date"])[["fc_precip_mm", "obs_precip_mm"]].sum().reset_index()
wd["wt"] = wd.zone.map(zw)
rain = wd.groupby("date").apply(lambda x: pd.Series({"fc": (x.fc_precip_mm * x.wt).sum() / x.wt.sum(),
                                                      "obs": (x.obs_precip_mm * x.wt).sum() / x.wt.sum()}))

ty = cal[(cal.typhoon_off_tpe > 0) | (cal.typhoon_off_ntpc > 0)]
rows = []
for d, r in ty.iterrows():
    if d not in tot.index:
        continue
    past = clean[(clean.index < d - pd.Timedelta(days=1)) & (clean.index >= d - pd.Timedelta(days=42))]
    base = past[past.index.weekday == 6].tail(4).median()
    rows.append({"date": d, "dow": "一二三四五六日"[d.weekday()], "name": r.typhoon_name, "n": tot[d], "base": base,
                 "fc": rain.loc[d, "fc"], "obs": rain.loc[d, "obs"]})
D = pd.DataFrame(rows)
D["ratio"] = D.n / D.base


def fit(tr, xcol, ridge=1.0):
    wgt = tr.base.values
    X = np.c_[np.ones(len(tr))] if xcol is None else np.c_[np.ones(len(tr)), np.log1p(tr[xcol].values)]
    y = np.log(tr.ratio.values)
    A = X.T @ (X * wgt[:, None]) + ridge * np.diag([0] + [1] * (X.shape[1] - 1)) * wgt.mean()
    return np.linalg.solve(A, X.T @ (y * wgt))


def pred(b, te, xcol):
    X = np.c_[np.ones(len(te))] if xcol is None else np.c_[np.ones(len(te)), np.log1p(te[xcol].values)]
    return te.base.values * np.clip(np.exp(X @ b), 0.03, 1.2)


VARIANTS = {"不用雨量（常數）": (None, None), "A 預報訓練→預報測試（現在）": ("fc", "fc"),
            "B 實際訓練→實際測試（完美預報）": ("obs", "obs"), "C 實際訓練→預報測試": ("obs", "fc")}


def wape(a, p):
    return float(np.abs(a - p).sum() / a.sum() * 100)


def run(split):
    out, perday = {}, {}
    for k, (xtr, xte) in VARIANTS.items():
        P = pd.Series(np.nan, index=D.index)
        for test_idx, train_idx in split():
            tr, te = D.loc[train_idx], D.loc[test_idx]
            b = fit(tr, xtr)
            P.loc[test_idx] = pred(b, te, xte)
        m = P.notna()
        out[k] = wape(D.n[m], P[m])
        perday[k] = (P / D.n).round(2)
    return out, pd.DataFrame(perday)


def loto():                         # leave one typhoon out
    for nm in D.name.unique():
        yield D.index[D.name == nm], D.index[D.name != nm]


def time_order():                   # 2026 days trained on 2024 days only (like typhoon_v2 --apply MAIN)
    yield D.index[D.date >= "2026-01-01"], D.index[D.date < "2026-01-01"]


pd.set_option("display.width", 200)
print("颱風停班日（全網每日）：")
print(D.assign(n=(D.n / 1e4).round(1), base=(D.base / 1e4).round(1), ratio=(D.ratio * 100).round(0),
               fc=D.fc.round(0), obs=D.obs.round(0)).to_string(index=False))
print("\n相關係數  log(剩幾成) vs log1p(預報雨量): %.2f   vs log1p(實際雨量): %.2f" % (
    np.corrcoef(np.log(D.ratio), np.log1p(D.fc))[0, 1], np.corrcoef(np.log(D.ratio), np.log1p(D.obs))[0, 1]))
for title, sp in [("留一個颱風（9 天）", loto), ("照時間順序：2024 訓練 → 2026 測試（4 天）", time_order)]:
    o, pdd = run(sp)
    print(f"\n== {title}：全網每日 WAPE")
    for k, v in o.items():
        print(f"  {k:24s} {v:5.1f}%")
    print("  預測 ÷ 實際（每天）：")
    print(pd.concat([D[["date", "dow"]].assign(date=D.date.dt.strftime("%Y-%m-%d")), pdd], axis=1)
          .dropna().to_string(index=False))

# ---- part 2: day-ahead factors beyond rain (wind duration etc.) ----
w["wt"] = w.zone.map(zw)
def zmean(x, col): return (x[col] * x.wt).sum() / x.wt.sum()
feat = []
for d in D.date:
    x = w[w.date == d]
    hz = x.groupby("hour").apply(lambda y: pd.Series({c: zmean(y, c) for c in ["fc_precip_mm", "fc_wind_gust", "obs_wind_gust"]}))
    svc = hz.loc[6:23]
    feat.append({"gust_fc_max": svc.fc_wind_gust.max(), "gust_obs_max": svc.obs_wind_gust.max(),
                 "gust_fc_hrs50": (svc.fc_wind_gust >= 50).sum(),
                 "rain_am": svc.loc[6:11, "fc_precip_mm"].sum(), "rain_pm": svc.loc[15:23, "fc_precip_mm"].sum(),
                 "rain_late_share": svc.loc[15:23, "fc_precip_mm"].sum() / max(svc.fc_precip_mm.sum(), 0.1),
                 "rain_prevday": w[(w.date == d - pd.Timedelta(days=1)) & w.hour.between(6, 23)].groupby("hour")
                                  .apply(lambda y: zmean(y, "fc_precip_mm")).sum()})
F = pd.concat([D.reset_index(drop=True), pd.DataFrame(feat)], axis=1)
F["day_idx"] = F.groupby("name").cumcount() + 1
F["sat"] = (F.date.dt.weekday == 5).astype(int)
# leave-one-typhoon-out residual of the current rain-only model
res = np.full(len(F), np.nan)
for nm in F.name.unique():
    te, tr = F.name == nm, F.name != nm
    res[te.values] = np.log(F.ratio[te].values) - np.log(pred(fit(F[tr], "fc"), F[te], "fc") / F.base[te].values)
F["resid"] = res
cols = ["gust_fc_max", "gust_obs_max", "gust_fc_hrs50", "rain_am", "rain_pm", "rain_late_share", "rain_prevday", "day_idx", "sat"]
pd.set_option("display.width", 250)
print(F[["date", "name", "ratio", "fc", "resid"] + cols].round(2).to_string(index=False))
print("\ncorrelation with residual (positive = more riders than rain predicts):")
for c in cols:
    print(f"  {c:16s} {np.corrcoef(F[c], F.resid)[0, 1]:+.2f}")

def loto_multi(xcols, ridge=1.0):
    P = np.full(len(F), np.nan)
    for nm in F.name.unique():
        te, tr = (F.name == nm).values, (F.name != nm).values
        def X(df): return np.c_[np.ones(len(df))] if not xcols else np.c_[np.ones(len(df)), df[xcols].values]
        Xt, wt, y = X(F[tr]), F.base[tr].values, np.log(F.ratio[tr].values)
        mu, sd = Xt[:, 1:].mean(0), Xt[:, 1:].std(0) + 1e-9
        Z = lambda M: np.c_[M[:, :1], (M[:, 1:] - mu) / sd]
        A = Z(Xt).T @ (Z(Xt) * wt[:, None]) + ridge * np.diag([0] + [1] * len(xcols)) * wt.mean()
        b = np.linalg.solve(A, Z(Xt).T @ (y * wt))
        P[te] = F.base[te].values * np.clip(np.exp(Z(X(F[te])) @ b), 0.03, 1.2)
    return wape(F.n, P), np.round(P / F.n, 2)
F["lr"] = np.log1p(F.fc)
print("\nLOTO network-day WAPE (standardised ridge):")
for xs in [[], ["lr"], ["lr", "gust_fc_max"], ["lr", "gust_fc_hrs50"], ["lr", "rain_late_share"], ["lr", "rain_prevday"],
           ["lr", "day_idx"], ["lr", "sat"]]:
    wv, r = loto_multi([c if c != "rain_prevday" else c for c in xs] if xs else [])
    print(f"  {'+'.join(xs) or 'constant':28s} {wv:5.1f}%   pred/actual {list(r)}")

def time_multi(xcols, ridge=1.0):
    tr, te = (F.date < "2026-01-01").values, (F.date >= "2026-01-01").values
    def X(df): return np.c_[np.ones(len(df))] if not xcols else np.c_[np.ones(len(df)), df[xcols].values]
    Xt, wt, y = X(F[tr]), F.base[tr].values, np.log(F.ratio[tr].values)
    mu, sd = Xt[:, 1:].mean(0), Xt[:, 1:].std(0) + 1e-9
    Z = lambda M: np.c_[M[:, :1], (M[:, 1:] - mu) / sd]
    A = Z(Xt).T @ (Z(Xt) * wt[:, None]) + ridge * np.diag([0] + [1] * len(xcols)) * wt.mean()
    b = np.linalg.solve(A, Z(Xt).T @ (y * wt))
    P = F.base[te].values * np.clip(np.exp(Z(X(F[te])) @ b), 0.03, 1.2)
    return wape(F.n[te], P), np.round(P / F.n[te].values, 2)
print("\n2024 train -> 2026 test (4 days):")
for xs in [[], ["lr"], ["lr", "gust_fc_max"], ["lr", "gust_fc_hrs50"], ["gust_fc_hrs50"]]:
    wv, r = time_multi(xs)
    print(f"  {'+'.join(xs) or 'constant':28s} {wv:5.1f}%   pred/actual {list(r)}")
print("\nLOTO gust only:", loto_multi(["gust_fc_hrs50"]))

print("\nthreshold sensitivity (gust-hours only):")
for th in (30, 40, 50, 60, 70):
    hrs = []
    for d in F.date:
        x = w[(w.date == d) & w.hour.between(6, 23)]
        hz = x.groupby("hour").apply(lambda y: zmean(y, "fc_wind_gust"))
        hrs.append((hz >= th).sum())
    F[f"h{th}"] = hrs
    print(f"  >= {th} km/h  hours {hrs}  LOTO {loto_multi([f'h{th}'])[0]:5.1f}%  2024->2026 {time_multi([f'h{th}'])[0]:5.1f}%")

F["lh50"] = np.log1p(F.h50)
print("\nlog1p(hours>=50):", loto_multi(["lh50"])[0], time_multi(["lh50"])[0], "| with rain:", loto_multi(["lr", "lh50"])[0], time_multi(["lr", "lh50"])[0])
