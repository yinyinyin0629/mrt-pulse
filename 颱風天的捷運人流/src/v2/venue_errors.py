"""Venue / event spikes in the final model's errors, 2026-01..10 (val + test), ordinary days only.
A 'spike day' = station-day where actual > prediction by >= 25% and >= 1,000 trips."""
import json
import numpy as np
import pandas as pd

from common import OUT, TABLE, day_type

key = ["o", "hour", "date"]
v = pd.read_pickle(OUT / "val_preds_obj.pkl")[key + ["n", "xgb_l1w"]]
t = pd.read_pickle(OUT / "test_preds_final.pkl")[key + ["n", "xgb_l1w"]]
d = pd.concat([v, t]).rename(columns={"xgb_l1w": "p"})
d["o"] = d.o.astype(str)
tab = pd.read_pickle(TABLE)[key + ["dow", "holiday_type", "is_makeup_workday", "typhoon_off", "typhoon_p1",
                                   "typhoon_p2", "nye"]]
tab["o"] = tab.o.astype(str)
d = d.merge(tab, on=key)
d = d[day_type(d) == "normal"]
d["ae"] = (d.p - d.n).abs()
TOT = d.ae.sum()

sd = d.groupby(["o", "date"]).agg(n=("n", "sum"), p=("p", "sum"), ae=("ae", "sum"), dow=("dow", "first")).reset_index()
sd["ratio"] = sd.n / sd.p
sd["spike"] = (sd.ratio >= 1.25) & (sd.n - sd.p >= 1000)
st = sd.groupby("o").agg(days=("date", "size"), spike_days=("spike", "sum"), ae=("ae", "sum"), n=("n", "sum"))
st["spike_ae"] = sd[sd.spike].groupby("o").ae.sum()
st = st.fillna(0)
st["WAPE%"] = (st.ae / st.n * 100).round(1)
st["佔全網誤差%"] = (st.ae / TOT * 100).round(2)
st["暴增日佔該站誤差%"] = (st.spike_ae / st.ae * 100).round(0)
sp = sd[sd.spike]
st["暴增日平均低估%"] = ((sp.groupby("o").ratio.mean() - 1) * 100).round(0)
st["暴增日最大低估%"] = ((sp.groupby("o").ratio.max() - 1) * 100).round(0)
st["暴增日週末比例%"] = (sp.assign(we=sp.dow >= 5).groupby("o").we.mean() * 100).round(0)
top = st[st.spike_days >= 3].sort_values("spike_ae", ascending=False).head(15)
print("spike days total", int(sd.spike.sum()), "of", len(sd), "station-days;",
      f"their share of all normal-day error {sd[sd.spike].ae.sum() / TOT * 100:.1f}%")
print(top[["spike_days", "WAPE%", "佔全網誤差%", "暴增日佔該站誤差%", "暴增日平均低估%", "暴增日最大低估%", "暴增日週末比例%"]].to_string())

# hourly shape of the excess on spike days vs prediction, top venue stations
venues = list(top.index[:6])
hp = d.merge(sp[["o", "date"]], on=["o", "date"])
hp = hp[hp.o.isin(venues)].groupby(["o", "hour"])[["n", "p"]].sum()
hp["excess"] = hp.n - hp.p
shape = (hp.excess / hp.groupby(level=0).excess.transform("sum") * 100).round(1).unstack(0).fillna(0)
print("\nshare of spike-day excess by hour (%):\n", shape.loc[[h for h in shape.index if h >= 10]].to_string())

# biggest single spike days
big = sp.sort_values("ratio", ascending=False).head(15)
big = big.assign(低估=((big.ratio - 1) * 100).round(0), 星期=big.dow.map(dict(enumerate("一二三四五六日"))))
print("\n", big[["date", "o", "星期", "n", "p", "低估"]].round(0).to_string(index=False))

# daily ratio series for the chart
series = sd[sd.o.isin(venues[:4])].pivot(index="date", columns="o", values="ratio").round(3)
json.dump({"venues": venues[:4], "dates": series.index.strftime("%m-%d").tolist(),
           "ratio": {c: series[c].tolist() for c in series.columns},
           "hour_shape": {c: shape[c].tolist() for c in venues[:4]}, "hours": shape.index.tolist()},
          open(OUT / "venue_chart.json", "w", encoding="utf-8"), ensure_ascii=False)
