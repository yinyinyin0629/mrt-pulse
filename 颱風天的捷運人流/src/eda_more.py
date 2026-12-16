"""Additional EDA on MRT station dynamics: Entries vs Exits and Hourly Pulses."""
from pathlib import Path
import pandas as pd

ROOT = Path("C:/Users/81063/.gemini/antigravity/scratch/mrt-pulse")
ENTRIES_PATH = ROOT / "data" / "processed" / "entries.csv"
EXITS_PATH = ROOT / "data" / "processed" / "exits.csv"

def analyze_more():
    entries = pd.read_csv(ENTRIES_PATH)
    exits = pd.read_csv(EXITS_PATH)
    
    # 1. Compare Mid-Autumn Festival
    # 2024-09-17 was Tuesday (中秋節), normal Tuesday was 2024-09-24
    mid_autumn_2024 = entries[entries['date'] == '2024-09-17']['n'].sum()
    normal_tue_2024 = entries[entries['date'] == '2024-09-24']['n'].sum()
    print(f"2024 Mid-Autumn (Tue 9/17): {mid_autumn_2024:,.0f} vs Normal Tue (9/24): {normal_tue_2024:,.0f} ({mid_autumn_2024/normal_tue_2024-1:.1%})")

    # 2. Inflow vs Outflow imbalance (Morning Rush Hour 08:00)
    # Check 2026-09 exits vs entries
    merged = entries.merge(exits, on=['date', 'hour', 'o'], suffixes=('_in', '_out'))
    merged_morning = merged[(merged['date'] == '2026-09-16') & (merged['hour'] == 8)]  # a normal Wednesday
    merged_morning['net_flow'] = merged_morning['n_out'] - merged_morning['n_in'] # positive = net destination
    
    print("\n--- Morning Rush Hour (08:00) Net Absorbers (Jobs/Schools Destinations) ---")
    print(merged_morning.sort_values('net_flow', ascending=False)[['o', 'n_in', 'n_out', 'net_flow']].head(6).to_string(index=False))

    print("\n--- Morning Rush Hour (08:00) Net Exporters (Bedrooms/Suburbs Origins) ---")
    print(merged_morning.sort_values('net_flow', ascending=True)[['o', 'n_in', 'n_out', 'net_flow']].head(6).to_string(index=False))

    # 3. Halloween effect (2026-10-31 evening, Saturday)
    # Check Zhongshan and Ximen
    halloween = entries[(entries['date'] == '2026-10-31') & (entries['hour'].isin([15, 16, 17, 18, 19, 20]))]
    normal_sat = entries[(entries['date'] == '2026-10-17') & (entries['hour'].isin([15, 16, 17, 18, 19, 20]))]
    h_zs = halloween[halloween['o'] == '中山']['n'].sum()
    n_zs = normal_sat[normal_sat['o'] == '中山']['n'].sum()
    print(f"\nZhongshan Station Halloween (Sat 10/31 15~20h): {h_zs:,.0f} vs Normal Sat: {n_zs:,.0f} ({h_zs/n_zs-1:.1%})")

if __name__ == '__main__':
    analyze_more()
