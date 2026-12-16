"""Explanatory power (R2) and what drives the final model's predictions (SHAP via xgboost pred_contribs).
Final config: xgb_l1w (log1p target, absolute error, volume weights), eta 0.05, 1500 rounds,
features base+cal+wxlite, fit on train+val, explained on the test period."""
import json
import numpy as np
import pandas as pd
import xgboost as xgb

from common import load, OUT, CAT
from train_tabular import base_pred

GROUPS = {
    "歷史人數（過去幾週同時段）": ["lag7", "lag14", "lag21", "lag28", "med4", "mean4", "lag1d", "sun4", "wk4"],
    "依日子類型切換的基準": ["base_adj"],
    "颱風": ["typhoon_off", "typhoon_off_tpe", "typhoon_off_ntpc", "typhoon_day_idx", "typhoon_p1",
            "sea_warning", "land_warning", "warn_gust"],
    "節日與假期": ["is_workday", "is_makeup_workday", "holiday_type", "holiday_block_len", "holiday_block_pos",
                "pre_long_holiday", "post_long_holiday", "nye", "labor_day", "weekday_off", "cny", "chuxi",
                "long_weekend", "zhongyuan", "vac_mismatch"],
    "天氣（預報雨量）": ["fc_precip_day", "fc_wet_hours_day"],
    "車站特性": ["o", "st_weekend_ratio", "st_am_share", "st_daily_mean", "months_open"],
    "時段與星期": ["hour", "dow", "month"],
}


def r2(a, p):
    a, p = np.asarray(a, float), np.asarray(p, float)
    return float(1 - ((a - p) ** 2).sum() / ((a - a.mean()) ** 2).sum())


g, feats = load(("base", "cal", "wxlite"))
g = g[g.med4.notna() | g.mean4.notna()]
fit, te = g[g.split != "test"], g[g.split == "test"]
w = base_pred(fit, adj=True).clip(lower=1).values
params = dict(objective="reg:absoluteerror", eta=0.05, max_depth=10, subsample=0.8, colsample_bytree=0.8,
              tree_method="hist", max_cat_to_onehot=1, nthread=0)
m = xgb.train(params, xgb.DMatrix(fit[feats], fit.y, weight=w, enable_categorical=True), num_boost_round=1500)
m.save_model(str(OUT / "final_xgb.json"))
dte = xgb.DMatrix(te[feats], enable_categorical=True)
p_log = m.predict(dte)
p = np.expm1(p_log).clip(0)
b0 = base_pred(te)

res = {"R2": {
    "最終模型：站×小時（人數）": r2(te.n, p), "最終模型：站×小時（log）": r2(te.y, p_log),
    "最終模型：站×日": r2(te.assign(p=p).groupby(["o", "date"], observed=True).n.sum(),
                          te.assign(p=p).groupby(["o", "date"], observed=True).p.sum()),
    "最終模型：全網×日": r2(te.groupby("date").n.sum(), te.assign(p=p).groupby("date").p.sum()),
    "簡單基準：站×小時（人數）": r2(te.n, b0),
    "簡單基準：全網×日": r2(te.groupby("date").n.sum(), te.assign(b=b0).groupby("date").b.sum()),
}}
# R2 of day-to-day changes at network level (removes the easy "big stations are big" part)
nd = te.assign(p=p, b=b0).groupby("date")[["n", "p", "b"]].sum()
res["R2"]["全網每日「偏離平常」的部分（模型）"] = r2(nd.n - nd.n.mean(), nd.p - nd.n.mean())

# SHAP on a sample of test rows (log scale contributions)
samp = te.sample(60000, random_state=0)
contrib = m.predict(xgb.DMatrix(samp[feats], enable_categorical=True), pred_contribs=True)
sh = pd.DataFrame(np.abs(contrib[:, :-1]), columns=feats)
grp = {k: float(sh[[c for c in v if c in feats]].sum(axis=1).mean()) for k, v in GROUPS.items()}
other = [c for c in feats if not any(c in v for v in GROUPS.values())]
if other:
    grp["其他"] = float(sh[other].sum(axis=1).mean())
tot = sum(grp.values())
res["shap_share_all"] = {k: round(v / tot * 100, 1) for k, v in sorted(grp.items(), key=lambda x: -x[1])}
# same, but only on special days (holiday / typhoon), where the model departs most from history
spec = (samp.typhoon_off > 0) | (samp.holiday_type.astype(str) != "none")
if spec.any():
    shs = sh[spec.values]
    gs = {k: float(shs[[c for c in v if c in feats]].sum(axis=1).mean()) for k, v in GROUPS.items()}
    ts = sum(gs.values())
    res["shap_share_special_days"] = {k: round(v / ts * 100, 1) for k, v in sorted(gs.items(), key=lambda x: -x[1])}
res["shap_top_features"] = sh.mean().sort_values(ascending=False).head(12).round(4).to_dict()
res = json.loads(json.dumps(res, default=float))
(OUT / "explain_final.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
