"""Export the data behind the website (site/data/*.json) from the final walk-forward run.
Predictions: results/v2/wf_{TAG}_MAIN.pkl, TAG default "final" (train 2023-2025 -> predict 2026-01..10,
frozen XGBoost + typhoon module). Usage: python src/v2/export_site.py [tag]"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RES, PROC, EXT = ROOT / "results" / "v2", ROOT / "data" / "processed", ROOT / "data" / "external"
OUT = ROOT / "site" / "data"
OUT.mkdir(parents=True, exist_ok=True)
HOURS = [0, 1] + list(range(5, 24))
DOW = "一二三四五六日"
dump = lambda name, obj: (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
                                                 encoding="utf-8")

import sys
TAG = sys.argv[1] if len(sys.argv) > 1 else "final"     # final = fixed + typhoon module (typhoon_v2.py --apply)
if not (RES / f"wf_{TAG}_MAIN.pkl").exists():
    TAG = "allwx"
print("using walk-forward tag", TAG)
p = pd.read_pickle(RES / f"wf_{TAG}_MAIN.pkl")
p["o"] = p.o.astype(str)
tab = pd.read_pickle(PROC / "model_table_allwx.pkl")
tab = tab[tab.date >= "2026-01-01"]
tab["o"] = tab.o.astype(str)
stations = sorted(p.o.unique())
dates = sorted(p.date.unique())

# ---- day info ----
cal = tab.groupby("date").agg(holiday_type=("holiday_type", "first"), holiday_name=("holiday_name", "first"),
                              typhoon_off=("typhoon_off", "max"), typhoon_name=("typhoon_name", "first"),
                              p1=("typhoon_p1", "max"), p2=("typhoon_p2", "max"), makeup=("is_makeup_workday", "max"), nye=("nye", "max"),
                              custom=("custom", "first"), rain=("fc_precip_day", "mean"))
ev = pd.concat([pd.read_csv(f) for f in (EXT / "events").glob("*.csv")], ignore_index=True)
ev["date"] = pd.to_datetime(ev.date, errors="coerce")
VENUE = {"taipei_dome": "大巨蛋", "taipei_arena": "小巨蛋", "tainex": "南港展覽館"}
ev = ev[(ev.date >= "2026-01-01") & ~ev.date.isin(cal.index[cal.typhoon_off > 0])]   # typhoon day-off: not held
evd = ev.groupby(["date", "venue"]).event_name.apply(lambda s: list(dict.fromkeys(s))[:2]).reset_index()


sys.path.insert(0, str(Path(__file__).parent))
from common import day_type as eval_day_type          # review fix: same day-type rules as the evaluation
cal["etype"] = eval_day_type(cal.rename(columns={"p1": "typhoon_p1", "p2": "typhoon_p2", "makeup": "is_makeup_workday"}))
SITE = {"typhoon_off": "typhoon", "typhoon_after": "after", "nye": "nye", "makeup_workday": "makeup",
        "holiday": "holiday", "normal": "normal"}


def day_type(r):
    t = SITE[r.etype]
    if t == "typhoon":
        return t, f"{r.typhoon_name}颱風停班停課" if isinstance(r.typhoon_name, str) else "颱風停班停課"
    if t == "after":
        return t, "颱風隔天"
    if t == "nye":
        return t, "跨年夜"
    if t == "makeup":
        return t, "補班日"
    if t == "holiday":
        nm = r.holiday_name if isinstance(r.holiday_name, str) and r.holiday_name.strip() else str(r.holiday_type)
        if any(k in nm for k in ("補假", "調整放假")):          # say which holiday the make-up day belongs to
            nm = f"{r.holiday_type}{nm}"
        return "holiday", nm
    return "normal", ""


net = p.groupby("date")[["n", "model", "baseline"]].sum()
nh = p.groupby(["date", "hour"])[["n", "model", "baseline"]].sum()
days = []
for d in dates:
    r = cal.loc[d]
    t, label = day_type(r)
    evs = [{"venue": VENUE.get(x.venue, x.venue), "names": x.event_name} for x in evd[evd.date == d].itertuples()]
    h = nh.loc[d].reindex(HOURS).fillna(0)
    days.append({"d": pd.Timestamp(d).strftime("%Y-%m-%d"), "dow": DOW[pd.Timestamp(d).weekday()], "type": t,
                 "label": label, "custom": "" if str(r.custom) in ("none", "nan") else str(r.custom),
                 "rain": None if pd.isna(r.rain) else round(float(r.rain), 1), "events": evs,
                 "act": int(net.loc[d, "n"]), "pred": int(round(net.loc[d, "model"])),
                 "base": int(round(net.loc[d, "baseline"])),
                 "h_act": h.n.astype(int).tolist(), "h_pred": h.model.round().astype(int).tolist(),
                 "h_base": h.baseline.round().astype(int).tolist()})
dump("days.json", days)

# ---- stations & lines (map) ----
geo = json.load(open(ROOT / "data" / "geo" / "osm_metro_lines.json", encoding="utf-8"))
coords = geo["coords"]
alias = {"BL板橋": "板橋", "Y板橋": "板橋", "大橋頭站": "大橋頭"}
extra = {"廣慈/奉天宮": [25.0300, 121.5860]}
st_lines = {}
for ln in geo["lines"]:
    for s in ln["stations"]:
        st_lines.setdefault(s, []).append(ln["color"])
cl = pd.read_csv(PROC / "station_clusters.csv").set_index("o").cluster.astype(str).to_dict() \
    if (PROC / "station_clusters.csv").exists() else {}
CLN = {"0": "都心商圈／轉乘", "1": "產業園區", "2": "商辦混合", "3": "觀光", "4": "住宅"}
st_out = []
for s in stations:
    key = s if s in coords else alias.get(s, s)
    xy = coords.get(key) or extra.get(s)
    lines = st_lines.get(key, [])
    if s == "BL板橋":
        lines = ["#0070bd"]
    if s == "Y板橋":
        lines = ["#ffdb00"]
    st_out.append({"name": s, "lat": xy[0] if xy else None, "lon": xy[1] if xy else None,
                   "lines": list(dict.fromkeys(lines)), "type": CLN.get(cl.get(s, ""), "新站")})
dump("stations.json", st_out)
lines_out = [{"line": ln["line"], "color": ln["color"],
              "path": [[coords[s][1], coords[s][0]] for s in ln["stations"] if s in coords]} for ln in geo["lines"]]
dump("lines.json", lines_out)

# ---- station x day ----
sd = p.groupby(["date", "o"])[["n", "model", "baseline"]].sum().round().astype(int)
idx = pd.MultiIndex.from_product([dates, stations])
sd = sd.reindex(idx).fillna(-1).astype(int)            # -1 = no service that day (not open yet / known closure)
dump("station_days.json", {"stations": stations, "dates": [d["d"] for d in days],
                           "act": sd.n.values.reshape(len(dates), -1).tolist(),
                           "pred": sd.model.values.reshape(len(dates), -1).tolist(),
                           "base": sd.baseline.values.reshape(len(dates), -1).tolist()})

# ---- hourly per station, one file per month ----
p["ym"] = p.date.dt.strftime("%Y-%m")
for ym, x in p.groupby("ym"):
    out = {"stations": stations, "hours": HOURS, "days": {}}
    for d, y in x.groupby("date"):
        piv = y.pivot_table(index="o", columns="hour", values=["n", "model"]).reindex(stations)
        a = piv["n"].reindex(columns=HOURS).fillna(-1).round().astype(int).values.tolist()
        m = piv["model"].reindex(columns=HOURS).fillna(-1).round().astype(int).values.tolist()
        out["days"][pd.Timestamp(d).strftime("%Y-%m-%d")] = {"act": a, "pred": m}
    dump(f"hourly_{ym}.json", out)

# ---- summary ----
wf = json.loads((RES / f"walkforward_{TAG}.json").read_text(encoding="utf-8"))
lab = {"F1": "2024 下半年", "F2": "2025 上半年", "F3": "2025 下半年", "2026H1": "2026 上半年", "2026H2": "2026/7–10"}
summary = {
    "tag": TAG,
    "folds": [{"period": lab[k], "model": wf[k]["model"]["station_hour_wape"],
               "base": wf[k]["baseline"]["station_hour_wape"],
               "base_adj": wf[k].get("baseline_adj", {}).get("station_hour_wape"),
               "net": wf[k]["model"]["network_day_wape"]}
              for k in ["F1", "F2", "F3", "2026H1", "2026H2"] if k in wf],
    "main": {"model": wf["MAIN"]["model"]["station_hour_wape"], "base": wf["MAIN"]["baseline"]["station_hour_wape"],
             "base_adj": wf["MAIN"].get("baseline_adj", {}).get("station_hour_wape"),
             "net": wf["MAIN"]["model"]["network_day_wape"], "net_base": wf["MAIN"]["baseline"]["network_day_wape"],
             "by_type": wf["MAIN"]["model"]["by_day_type"], "by_type_base": wf["MAIN"]["baseline"]["by_day_type"],
             "days": wf["MAIN"]["model"]["days_by_type"]},
}
dump("summary.json", summary)
sizes = {f.name: round(f.stat().st_size / 1024) for f in OUT.glob("*.json")}
print(json.dumps(sizes, ensure_ascii=False), "total KB", sum(sizes.values()))
