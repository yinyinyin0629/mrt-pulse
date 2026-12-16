"""Fetch hourly weather (day-ahead forecast + observed reanalysis) from Open-Meteo.

Output: data/external/weather/weather_hourly.csv
        data/external/weather/weather_hourly_shortlead_prob.csv (supplemental, see README)
Raw API responses are cached in data/external/weather/raw/ so re-runs are cheap.

Usage: python src/fetch_weather.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "external" / "weather"
RAW_DIR = OUT_DIR / "raw"

START, END = "2024-01-01", "2026-10-31"
TZ = "Asia/Taipei"
ZONES = {
    "taipei_center": (25.0478, 121.5170),
    "banqiao": (25.0143, 121.4672),
    "tamsui": (25.1677, 121.4456),
    "nangang": (25.0553, 121.6170),
}

PREV_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
HIST_FC_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# api variable -> output column
FC_VARS = {
    "precipitation_previous_day1": "fc_precip_mm",
    "precipitation_probability_previous_day1": "fc_precip_prob",
    "temperature_2m_previous_day1": "fc_temp",
    "apparent_temperature_previous_day1": "fc_apparent_temp",
    "wind_gusts_10m_previous_day1": "fc_wind_gust",
}
OBS_VARS = {
    "precipitation": "obs_precip_mm",
    "temperature_2m": "obs_temp",
    "apparent_temperature": "obs_apparent_temp",
    "wind_gusts_10m": "obs_wind_gust",
}
SHORTLEAD_VARS = {"precipitation_probability": "hf_precip_prob_shortlead"}

COLUMNS = ["zone", "datetime", *FC_VARS.values(), *OBS_VARS.values()]
SLEEP_S = 1.5


def year_chunks(start: str, end: str):
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    for y in range(s.year, e.year + 1):
        cs = max(s, pd.Timestamp(f"{y}-01-01"))
        ce = min(e, pd.Timestamp(f"{y}-12-31"))
        yield cs.strftime("%Y-%m-%d"), ce.strftime("%Y-%m-%d")


def get_json(url: str, params: dict, cache: Path, max_tries: int = 6) -> dict:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    wait = 10.0
    for attempt in range(max_tries):
        r = requests.get(url, params=params, timeout=120)
        if r.status_code == 429 or r.status_code >= 500:
            print(f"  HTTP {r.status_code}, retry in {wait:.0f}s")
            time.sleep(wait)
            wait *= 2
            continue
        r.raise_for_status()
        data = r.json()
        cache.write_text(json.dumps(data), encoding="utf-8")
        time.sleep(SLEEP_S)
        return data
    raise RuntimeError(f"Gave up on {url} {params}")


def fetch(url: str, tag: str, zone: str, lat: float, lon: float, var_map: dict) -> pd.DataFrame:
    frames = []
    for cs, ce in year_chunks(START, END):
        params = dict(latitude=lat, longitude=lon, timezone=TZ, start_date=cs,
                      end_date=ce, hourly=",".join(var_map))
        cache = RAW_DIR / f"{tag}_{zone}_{cs}_{ce}.json"
        print(f"{tag} {zone} {cs}..{ce}")
        h = get_json(url, params, cache)["hourly"]
        df = pd.DataFrame({var_map[k]: h.get(k, [None] * len(h["time"])) for k in var_map})
        df.insert(0, "time", pd.to_datetime(h["time"]))
        frames.append(df)
    return pd.concat(frames, ignore_index=True).set_index("time")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    full_idx = pd.date_range(f"{START} 00:00", f"{END} 23:00", freq="h")
    out, short = [], []
    for zone, (lat, lon) in ZONES.items():
        fc = fetch(PREV_RUNS_URL, "prevruns", zone, lat, lon, FC_VARS)
        obs = fetch(ARCHIVE_URL, "archive", zone, lat, lon, OBS_VARS)
        hf = fetch(HIST_FC_URL, "histfc", zone, lat, lon, SHORTLEAD_VARS)
        df = fc.join(obs, how="outer").reindex(full_idx)
        df = df.apply(pd.to_numeric, errors="coerce")
        df.insert(0, "zone", zone)
        df.insert(1, "datetime", full_idx.strftime("%Y-%m-%d %H:00"))
        out.append(df[COLUMNS])
        hf = hf.reindex(full_idx).apply(pd.to_numeric, errors="coerce")
        hf.insert(0, "zone", zone)
        hf.insert(1, "datetime", full_idx.strftime("%Y-%m-%d %H:00"))
        short.append(hf)

    res = pd.concat(out, ignore_index=True)
    res.to_csv(OUT_DIR / "weather_hourly.csv", index=False, float_format="%.2f")
    pd.concat(short, ignore_index=True).to_csv(
        OUT_DIR / "weather_hourly_shortlead_prob.csv", index=False, float_format="%.0f")
    print(f"rows: {len(res)}")

    # coverage summary
    d = pd.to_datetime(res["datetime"])
    for c in COLUMNS[2:]:
        nn = res[c].notna()
        first = d[nn].min() if nn.any() else None
        last = d[nn].max() if nn.any() else None
        print(f"{c:20s} first={first} last={last} missing={100 * (1 - nn.mean()):.2f}%")


if __name__ == "__main__":
    main()
