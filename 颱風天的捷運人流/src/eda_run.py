"""
EDA Script — Taipei MRT Ridership 2024-2026
Runs on all currently available monthly aggregated files in data/processed/monthly/
Covers all 18 items in the EDA Plan (descriptive statistics).
"""
from pathlib import Path
import pandas as pd
import numpy as np

ROOT    = Path("C:/Users/81063/.gemini/antigravity/scratch/mrt-pulse")
MONTHLY = ROOT / "data" / "processed" / "monthly"

# ── Load all available monthly files ──────────────────────────────────────────
def load_all():
    ef = sorted(MONTHLY.glob("entries_*.csv"))
    xf = sorted(MONTHLY.glob("exits_*.csv"))
    months = sorted(f.stem.replace("entries_","") for f in ef)
    print(f"Loaded months ({len(months)}): {months}\n")
    entries = pd.concat([pd.read_csv(f) for f in ef], ignore_index=True)
    exits   = pd.concat([pd.read_csv(f) for f in xf], ignore_index=True)
    entries["dt"]      = pd.to_datetime(entries["date"])
    entries["weekday"] = entries["dt"].dt.weekday        # 0=Mon … 6=Sun
    entries["hour"]    = entries["hour"].astype(int)
    exits["dt"]        = pd.to_datetime(exits["date"])
    return entries, exits

HOLIDAYS_LABEL = {
    # 2024
    "2024-01-01": "元旦",
    "2024-02-08": "春節初一", "2024-02-09": "春節初二", "2024-02-10": "春節初三",
    "2024-02-12": "春節初五（補假）",
    "2024-04-04": "清明節",
    "2024-04-05": "兒童節",
    "2024-06-10": "端午節",
    "2024-09-17": "中秋節",
    "2024-10-10": "國慶日",
    "2024-07-24": "凱米颱風", "2024-07-25": "凱米颱風（第二天）",
    "2024-10-02": "山陀兒颱風", "2024-10-03": "山陀兒颱風（第二天）",
    "2024-10-31": "康芮颱風",
    "2024-02-13": "春節補假", "2024-02-14": "春節補假",
    "2024-12-31": "跨年夜",
    "2024-02-28": "和平紀念日", "2025-02-28": "和平紀念日", "2026-02-27": "和平紀念日（補假）",
    "2024-05-01": "勞動節", "2025-05-01": "勞動節", "2026-05-01": "勞動節",
    # 2025（含 2025 年新增之教師節、光復節、行憲紀念日）
    "2025-01-01": "元旦",
    "2025-01-27": "春節（彈性放假）", "2025-01-28": "除夕", "2025-01-29": "春節初一",
    "2025-01-30": "春節初二", "2025-01-31": "春節初三",
    "2025-04-03": "兒童節（補假）", "2025-04-04": "清明節",
    "2025-05-30": "端午節（補假）",
    "2025-09-29": "教師節（補假）",
    "2025-10-06": "中秋節",
    "2025-10-10": "國慶日",
    "2025-10-24": "光復節（補假）",
    "2025-12-25": "行憲紀念日",
    "2025-12-31": "跨年夜",
    # 2026
    "2026-01-01": "元旦",
    "2026-02-16": "除夕", "2026-02-17": "春節初一", "2026-02-18": "春節初二",
    "2026-02-19": "春節初三", "2026-02-20": "春節（補假）",
    "2026-04-03": "兒童節（補假）", "2026-04-06": "清明節（補假）",
    "2026-06-19": "端午節",
    "2026-07-10": "巴威颱風", "2026-07-11": "巴威颱風（週六）",
    "2026-09-25": "中秋節",
    "2026-09-28": "教師節",
    "2026-10-09": "國慶連假",
    "2026-10-10": "國慶日",
    "2026-10-23": "薔琵颱風",
    "2026-10-24": "薔琵颱風（隔日週六）",
    "2026-10-26": "光復節（補假）",
}
TYPHOON_DAYS = ["2024-07-24","2024-07-25","2024-10-02","2024-10-03","2024-10-31",
                "2026-07-10","2026-07-11","2026-10-23","2026-10-24"]

SEP = "=" * 60

def print_section(title):
    print(f"\n{SEP}")
    print(f"  {title}")
    print(SEP)

# ══════════════════════════════════════════════════════════════════
# SECTION 0 — Dataset Overview
# ══════════════════════════════════════════════════════════════════
def s0_overview(entries):
    print_section("SECTION 0 — 資料集總覽")
    print(f"總筆數（Station-Hour-Day rows）: {len(entries):>12,}")
    print(f"起訖日期  : {entries['date'].min()} ~ {entries['date'].max()}")
    print(f"涵蓋天數  : {entries['date'].nunique()} 天")
    print(f"涵蓋站點  : {entries['o'].nunique()} 個")
    print(f"涵蓋小時  : {sorted(entries['hour'].unique())}")
    print(f"總旅次人次: {entries['n'].sum():>12,} 人次")

# ══════════════════════════════════════════════════════════════════
# SECTION 1 — 全網每日流量
# ══════════════════════════════════════════════════════════════════
def s1_daily_network(entries):
    print_section("SECTION 1 — 全網每日旅次總量")
    daily = entries.groupby("date")["n"].sum()
    daily.index = pd.to_datetime(daily.index)
    daily_df = daily.reset_index()
    daily_df.columns = ["date","total"]
    daily_df["weekday"] = daily_df["date"].dt.weekday
    daily_df["is_weekend"] = daily_df["weekday"].isin([5,6])

    print(f"\n── 全體（{len(daily_df)} 天）──")
    print(daily_df["total"].describe().rename({
        "count":"天數","mean":"平均","std":"標準差","min":"最小值",
        "25%":"Q1","50%":"中位數","75%":"Q3","max":"最大值"}).map("{:,.0f}".format))

    # Weekday vs Weekend
    for label, mask in [("平日（週一~五）", ~daily_df["is_weekend"]),
                        ("假日（週六~日）",  daily_df["is_weekend"])]:
        sub = daily_df[mask]["total"]
        print(f"\n── {label}（{len(sub)} 天）──")
        print(f"  平均: {sub.mean():>10,.0f}  |  中位數: {sub.median():>10,.0f}  |  SD: {sub.std():>10,.0f}")
        print(f"  最大: {sub.max():>10,.0f}  |  最小 : {sub.min():>10,.0f}")

    # Monthly average
    print("\n── 逐月平均日旅次 ──")
    daily_df["ym"] = daily_df["date"].dt.to_period("M")
    monthly_avg = daily_df.groupby("ym")["total"].mean()
    for ym, v in monthly_avg.items():
        print(f"  {ym}: {v:>12,.0f} 人次/天")

    # Top 10 / Bottom 10
    print("\n── Top 10 最高流量日 ──")
    top10 = daily_df.nlargest(10, "total")[["date","total","weekday"]]
    top10["星期"] = top10["weekday"].map({0:"週一",1:"週二",2:"週三",3:"週四",4:"週五",5:"週六",6:"週日"})
    top10["備註"] = top10["date"].astype(str).map(HOLIDAYS_LABEL).fillna("")
    for _, r in top10.iterrows():
        print(f"  {r['date'].date()}（{r['星期']}）{r['total']:>12,.0f} 人次  {r['備註']}")

    print("\n── Top 10 最低流量日 ──")
    bot10 = daily_df.nsmallest(10, "total")[["date","total","weekday"]]
    bot10["星期"] = bot10["weekday"].map({0:"週一",1:"週二",2:"週三",3:"週四",4:"週五",5:"週六",6:"週日"})
    bot10["備註"] = bot10["date"].astype(str).map(HOLIDAYS_LABEL).fillna("")
    for _, r in bot10.iterrows():
        print(f"  {r['date'].date()}（{r['星期']}）{r['total']:>12,.0f} 人次  {r['備註']}")

    return daily_df

# ══════════════════════════════════════════════════════════════════
# SECTION 2 — 逐小時流量分佈
# ══════════════════════════════════════════════════════════════════
def s2_hourly(entries):
    print_section("SECTION 2 — 全網逐小時流量分布（平日 vs 假日）")
    # 全網 = 每個 (日期, 小時) 先把所有車站加總，再對日期取平均；
    # 缺少紀錄的小時（如 2~4 時僅跨年夜有營運）補 0，避免少數日期扭曲平均。
    net = (entries.groupby(["date", "hour"])["n"].sum()
                  .unstack(fill_value=0)
                  .reindex(columns=range(24), fill_value=0))
    is_we = pd.to_datetime(net.index).weekday >= 5
    for label, mask in [("平日", ~is_we), ("假日", is_we)]:
        sub = net[mask]
        print(f"\n── {label} 逐小時全網平均人次（各站加總，{len(sub)} 天）──")
        print("  時段   平均人次      標準差")
        for h in range(24):
            m, s = sub[h].mean(), sub[h].std()
            bar = "█" * int(m / 10000)
            print(f"  {h:>2}h  {m:>10,.0f}  ±{s:>8,.0f}  {bar}")

# ══════════════════════════════════════════════════════════════════
# SECTION 3 — 車站排行
# ══════════════════════════════════════════════════════════════════
def s3_station_rank(entries):
    print_section("SECTION 3 — 車站平均日旅次排行")
    daily_st = entries.groupby(["date","o"])["n"].sum().reset_index()
    station_avg = daily_st.groupby("o")["n"].agg(["mean","std","min","max"])
    station_avg["CV"] = station_avg["std"] / station_avg["mean"]
    station_avg = station_avg.sort_values("mean", ascending=False)

    print("\n── Top 15 最繁忙車站（平均日進站旅次） ──")
    for i, (sta, r) in enumerate(station_avg.head(15).iterrows(), 1):
        print(f"  {i:>2}. {sta:<10} 平均 {r['mean']:>7,.0f} 人/天  SD={r['std']:>6,.0f}  CV={r['CV']:.3f}")

    print("\n── Bottom 10 最冷清車站（平均日進站旅次） ──")
    for i, (sta, r) in enumerate(station_avg.tail(10).iterrows(), 1):
        print(f"  {i:>2}. {sta:<10} 平均 {r['mean']:>7,.0f} 人/天  CV={r['CV']:.3f}")

    print("\n── Top 10 流量最不穩定車站（Coefficient of Variation 最高） ──")
    cv_top = station_avg.sort_values("CV", ascending=False).head(10)
    print("  （CV 越高 = 人潮越忽多忽少，特殊日衝擊越大，模型最難預測）")
    for sta, r in cv_top.iterrows():
        print(f"  {sta:<10} CV={r['CV']:.3f}  平均={r['mean']:>7,.0f}  SD={r['std']:>6,.0f}")

    return station_avg

# ══════════════════════════════════════════════════════════════════
# SECTION 4 — 通勤站 vs 休閒站
# ══════════════════════════════════════════════════════════════════
def s4_station_type(entries):
    print_section("SECTION 4 — 車站類型：臥城（通勤）vs 商圈（休閒）")
    daily_st = entries.groupby(["date","o","weekday"])["n"].sum().reset_index()
    daily_st["is_weekend"] = daily_st["weekday"].isin([5,6])
    pivot = daily_st.groupby(["o","is_weekend"])["n"].mean().unstack()
    pivot.columns = ["平日均量","假日均量"]
    pivot["假日平日比"] = pivot["假日均量"] / pivot["平日均量"]
    pivot = pivot.dropna()

    print("\n── Top 10 休閒型車站（假日 >> 平日）──")
    print("  （假日平日比 > 1 代表假日更多人，屬娛樂商圈型）")
    for sta, r in pivot.sort_values("假日平日比", ascending=False).head(10).iterrows():
        print(f"  {sta:<10} 假日={r['假日均量']:>7,.0f}  平日={r['平日均量']:>7,.0f}  比={r['假日平日比']:.3f}")

    print("\n── Top 10 通勤型車站（平日 >> 假日）──")
    print("  （假日平日比 < 1 代表假日人少，屬住宅區/辦公區型）")
    for sta, r in pivot.sort_values("假日平日比", ascending=True).head(10).iterrows():
        print(f"  {sta:<10} 假日={r['假日均量']:>7,.0f}  平日={r['平日均量']:>7,.0f}  比={r['假日平日比']:.3f}")

# ══════════════════════════════════════════════════════════════════
# SECTION 5 — 颱風日衝擊分析
# ══════════════════════════════════════════════════════════════════
def s5_typhoon(entries, daily_df):
    print_section("SECTION 5 — 颱風假衝擊分析")
    # Normal weekday baseline (exclude known holidays & typhoon days)
    all_special = set(HOLIDAYS_LABEL.keys())
    normal_wday = daily_df[
        (~daily_df["date"].astype(str).isin(all_special)) &
        (daily_df["weekday"] < 5)
    ]["total"]
    baseline = normal_wday.mean()
    # 週末颱風日改與「同一星期幾」的正常日比較（週六 ≠ 週日）
    normal_all = daily_df[~daily_df["date"].astype(str).isin(all_special)]
    we_base = normal_all.groupby("weekday")["total"].mean()
    print(f"正常平日全網平均旅次基準: {baseline:,.0f} 人次/天")
    print(f"正常週六 / 週日基準    : {we_base[5]:,.0f} / {we_base[6]:,.0f} 人次/天")

    typhoon_in_data = [d for d in TYPHOON_DAYS if d in daily_df["date"].astype(str).values]
    print(f"\n── 颱風假衝擊係數（現有資料中有 {len(typhoon_in_data)} 天颱風假）──")
    for d in typhoon_in_data:
        row = daily_df[daily_df["date"].astype(str) == d]
        if row.empty: continue
        v = row["total"].values[0]
        wd = int(row["weekday"].values[0])
        base, bname = (we_base[wd], "週六" if wd == 5 else "週日") if wd >= 5 else (baseline, "平日")
        pct = (v - base) / base * 100
        label = HOLIDAYS_LABEL.get(d, "")
        print(f"  {d}（{label}）: {v:>12,.0f} 人次  衝擊率: {pct:>+.1f}%  "
              f"（相當於正常{bname}的 {v/base:.1%}）")

# ══════════════════════════════════════════════════════════════════
# SECTION 6 — 晨峰 vs 晚峰
# ══════════════════════════════════════════════════════════════════
def s6_peak(entries):
    print_section("SECTION 6 — 早晚尖峰深度分析（平日）")
    wday = entries[~entries["weekday"].isin([5,6])]
    morning   = wday[wday["hour"].isin([7,8,9])]
    evening   = wday[wday["hour"].isin([17,18,19])]

    print("\n── 早尖峰（07~09h）進站最多車站 ──")
    m_top = morning.groupby("o")["n"].sum().sort_values(ascending=False).head(10)
    for sta, v in m_top.items():
        print(f"  {sta:<10} {v:>10,.0f} 人次（早尖峰三小時總計）")

    print("\n── 晚尖峰（17~19h）進站最多車站 ──")
    e_top = evening.groupby("o")["n"].sum().sort_values(ascending=False).head(10)
    for sta, v in e_top.items():
        print(f"  {sta:<10} {v:>10,.0f} 人次（晚尖峰三小時總計）")

    print("\n── 早尖峰 vs 晚尖峰差異最大車站（型態不對稱）──")
    m_st = morning.groupby("o")["n"].sum()
    e_st = evening.groupby("o")["n"].sum()
    diff = (e_st - m_st).dropna().sort_values(ascending=False)
    print("  晚尖峰遠大於早尖峰（可能是目的地/商業區）:")
    for sta, v in diff.head(5).items():
        print(f"    {sta:<10} 晚多 {v:>8,.0f} 人次")
    print("  早尖峰遠大於晚尖峰（可能是起點/住宅區）:")
    for sta, v in diff.tail(5).items():
        print(f"    {sta:<10} 早多 {abs(v):>8,.0f} 人次")

# ══════════════════════════════════════════════════════════════════
# SECTION 7 — 深夜不夜城
# ══════════════════════════════════════════════════════════════════
def s7_night(entries):
    print_section("SECTION 7 — 深夜不夜城（23:00 ~ 00:59）")
    night = entries[entries["hour"].isin([23, 0])]
    total_by_sta = entries.groupby("o")["n"].sum()
    night_by_sta = night.groupby("o")["n"].sum()
    ratio = (night_by_sta / total_by_sta * 100).dropna().sort_values(ascending=False)
    print("\n  車站名稱     深夜人次佔比（深夜量／全日量）")
    for sta, v in ratio.head(10).items():
        bar = "▓" * int(v * 2)
        print(f"  {sta:<10} {v:.2f}%  {bar}")

# ══════════════════════════════════════════════════════════════════
# SECTION 8 — 資料品質確認
# ══════════════════════════════════════════════════════════════════
def s8_quality(entries):
    print_section("SECTION 8 — 資料品質確認")
    # Missing dates?
    all_dates = pd.date_range(entries["date"].min(), entries["date"].max(), freq="D")
    actual_dates = pd.to_datetime(entries["date"].unique())
    missing = set(all_dates.date) - set(actual_dates.date)
    print(f"預期日期總數: {len(all_dates)}")
    print(f"實際日期總數: {entries['date'].nunique()}")
    print(f"缺漏日期數  : {len(missing)}" + (f"  → {sorted(missing)}" if missing else "  ✅ 無缺漏"))

    # Station count per month
    print("\n── 各月份站點數（應穩定在 120 個）──")
    entries["ym"] = entries["date"].str[:7]
    sta_per_month = entries.groupby("ym")["o"].nunique()
    for ym, cnt in sta_per_month.items():
        flag = "✅" if cnt >= 119 else "⚠️"
        print(f"  {ym}: {cnt} 個站  {flag}")

    # Distribution of n
    print("\n── 人次（n）分佈統計（Station-Hour 粒度）──")
    desc = entries["n"].describe(percentiles=[.25,.5,.75,.95,.99])
    for k, v in desc.items():
        print(f"  {k:<8}: {v:>12,.1f}")
    zero_pct = (entries["n"] == 0).mean() * 100
    print(f"  人次=0 比例: {zero_pct:.1f}%（深夜末班後的零人次紀錄）")


# ══════════════════════════════════════════════════════════════════
# 共用：正常日（排除所有已標記特殊日）
# ══════════════════════════════════════════════════════════════════
SPECIAL = set(HOLIDAYS_LABEL.keys())

def same_weekday_baseline(series, d, weeks=(1, 2, 3, 4)):
    """d 之前 1~4 週同星期、且非特殊日的平均值。series 以 Timestamp 為 index。"""
    vals = []
    for w in weeks:
        p = d - pd.Timedelta(weeks=w)
        if p in series.index and p.strftime("%Y-%m-%d") not in SPECIAL:
            vals.append(series[p])
    return np.mean(vals) if vals else np.nan

# ══════════════════════════════════════════════════════════════════
# SECTION 9 — 颱風前夕逃命潮（計畫 #12）
# ══════════════════════════════════════════════════════════════════
TYPHOON_FIRST_DAYS = {"2024-07-24": "凱米", "2024-10-02": "山陀兒", "2024-10-31": "康芮",
                      "2026-07-10": "巴威", "2026-10-23": "薔琵"}
EVE_HOURS = [18, 19, 20, 21]

def s9_typhoon_eve(entries):
    print_section("SECTION 9 — 颱風前夕逃命潮（T-1 晚間 18~21h）")
    eve = entries[entries["hour"].isin(EVE_HOURS)]
    st = eve.groupby(["dt", "o"])["n"].sum().unstack(fill_value=0)   # 日期 × 車站
    net = st.sum(axis=1)
    rows = []
    for d0, name in TYPHOON_FIRST_DAYS.items():
        d = pd.Timestamp(d0) - pd.Timedelta(days=1)
        if d not in net.index:
            continue
        base = same_weekday_baseline(net, d)
        rows.append((name, d, net[d], base))
        print(f"\n── {name}颱風前夕 {d.date()}（週{'一二三四五六日'[d.weekday()]}）──")
        print(f"  全網 18~21h：{net[d]:>10,.0f}  vs 前 4 週同星期 {base:>10,.0f}  → {net[d]/base-1:>+6.1%}")
        # 各站變化
        bases = pd.Series({s: same_weekday_baseline(st[s], d) for s in st.columns})
        chg = pd.DataFrame({"eve": st.loc[d], "base": bases})
        chg = chg[chg["base"] >= 1000]                       # 排除基數太小的站
        chg["pct"] = chg["eve"] / chg["base"] - 1
        chg["diff"] = chg["eve"] - chg["base"]
        print("  增幅最大車站（基數 ≥1,000）：")
        for s, r in chg.sort_values("pct", ascending=False).head(5).iterrows():
            print(f"    {s:<10} {r['eve']:>7,.0f} vs {r['base']:>7,.0f}  {r['pct']:>+6.1%}")
        print("  降幅最大車站：")
        for s, r in chg.sort_values("pct").head(3).iterrows():
            print(f"    {s:<10} {r['eve']:>7,.0f} vs {r['base']:>7,.0f}  {r['pct']:>+6.1%}")
    # 逐小時：前夕當晚 vs 基準
    print("\n── 前夕逐小時全網變化（18/19/20/21h）──")
    hr = entries.groupby(["dt", "hour"])["n"].sum().unstack(fill_value=0)
    for d0, name in TYPHOON_FIRST_DAYS.items():
        d = pd.Timestamp(d0) - pd.Timedelta(days=1)
        parts = []
        for h in [16, 17] + EVE_HOURS + [22, 23]:
            b = same_weekday_baseline(hr[h], d)
            parts.append(f"{h}h {hr.loc[d, h]/b-1:+.0%}")
        print(f"  {name:<4} " + " | ".join(parts))

# ══════════════════════════════════════════════════════════════════
# SECTION 10 — 國定假日影響力排行（計畫 #13）
# ══════════════════════════════════════════════════════════════════
def holiday_group(label):
    for key, grp in [("除夕", "春節"), ("春節", "春節"), ("清明", "清明/兒童節"), ("兒童", "清明/兒童節"),
                     ("端午", "端午節"), ("中秋", "中秋節"), ("國慶", "國慶日"), ("元旦", "元旦"),
                     ("教師", "教師節"), ("光復", "光復節"), ("行憲", "行憲紀念日"), ("跨年", "跨年夜"),
                     ("和平", "和平紀念日"), ("勞動", "勞動節")]:
        if key in label:
            return grp
    return None

def s10_holidays(daily_df):
    print_section("SECTION 10 — 國定假日影響力排行（vs 前 4 週同星期）")
    s = daily_df.set_index("date")["total"]
    rows = []
    for d0, label in HOLIDAYS_LABEL.items():
        g = holiday_group(label)
        d = pd.Timestamp(d0)
        if g is None or d not in s.index:
            continue
        base = same_weekday_baseline(s, d)
        rows.append({"date": d, "label": label, "group": g, "wd": d.weekday(),
                     "total": s[d], "base": base, "ratio": s[d] / base})
    df = pd.DataFrame(rows)
    print("\n── 各節日平均（僅計平日；週末遇節日差異不大另列）──")
    wk = df[df["wd"] < 5]
    agg = wk.groupby("group").agg(天數=("ratio", "size"), 平均比=("ratio", "mean"),
                                  最低比=("ratio", "min")).sort_values("平均比")
    for g, r in agg.iterrows():
        print(f"  {g:<10} {r['天數']:>2} 天  平均為正常的 {r['平均比']:>6.1%}  （最低 {r['最低比']:.1%}）")
    print("\n── 逐日明細 ──")
    for _, r in df.sort_values("date").iterrows():
        print(f"  {r['date'].date()}（週{'一二三四五六日'[r['wd']]}）{r['label']:<14} "
              f"{r['total']:>10,.0f} / {r['base']:>10,.0f} = {r['ratio']:>6.1%}")
    # 連假前一天（返鄉/出遊潮）
    print("\n── 連假前一個工作日（返鄉/出遊潮）──")
    for g in ["春節", "清明/兒童節", "端午節", "中秋節", "國慶日"]:
        firsts = sorted(df[df["group"] == g]["date"])
        seen = set()
        for d in firsts:
            p = d - pd.Timedelta(days=1)
            while p.weekday() >= 5 or p.strftime("%Y-%m-%d") in SPECIAL:
                p -= pd.Timedelta(days=1)
            if p in seen:
                continue
            seen.add(p)
            if p in s.index:
                print(f"  {g:<10} {p.date()}（週{'一二三四五六日'[p.weekday()]}） "
                      f"{s[p]/same_weekday_baseline(s, p)-1:>+6.1%}")

# ══════════════════════════════════════════════════════════════════
# SECTION 11 — 大型活動：車站日 Z-score（計畫 #14）
# ══════════════════════════════════════════════════════════════════
def s11_events(entries):
    print_section("SECTION 11 — 大型活動偵測：車站單日 Z-score")
    st = entries.groupby(["dt", "o"])["n"].sum().unstack()          # 日期 × 車站
    is_we = st.index.weekday >= 5
    normal = ~st.index.strftime("%Y-%m-%d").isin(SPECIAL)
    z = pd.DataFrame(index=st.index, columns=st.columns, dtype=float)
    for mask in [is_we, ~is_we]:                                    # 平日/假日分開算基準
        ref = st[mask & normal]
        z[mask] = (st[mask] - ref.mean()) / ref.std()
    long = z.stack().rename("z").reset_index()
    long.columns = ["dt", "o", "z"]
    long = long.merge(st.stack().rename("n").reset_index().set_axis(["dt", "o", "n"], axis=1))
    long["label"] = long["dt"].dt.strftime("%Y-%m-%d").map(HOLIDAYS_LABEL).fillna("")

    print("\n── 跨年夜（12/31）Z-score 最高車站 ──")
    for d in ["2024-12-31", "2025-12-31"]:
        sub = long[long["dt"] == d].nlargest(8, "z")
        print(f"  {d}：" + "、".join(f"{r.o}({r.z:.1f}σ, {r.n:,.0f})" for r in sub.itertuples()))

    print("\n── 全期 Top 25 車站-日異常暴增（非跨年夜）──")
    top = long[(long["label"] != "跨年夜")].nlargest(25, "z")
    for r in top.itertuples():
        print(f"  {r.dt.date()}（週{'一二三四五六日'[r.dt.weekday()]}）{r.o:<10} "
              f"z={r.z:>5.1f}  n={r.n:>7,.0f}  {r.label}")

    print("\n── 各站「異常日」次數（z ≥ 4）Top 10：最常有活動的車站 ──")
    cnt = long[long["z"] >= 4].groupby("o").size().sort_values(ascending=False).head(10)
    for s, c in cnt.items():
        print(f"  {s:<10} {c:>3} 天")

# ══════════════════════════════════════════════════════════════════
# SECTION 12 — 星期五效應 TGIF（計畫 #15）
# ══════════════════════════════════════════════════════════════════
def s12_tgif(entries, daily_df):
    print_section("SECTION 12 — 星期五效應（排除特殊日）")
    nd = daily_df[~daily_df["date"].dt.strftime("%Y-%m-%d").isin(SPECIAL)]
    by = nd.groupby("weekday")["total"].agg(["mean", "std", "size"])
    mon_thu = nd[nd["weekday"] <= 3]["total"].mean()
    for wd, r in by.iterrows():
        print(f"  週{'一二三四五六日'[wd]}  {r['mean']:>10,.0f} ± {r['std']:>8,.0f}  "
              f"（{r['size']:.0f} 天）  vs 週一~四 {r['mean']/mon_thu-1:>+6.1%}")
    # 檢定：週五 vs 週一~四
    from scipy import stats
    fri = nd[nd["weekday"] == 4]["total"]; mt = nd[nd["weekday"] <= 3]["total"]
    t, p = stats.ttest_ind(fri, mt, equal_var=False)
    print(f"\n  Welch t-test 週五 vs 週一~四：t={t:.2f}, p={p:.2e}")
    # 週五勝率：同一週內週五是否為最高
    w = nd[nd["weekday"] <= 4].copy()
    w["wk"] = w["date"].dt.to_period("W")
    full = w.groupby("wk").filter(lambda g: len(g) == 5)
    win = full.loc[full.groupby("wk")["total"].idxmax(), "weekday"].value_counts()
    nw = full["wk"].nunique()
    print(f"  完整工作週 {nw} 週中，單週最高日分布：" +
          "、".join(f"週{'一二三四五六日'[k]} {v} 次" for k, v in win.sort_index().items()))
    # 逐小時：週五 vs 週一~四
    print("\n── 逐小時全網：週五 vs 週一~四 ──")
    hr = entries[~entries["date"].isin(SPECIAL)].groupby(["dt", "hour"])["n"].sum().unstack(fill_value=0)
    f = hr[hr.index.weekday == 4].mean(); m = hr[hr.index.weekday <= 3].mean()
    for h in [7, 8, 9, 12, 15, 17, 18, 19, 20, 21, 22, 23, 0]:
        print(f"  {h:>2}h  週五 {f[h]:>9,.0f}  週一~四 {m[h]:>9,.0f}  {f[h]/m[h]-1:>+6.1%}")

# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    entries, exits = load_all()
    s0_overview(entries)
    daily_df = s1_daily_network(entries)
    s2_hourly(entries)
    s3_station_rank(entries)
    s4_station_type(entries)
    s5_typhoon(entries, daily_df)
    s6_peak(entries)
    s7_night(entries)
    s8_quality(entries)
    s9_typhoon_eve(entries)
    s10_holidays(daily_df)
    s11_events(entries)
    s12_tgif(entries, daily_df)
    print(f"\n{'='*60}")
    print("  ✅ EDA 完成！")
    print("="*60)
