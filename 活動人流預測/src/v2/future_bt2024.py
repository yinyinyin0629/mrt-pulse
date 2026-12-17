"""Pretend the data ends 2024-10-31: train the page's model set-up and forecast 2024-11-01 .. 2025-10-31 recursively
(same code as future_model.backtest), to measure the model's level bias by horizon on a period independent of bt365."""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import numpy as np, pandas as pd
import future_model as fm
g = pd.read_pickle(fm.TABLE); g = g[g.hour.isin(fm.HOURS)]; g["o"] = g.o.astype(str)
ev_here = (g.ev_near == 0) & (g.ev_n > 0); g["clean"] = (g.special == 0) & ~ev_here
g["_key"] = [fm.occ_key(r) for r in g[["custom", "holiday_type", "nye", "block_first"]].astype({"custom": str, "holiday_type": str}).itertuples()]
cats = {c: [str(x) for x in (g[c].cat.categories if hasattr(g[c], "cat") else sorted(g[c].astype(str).unique()))] for c in fm.CAT}
for c in fm.CAT: g[c] = pd.Categorical(g[c].astype(str), categories=cats[c])
static = g.drop_duplicates("o")[["o", "st_weekend_ratio", "st_am_share", "st_daily_mean", "st_cluster", "zone"]].copy(); static["o"] = static.o.astype(str)
mo = g.groupby("o", observed=True).months_open.max(); static["months_open_last"] = static.o.map(mo)
s = static.copy(); s["months_open"] = np.where(s.months_open_last < 36, s.months_open_last + 3, 36).clip(max=36); static = s.drop(columns="months_open_last")
cal = g.drop_duplicates("date").set_index("date")[fm.CAL_DAY].copy(); cal["custom"] = cal.custom.astype(str); cal["holiday_type"] = cal.holiday_type.astype(str)
m = fm.train(g, "2024-10-31")
bt = fm.forecast(g, m, cal, "2024-10-31", "2024-11-01", "2025-10-31", static, cats)
act = g[(g.date >= "2024-11-01") & (g.date <= "2025-10-31")][["o", "hour", "date", "n", "typhoon_off"]]; act["o"] = act.o.astype(str)
bt = bt.merge(act, on=["o", "hour", "date"], how="inner")
bt[["date", "o", "hour", "pred", "n", "typhoon_off"]].to_csv(fm.OUT / "pred_backtest_bt2024.csv.gz", index=False)
print("done", len(bt))
