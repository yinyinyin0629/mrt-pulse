"""Package the v2 model results into deliverables/model_results_v2/ (tables, predictions, charts, docs)."""
from pathlib import Path
import json
import shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "v2"
DST = ROOT / "deliverables" / "model_results_v2"
for sub in ("tables", "predictions", "figures", "docs"):
    (DST / sub).mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
rd = lambda f: json.loads((RES / f).read_text(encoding="utf-8"))

NAMES = {"b0": "基準：過去4週中位數", "b0adj": "基準：依日子類型切換", "b1": "切換基準×事件比例",
         "lgbm_ratio": "LightGBM（比例）", "cat": "CatBoost", "xgb_final": "XGBoost（日雨量）",
         "xgb_tuned": "XGBoost（加權絕對誤差＋調參）★最終", "lstm": "LSTM",
         "ens_xgb_lstm": "XGBoost+LSTM平均", "ens_tuned_lstm": "XGBoost（調參）+LSTM平均"}

# 1. final test comparison
fc = rd("final_comparison.json")
rows = []
for m, r in fc.items():
    rows.append({"模型": NAMES.get(m, m), "站×小時WAPE%": r["station_hour_wape"], "站×日WAPE%": r["station_day_wape"],
                 "全網×日WAPE%": r["network_day_wape"],
                 **{f"{k}%": v for k, v in r["by_day_type"].items()},
                 **{f"站型_{k}%": v for k, v in r.get("by_station_type", {}).items()}})
comp = pd.DataFrame(rows).rename(columns={"normal%": "一般日%", "holiday%": "假日%", "typhoon_off%": "颱風停班%",
                                          "typhoon_after%": "颱風隔天%", "站型_commute%": "通勤站%",
                                          "站型_mixed%": "混合站%", "站型_leisure%": "休閒站%"})
arx = rd("metrics_arx.json")["test"]
comp = pd.concat([comp, pd.DataFrame([{"模型": "自我迴歸ARX（全網日總量）", "全網×日WAPE%": arx["network_day_wape"],
                                       "一般日%": arx["by_day_type"].get("normal"), "假日%": arx["by_day_type"].get("holiday"),
                                       "颱風停班%": arx["by_day_type"].get("typhoon_off"),
                                       "颱風隔天%": arx["by_day_type"].get("typhoon_after")}])], ignore_index=True)
comp.to_csv(DST / "tables" / "1_測試期模型比較.csv", index=False, encoding="utf-8-sig")

# 2. validation experiments (model / objective / tuning / feature groups)
val = []
def add(group, label, f, model):
    r = rd(f)["results"]["val"][model]
    val.append({"實驗": group, "設定": label, "驗證期WAPE%": r["station_hour_wape"],
                "一般日%": r["by_day_type"].get("normal"), "假日%": r["by_day_type"].get("holiday")})
for lab, f in [("只有歷史人數", "metrics_tabular_abl_base.json"), ("+節日事件", "metrics_tabular_abl_cal.json"),
               ("+節日+天氣（含每小時）", "metrics_tabular_v3.json"), ("+節日+天氣（只用日雨量）", "metrics_tabular_v4_wxlite.json")]:
    add("特徵組合（XGBoost）", lab, f, "xgb")
for m, lab in [("xgb", "log人數＋平方誤差（原本）"), ("xgb_w", "依規模加權"), ("xgb_l1w", "依規模加權＋絕對誤差"),
               ("xgb_tw", "Tweedie"), ("xgb_pois", "Poisson")]:
    add("訓練目標（XGBoost）", lab, "metrics_tabular_obj.json", m)
for k, lab in [("d8", "深度8"), ("d12", "深度12"), ("eta05", "學習率0.05＋1500輪 ★"), ("mcw20", "min_child_weight 20"),
               ("col06", "欄位抽樣0.6")]:
    add("調參（加權絕對誤差）", lab, f"metrics_tabular_tune_{k}.json", "xgb_l1w")
add("車站分群特徵", "+車站分群", "metrics_tabular_cluster.json", "xgb_l1w")
for m, lab in [("lgbm", "LightGBM"), ("lgbm_ratio", "LightGBM（比例）"), ("cat", "CatBoost")]:
    add("其他模型（日雨量特徵）", lab, "metrics_tabular_v4_wxlite.json", m)
lv = rd("metrics_lstm.json")["val"]["lstm"]
val.append({"實驗": "其他模型", "設定": "LSTM", "驗證期WAPE%": lv["station_hour_wape"],
            "一般日%": lv["by_day_type"].get("normal"), "假日%": lv["by_day_type"].get("holiday")})
pd.DataFrame(val).to_csv(DST / "tables" / "2_驗證期實驗.csv", index=False, encoding="utf-8-sig")

# 3. typhoon leave-one-out, feature importance
lo = rd("typhoon_loto.json")
pd.DataFrame(lo["by_typhoon"]).T.assign(**{}).rename(columns={"tree": "樹模型", "rule": "切換基準×颱風比例",
                                                               "blend": "兩者平均"}) \
    .to_csv(DST / "tables" / "3_颱風留一驗證.csv", encoding="utf-8-sig")
# importance of the FINAL model (walk-forward MAIN fit: train 2023-2025, all review fixes, tag "fixed")
imp = pd.read_csv(RES / "wf_final_importance.csv", index_col=0).iloc[:, 0].sort_values(ascending=False).rename("gain")
(imp / imp.sum() * 100).round(2).rename("重要度%").to_csv(DST / "tables" / "4_最終模型特徵重要度.csv",
                                                         encoding="utf-8-sig", index_label="特徵")

# 4. test-period predictions of the final model (+ LSTM, baseline)
key = ["o", "hour", "date"]
fin = pd.read_pickle(RES / "test_preds_final2.pkl")
ls = pd.read_pickle(RES / "test_preds_lstm.pkl")[key + ["lstm"]]
fin["o"], ls["o"] = fin.o.astype(str), ls.o.astype(str)
p = fin.merge(ls, on=key, how="left")
out = p[["date", "hour", "o", "n", "xgb_l1w", "lstm", "b0"]].rename(
    columns={"date": "日期", "hour": "小時", "o": "車站", "n": "實際進站", "xgb_l1w": "預測_最終XGBoost",
             "lstm": "預測_LSTM", "b0": "預測_基準"})
out[["預測_最終XGBoost", "預測_LSTM", "預測_基準"]] = out[["預測_最終XGBoost", "預測_LSTM", "預測_基準"]].round(0)
out.sort_values(["日期", "車站", "小時"]).to_csv(DST / "predictions" / "測試期逐站逐時預測_2026-07至10.csv",
                                             index=False, encoding="utf-8-sig")
day = p.groupby("date")[["n", "xgb_l1w", "lstm", "b0"]].sum()
day.round(0).rename(columns={"n": "實際", "xgb_l1w": "最終XGBoost", "lstm": "LSTM", "b0": "基準"}) \
    .to_csv(DST / "predictions" / "測試期全網每日預測.csv", encoding="utf-8-sig", index_label="日期")

# 5. charts
f, ax = plt.subplots(figsize=(14, 4.8))
ax.plot(day.index, day.n / 1e4, color="#1A1D21", lw=2, label="實際")
ax.plot(day.index, day.xgb_l1w / 1e4, color="#0B6BBF", lw=1.6, label="最終 XGBoost")
ax.plot(day.index, day.b0 / 1e4, color="#9AA3AE", lw=1.2, ls="--", label="基準（過去4週中位數）")
for d, name in [("2026-07-10", "巴威"), ("2026-10-23", "薔琵")]:
    ax.annotate(name + "颱風", (pd.Timestamp(d), day.n.loc[d] / 1e4), xytext=(10, -30), textcoords="offset points",
                color="#D90F33", arrowprops=dict(arrowstyle="->", color="#D90F33"))
ax.set_ylabel("全網每日進站（萬人次）"); ax.set_title("測試期 2026/7–10：全網每日實際 vs 預測")
ax.grid(alpha=.3); ax.legend()
f.tight_layout(); f.savefig(DST / "figures" / "1_測試期全網每日實際vs預測.png", dpi=140)

c = comp.dropna(subset=["站×小時WAPE%"]).sort_values("站×小時WAPE%")
f, ax = plt.subplots(figsize=(9, 5))
cols = ["#0B6BBF" if "最終" in m else "#9AA3AE" for m in c["模型"]]
ax.barh(c["模型"], c["站×小時WAPE%"], color=cols)
for y, v in enumerate(c["站×小時WAPE%"]):
    ax.text(v + 0.1, y, f"{v:.2f}%", va="center")
ax.invert_yaxis(); ax.set_xlabel("測試期 站×小時 WAPE（%，越低越好）"); ax.set_title("各模型測試期誤差")
f.tight_layout(); f.savefig(DST / "figures" / "2_各模型測試期誤差.png", dpi=140)

typ = comp.set_index("模型")[["一般日%", "假日%", "颱風停班%", "颱風隔天%"]].loc[
    [NAMES["b1"], NAMES["xgb_tuned"], NAMES["lstm"], NAMES["ens_tuned_lstm"]]]
f, ax = plt.subplots(figsize=(10, 4.5))
typ.T.plot(kind="bar", ax=ax, color=["#9AA3AE", "#0B6BBF", "#D9541E", "#0E8F5B"], rot=0)
ax.set_ylabel("WAPE %"); ax.set_title("依日子類型：各模型測試期誤差"); ax.grid(axis="y", alpha=.3)
f.tight_layout(); f.savefig(DST / "figures" / "3_依日子類型誤差.png", dpi=140)

ZH = {"base_adj": "依日子類型切換的基準", "typhoon_off_ntpc": "颱風停班（新北）", "typhoon_off_tpe": "颱風停班（台北）",
      "typhoon_off": "颱風停班", "med4": "過去4週中位數", "mean4": "過去4週平均", "typhoon_day_idx": "颱風第幾天",
      "wk4": "過去4個平日中位數", "sun4": "過去4個週日中位數", "weekday_off": "平日放假", "chuxi": "除夕",
      "labor_day": "勞動節", "lag7": "上週同時段", "lag14": "2週前同時段", "lag1d": "昨天同時段",
      "long_weekend": "長連假", "holiday_block_len": "連假長度", "is_makeup_workday": "補班日", "hour": "小時",
      "o": "車站", "dow": "星期幾", "cny": "春節", "holiday_type": "假日類型", "is_workday": "是否上班日",
      "fc_precip_day": "預報日雨量", "fc_wet_hours_day": "預報降雨時數", "pre_long_holiday": "連假前一天",
      "post_long_holiday": "收假日", "typhoon_p1": "颱風隔天", "warn_gust": "警報×陣風", "nye": "跨年夜",
      "vac_mismatch": "寒暑假交界", "holiday_block_pos": "連假第幾天", "st_weekend_ratio": "車站平假日比"}
top = (imp / imp.sum() * 100).head(15)[::-1]
top.index = [f"{ZH.get(k, k)}（{k}）" for k in top.index]
f, ax = plt.subplots(figsize=(9, 5.5))
ax.barh(top.index, top.values, color="#0B6BBF"); ax.set_xlabel("重要度（gain，%）")
ax.set_title("最終模型前 15 個重要特徵"); f.tight_layout(); f.savefig(DST / "figures" / "4_特徵重要度.png", dpi=140)

# 5b. walk-forward evaluation (frozen config, train 2023+ with 2023 weather filled by observations)
wf = rd("walkforward_final.json")    # final run with all review fixes + typhoon module
lab = {"F1": "2024下半年", "F2": "2025上半年", "F3": "2025下半年", "MAIN": "2026全年(1-10月)",
       "2026H1": "2026上半年", "2026H2": "2026/7-10月"}
rows = []
for k in ["F1", "F2", "F3", "MAIN", "2026H1", "2026H2"]:
    m, b, ba = wf[k]["model"], wf[k]["baseline"], wf[k]["baseline_adj"]
    rows.append({"期間": lab[k], "訓練資料": {"F1": "2023/1–2024/6", "F2": "2023/1–2024/12", "F3": "2023/1–2025/6"}.get(k, "2023/1–2025/12"),
                 "基準WAPE%": b["station_hour_wape"], "基準(依日子類型)WAPE%": ba["station_hour_wape"],
                 "模型WAPE%": m["station_hour_wape"],
                 "模型站×日%": m["station_day_wape"], "模型全網×日%": m["network_day_wape"],
                 "基準全網×日%": b["network_day_wape"],
                 **{f"{zh}%": m["by_day_type"].get(en) for en, zh in [("normal", "一般日"), ("holiday", "假日"),
                    ("typhoon_off", "颱風停班"), ("typhoon_after", "颱風隔天"), ("makeup_workday", "補班日")]},
                 **{f"{zh}天數": m["days_by_type"].get(en) for en, zh in [("holiday", "假日"), ("typhoon_off", "颱風停班")]}})
pd.DataFrame(rows).to_csv(DST / "tables" / "6_時間序列交叉驗證與2026全年.csv", index=False, encoding="utf-8-sig")

main = pd.read_pickle(RES / "wf_final_MAIN.pkl")
main["o"] = main.o.astype(str)
main[["date", "hour", "o", "n", "model", "baseline"]].rename(columns={
    "date": "日期", "hour": "小時", "o": "車站", "n": "實際進站", "model": "預測_最終模型", "baseline": "預測_基準"}) \
    .round(0).sort_values(["日期", "車站", "小時"]) \
    .to_csv(DST / "predictions" / "2026全年逐站逐時預測_1至10月.csv", index=False, encoding="utf-8-sig")
dm = main.groupby("date")[["n", "model", "baseline"]].sum()
dm.round(0).rename(columns={"n": "實際", "model": "最終模型", "baseline": "基準"}) \
    .to_csv(DST / "predictions" / "2026全年全網每日預測.csv", encoding="utf-8-sig", index_label="日期")
f, ax = plt.subplots(figsize=(15, 4.8))
ax.plot(dm.index, dm.n / 1e4, color="#1A1D21", lw=1.8, label="實際")
ax.plot(dm.index, dm.model / 1e4, color="#0B6BBF", lw=1.3, label="最終模型（用 2023–2025 訓練）")
ax.plot(dm.index, dm.baseline / 1e4, color="#9AA3AE", lw=1, ls="--", label="基準（過去4週中位數）")
for d, name in [("2026-02-16", "除夕"), ("2026-07-10", "巴威颱風"), ("2026-10-23", "薔琵颱風")]:
    ax.annotate(name, (pd.Timestamp(d), dm.n.loc[d] / 1e4), xytext=(8, -26), textcoords="offset points",
                color="#D90F33", arrowprops=dict(arrowstyle="->", color="#D90F33"))
ax.set_ylabel("全網每日進站（萬人次）"); ax.set_title("2026 年 1–10 月：全網每日實際 vs 預測（模型只用 2023–2025 年訓練）")
ax.grid(alpha=.3); ax.legend(loc="lower left")
f.tight_layout(); f.savefig(DST / "figures" / "0_2026全年全網每日實際vs預測.png", dpi=140)

per = pd.DataFrame(rows).set_index("期間").loc[[lab[k] for k in ["F1", "F2", "F3", "2026H1", "2026H2"]]]
f, ax = plt.subplots(figsize=(10, 4.5))
x = np.arange(len(per))
ax.bar(x - 0.27, per["基準WAPE%"], 0.27, color="#C5CBD3", label="基準：過去4週中位數")
ax.bar(x, per["基準(依日子類型)WAPE%"], 0.27, color="#6E7B8C", label="基準：放假日改用週日")
ax.bar(x + 0.27, per["模型WAPE%"], 0.27, color="#0B6BBF", label="最終模型")
for i, (b, a, m) in enumerate(zip(per["基準WAPE%"], per["基準(依日子類型)WAPE%"], per["模型WAPE%"])):
    for dx, v in ((-0.27, b), (0, a), (0.27, m)):
        ax.text(i + dx, v + 0.15, f"{v:.1f}", ha="center", fontsize=9)
ax.set_xticks(x); ax.set_xticklabels(per.index); ax.set_ylabel("站×小時 WAPE %")
ax.set_title("時間序列交叉驗證：每個期間都只用「之前」的資料訓練"); ax.legend(); ax.grid(axis="y", alpha=.3)
f.tight_layout(); f.savefig(DST / "figures" / "5_時間序列交叉驗證.png", dpi=140)

# 6. copy docs and supporting figures
for src, dst in [("docs/model_report_v2.md", "docs/模型報告_v2.md"),
                 ("docs/error_analysis_obj_xgb_l1w.md", "docs/誤差分析.md"),
                 ("docs/eda_v2/README.md", "docs/EDA_v2.md"),
                 ("docs/station_clusters/README.md", "docs/車站分群.md")]:
    shutil.copy(ROOT / src, DST / dst)
for fig in list((ROOT / "docs" / "eda_v2").glob("*.png")) + list((ROOT / "docs" / "station_clusters").glob("*.png")):
    shutil.copy(fig, DST / "figures" / fig.name)
print("written to", DST)

