# drop the ghost rows the fixed dataset no longer produces: station-days with 0 trips all day at the
# 2024 closure stations (only F1 is affected), then re-score
import json, pandas as pd
from common import evaluate, save, OUT
res = json.loads((OUT / "walkforward_fixed.json").read_text(encoding="utf-8"))
p = pd.read_pickle(OUT / "wf_fixed_F1.pkl")
sd = p.groupby(["o", "date"], observed=True).n.transform("sum")
ghost = (sd == 0) & p.o.astype(str).isin(["中原", "板新", "橋和"]) & (p.date <= "2024-12-11")
print("ghost rows", int(ghost.sum()), sorted(p.loc[ghost, "date"].dt.strftime("%m-%d").unique()))
p = p[~ghost]; p.to_pickle(OUT / "wf_fixed_F1.pkl")
res["F1"] = evaluate(p, ["baseline", "baseline_adj", "model"])
r = res["F1"]; print("F1", r["baseline"]["station_hour_wape"], r["baseline_adj"]["station_hour_wape"], r["model"]["station_hour_wape"], r["model"]["network_day_wape"], r["model"]["by_day_type"])
save("walkforward_fixed.json", res)
