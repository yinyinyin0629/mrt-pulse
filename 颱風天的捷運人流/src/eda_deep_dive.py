"""Exploratory Data Analysis (EDA) on Taipei MRT Ridership Dataset."""
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path("C:/Users/81063/.gemini/antigravity/scratch/mrt-pulse")
ENTRIES_PATH = ROOT / "data" / "processed" / "entries.csv"
EXITS_PATH = ROOT / "data" / "processed" / "exits.csv"

def run_eda():
    entries = pd.read_csv(ENTRIES_PATH)
    print("=" * 60)
    print("1. DATASET SCALE")
    print(f"Total Rows: {len(entries):,}")
    print(f"Date Range: {entries['date'].min()} ~ {entries['date'].max()} ({entries['date'].nunique()} days)")
    print(f"Total Stations: {entries['o'].nunique()}")
    print(f"Total Passenger Trips Recorded: {entries['n'].sum():,}人次")
    print("=" * 60)

    # Convert date to datetime
    entries['dt'] = pd.to_datetime(entries['date'])
    entries['weekday'] = entries['dt'].dt.weekday  # 0=Mon, 6=Sun
    entries['is_weekend'] = entries['weekday'].isin([5, 6])

    # 1. Total Daily Network Flow
    daily_network = entries.groupby('date')['n'].sum().reset_index()
    daily_network['dt'] = pd.to_datetime(daily_network['date'])
    daily_network['weekday_name'] = daily_network['dt'].dt.day_name()
    
    print("\n2. EXTREME FLOW DAYS (HIGHEST & LOWEST)")
    print("--- Top 5 Highest Flow Days ---")
    print(daily_network.sort_values('n', ascending=False).head(5).to_string(index=False))
    print("\n--- Top 5 Lowest Flow Days (Disasters & Holidays) ---")
    print(daily_network.sort_values('n', ascending=True).head(5).to_string(index=False))

    # 2. Typhoon Impact Analysis
    typhoon_days = ['2024-10-02', '2024-10-03', '2024-10-31', '2026-10-23']
    normal_weekdays = daily_network[
        (~daily_network['date'].isin(typhoon_days)) & 
        (~daily_network['dt'].dt.weekday.isin([5, 6])) &
        (~daily_network['date'].isin(['2024-09-17', '2024-10-10', '2026-09-25', '2026-09-28', '2026-10-09', '2026-10-10']))
    ]
    avg_normal_weekday = normal_weekdays['n'].mean()
    print(f"\nAverage Normal Weekday Network Flow: {avg_normal_weekday:,.0f}人次")
    
    print("\n3. TYPHOON DAY IMPACT RATE")
    for t_date in typhoon_days:
        day_row = daily_network[daily_network['date'] == t_date]
        if not day_row.empty:
            flow = day_row['n'].values[0]
            drop_pct = (flow - avg_normal_weekday) / avg_normal_weekday * 100
            print(f"  {t_date} ({day_row['weekday_name'].values[0]}): {flow:,.0f}人次 ({drop_pct:.1f}%)")

    # 3. Station Profiles: Busiest vs Quietest
    station_daily = entries.groupby(['date', 'o'])['n'].sum().reset_index()
    station_avg = station_daily.groupby('o')['n'].mean().sort_values(ascending=False)
    print("\n4. TOP 10 BUSIEST STATIONS (Avg Daily Entries)")
    print(station_avg.head(10).round().astype(int).to_string())
    print("\n5. TOP 5 QUIETEST STATIONS (Avg Daily Entries)")
    print(station_avg.tail(5).round().astype(int).to_string())

    # 4. Station Typology: Commute vs Leisure (Weekday vs Weekend Ratio)
    station_wday = station_daily.merge(daily_network[['date', 'weekday_name', 'dt']], on='date')
    station_wday['is_weekend'] = station_wday['dt'].dt.weekday.isin([5, 6])
    type_stats = station_wday.groupby(['o', 'is_weekend'])['n'].mean().unstack()
    type_stats.columns = ['Weekday_Avg', 'Weekend_Avg']
    type_stats['Weekend_Ratio'] = type_stats['Weekend_Avg'] / type_stats['Weekday_Avg']
    
    print("\n6. EXTREME LEISURE STATIONS (Weekend >> Weekday)")
    print(type_stats.sort_values('Weekend_Ratio', ascending=False).head(5).round(2).to_string())
    
    print("\n7. EXTREME COMMUTE STATIONS (Weekday >> Weekend)")
    print(type_stats.sort_values('Weekend_Ratio', ascending=True).head(5).round(2).to_string())

    # 5. Night Owl Stations (Midnight Flow: Hour 0 & 23)
    late_night = entries[entries['hour'].isin([23, 0])].groupby('o')['n'].sum()
    total_flow = entries.groupby('o')['n'].sum()
    night_ratio = (late_night / total_flow * 100).sort_values(ascending=False)
    print("\n8. NIGHT OWL STATIONS (Highest % of Flow at Midnight 23:00~00:00)")
    print(night_ratio.head(5).round(2).astype(str) + "%")

    # 6. Typhoon Eve Spike (Hour 18~21 on day before typhoon)
    typhoon_eves = ['2024-10-01', '2024-10-30', '2026-10-22']
    eve_entries = entries[entries['date'].isin(typhoon_eves) & entries['hour'].isin([18, 19, 20])]
    print("\n9. TYPHOON EVE SHOPPING RUSH STATIONS")
    eve_sum = eve_entries.groupby('o')['n'].sum().sort_values(ascending=False)
    print(eve_sum.head(5).to_string())

if __name__ == '__main__':
    run_eda()
