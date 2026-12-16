"""Choose how to predict typhoon day-off days WITHOUT touching the test typhoons:
leave-one-typhoon-out over the three 2024 typhoons (凱米, 山陀兒, 康芮).

For each held-out typhoon: fit on all data up to 2025-12-31 except that typhoon's days, then predict
its day-off days with
  tree   : LightGBM (log1p target, full v2 features)
  rule   : base_adj x multiplier[station type, hour group], multipliers learned on the other typhoons
  blend  : geometric mean of tree and rule
The method chosen here is then applied once to the 2026 test typhoons (巴威, 薔琵).
"""
import numpy as np
import pandas as pd
import lightgbm as lgb

from common import load, wape, CAT, save
from train_tabular import LGB_PARAMS, base_pred

TYPHOONS = {"凱米": ["2024-07-24", "2024-07-25"], "山陀兒": ["2024-10-02", "2024-10-03"], "康芮": ["2024-10-31"]}
HG = {**{h: "night" for h in (0, 1, 5, 6)}, **{h: "am_peak" for h in (7, 8, 9)},
      **{h: "day" for h in range(10, 17)}, **{h: "pm_peak" for h in (17, 18, 19)},
      **{h: "evening" for h in range(20, 24)}}


def stype(df):
    return pd.cut(df.st_weekend_ratio, [0, 0.6, 0.95, 9], labels=["commute", "mixed", "leisure"]).astype(str)


def rule_mult(days):
    t = days.assign(st=stype(days), hg=days.hour.map(HG), b=base_pred(days, adj=True))
    s = t.groupby(["st", "hg"])[["n", "b"]].sum()
    return (s.n / s.b).rename("m")


def apply_rule(df, mult):
    k = pd.MultiIndex.from_arrays([stype(df), df.hour.map(HG)])
    return base_pred(df, adj=True).values * mult.reindex(k).fillna(mult.mean()).values


def main():
    g, feats = load(("base", "cal", "wx"))
    g = g[(g.med4.notna() | g.mean4.notna()) & (g.date <= "2026-06-30")]
    cats = [c for c in CAT if c in feats]
    rows = []
    for name, days in TYPHOONS.items():
        hold = g.date.isin(pd.to_datetime(days))
        fit = g[(g.date <= "2025-12-31") & ~hold]
        sc = g[hold].copy()
        m = lgb.train(LGB_PARAMS, lgb.Dataset(fit[feats], fit.y, categorical_feature=cats), num_boost_round=800)
        sc["tree"] = np.expm1(m.predict(sc[feats])).clip(0)
        other = g[(g.typhoon_off > 0) & ~hold & (g.date <= "2025-12-31")]
        sc["rule"] = apply_rule(sc, rule_mult(other))
        sc["blend"] = np.sqrt(sc.tree * sc.rule)
        sc["typhoon"] = name
        rows.append(sc[["typhoon", "date", "o", "hour", "n", "tree", "rule", "blend", "st_weekend_ratio"]])
        print(name, {k: round(wape(sc.n, sc[k]), 1) for k in ("tree", "rule", "blend")},
              "network ratio pred/actual:", {k: round(sc[k].sum() / sc.n.sum(), 2) for k in ("tree", "rule", "blend")},
              flush=True)
    r = pd.concat(rows)
    res = {k: round(wape(r.n, r[k]), 2) for k in ("tree", "rule", "blend")}
    print("pooled LOTO WAPE:", res)
    save("typhoon_loto.json", {"pooled_wape": res, "by_typhoon": {
        t: {k: round(wape(x.n, x[k]), 2) for k in ("tree", "rule", "blend")} for t, x in r.groupby("typhoon")}})


if __name__ == "__main__":
    main()
