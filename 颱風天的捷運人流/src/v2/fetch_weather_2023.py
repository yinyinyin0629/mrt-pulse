"""2023 hourly OBSERVED weather (Open-Meteo Archive / ERA5) for the 4 zones.
Day-ahead forecasts are not archived before 2024-01-19, so 2023 can only use observations;
they are used as a TRAINING-ONLY stand-in for the forecast columns (flag fc_is_proxy = 1)."""
import time
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "external" / "weather" / "weather_hourly_2023_obs.csv"
ZONES = {"taipei_center": (25.0478, 121.5170), "banqiao": (25.0143, 121.4672),
         "tamsui": (25.1677, 121.4456), "nangang": (25.0553, 121.6170)}
VARS = "precipitation,temperature_2m,apparent_temperature,wind_gusts_10m"

rows = []
for z, (lat, lon) in ZONES.items():
    for attempt in range(4):
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", timeout=120, params=dict(
            latitude=lat, longitude=lon, start_date="2023-01-01", end_date="2024-01-18",
            hourly=VARS, timezone="Asia/Taipei"))
        if r.status_code == 200:
            break
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()
    h = r.json()["hourly"]
    d = pd.DataFrame({"zone": z, "datetime": pd.to_datetime(h["time"]), "obs_precip_mm": h["precipitation"],
                      "obs_temp": h["temperature_2m"], "obs_apparent_temp": h["apparent_temperature"],
                      "obs_wind_gust": h["wind_gusts_10m"]})
    rows.append(d)
    print(z, len(d), "rows, total rain mm:", round(d.obs_precip_mm.sum(), 1), flush=True)
    time.sleep(2)
out = pd.concat(rows)
out["datetime"] = out.datetime.dt.strftime("%Y-%m-%d %H:00")
out.to_csv(OUT, index=False)
print("wrote", OUT, len(out))
