# apply the cold-start rule to the saved fixed-run predictions (same rule now in walkforward.py) and re-score
import json, pandas as pd
from common import evaluate, save, OUT, ROOT
g = pd.read_pickle(ROOT / "data/processed/model_table_allwx.pkl", )[["o", "hour", "date", "med4", "mean4"]]
g["o"] = g.o.astype(str); g["cold"] = g.med4.isna() & g.mean4.isna(); g = g.drop(columns=["med4", "mean4"])
res = json.loads((OUT / "walkforward_fixed.json").read_text(encoding="utf-8"))
cols = ["baseline", "baseline_adj", "model"]
for f in ["F1", "F2", "F3", "MAIN"]:
    p = pd.read_pickle(OUT / f"wf_fixed_{f}.pkl"); oc = p.o.dtype; p["o"] = p.o.astype(str)
    p = p.drop(columns=[c for c in ["cold"] if c in p]).merge(g, on=["o", "hour", "date"], how="left")
    print(f, "cold rows", int(p.cold.sum()), "stations", sorted(p.loc[p.cold, "o"].unique())[:6])
    p.loc[p.cold, "model"] = p.loc[p.cold, "baseline_adj"]
    p = p.drop(columns="cold"); p["o"] = p.o.astype(oc); p.to_pickle(OUT / f"wf_fixed_{f}.pkl")
    res[f] = evaluate(p, cols)
    if f == "MAIN":
        for h, (lo, hi) in {"2026H1": ("2026-01-01", "2026-06-30"), "2026H2": ("2026-07-01", "2026-10-31")}.items():
            res[h] = evaluate(p[(p.date >= lo) & (p.date <= hi)], cols)
for k in ["F1", "F2", "F3", "MAIN", "2026H1", "2026H2"]:
    r = res[k]; print(k, r["baseline"]["station_hour_wape"], r["baseline_adj"]["station_hour_wape"], r["model"]["station_hour_wape"], r["model"]["network_day_wape"], r["model"]["by_day_type"])
save("walkforward_fixed.json", res)
