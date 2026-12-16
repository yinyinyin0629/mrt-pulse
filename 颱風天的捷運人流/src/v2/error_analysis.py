"""Where does the validation error (2026/1-6) come from?  Uses val_preds_<tag>.pkl, column <model>.
For each slice: share of total absolute error, WAPE inside the slice, and bias (sum pred / sum actual - 1).
Usage: python src/v2/error_analysis.py [tag] [model]
"""
import sys
import numpy as np
import pandas as pd

from common import OUT, TABLE, day_type, ROOT

tag = sys.argv[1] if len(sys.argv) > 1 else "obj"
model = sys.argv[2] if len(sys.argv) > 2 else "xgb"
v = pd.read_pickle(OUT / f"val_preds_{tag}.pkl")
v["o"] = v.o.astype(str)
t = pd.read_pickle(TABLE)[["o", "hour", "date", "dow", "is_workday", "holiday_type", "is_makeup_workday",
                           "typhoon_off", "typhoon_p1", "typhoon_p2", "nye", "fc_precip_day", "st_daily_mean",
                           "pre_long_holiday", "post_long_holiday", "vac_mismatch"]]
t["o"] = t.o.astype(str)
d = v[["o", "hour", "date", "n", model, "st_weekend_ratio"]].merge(t, on=["o", "hour", "date"])
d["p"] = d[model]
d["ae"] = (d.p - d.n).abs()
d["err"] = d.p - d.n
TOT = d.ae.sum()
d["day_type"] = day_type(d)
d["st_type"] = pd.cut(d.st_weekend_ratio, [0, 0.6, 0.95, 9], labels=["通勤", "混合", "休閒"]).astype(str)
d["hour_grp"] = pd.cut(d.hour, [-1, 1, 6, 9, 16, 19, 23], labels=["深夜0-1", "清晨5-6", "早峰7-9", "日間10-16",
                                                                 "晚峰17-19", "晚間20-23"]).astype(str)
d["size"] = pd.qcut(d.st_daily_mean, 5, labels=["最小20%", "小", "中", "大", "最大20%"]).astype(str)
d["wk"] = np.where(d.dow >= 5, "週末", "平日")
d["rain"] = pd.cut(d.fc_precip_day, [-1, 0.1, 5, 20, 1e9], labels=["0", "0-5", "5-20", "20+"]).astype(str)


def table(key, top=None, sort="share"):
    s = d.groupby(key, observed=True).agg(n=("n", "sum"), p=("p", "sum"), ae=("ae", "sum"), rows=("n", "size"))
    s["誤差佔比%"] = (s.ae / TOT * 100).round(1)
    s["WAPE%"] = (s.ae / s.n * 100).round(2)
    s["偏差%"] = ((s.p / s.n - 1) * 100).round(1)
    s = s.sort_values("誤差佔比%" if sort == "share" else "WAPE%", ascending=False)
    if top:
        s = s.head(top)
    return s[["rows", "誤差佔比%", "WAPE%", "偏差%"]]


out = []
def show(title, tb):
    try:
        md = tb.to_markdown()
    except ImportError:            # tabulate not installed
        md = "```\n" + tb.to_string() + "\n```"
    out.append(f"\n### {title}\n\n" + md)
    print(f"\n== {title}\n{tb.to_string()}")


print(f"model {model}: val WAPE {TOT / d.n.sum() * 100:.2f}%  rows {len(d):,}")
show("日子類型", table("day_type"))
show("平日 / 週末", table("wk"))
show("時段", table("hour_grp"))
show("每個小時", table("hour", sort="share"))
show("車站類型", table("st_type"))
show("車站規模（依平均日運量分 5 組）", table("size"))
show("預報日雨量", table(["wk", "rain"]))
show("誤差最大的 15 站（佔比）", table("o", 15))
show("WAPE 最高的 15 站", table("o", 15, sort="wape"))
dd = d.groupby("date").agg(n=("n", "sum"), p=("p", "sum"), ae=("ae", "sum"), dt=("day_type", "first"))
dd["誤差佔比%"] = (dd.ae / TOT * 100).round(2)
dd["站×小時 WAPE%"] = (dd.ae / dd.n * 100).round(1)
dd["全網偏差%"] = ((dd.p / dd.n - 1) * 100).round(1)
show("誤差最大的 15 天", dd.sort_values("誤差佔比%", ascending=False).head(15)[["dt", "誤差佔比%", "站×小時 WAPE%", "全網偏差%"]])
# concentration
srt = np.sort(d.ae.values)[::-1]
cum = np.cumsum(srt) / srt.sum()
conc = {f"前{q}% 的站×小時": f"{cum[int(len(srt) * q / 100) - 1] * 100:.1f}% 的誤差" for q in (1, 5, 10, 25)}
print("\n== 誤差集中度", conc)
out.append("\n### 誤差集中度\n\n" + "\n".join(f"- {k}：{v}" for k, v in conc.items()))
# normal-day noise floor: how much of the normal-day error is irreducible-looking (small relative error)
nd = d[d.day_type == "normal"]
rel = (nd.p / nd.n.clip(lower=1) - 1).abs()
print("\n== 一般日：相對誤差 <10% 的列佔誤差", f"{nd.ae[rel < 0.1].sum() / nd.ae.sum() * 100:.1f}%")
(ROOT / "docs" / f"error_analysis_{tag}_{model}.md").write_text(
    f"# 驗證期誤差分析（{model}，2026/1–6）\n\n整體 WAPE {TOT / d.n.sum() * 100:.2f}%。"
    "誤差佔比 = 該組的絕對誤差 ÷ 全部絕對誤差；偏差 = 預測總量 ÷ 實際總量 − 1（正值 = 高估）。\n"
    + "\n".join(out), encoding="utf-8")
