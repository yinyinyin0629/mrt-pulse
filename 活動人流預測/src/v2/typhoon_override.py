"""Teammate's new typhoon-day forecast (ty_mrt_pt, branch typhoon-methods,
deliverables/model_results_v2/predictions/2026全年逐站逐時預測_1至10月.csv).

That file equals the forecast site's hourly_2026-*.json on every day except the typhoon days 2026-07-10, 07-11,
10-23 and 10-24, where 預測_最終模型 comes from typhoon_final/ (the night-before forecast; hour 05 keeps the old
value). Same hours (0, 1, 5..23, entry hour as in the old files) and same station names; 廣慈/奉天宮 is missing
from the file, so it keeps its old value.

new_pred() -> {date: {(hour, station): pred}} for the days where the new file differs from the old forecast.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "teammate_predictions" / "pred_2026.csv"
DAYS = ["2026-07-10", "2026-07-11", "2026-10-23", "2026-10-24"]


def new_pred():
    df = pd.read_csv(SRC, encoding="utf-8-sig")
    df = df[df["日期"].isin(DAYS)]
    return {d: {(int(h), s): float(p) for h, s, p in zip(g["小時"], g["車站"], g["預測_最終模型"])}
            for d, g in df.groupby("日期")}
