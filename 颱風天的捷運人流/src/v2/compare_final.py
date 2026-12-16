"""Final test-period comparison of every model on the same rows (2026-07..10).
The XGBoost+LSTM ensemble is a pre-specified equal-weight average (not tuned on test)."""
import pandas as pd

from common import evaluate, save, OUT

key = ["o", "hour", "date"]
v3 = pd.read_pickle(OUT / "test_preds_v3.pkl")                # baselines + v3 tree models, plus day-type columns
v4 = pd.read_pickle(OUT / "test_preds_v4_wxlite.pkl")[key + ["xgb"]].rename(columns={"xgb": "xgb_final"})
ls = pd.read_pickle(OUT / "test_preds_lstm.pkl")[key + ["lstm"]]
tuned = pd.read_pickle(OUT / "test_preds_final2.pkl")[key + ["xgb_l1w"]].rename(columns={"xgb_l1w": "xgb_tuned"})
for d in (v3, v4, ls, tuned):
    d["o"] = d.o.astype(str)
df = v3.merge(v4, on=key).merge(ls, on=key).merge(tuned, on=key)   # LSTM lacks 441 rows of a new station
df["ens_xgb_lstm"] = (df.xgb_final + df.lstm) / 2
df["ens_tuned_lstm"] = (df.xgb_tuned + df.lstm) / 2
models = ["b0", "b0adj", "b1", "lgbm_ratio", "cat", "xgb_final", "xgb_tuned", "lstm", "ens_xgb_lstm",
          "ens_tuned_lstm"]
res = evaluate(df, models)
save("final_comparison.json", res)

names = {"b0": "基準：過去 4 週中位數", "b0adj": "基準：依日子類型切換", "b1": "切換基準 × 事件比例",
         "lgbm_ratio": "LightGBM（比例）", "cat": "CatBoost", "xgb_final": "XGBoost（日雨量）",
         "xgb_tuned": "XGBoost（加權絕對誤差＋調參）", "lstm": "LSTM",
         "ens_xgb_lstm": "XGBoost + LSTM 平均", "ens_tuned_lstm": "XGBoost（調參）+ LSTM 平均"}
cols = ["normal", "holiday", "typhoon_off", "typhoon_after"]
print("| 模型 | 站×小時 | 站×日 | 全網×日 | 一般日 | 假日 | 颱風停班 | 颱風隔天 | 通勤站 | 休閒站 |")
print("|---|---|---|---|---|---|---|---|---|---|")
for m in models:
    r = res[m]
    bt, bs = r["by_day_type"], r.get("by_station_type", {})
    print(f"| {names[m]} | {r['station_hour_wape']} | {r['station_day_wape']} | {r['network_day_wape']} | "
          + " | ".join(str(bt.get(c, '-')) for c in cols) + f" | {bs.get('commute', '-')} | {bs.get('leisure', '-')} |")
print("rows", len(df), "days", r["days_by_type"])
