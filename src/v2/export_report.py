"""CSV files behind the results page (颱風日強風時數 + 暴增預警), written to deliverables/report_2026-12/.
Every number comes from a saved result: results/v2/*.json, wf_*.pkl, the model table and the site data.
Usage (repo root): python src/v2/export_report.py
"""
import contextlib
import io
import json
import runpy
import sys
import warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
RES = ROOT / "results" / "v2"
OUT = ROOT / "deliverables" / "report_2026-12"
OUT.mkdir(parents=True, exist_ok=True)
J = lambda f: json.loads((RES / f).read_text(encoding="utf-8"))
save = lambda df, f: df.to_csv(OUT / f, index=False, encoding="utf-8")

# 1. periods: station-hour WAPE per walk-forward period
old, new = J("walkforward_rebuild.json"), J("walkforward_v3w.json")
names = {"F1": "2024 下半年", "F2": "2025 上半年", "F3": "2025 下半年", "MAIN": "2026 年 1–10 月"}
save(pd.DataFrame([{"period": names[k], "baseline_4w": old[k]["baseline"]["station_hour_wape"],
                    "baseline_daytype": old[k]["baseline_adj"]["station_hour_wape"],
                    "model_before": old[k]["model"]["station_hour_wape"],
                    "model_after": new[k]["model"]["station_hour_wape"]} for k in names]), "periods.csv")

# 2. typhoon methods: leave-one-typhoon-out (9 days) and strict time order 2026 (4 days), station-hour WAPE
loto, tord = J("typhoon_v2_loto.json"), J("typhoon_v2_timeorder.json")
k9, k26 = "2024–26（9天）", "2026（4天）"
pick = [("現在的模型", "XGBoost（不用颱風模組）"), ("常數（其他颱風平均）", "猜其他颱風的平均比例"),
        ("全天雨量＋時段形狀＋車站係數", "雨量版（原本的正式版）"),
        ("全天雨量＋強風時數＋時段形狀＋車站係數", "雨量＋強風"),
        ("強風時數＋時段形狀＋車站係數", "強風版（新）")]
save(pd.DataFrame([{"method": lab, "loto_9days": loto[k9][key],
                    "time_2026": (tord["2026（4天）"][key] if key in tord["2026（4天）"] else loto[k26][key])}
                   for key, lab in pick]), "typhoon_methods.csv")

# 3. typhoon days: network totals, rain version vs wind version
import typhoon_v2 as T  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    t = T.load()
    h = T.hourly_table(t)
days = h.groupby("date").agg(name=("name", "first"), wind_hrs=("wind_hrs", "first"), rain=("rain_day", "mean")).reset_index()
rows = []
for d, nm, wh, rn in days.itertuples(index=False):
    if d < pd.Timestamp("2024-01-01"):
        continue
    f = "MAIN" if d.year == 2026 else "F1"
    r = pd.read_pickle(RES / f"wf_rebuild_{f}.pkl"); w = pd.read_pickle(RES / f"wf_wind_{f}.pkl")
    r, w = r[r.date == d], w[w.date == d]
    rows.append({"date": d.strftime("%Y-%m-%d"), "label": f"{d.month}/{d.day} {nm}", "actual": int(r.n.sum()),
                 "pred_rain": round(float(r.model.sum())), "pred_wind": round(float(w.model.sum())),
                 "wind_hours": int(wh), "rain_mm": round(float(rn), 1)})
save(pd.DataFrame(rows), "typhoon_days.csv")

# 4. forecast vs observed rain (network-day, src/v2/typhoon_day_check.py)
with contextlib.redirect_stdout(io.StringIO()):
    ns = runpy.run_path(str(Path(__file__).parent / "typhoon_day_check.py"), run_name="lib")
o1, _ = ns["run"](ns["loto"]); o2, _ = ns["run"](ns["time_order"])
lab = {"不用雨量（常數）": "不用雨量", "A 預報訓練→預報測試（現在）": "預報雨量（現在）",
       "B 實際訓練→實際測試（完美預報）": "實際雨量（天氣完全猜對）", "C 實際訓練→預報測試": "實際雨量訓練、預報測試"}
save(pd.DataFrame([{"version": lab[k], "loto_9days": round(o1[k], 1), "time_2026": round(o2[k], 1)} for k in lab]),
     "rain_test.csv")

# 5. where the 2026 typhoon error sits (wind version, strict time order)
cut = "2025-12-31"
tt = t[t.date >= "2026-01-01"].copy()
tt["p"], _ = T.predict_typhoon(h[h.date <= cut], t[t.date <= cut], h[h.date >= "2026-01-01"], tt,
                               T.SPECS["強風時數＋時段形狀＋車站係數"])
w0 = T.wape(tt.n.values, tt.p.values)
w1 = T.wape(tt.n.values, (tt.p * tt.groupby("date").n.transform("sum") / tt.groupby("date").p.transform("sum")).values)
s2 = tt.groupby(["date", "hour"]).n.transform("sum") / tt.groupby(["date", "hour"]).p.transform("sum")
w2 = T.wape(tt.n.values, (tt.p * s2).values)
noise = float(np.sqrt(2 * tt.n.values / np.pi).sum() / tt.n.sum() * 100)
save(pd.DataFrame([{"part": "全天總量猜錯", "points": round(w0 - w1, 1)},
                   {"part": "一天內各時段的分配", "points": round(w1 - w2, 1)},
                   {"part": "各車站之間的分配", "points": round(w2 - noise, 1)},
                   {"part": "隨機（無法消除）", "points": round(noise, 1)}]), "typhoon_error_split.csv")

# 6. surge scores, old (wind) vs new (v3w)
se = J("surge_eval_wind_v3w.json")
lab = [("recall", "抓到率"), ("precision", "預警後真的暴增"), ("precision (+15%)", "預警後至少多 15%"),
       ("size", "暴增大小估到幾成"), ("surge WAPE", "暴增日誤差（WAPE）")]
save(pd.DataFrame([{"metric": b, "before": round(se[a]["wind"], 3), "after": round(se[a]["v3w"], 3)} for a, b in lab]
                  + [{"metric": "暴增站日數", "before": se["surge days"]["wind"], "after": se["surge days"]["v3w"]}]),
     "surge_scores.csv")

# 7. targeted occasions (station-day error and share of the extra riders predicted)
import surge_eval as sv  # noqa: E402
ref = sv.load("wind")[["o", "hour", "date", "baseline_adj"]]
S = {}
for tag in ("wind", "v3w"):
    p = sv.load(tag).drop(columns="baseline_adj").merge(ref, on=["o", "hour", "date"])
    S[tag] = p.groupby(["o", "date"])[["n", "model", "baseline_adj"]].sum()
fw = set(pd.read_csv(ROOT / "data/external/events/dadaocheng_fireworks.csv", parse_dates=["date"]).date)
groups = [("大稻埕煙火", lambda o, d: o in ("北門", "大橋頭站", "台北橋") and d in fw),
          ("春節初一 廟宇", lambda o, d: o in ("龍山寺", "行天宮") and d.strftime("%Y-%m-%d") in ("2025-01-29", "2026-02-17")),
          ("跨年 信義區", lambda o, d: o in ("市政府", "台北101/世貿", "象山", "信義安和") and d.strftime("%m-%d") == "12-31"),
          ("連假第一天（全網）", lambda o, d: d.strftime("%Y-%m-%d") in ("2025-02-28", "2025-04-03", "2025-05-30",
                                                                 "2026-04-03", "2026-06-19", "2026-09-25", "2025-10-10"))]
rows = []
for name, f in groups:
    idx = [k for k in S["wind"].index if f(*k)]
    r = {"occasion": name, "station_days": len(idx)}
    for tag, sfx in (("wind", "before"), ("v3w", "after")):
        x = S[tag].loc[idx]
        r[f"err_{sfx}"] = round(float(np.abs(x.n - x.model).sum() / x.n.sum() * 100), 1)
        r[f"size_{sfx}"] = round(float((x.model - x.baseline_adj).sum() / (x.n - x.baseline_adj).sum()), 2)
    rows.append(r)
save(pd.DataFrame(rows), "surge_occasions.csv")

# 8. every 2026 surge or warning station-day (same as the website section)
sj = json.loads((ROOT / "site" / "data" / "surges.json").read_text(encoding="utf-8"))
d = pd.DataFrame(sj["days"])
d["result"] = np.select([d.surge & d.warn, d.surge & ~d.warn], ["抓到", "沒抓到"], "誤報")
d = d.rename(columns={"d": "date", "o": "station", "why": "reason", "peak": "peak_hour"})
save(d[["date", "station", "reason", "normal", "pred", "act", "peak_hour", "result"]], "surge_days_2026.csv")
print("\n".join(sorted(f.name for f in OUT.glob("*.csv"))))
