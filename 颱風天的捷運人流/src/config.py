"""Shared settings for the Taipei MRT ridership project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
DEMO = ROOT / "demo"

# 臺北捷運每日分時各站OD流量統計資料 — index of monthly CSV files (data.gov.tw #128506)
INDEX_URL = ("https://data.taipei/api/dataset/63f31c7e-7fc3-418b-bd82-b95158755b4d/"
             "resource/eb481f58-1238-4cff-8caa-fa7bb20cb4f4/download")

# Months used for training (2024 adds three typhoon day-off examples) and the months shown in the demo
MONTHS = ["202409", "202410", "202608", "202609", "202610"]
DEMO_MONTHS = ["202609", "202610"]

# Calendar flags. 停班停課 is announced the evening before, so it is known at forecast time.
HOLIDAYS = ["2024-09-17", "2024-10-10",                       # 中秋、國慶
            "2026-09-25", "2026-09-28", "2026-10-09", "2026-10-10"]  # 中秋、教師節、國慶補假、國慶
TYPHOON_DAYS_OFF = ["2024-10-02", "2024-10-03",  # 山陀兒
                    "2024-10-31",                # 康芮
                    "2026-10-23"]                # 薔琵
EVENT_LABELS = {"2026-09-25": "中秋節", "2026-09-28": "教師節", "2026-10-09": "國慶連假",
                "2026-10-10": "國慶日", "2026-10-23": "薔琵颱風 停班停課", "2026-10-24": "颱風隔日"}

# Days excluded from the "normal day" error metrics
ABNORMAL_DAYS = ["2026-09-25", "2026-09-26", "2026-09-27", "2026-09-28", "2026-10-09", "2026-10-10",
                 "2026-10-23", "2026-10-24", "2026-10-25", "2026-10-26"]

# Rolling evaluation: retrain every 7 days from this date, using only data before each week
EVAL_START, EVAL_END = "2026-09-01", "2026-10-31"

LGBM_PARAMS = dict(objective="regression", learning_rate=0.05, num_leaves=63, min_data_in_leaf=50,
                   feature_fraction=0.9, bagging_fraction=0.8, bagging_freq=1, verbose=-1, seed=0)
LGBM_ROUNDS = 500
