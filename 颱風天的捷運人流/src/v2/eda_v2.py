"""EDA v2: effects of rain / temperature / typhoon / holidays on MRT entries, measured as the
log-ratio residual r = log1p(n) - log1p(med4) against the clean 4-week same-weekday baseline.

Run:  python src/v2/eda_v2.py  > docs/eda_v2/_tables.txt
Writes PNG figures to docs/eda_v2/. Conclusions use split == 'train' only (val/test only as robustness).
No statsmodels (blocked on this machine): regressions via numpy.linalg.lstsq, tests via scipy.stats.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "eda_v2"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)

TYPES = ["commuter", "mixed", "leisure"]
TYPE_ZH = {"commuter": "通勤站(<0.6)", "mixed": "混合站", "leisure": "休閒站(>0.95)", "all": "全網"}
COL = {"commuter": "#1f77b4", "mixed": "#7f7f7f", "leisure": "#d62728", "all": "#000000"}
HG = {0: "深夜0-1", 1: "深夜0-1", 5: "清晨5-6", 6: "清晨5-6", 7: "早峰7-9", 8: "早峰7-9", 9: "早峰7-9",
      **{h: "日間10-16" for h in range(10, 17)}, 17: "晚峰17-19", 18: "晚峰17-19", 19: "晚峰17-19",
      **{h: "晚間20-23" for h in range(20, 24)}}
HG_ORDER = ["深夜0-1", "清晨5-6", "早峰7-9", "日間10-16", "晚峰17-19", "晚間20-23"]
RAIN_BINS = [-1, 0.1, 5, 20, 50, 1e9]
RAIN_LAB = ["0", "0.1-5", "5-20", "20-50", "50+"]


def title(s):
    print("\n" + "=" * 100 + "\n## " + s + "\n" + "=" * 100)


def lr(n, m):
    return np.log1p(n) - np.log1p(m)


def ci(x):
    """mean, 95% CI half width, n for a 1-D sample (usually one value per date)."""
    x = pd.Series(x).dropna()
    if len(x) < 2:
        return x.mean(), np.nan, len(x)
    return x.mean(), stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)), len(x)


def summ(df, by, val="r", date="date"):
    """date-clustered summary: average within date first, then mean / CI across dates."""
    d = df.groupby(by + [date], observed=True)[val].mean().reset_index()
    rows = []
    for k, g in d.groupby(by, observed=True):
        m, h, n = ci(g[val])
        rows.append((*(k if isinstance(k, tuple) else (k,)), m, h, n))
    return pd.DataFrame(rows, columns=by + ["mean", "ci95", "n_days"])


def pct(x):
    return (np.exp(x) - 1) * 100


# ----------------------------------------------------------------------------------------------- load
cols = ["o", "hour", "date", "n", "med4", "dow", "is_workday", "is_makeup_workday", "holiday_type",
        "holiday_block_len", "holiday_block_pos", "pre_long_holiday", "post_long_holiday", "typhoon_off",
        "typhoon_day_idx", "typhoon_p1", "typhoon_p2", "sea_warning", "land_warning", "custom", "school_vacation",
        "nye", "special", "event_name", "typhoon_name", "zone", "fc_precip_mm", "fc_precip_day", "fc_wet_hours_day",
        "fc_precip_max_hour", "fc_temp", "fc_apparent_temp", "fc_wind_gust", "fc_gust_day_max", "obs_precip_mm",
        "obs_temp", "obs_precip_day", "st_weekend_ratio", "months_open", "split"]
df = pd.read_pickle(ROOT / "data" / "processed" / "model_table.pkl")[cols]
df = df[df.med4.notna() & df.st_weekend_ratio.notna() & (df.months_open >= 6)]
df["stype"] = np.select([df.st_weekend_ratio < 0.6, df.st_weekend_ratio > 0.95], ["commuter", "leisure"], "mixed")
df["hg"] = df.hour.map(HG)

# ------------------------------------------------------------------------------------- day calendar
cal = df.drop_duplicates("date").set_index("date")[
    ["dow", "is_workday", "is_makeup_workday", "holiday_type", "holiday_block_len", "holiday_block_pos",
     "pre_long_holiday", "post_long_holiday", "typhoon_off", "typhoon_day_idx", "typhoon_p1", "typhoon_p2",
     "sea_warning", "land_warning", "custom", "school_vacation", "nye", "special", "event_name", "typhoon_name",
     "split"]].sort_index()
cal["clean"] = ((cal.special == 0) & (cal.sea_warning == 0) & (cal.land_warning == 0) & (cal.pre_long_holiday == 0)
                & (cal.post_long_holiday == 0) & (cal.custom == "none") & cal.event_name.isna()
                & (cal.holiday_block_len < 3) & (cal.nye == 0))
cal["daytype"] = np.where(cal.is_workday == 1, "workday", "weekend")
# share of the 4 baseline weeks (t-7..t-28) that were school vacation -> baseline mismatch
sv = cal.school_vacation.reindex(pd.date_range(cal.index.min(), cal.index.max())).fillna(0)
cal["vac_base_share"] = sum(sv.shift(7 * k) for k in (1, 2, 3, 4)).reindex(cal.index) / 4
cal["vac_mismatch"] = cal.school_vacation - cal.vac_base_share
df = df.merge(cal[["clean", "daytype", "vac_mismatch"]], left_on="date", right_index=True)

# -------------------------------------------------------------------------------------- zone-day weather
zw = (df[df.hour.between(6, 23)].groupby(["zone", "date"])
      .agg(fc_day=("fc_precip_day", "first"), fc_wet=("fc_wet_hours_day", "first"),
           fc_maxh=("fc_precip_max_hour", "first"), gust=("fc_gust_day_max", "first"),
           obs_day=("obs_precip_day", "first"), tmax=("fc_temp", "max"), atmax=("fc_apparent_temp", "max"),
           obs_tmax=("obs_temp", "max")).reset_index())
zw = zw.sort_values(["zone", "date"])
zw["atmax_anom"] = zw.atmax - zw.groupby("zone").atmax.transform(lambda s: s.shift(1).rolling(28, min_periods=14).mean())
zw["rain_bin"] = pd.cut(zw.fc_day, RAIN_BINS, labels=RAIN_LAB)
zw["obs_bin"] = pd.cut(zw.obs_day, RAIN_BINS, labels=RAIN_LAB)

# --------------------------------------------------------------------------------- aggregate tables
# station-day
sd = df.groupby(["o", "date", "stype", "zone", "split"], observed=True)[["n", "med4"]].sum().reset_index()
sd = sd[sd.med4 >= 200]
sd["r"] = lr(sd.n, sd.med4)
sd = sd.merge(cal[["clean", "daytype"]], left_on="date", right_index=True).merge(zw, on=["zone", "date"])
# zone x type x date x hour (weather is zone-level, so this keeps all weather variation, less noise)
zh = df.groupby(["zone", "stype", "date", "hour", "split"], observed=True).agg(
    n=("n", "sum"), med4=("med4", "sum"), fc_h=("fc_precip_mm", "first"), obs_h=("obs_precip_mm", "first"),
    temp_h=("fc_apparent_temp", "first")).reset_index()
zh = zh[zh.med4 >= 50]
zh["r"] = lr(zh.n, zh.med4)
zh = zh.merge(cal[["clean", "daytype"]], left_on="date", right_index=True).merge(zw, on=["zone", "date"])
zh["hg"] = zh.hour.map(HG)
# network-day, network-day by type, network day x hour, by type x hourgroup
nd = df.groupby("date")[["n", "med4"]].sum()
nd["r"] = lr(nd.n, nd.med4)
ndt = df.groupby(["date", "stype"])[["n", "med4"]].sum().reset_index()
ndt["r"] = lr(ndt.n, ndt.med4)
ndt = ndt.pivot(index="date", columns="stype", values="r")
ndh = df.groupby(["date", "hour"])[["n", "med4"]].sum().reset_index()
ndh["r"] = lr(ndh.n, ndh.med4)
ndh = ndh.pivot(index="date", columns="hour", values="r")
ndg = df.groupby(["date", "hg"])[["n", "med4"]].sum().reset_index()
ndg["r"] = lr(ndg.n, ndg.med4)
ndg = ndg.pivot(index="date", columns="hg", values="r")[HG_ORDER]
ndtg = df.groupby(["date", "stype", "hg"])[["n", "med4"]].sum().reset_index()
ndtg["r"] = lr(ndtg.n, ndtg.med4)
day = cal.join(nd.r).join(ndt).join(ndg)

title("0. 資料概況")
print("rows used", len(df), "stations", df.o.nunique(), "station types:",
      df.drop_duplicates("o").stype.value_counts().to_dict())
print("days by split:", cal.split.value_counts().to_dict())
print("clean days (train):", cal[(cal.split == "train")].groupby("daytype").clean.sum().to_dict())
cl = day[day.clean & (day.split == "train")]
print("network r on clean train days: mean/sd by daytype")
print(cl.groupby("daytype").r.agg(["mean", "std", "count"]).round(4))

# ===================================================================================== 1. RAIN
title("1a. 預報日雨量分箱 (station-day r, 相對於 0mm 箱, train clean days)")
tr = sd[(sd.split == "train") & sd.clean & sd.fc_day.notna()]
rows = []
for (dt, st), g in pd.concat([tr, tr.assign(stype="all")]).groupby(["daytype", "stype"]):
    s = summ(g, ["rain_bin"])
    s["delta"] = s["mean"] - s.loc[s.rain_bin == "0", "mean"].values[0]
    s["daytype"], s["stype"] = dt, st
    rows.append(s)
rain_tab = pd.concat(rows)
rain_tab["delta_pct"] = pct(rain_tab.delta)
print(rain_tab.pivot_table(index=["daytype", "stype"], columns="rain_bin", values="delta_pct", observed=True).round(1))
print("ci95 (log units) / n_days:")
print(rain_tab.pivot_table(index=["daytype", "stype"], columns="rain_bin", values="ci95", observed=True).round(3))
print(rain_tab[rain_tab.stype == "all"].pivot_table(index="daytype", columns="rain_bin", values="n_days", observed=True))

# test: 20+ vs 0 on workdays, date-level
for dt in ["workday", "weekend"]:
    g = tr[tr.daytype == dt].groupby("date").agg(r=("r", "mean"), fc=("fc_day", "mean"))
    a, b = g[g.fc >= 20].r, g[g.fc < 0.1].r
    print(dt, "network-avg fc>=20mm vs 0mm: Welch t p=%.2g, diff=%.1f%%  (n=%d vs %d days)" % (
        stats.ttest_ind(a, b, equal_var=False).pvalue, pct(a.mean() - b.mean()), len(a), len(b)))

# robustness val+test
rb = sd[(sd.split != "train") & sd.clean & sd.fc_day.notna()]
rows = []
for dt, g in rb.groupby("daytype"):
    s = summ(g, ["rain_bin"])
    s["delta_pct"] = pct(s["mean"] - s.loc[s.rain_bin == "0", "mean"].values[0])
    s["daytype"] = dt
    rows.append(s)
print("robustness val+test (all stations):")
print(pd.concat(rows).pivot_table(index="daytype", columns="rain_bin", values=["delta_pct", "n_days"], observed=True).round(1))

# figure 1
fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
x = np.arange(len(RAIN_LAB))
for ax, dt in zip(axes, ["workday", "weekend"]):
    for i, st in enumerate(["commuter", "mixed", "leisure", "all"]):
        s = rain_tab[(rain_tab.daytype == dt) & (rain_tab.stype == st)].set_index("rain_bin").reindex(RAIN_LAB)
        ax.errorbar(x + (i - 1.5) * 0.08, pct(s.delta), yerr=s.ci95 * 100, marker="o", capsize=3,
                    color=COL[st], lw=2.4 if st == "all" else 1.4, label=TYPE_ZH[st])
    ax.axhline(0, color="#999", lw=0.8)
    ax.set_xticks(x, RAIN_LAB)
    ax.set_xlabel("隔日預報日雨量 fc_precip_day (mm, 6-23 時加總)")
    ax.set_title("平日 (一般工作日)" if dt == "workday" else "週末 (一般週六日)")
n0 = rain_tab[(rain_tab.stype == "all")].pivot_table(index="daytype", columns="rain_bin", values="n_days", observed=True)
axes[0].set_ylabel("相對於無雨日的運量偏差 (%)")
axes[0].legend(frameon=False, fontsize=9)
fig.suptitle("預報雨量越大運量越低：週末跌幅約為平日的 4-5 倍，休閒站最敏感 (train, 誤差線=日層級 95% CI)", fontsize=12)
fig.tight_layout()
fig.savefig(OUT / "fig1_rain_bins.png", dpi=150)
plt.close(fig)

title("1b. 雨效果 x 時段 (zone-type-hour r, fc_day>=20 減 fc_day=0, train clean)")
zt = zh[(zh.split == "train") & zh.clean & zh.fc_day.notna()]
hr = []
for dt, g in zt.groupby("daytype"):
    d0 = g[g.fc_day < 0.1].groupby("hour").r.mean()
    for lab, lo, hi in [("5-20", 5, 20), ("20+", 20, 1e9)]:
        d1 = g[(g.fc_day >= lo) & (g.fc_day < hi)].groupby("hour").r.mean()
        hr.append(pd.DataFrame({"daytype": dt, "bin": lab, "hour": d1.index, "delta_pct": pct(d1 - d0).values}))
hr = pd.concat(hr)
print(hr.pivot_table(index="hour", columns=["daytype", "bin"], values="delta_pct").round(1))
# by hour group x station type, 20+
hg_tab = []
for (dt, st), g in zt.groupby(["daytype", "stype"]):
    d0 = g[g.fc_day < 0.1].groupby("hg").r.mean()
    d1 = g[g.fc_day >= 20].groupby("hg").r.mean()
    hg_tab.append(pd.DataFrame({"daytype": dt, "stype": st, "hg": d0.index, "d": pct(d1 - d0).values}))
hg_tab = pd.concat(hg_tab).pivot_table(index=["daytype", "stype"], columns="hg", values="d")[HG_ORDER]
print("fc_day>=20 vs 0, % by hour group x station type:")
print(hg_tab.round(1))

fig, ax = plt.subplots(figsize=(10, 4.4))
for (dt, b), g in hr.groupby(["daytype", "bin"]):
    ax.plot(g.hour, g.delta_pct, marker="o", ls="-" if dt == "workday" else "--",
            color="#1f77b4" if b == "5-20" else "#d62728",
            label=f"{'平日' if dt == 'workday' else '週末'} 預報 {b} mm")
ax.axhline(0, color="#999", lw=0.8)
ax.set_xticks([0, 1] + list(range(5, 24)))
ax.set_xlabel("小時")
ax.set_ylabel("相對於無雨日的偏差 (%)")
ax.set_title("雨天的跌幅集中在日間與晚間離峰；平日早峰幾乎不受影響 (train)")
ax.legend(frameon=False, ncol=2, fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "fig2_rain_by_hour.png", dpi=150)
plt.close(fig)

title("1c. 哪種雨量特徵較有資訊量 (zone-type-hour r, OLS R^2, hours 6-23, train clean)")


def r2(y, X):
    X = np.column_stack([np.ones(len(y))] + [np.asarray(c, float) for c in X])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ b
    return 1 - res.var() / y.var(), b


zz = zt[zt.hour.between(6, 23) & zt.fc_h.notna() & zt.obs_h.notna()].copy()
for c, s in [("fc_h", "lh"), ("fc_day", "ld"), ("fc_maxh", "lmx"), ("obs_h", "loh"), ("obs_day", "lod")]:
    zz[s] = np.log1p(zz[c].clip(lower=0))
zz["wet"] = zz.fc_wet
specs = {"hourly log1p(fc_precip_mm)": ["lh"], "daily log1p(fc_precip_day)": ["ld"],
         "fc_wet_hours_day": ["wet"], "log1p(fc_precip_max_hour)": ["lmx"],
         "daily + hourly": ["ld", "lh"], "daily + wet_hours": ["ld", "wet"],
         "daily + wet + hourly + maxh": ["ld", "wet", "lh", "lmx"],
         "[upper bound] obs hourly": ["loh"], "[upper bound] obs daily": ["lod"],
         "[upper bound] obs daily + hourly": ["lod", "loh"]}
rows = []
for dt, g in zz.groupby("daytype"):
    y = g.r.values - g.groupby(["zone", "stype", "hour"]).r.transform("mean").values  # remove cell means
    for name, v in specs.items():
        rows.append((dt, name, r2(y, [g[c] for c in v])[0] * 100))
r2tab = pd.DataFrame(rows, columns=["daytype", "spec", "R2_pct"]).pivot(index="spec", columns="daytype", values="R2_pct")
print(r2tab.loc[list(specs)].round(2))

title("1d. 預報 vs 觀測雨量: 與 r 的相關 (zone-type-day, train clean)")
zd = sd[(sd.split == "train") & sd.clean].groupby(["zone", "stype", "date", "daytype"]).agg(
    r=("r", "mean"), fc=("fc_day", "first"), obs=("obs_day", "first"), wet=("fc_wet", "first")).dropna().reset_index()
rows = []
for dt, g in zd.groupby("daytype"):
    rows.append((dt, "pearson r ~ log1p(fc_day)", stats.pearsonr(g.r, np.log1p(g.fc))[0]))
    rows.append((dt, "pearson r ~ log1p(obs_day)", stats.pearsonr(g.r, np.log1p(g.obs))[0]))
    rows.append((dt, "spearman r ~ fc_day", stats.spearmanr(g.r, g.fc)[0]))
    rows.append((dt, "spearman r ~ obs_day", stats.spearmanr(g.r, g.obs)[0]))
    rows.append((dt, "pearson log1p(fc) ~ log1p(obs)", stats.pearsonr(np.log1p(g.fc), np.log1p(g.obs))[0]))
    # slope ratio
    sf = np.polyfit(np.log1p(g.fc), g.r, 1)[0]
    so = np.polyfit(np.log1p(g.obs), g.r, 1)[0]
    rows.append((dt, "slope per log1p(mm): fc", sf))
    rows.append((dt, "slope per log1p(mm): obs", so))
    rows.append((dt, "n zone-type-days", len(g)))
print(pd.DataFrame(rows, columns=["daytype", "stat", "value"]).pivot(index="stat", columns="daytype", values="value").round(3))
# observed bins for comparison
obs_tab = []
for dt, g in tr.groupby("daytype"):
    s = summ(g, ["obs_bin"])
    s["delta_pct"] = pct(s["mean"] - s.loc[s.obs_bin == "0", "mean"].values[0])
    s["daytype"] = dt
    obs_tab.append(s)
obs_tab = pd.concat(obs_tab)
print("observed-rain bins (all stations, delta % vs 0mm):")
print(obs_tab.pivot_table(index="daytype", columns="obs_bin", values=["delta_pct", "n_days"], observed=True).round(1))
# confusion fc vs obs at zone-day level
zwt = zw[zw.date.isin(cal.index[(cal.split == "train")])]
print("zone-day crosstab fc bin (rows) x obs bin (cols), train:")
print(pd.crosstab(zwt.rain_bin, zwt.obs_bin))

fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
g = zd[zd.daytype == "workday"]
for ax, c, lab in [(axes[0], "fc", "預報日雨量 (fc_precip_day)"), (axes[1], "obs", "觀測日雨量 (obs_precip_day, 僅上限)")]:
    xx = np.log1p(g[c])
    ax.scatter(xx, pct(g.r), s=4, alpha=0.15, color="#555")
    bins = pd.cut(g[c], RAIN_BINS, labels=RAIN_LAB)
    m = g.groupby(bins, observed=True).agg(x=(c, lambda v: np.log1p(v).mean()), y=("r", "mean"))
    ax.plot(m.x, pct(m.y), "o-", color="#d62728", lw=2, label="分箱平均")
    rr = stats.pearsonr(xx, g.r)[0]
    ax.set_title(f"{lab}\nPearson r = {rr:.3f}")
    ax.set_xlabel("log1p(mm)")
    ax.set_ylim(-40, 25)
    ax.axhline(0, color="#999", lw=0.8)
axes[0].set_ylabel("平日 zone x 站型 x 日 偏差 (%)")
axes[0].legend(frameon=False)
fig.suptitle("隔日預報雨量與運量偏差的相關並不輸給觀測(再分析)雨量 (train, 一般工作日)", fontsize=12)
fig.tight_layout()
fig.savefig(OUT / "fig3_fc_vs_obs.png", dpi=150)
plt.close(fig)

# ===================================================================================== 2. TEMP / GUST
title("2. 溫度 / 體感 / 陣風 (station-day r, train clean, 只取乾日 fc_day<1)")
dry = tr[tr.fc_day < 1].copy()
dry["at_bin"] = pd.cut(dry.atmax, [-50, 15, 20, 25, 30, 35, 38, 60])
dry["anom_bin"] = pd.cut(dry.atmax_anom, [-50, -6, -3, -1, 1, 3, 6, 50])
dry["gust_bin"] = pd.cut(dry.gust, [0, 20, 30, 40, 50, 200])
temp_res = {}
for b in ["at_bin", "anom_bin", "gust_bin"]:
    rows = []
    for dt, g in dry.groupby("daytype"):
        s = summ(g, [b])
        s["mean_pct"] = pct(s["mean"])
        s["daytype"] = dt
        rows.append(s)
    t = pd.concat(rows)
    temp_res[b] = t
    print(f"-- {b}: mean r (%) and n_days")
    print(t.pivot_table(index=b, columns="daytype", values=["mean_pct", "n_days"], observed=True).round(2))
for dt, g in dry.groupby("daytype"):
    gd = g.groupby("date").agg(r=("r", "mean"), at=("atmax", "mean"), an=("atmax_anom", "mean"), gu=("gust", "mean")).dropna()
    print(dt, "date-level pearson: r~atmax %.3f (p=%.2g), r~atmax_anom %.3f (p=%.2g), r~gust %.3f (p=%.2g), n=%d" % (
        *stats.pearsonr(gd.r, gd["at"]), *stats.pearsonr(gd.r, gd.an), *stats.pearsonr(gd.r, gd.gu), len(gd)))
# leisure vs commuter heat
for st in TYPES:
    g = dry[(dry.stype == st) & (dry.daytype == "weekend")].groupby("date").agg(r=("r", "mean"), at=("atmax", "mean")).dropna()
    print("weekend", st, "r~atmax pearson %.3f p=%.2g; hot(>=35) - mild(25-30): %.1f%%" % (
        *stats.pearsonr(g.r, g["at"]), pct(g[g["at"] >= 35].r.mean() - g[(g["at"] >= 25) & (g["at"] < 30)].r.mean())))

fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), sharey=True)
for ax, b, lab in [(axes[0], "at_bin", "預報最高體感溫度 (°C)"), (axes[1], "anom_bin", "體感最高溫距前 28 日平均 (°C)"),
                   (axes[2], "gust_bin", "預報最大陣風 (km/h)")]:
    t = temp_res[b]
    for i, dt in enumerate(["workday", "weekend"]):
        s = t[t.daytype == dt]
        s = s[s.n_days >= 5]
        xs = np.arange(len(s))
        ax.errorbar(xs + (i - 0.5) * 0.1, s.mean_pct, yerr=s.ci95 * 100, marker="o", capsize=3,
                    color="#1f77b4" if dt == "workday" else "#d62728", label="平日" if dt == "workday" else "週末")
        ax.set_xticks(xs, [str(v) for v in s[b]], rotation=30, fontsize=8)
    ax.axhline(0, color="#999", lw=0.8)
    ax.set_xlabel(lab)
axes[0].set_ylabel("運量偏差 (%)")
axes[0].legend(frameon=False)
fig.suptitle("乾日下溫度與陣風幾乎無可見效果 (train, 非颱風無雨日; 只顯示 >=5 日的箱)", fontsize=12)
fig.tight_layout()
fig.savefig(OUT / "fig4_temp_gust.png", dpi=150)
plt.close(fig)

# ===================================================================================== 3. TYPHOON
title("3a. 颱風相關日 (網路層級 r, %)")
ty = day[(day.sea_warning + day.typhoon_off + day.typhoon_p1 + day.typhoon_p2) > 0].copy()
ty["label"] = np.select([ty.typhoon_off.eq(1) & ty.typhoon_day_idx.eq(1), ty.typhoon_off.eq(1) & ty.typhoon_day_idx.eq(2),
                         ty.typhoon_p1.eq(1), ty.typhoon_p2.eq(1), ty.land_warning.eq(1), ty.sea_warning.eq(1)],
                        ["停班停課D1", "停班停課D2", "復工第1天(p1)", "復工第2天(p2)", "陸警(未停班)", "海警(未停班)"], "")
fcd = zw[zw.zone == "taipei_center"].set_index("date")[["fc_day", "obs_day", "gust"]]
ty = ty.join(fcd)
show = ty[["typhoon_name", "split", "dow", "daytype", "label", "fc_day", "obs_day", "gust", "r", "commuter", "mixed", "leisure"]].copy()
for c in ["r", "commuter", "mixed", "leisure"]:
    show[c] = pct(show[c]).round(1)
print(show.round(1).to_string())
print("\nsummary by label (mean %, n days) all splits / train only")
for nm, sub in [("all", show), ("train", show[show.split == "train"])]:
    print(nm)
    print(sub.groupby("label")[["r", "commuter", "mixed", "leisure"]].agg(["mean", "count"]).round(1))

# expected r on warning-no-off days given rain (clean-day rain bin means, network level, train)
cl_rain = day[day.clean & (day.split == "train")].join(fcd)
cl_rain["rb"] = pd.cut(cl_rain.fc_day, RAIN_BINS, labels=RAIN_LAB)
exp = cl_rain.groupby(["daytype", "rb"], observed=True).r.mean()
wn = ty[ty.label.isin(["陸警(未停班)", "海警(未停班)"]) & (ty.holiday_type == "none")].copy()
wn["rb"] = pd.cut(wn.fc_day, RAIN_BINS, labels=RAIN_LAB)
wn["expected_from_rain"] = [exp.get((a, b), np.nan) for a, b in zip(wn.daytype, wn.rb)]
wn["excess"] = wn.r - wn.expected_from_rain
print("\nwarning-but-no-day-off days: r vs expectation from forecast rain alone (%)")
w2 = wn[["typhoon_name", "split", "daytype", "label", "fc_day", "r", "expected_from_rain", "excess"]].copy()
for c in ["r", "expected_from_rain", "excess"]:
    w2[c] = pct(w2[c])
print(w2.round(1).to_string())
for nm, sub in [("train", wn[wn.split == "train"]), ("all", wn)]:
    for lab in ["海警(未停班)", "陸警(未停班)"]:
        s = sub[sub.label == lab]
        m, h, n = ci(s.excess)
        print(f"{nm} {lab}: mean excess {pct(m):.1f}% (95% CI ±{h * 100:.1f}pp), n={n}, "
              f"Wilcoxon p={stats.wilcoxon(s.excess).pvalue if n >= 6 else float('nan'):.2g}")
ww = wn.join(fcd[["gust"]], rsuffix="_tpe")
print("warning-no-off days: spearman(excess, forecast gust) = %.3f p=%.2g ; spearman(excess, fc_day) = %.3f p=%.2g (n=%d, all splits)" % (
    *stats.spearmanr(ww.excess, ww.gust), *stats.spearmanr(ww.excess, ww.fc_day), len(ww)))
print("  gust>=60 km/h: mean excess %.1f%% (n=%d); gust<60: %.1f%% (n=%d)" % (
    pct(ww[ww.gust >= 60].excess.mean()), (ww.gust >= 60).sum(), pct(ww[ww.gust < 60].excess.mean()), (ww.gust < 60).sum()))
# land warning on workday, by hour group
lw = wn[(wn.label == "陸警(未停班)") & (wn.daytype == "workday")].index
print("land-warning no-off workdays, hour-group r (%):")
print(pct(day.loc[lw, HG_ORDER]).round(1).assign(name=day.loc[lw, "typhoon_name"]).to_string())
print("eve-of-day-off (day before typhoon_off D1), hour-group r (%):")
d1 = day.index[(day.typhoon_off == 1) & (day.typhoon_day_idx == 1)]
eve = [d - pd.Timedelta(days=1) for d in d1]
print(pct(day.loc[eve, HG_ORDER + ["r"]]).round(1).assign(name=day.loc[eve, "typhoon_name"]).to_string())

title("3b. 颱風日時段剖面 (網路 hour r, %)")
prof = {}
for lab in ["停班停課D1", "停班停課D2", "復工第1天(p1)", "復工第2天(p2)"]:
    # drop p1/p2 days that are themselves holidays (2026-10-25/26 光復節) so the profile is not contaminated
    ds = ty.index[(ty.label == lab) & (ty.holiday_type == "none")]
    prof[lab] = pct(ndh.loc[ds].mean())
    print(lab, "n=", len(ds), [d.strftime("%Y-%m-%d") for d in ds])
prof = pd.DataFrame(prof)
print(prof.round(1).T.to_string())
tyt = ndtg.merge(ty[["label"]], left_on="date", right_index=True)
tyt = tyt[tyt.label.isin(["停班停課D1", "停班停課D2", "復工第1天(p1)", "復工第2天(p2)"])]
print("by station type x hour group (mean % over days):")
print(pct(tyt.groupby(["label", "stype", "hg"]).r.mean().unstack()[HG_ORDER]).round(1))

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
cols4 = {"停班停課D1": "#d62728", "停班停課D2": "#ff7f0e", "復工第1天(p1)": "#1f77b4", "復工第2天(p2)": "#2ca02c"}
for lab, s in prof.items():
    axes[0].plot(s.index, s.values, "o-", color=cols4[lab],
                 label=f"{lab} (n={int(((ty.label == lab) & (ty.holiday_type == 'none')).sum())})")
axes[0].axhline(0, color="#999", lw=0.8)
axes[0].set_xticks([0, 1] + list(range(5, 24)))
axes[0].set_xlabel("小時")
axes[0].set_ylabel("相對於同星期基準 (%)")
axes[0].set_title("停班停課日全天跌 70-90%；復工第 1 天即回到基準")
axes[0].legend(frameon=False, fontsize=9)
tyc = ty[ty.holiday_type == "none"]
bt = pct(tyc.groupby("label")[["commuter", "mixed", "leisure"]].mean()).reindex(list(cols4) + ["海警(未停班)", "陸警(未停班)"])
nlab = tyc.label.value_counts()
xs = np.arange(len(bt))
for i, st in enumerate(TYPES):
    axes[1].bar(xs + (i - 1) * 0.27, bt[st], 0.27, color=COL[st], label=TYPE_ZH[st])
axes[1].set_xticks(xs, [f"{k}\nn={nlab.get(k, 0)}" for k in bt.index], fontsize=8)
axes[1].axhline(0, color="#999", lw=0.8)
axes[1].set_ylabel("日運量偏差 (%)")
axes[1].set_title("依站型 (train+test, 排除與國定假日重疊日, 樣本極小)")
axes[1].legend(frameon=False, fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "fig5_typhoon.png", dpi=150)
plt.close(fig)

# ===================================================================================== 4. HOLIDAYS
title("4a. 國定假日類型 (網路 r %, 依當天原本是平日或週末)")
H = day.copy()
H["dowclass"] = np.where(H.dow < 5, "週間(一~五)", "週六日")
hol = H[(H.holiday_type != "none")]
for nm, sub in [("train", hol[hol.split == "train"]), ("all", hol)]:
    t = sub.groupby(["holiday_type", "dowclass"]).agg(n=("r", "size"), r=("r", lambda v: pct(v.mean())),
                                                      commuter=("commuter", lambda v: pct(v.mean())),
                                                      leisure=("leisure", lambda v: pct(v.mean())),
                                                      r_min=("r", lambda v: pct(v.min())), r_max=("r", lambda v: pct(v.max())))
    print(nm)
    print(t.round(1).to_string())

title("4b. 連假位置 (block_len>=3, 不含颱風日; first/middle/last)")
lb = H[(H.holiday_block_len >= 3) & (H.typhoon_off == 0) & (H.is_workday == 0)].copy()
lb["pos"] = np.select([lb.holiday_block_pos == 1, lb.holiday_block_pos == lb.holiday_block_len], ["first", "last"], "middle")
lb["is_cny"] = lb.holiday_type.eq("春節") | (lb.holiday_block_len >= 7)
for nm, sub in [("train", lb[lb.split == "train"]), ("all", lb)]:
    t = sub.groupby(["is_cny", "dowclass", "pos"]).agg(n=("r", "size"), r=("r", lambda v: pct(v.mean())),
                                                       commuter=("commuter", lambda v: pct(v.mean())),
                                                       mixed=("mixed", lambda v: pct(v.mean())),
                                                       leisure=("leisure", lambda v: pct(v.mean())))
    print(nm)
    print(t.round(1).to_string())
print("train, non-CNY long weekend hour-group profile by pos (%):")
print(pct(lb[(lb.split == "train") & ~lb.is_cny].groupby("pos")[HG_ORDER].mean()).round(1))
# 2-day ordinary weekends (block_len 2) for reference
print("ordinary weekend days r (clean, train) by dow: ", pct(H[H.clean & (H.split == "train") & (H.dow >= 5)].groupby("dow").r.mean()).round(2).to_dict())

title("4c. 連假前一天 / 連假後第一天 (工作日, 非颱風)")
pp = H[(H.pre_long_holiday + H.post_long_holiday > 0) & (H.typhoon_off == 0) & (H.typhoon_p1 == 0) & (H.typhoon_p2 == 0)].copy()
pp["kind"] = np.where(pp.pre_long_holiday == 1, "pre", "post")
for nm, sub in [("train", pp[pp.split == "train"]), ("all", pp)]:
    print(nm, "n days:", sub.kind.value_counts().to_dict())
    print(pct(sub.groupby("kind")[["r", "commuter", "mixed", "leisure"] + HG_ORDER].mean()).round(1).T)
print("per-day list (train):")
print(pct(pp[pp.split == "train"][["r", "commuter", "leisure", "早峰7-9", "晚峰17-19", "晚間20-23"]]).round(1)
      .assign(kind=pp.kind, dow=pp.dow).to_string())
# compare with ordinary fridays / mondays
for d, lab in [(4, "ordinary Friday"), (0, "ordinary Monday")]:
    s = H[H.clean & (H.split == "train") & (H.dow == d)]
    print(lab, pct(s[["r"] + HG_ORDER].mean()).round(1).to_dict())
ppt = ndtg.merge(pp[["kind", "split"]], left_on="date", right_index=True)
ppt = ppt[ppt.split == "train"]
ppp = pct(ppt.groupby(["kind", "stype", "hg"]).r.mean().unstack()[HG_ORDER])
print(ppp.round(1))

title("4d. 補行上班日 (週六上班, 只有 2 天, 均在 train)")
mk = H[H.is_makeup_workday == 1]
print(pct(mk[["r", "commuter", "mixed", "leisure"] + HG_ORDER]).round(1).assign(dow=mk.dow, split=mk.split).to_string())

title("4e. 學校寒暑假 (一般工作日, train): 依 baseline 不一致程度 vac_mismatch")
sv = sd[(sd.split == "train") & sd.clean & (sd.daytype == "workday")].merge(cal[["school_vacation", "vac_mismatch"]],
                                                                             left_on="date", right_index=True)
sv["mm"] = pd.cut(sv.vac_mismatch, [-1.1, -0.6, -0.1, 0.1, 0.6, 1.1], labels=["-1~-0.75(放完假, 基準仍是假期)", "-0.5~-0.25",
                                                                              "0(基準與今天一致)", "+0.25~+0.5", "+0.75~+1(剛放假, 基準是上學日)"])
vt = summ(pd.concat([sv, sv.assign(stype="all")]), ["stype", "mm"])
vt["pct"] = pct(vt["mean"])
print(vt.pivot_table(index="mm", columns="stype", values=["pct", "n_days"], observed=True).round(1))
s2 = summ(pd.concat([sv, sv.assign(stype="all")]), ["stype", "school_vacation"])
s2["pct"] = pct(s2["mean"])
print("raw school_vacation 0/1:")
print(s2.pivot_table(index="school_vacation", columns="stype", values=["pct", "n_days"]).round(1))
# hour groups for mismatch +1 days
svh = ndtg.merge(cal[["vac_mismatch", "clean", "daytype", "split"]], left_on="date", right_index=True)
svh = svh[svh.clean & (svh.daytype == "workday") & (svh.split == "train")]
svh["mm"] = np.select([svh.vac_mismatch > 0.6, svh.vac_mismatch < -0.6], ["+1", "-1"], "0")
print(pct(svh.groupby(["mm", "stype", "hg"]).r.mean().unstack()[HG_ORDER]).round(1))

fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
order = list(sv.mm.cat.categories)
xs = np.arange(len(order))
for i, st in enumerate(TYPES + ["all"]):
    s = vt[vt.stype == st].set_index("mm").reindex(order)
    axes[0].errorbar(xs + (i - 1.5) * 0.08, s.pct, yerr=s.ci95 * 100, marker="o", capsize=3, color=COL[st],
                     lw=2.4 if st == "all" else 1.4, label=TYPE_ZH[st])
axes[0].set_xticks(xs, [o.replace("(", "\n(") for o in order], fontsize=7.5)
axes[0].axhline(0, color="#999", lw=0.8)
axes[0].set_ylabel("平日運量偏差 (%)")
axes[0].set_xlabel("vac_mismatch = 今天是否放假 - 基準 4 週中放假的比例")
axes[0].set_title("寒暑假效果只在基準視窗跨越放假邊界時出現")
axes[0].legend(frameon=False, fontsize=8)
hp = pct(svh[svh.mm == "+1"].groupby(["stype", "hg"]).r.mean().unstack()[HG_ORDER])
for st in TYPES:
    axes[1].plot(HG_ORDER, hp.loc[st], "o-", color=COL[st], label=TYPE_ZH[st])
axes[1].axhline(0, color="#999", lw=0.8)
axes[1].set_title("剛放假 (mismatch≈+1) 的時段剖面: 清晨/早峰跌最多")
axes[1].set_ylabel("偏差 (%)")
axes[1].tick_params(axis="x", labelsize=8)
axes[1].legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "fig8_school_vacation.png", dpi=150)
plt.close(fig)

title("4f. 農曆習俗日 (網路 r %)")
cu = H[H.custom != "none"].copy()
cu["also_holiday"] = (cu.holiday_type != "none") | (cu.is_workday == 0)
cshow = pct(cu[["r", "commuter", "mixed", "leisure", "晚峰17-19", "晚間20-23"]]).round(1)
cshow = cshow.assign(custom=cu.custom, dow=cu.dow, workday=cu.is_workday, hol=cu.holiday_type, split=cu.split)
print(cshow.sort_values(["custom"]).to_string())
# non-holiday customs on workdays: compare to clean workdays of same split
ref = H[H.clean & (H.daytype == "workday")]
nh = cu[(cu.is_workday == 1) & (cu.holiday_type == "none")]
print("non-holiday custom days on workdays, mean r % (train / all) and z vs clean-workday sd:")
sdw = ref[ref.split == "train"].r.std()
for nm, sub in [("train", nh[nh.split == "train"]), ("all", nh)]:
    t = sub.groupby("custom").agg(n=("r", "size"), r=("r", "mean"), eve=("晚間20-23", "mean"), leis=("leisure", "mean"))
    t["z"] = (t.r - ref[ref.split == "train"].r.mean()) / sdw
    print(nm)
    print(t.assign(r=pct(t.r), eve=pct(t.eve), leis=pct(t.leis)).round(2))
print("clean train workday network r: mean %.2f%%, sd %.2f%%" % (pct(ref[ref.split == 'train'].r.mean()), sdw * 100))
# station-level: top stations on 元宵 / 七夕
for c in ["元宵", "七夕", "中元"]:
    ds = cu.index[cu.custom == c]
    s = sd[sd.date.isin(ds)].groupby("o").r.mean().sort_values()
    print(c, "top+ stations:", pct(s.tail(5)).round(1).to_dict(), " top- :", pct(s.head(3)).round(1).to_dict())

title("4g. 跨年夜 / 選舉投票等事件")
ev = H[(H.nye == 1) | H.event_name.notna()]
print(pct(ev[["r", "commuter", "leisure"] + HG_ORDER]).round(1).assign(ev=ev.event_name, split=ev.split).to_string())

# holiday figure
fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
ht = hol[hol.split == "train"].groupby(["holiday_type", "dowclass"]).r.agg(["mean", "size"]).reset_index()
ht = ht[ht.dowclass == "週間(一~五)"].sort_values("mean")
axes[0].barh([f"{a} (n={b})" for a, b in zip(ht.holiday_type, ht["size"])], pct(ht["mean"]), color="#1f77b4")
axes[0].set_xlabel("相對於同星期一般日 (%)")
axes[0].set_title("落在週間的國定假日: 春節 -45%, 其餘 -21~-38% (train)")
lbt = lb[(lb.split == "train")].groupby(["is_cny", "pos"])[["commuter", "mixed", "leisure"]].mean()
lbt = pct(lbt.loc[False].reindex(["first", "middle", "last"]))
xs = np.arange(3)
for i, st in enumerate(TYPES):
    axes[1].bar(xs + (i - 1) * 0.27, lbt[st], 0.27, color=COL[st], label=TYPE_ZH[st])
nl = lb[(lb.split == "train") & ~lb.is_cny].pos.value_counts()
axes[1].set_xticks(xs, [f"{p}\nn={nl.get(p, 0)}" for p in ["first", "middle", "last"]])
axes[1].axhline(0, color="#999", lw=0.8)
axes[1].set_title("非春節連假 (>=3 天) 的位置效果, 依站型 (train)")
axes[1].set_ylabel("偏差 (%)")
axes[1].legend(frameon=False, fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "fig6_holidays.png", dpi=150)
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
for ax, k, t in [(axes[0], "pre", "連假前一個工作日"), (axes[1], "post", "連假後第一個工作日")]:
    for st in TYPES:
        ax.plot(HG_ORDER, ppp.loc[(k, st)], "o-", color=COL[st], label=TYPE_ZH[st])
    ax.axhline(0, color="#999", lw=0.8)
    ax.set_title(f"{t} (train, n={int((pp[pp.split == 'train'].kind == k).sum())})")
    ax.tick_params(axis="x", labelsize=8)
axes[0].set_ylabel("偏差 (%)")
axes[0].legend(frameon=False, fontsize=9)
fig.suptitle("連假前: 早峰約 -9%、晚間/深夜上升；連假後: 全天約 -2~-3%", fontsize=12)
fig.tight_layout()
fig.savefig(OUT / "fig7_pre_post_holiday.png", dpi=150)
plt.close(fig)

title("4h. 週間放假日改用『週末基準』是否更準 (station-day |r|, 非颱風)")
# baseline candidates: med4 (same weekday) vs median of last 4 clean Sundays / Saturdays, same station-hour
base = df[["o", "hour", "date", "n", "dow"]].merge(cal[["special", "holiday_block_len"]], left_on="date", right_index=True)
for d, nm in [(6, "sun4"), (5, "sat4")]:
    s = base[(base.dow == d) & (base.special == 0) & (base.holiday_block_len < 3)].sort_values(["o", "hour", "date"])
    s[nm] = s.groupby(["o", "hour"]).n.transform(lambda v: v.rolling(4, min_periods=2).median())
    s = s[["o", "hour", "date", nm]].rename(columns={"date": "bdate"}).sort_values("bdate")
    base = pd.merge_asof(base.sort_values("date"), s, left_on="date", right_on="bdate", by=["o", "hour"],
                         allow_exact_matches=False).drop(columns="bdate")
bm = base.merge(df[["o", "hour", "date", "med4", "stype"]], on=["o", "hour", "date"])
wk = cal[(cal.dow < 5) & (cal.is_workday == 0) & (cal.typhoon_off == 0)]
wk = wk.assign(grp=np.where(wk.holiday_type == "春節", "春節", "其他國定假日"))
bsd = bm[bm.date.isin(wk.index)].groupby(["o", "date", "stype"])[["n", "med4", "sun4", "sat4"]].sum().reset_index()
bsd = bsd[bsd.med4 >= 200].merge(wk[["grp", "split"]], left_on="date", right_index=True)
for c in ["med4", "sun4", "sat4"]:
    bsd["r_" + c] = lr(bsd.n, bsd[c])
out = bsd.groupby(["split", "grp", "stype"]).agg(
    n_days=("date", "nunique"), **{f"mean_{c}": ("r_" + c, lambda v: pct(v.mean())) for c in ["med4", "sun4", "sat4"]},
    **{f"MAE_{c}": ("r_" + c, lambda v: v.abs().mean() * 100) for c in ["med4", "sun4", "sat4"]})
print(out.round(1).to_string())

# ===================================================================================== 5. INTERACTIONS
title("5. 交互作用彙整: 每單位 log1p(fc_day) 的斜率 (station-day, train clean)")
rows = []
for (dt, st), g in tr.groupby(["daytype", "stype"]):
    gd = g.groupby(["date", "zone"]).agg(r=("r", "mean"), x=("fc_day", "first")).dropna()
    b = np.polyfit(np.log1p(gd.x), gd.r, 1)[0]
    rows.append((dt, st, b * 100, len(gd)))
print(pd.DataFrame(rows, columns=["daytype", "stype", "slope_pct_per_log1p_mm", "n_zone_days"]).round(2))
# station-level slope vs weekend ratio (continuous)
rows = []
for o, g in tr[tr.daytype == "workday"].groupby("o"):
    b = np.polyfit(np.log1p(g.fc_day), g.r, 1)[0]
    rows.append((o, b, g.stype.iloc[0]))
slopes = pd.DataFrame(rows, columns=["o", "b", "stype"]).merge(
    df.drop_duplicates("o")[["o", "st_weekend_ratio"]], on="o")
rho = stats.spearmanr(slopes.st_weekend_ratio, slopes.b)
print("station workday rain slope vs st_weekend_ratio: spearman %.3f p=%.2g (n=%d)" % (rho[0], rho[1], len(slopes)))
rows = []
for o, g in tr[tr.daytype == "weekend"].groupby("o"):
    rows.append((o, np.polyfit(np.log1p(g.fc_day), g.r, 1)[0]))
s2 = pd.DataFrame(rows, columns=["o", "bw"]).merge(slopes, on="o")
rho2 = stats.spearmanr(s2.st_weekend_ratio, s2.bw)
print("station weekend rain slope vs st_weekend_ratio: spearman %.3f p=%.2g" % rho2)
print("most rain-sensitive stations (workday slope %/log1p mm):", (slopes.sort_values("b").head(6).set_index("o").b * 100).round(1).to_dict())

fig, ax = plt.subplots(figsize=(7, 4.6))
for st in TYPES:
    s = s2[s2.stype == st]
    ax.scatter(s.st_weekend_ratio, s.b * 100, color=COL[st], s=18, label=f"{TYPE_ZH[st]} 平日")
    ax.scatter(s.st_weekend_ratio, s.bw * 100, color=COL[st], s=18, marker="x", alpha=0.7)
ax.set_xlabel("st_weekend_ratio (週末/平日運量比)")
ax.set_ylabel("雨量斜率 (% / log1p(mm))")
ax.set_title(f"越偏休閒的車站對雨越敏感 (o=平日 Spearman {rho[0]:.2f}, x=週末 {rho2[0]:.2f})")
ax.axhline(0, color="#999", lw=0.8)
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "fig9_rain_slope_by_station.png", dpi=150)
plt.close(fig)
print("\nDONE")
