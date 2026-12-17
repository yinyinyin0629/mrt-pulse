"""The simplified formula (做法 B) of the 未來預測 page, shared by build_future_data.py and future_eval.py.

  forecast = baseline x ratio (+ the event extra, added by the page)
  baseline : median of the last 4 clean days of the right kind before the data end `cut`
             (same weekday; an off-day on Mon-Fri -> Sundays; a working Saturday/Sunday -> Mon-Fri)
  ratio    : holiday key (除夕, 春節初一 .. 初五, 小年夜, each national holiday, 補假, 跨年, a weekend day inside a long
             weekend): median over the earlier occurrences (before `cut`) of actual / the same kind of baseline at
             that time, per hour x station (or segment); typhoon day-off: the same over earlier typhoon day-offs
             (Sunday baseline); typhoon warning on a working day: over earlier warning-only working days.
Clean day = no typhoon, not the 2 days after one, not a day off with a holiday name, no make-up day, not 12/31
(forecast_segments.calendar()).
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                       # noqa: E402
import calendar_future                         # noqa: E402
import forecast_segments as fs                 # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CNY = {"除夕", "春節初一", "春節初二", "春節初三", "春節初四", "春節初五"}
GROUPS = [("除夕", "春節"), ("小年夜", "春節"), ("春節", "春節"), ("清明", "清明兒童"), ("兒童", "清明兒童"), ("端午", "端午"),
          ("中秋", "中秋"), ("國慶", "國慶"), ("開國", "元旦"), ("和平", "228"), ("勞動", "勞動節"), ("教師", "教師節"),
          ("孔子", "教師節"), ("光復", "光復節"), ("行憲", "行憲"), ("掃墓", "清明兒童")]
KEY_NAME = {"春節": "春節", "清明兒童": "清明連假", "端午": "端午節", "中秋": "中秋節", "國慶": "國慶日", "元旦": "元旦",
            "228": "和平紀念日", "勞動節": "勞動節", "教師節": "教師節", "光復節": "光復節", "行憲": "行憲紀念日",
            "補假": "補假", "nye": "跨年（12/31）", "小年夜": "小年夜", "blk_first": "連假第一天", "blk_mid": "連假中間",
            "blk_last": "連假最後一天", "wkhol": "平日單日放假"}


def group(name):
    for k, g in GROUPS:
        if k in str(name):
            return g
    return "其他假日"


def day_table():
    """one row per date 2023-01-01 .. 2027-12-31: off, key, typhoon, warning, estimated"""
    hist = pd.concat([pd.read_csv(ROOT / "data" / "external" / "calendar" / f, parse_dates=["date"])
                      for f in ("calendar_daily_2023.csv", "calendar_daily.csv")]).drop_duplicates("date", keep="last")
    hist["estimated"] = 0
    fut = calendar_future.future_calendar()
    c = pd.concat([hist, fut[fut.date > hist.date.max()]], ignore_index=True).sort_values("date").reset_index(drop=True)
    c["off"] = c.is_workday.fillna(1).astype(int) == 0
    c["ty"] = (c.typhoon_off_tpe.fillna(0).astype(float) > 0) | (c.typhoon_off_ntpc.fillna(0).astype(float) > 0)
    c["warn"] = ((c.sea_warning.fillna(0).astype(float) > 0) | (c.land_warning.fillna(0).astype(float) > 0)) & ~c.ty
    # long-weekend blocks (consecutive days off, typhoon days not counted)
    off = c.off.values
    blen = np.zeros(len(c), int)
    i = 0
    while i < len(c):
        if off[i]:
            j = i
            while j < len(c) and off[j]:
                j += 1
            blen[i:j] = j - i
            i = j
        else:
            i += 1
    c["block"] = blen
    pos = np.zeros(len(c), int)
    for i in range(len(c)):
        pos[i] = (pos[i - 1] + 1 if i and off[i - 1] else 1) if off[i] else 0
    c["pos"] = pos
    name = c.holiday_name.fillna("").astype(str).str.strip()
    cust = c.custom_name.fillna("").astype(str).str.strip()
    keys = []
    for r, nm, cu in zip(c.itertuples(), name, cust):
        d = r.date
        # 春節 days, 小年夜 and 跨年 keep their own key (distinct station patterns); every other day off in a long
        # weekend is keyed by its position (first / middle / last day), a lone weekday holiday by "wkhol": the same
        # holiday falls on a different weekday every year, so the name alone does not carry over (tested, 17ax)
        if cu in CNY:
            k = cu
        elif r.off and nm == "小年夜":
            k = "小年夜"
        elif d.strftime("%m-%d") == "12-31":
            k = "nye"
        elif r.off and r.block >= 3:
            k = "blk_first" if r.pos == 1 else "blk_last" if r.pos == r.block else "blk_mid"
        elif r.off and d.dayofweek < 5:
            k = "wkhol"
        else:
            k = ""
        keys.append(k)
    c["key"] = keys
    c["d"] = c.date.dt.strftime("%Y-%m-%d")
    return c.set_index("d")


def label(key):
    return key if key in CNY else KEY_NAME.get(key, key)


def base_days(day, off):
    """which weekdays the baseline uses for this day"""
    w = pd.Timestamp(day).dayofweek
    if off and w < 5:
        return {6}
    if not off and w >= 5:
        return {0, 1, 2, 3, 4}
    return {w}


class Formula:
    def __init__(self, panel, clean, days):
        self.p, self.clean, self.D = panel, clean, days
        self.dates = sorted(panel)

    def base(self, before, weekdays):
        pick = [d for d in self.dates if d < before and d in self.clean and pd.Timestamp(d).dayofweek in weekdays][-4:]
        return (np.median(np.stack([self.p[d] for d in pick]), axis=0) if len(pick) >= 2 else None), pick

    def season(self, day, weekdays, cut, nmax=3):
        """time-of-year factor for the baseline (17bd): the network total per hour on the clean days of this kind
        within +-14 days of the same date in earlier years, / the baseline of that year's data end (same cut date).
        Uses the nearest earlier years with data in that window before `cut` (at most nmax), averaged; None if there is none.
        Network per hour, not per station: in the full-year test it was better in 10 of 12 months (per station was
        better overall but worse in 4 months and on holidays)."""
        t, c = pd.Timestamp(day), pd.Timestamp(cut)
        fac = []
        for a in range(1, 6):
            ca, da = c - pd.DateOffset(years=a), t - pd.DateOffset(years=a)
            if da - pd.Timedelta(days=14) >= c:
                continue
            b, _ = self.base(ca.strftime("%Y-%m-%d"), weekdays)
            lo, hi = (da - pd.Timedelta(days=14)).strftime("%Y-%m-%d"), (da + pd.Timedelta(days=14)).strftime("%Y-%m-%d")
            win = [d for d in self.dates if lo <= d <= hi and d < cut and d in self.clean and pd.Timestamp(d).dayofweek in weekdays]
            if b is None or len(win) < 2:
                continue
            m = np.median(np.stack([self.p[d] for d in win]), axis=0)
            fac.append(m.reshape(m.shape[0], -1).sum(1) / np.maximum(b.reshape(b.shape[0], -1).sum(1), 1))
            if len(fac) == nmax:
                break
        return np.mean(fac, axis=0) if fac else None

    def ratios(self, occ, cut, min_base):
        """[median, p10, p90] of actual / baseline over the occurrences before cut (the baseline at that time)"""
        R = []
        for d in occ:
            if d >= cut or d not in self.p:
                continue
            r = self.D.loc[d]
            b, _ = self.base(d, base_days(d, bool(r.off) or bool(r.ty)))
            if b is None:
                continue
            R.append(np.where(b >= min_base, self.p[d] / np.maximum(b, 1), np.nan))
        if not R:
            return None, 0
        R = np.stack(R)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            q = np.nanpercentile(R, [50, 10, 90], axis=0)
            net = np.nanmedian(R.reshape(R.shape[0], R.shape[1], -1), axis=(0, 2))
            allq = np.nanpercentile(R, [50, 10, 90])
        q = np.where(np.isnan(q), net[None, :, None], q)
        q = np.where(np.isnan(q), allq[:, None, None], q)
        return q, len(R)

    def tables(self, cut, min_base):
        """baselines as of cut + every ratio table learned before cut"""
        D = self.D
        bases = {str(w): self.base(cut, {w})[0] for w in range(7)}
        bases["wk"] = self.base(cut, {0, 1, 2, 3, 4})[0]
        rat, n = {}, {}
        rat["typhoon"], n["typhoon"] = self.ratios(list(D.index[D.ty]), cut, min_base)
        rat["warn"], n["warn"] = self.ratios(list(D.index[D.warn & ~D.off]), cut, min_base)
        for k in sorted(set(D.key) - {""}):
            q, m = self.ratios(list(D.index[(D.key == k) & ~D.ty]), cut, min_base)
            if q is not None:
                rat["h:" + k], n["h:" + k] = q, m
        # 跨年: the extra crowd is added, not multiplied (17be): a 12/31 on a Friday would otherwise scale the
        # party crowd with the busier Friday baseline; tested on 2024-12-31 / 2025-12-31 (learning only from earlier
        # years) the added extra was better (station-hour 22.0 -> 14.0 %, 15.4 -> 9.5 %)
        ex = self.extras(list(D.index[(D.key == "nye") & ~D.ty]), cut)
        if ex is not None:
            rat["add:nye"] = ex
        return bases, rat, n

    def extras(self, occ, cut):
        """median of actual - the baseline then, over the occurrences before cut"""
        X = []
        for d in occ:
            if d >= cut or d not in self.p:
                continue
            r = self.D.loc[d]
            b, _ = self.base(d, base_days(d, bool(r.off)))
            if b is not None:
                X.append(self.p[d] - b)
        return np.median(np.stack(X), axis=0) if X else None

    @staticmethod
    def predict(bases, rat, day, off, key, ty, use_holiday=True, sf=None):
        """the formula for one day: baseline (x the time-of-year factor sf, per hour) x ratio (跨年: + extra);
        returns (median, p10, p90) arrays or the median only"""
        if ty == "off":
            b = bases["6"]
            q = rat["typhoon"]
        else:
            w = base_days(day, off)
            b = bases["6"] if w == {6} else bases["wk"] if len(w) == 5 else bases[str(next(iter(w)))]
        if sf is not None:
            b = b * sf.reshape(-1, *([1] * (b.ndim - 1)))
        if ty != "off":
            q = rat.get("h:" + key) if use_holiday and key else None
            if ty == "warn":
                q = rat["warn"]
            elif use_holiday and key == "nye" and "add:nye" in rat:
                return np.maximum(b + rat["add:nye"], 0), None, None
        if q is None:
            return b, None, None
        return b * q[0], b * q[1], b * q[2]


def station_panel():
    e = pd.read_csv(ROOT / "data" / "processed" / "station_entries.csv.gz", usecols=["o", "date", "hour", "n"])
    e["o"] = e.o.astype(str).replace(bf.ALIAS)
    e = e[e.o.isin(bf.six) & e.hour.isin(bf.HOURS)]
    e = e.groupby(["date", "hour", "o"], as_index=False).n.sum()
    hi = {h: i for i, h in enumerate(bf.HOURS)}
    out = {}
    for d, g in e.groupby("date"):
        a = np.zeros((len(bf.HOURS), bf.S), np.float32)
        a[g.hour.map(hi).values, g.o.map(bf.six).values] = g.n.values
        out[str(d)[:10]] = a
    return out


def segment_panel():
    out = {}
    for f in sorted(fs.FLOWS.glob("flows_2*.npz")):
        z = np.load(f)
        for i, d in enumerate(z["dates"]):
            out[str(d)[:10]] = z["load"][i].astype(np.float32)
    return out
