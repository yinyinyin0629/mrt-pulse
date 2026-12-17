"""Weekend level fix for the recursive model (17be).

The recursive model (future_model.py) under-forecasts ordinary weekends (Sat/Sun without a holiday key) more and more
after the first quarter, in two independent pretend tests:
                       pred / actual on ordinary weekends, by quarter after the data end
  bt2024 (2024-11..2025-10, src/v2/future_bt2024.py)   1/1.020  1/1.124  1/1.094  1/1.113
  bt365  (2025-11..2026-10, future_model.py)           1/1.063  1/1.152  1/1.146  1/1.108
Full-strength factors learned on one period and tested on the other: bt365 9.03 -> 8.59 %, but bt2024 9.29 -> 9.28 %
(the network level gets right, the station pattern does not). Half strength helped both ways (bt365 9.03 -> 8.70,
bt2024 9.29 -> 9.07 %). The half was chosen AFTER seeing that result (stated on the page and in PROCESS_LOG).
"""
import pandas as pd

BT2024 = {1: 1.020, 2: 1.124, 3: 1.094, 4: 1.113}
BT365 = {1: 1.063, 2: 1.152, 3: 1.146, 4: 1.108}
BOTH = {q: (BT2024[q] + BT365[q]) / 2 for q in BT2024}
STRENGTH = 0.5


def factor(day, start, key, off, table=BOTH):
    """multiplier for the model's forecast on `day` (start = first forecast day)"""
    t = pd.Timestamp(day)
    if t.dayofweek < 5 or not off or key:
        return 1.0
    q = min(4, int((t - pd.Timestamp(start)).days // 30.5 // 3) + 1)
    return 1 + (table[q] - 1) * STRENGTH
