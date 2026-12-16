"""Predicted OD flows for the typhoon week.

LightGBM predicts entries per station-hour. To draw predicted *flows*, each origin's predicted entries are
split across destinations using that origin's destination shares from the previous 4 normal same-weekday days
(same hour). Only past data is used, so the predicted map stays out-of-sample.
"""
import json, re
import pandas as pd

from config import RAW, PROCESSED
RAWD = str(RAW) + '/'
D = str(PROCESSED) + '/'
ABN = {'2026-09-25', '2026-09-26', '2026-09-27', '2026-09-28', '2026-10-09', '2026-10-10',
       '2026-10-23', '2026-10-24', '2026-10-25', '2026-10-26'}
WEEK = [str(d.date()) for d in pd.date_range('2026-10-19', '2026-10-25')]
HOURS = [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1]
TOP = 600

flow = json.load(open(D + 'flow_week.json', encoding='utf-8'))
st = flow['stations']; si = {s: i for i, s in enumerate(st)}

def hist_days(day):
    t = pd.Timestamp(day); out = []
    k = 1
    while len(out) < 4 and k < 12:
        c = str((t - pd.Timedelta(days=7 * k)).date())
        if c not in ABN and c >= '2026-09-01':
            out.append(c)
        k += 1
    return out

need = sorted({h for d in WEEK for h in hist_days(d)})
frames = []
for m in ['202609', '202610']:
    x = pd.read_csv(RAWD + f'mrt_od_{m}.csv', encoding='utf-8-sig')
    x.columns = ['date', 'hour', 'o', 'dst', 'n']
    frames.append(x[x.date.isin(need)])
od = pd.concat(frames)
origins = set(od.o)
od['dst'] = od.dst.map(lambda s: re.sub('^[A-Z]+', '', s)
                       if s not in origins and re.sub('^[A-Z]+', '', s) in origins else s)
od = od[od.o.isin(si) & od.dst.isin(si)]
od = od.groupby(['date', 'hour', 'o', 'dst'], as_index=False).n.sum()

lg = pd.read_csv(D + 'predictions.csv')
lg = lg[lg.date.isin(WEEK)]
L = {(r.date, r.hour, r.o): r.lgbm for r in lg.itertuples()}

pflows, pentries, used = {}, {}, {}
for day in WEEK:
    hd = hist_days(day); used[day] = hd
    h_od = od[od.date.isin(hd)].groupby(['hour', 'o', 'dst']).n.sum()
    tot_o = h_od.groupby(level=[0, 1]).sum()
    share = (h_od / tot_o).rename('share').reset_index()
    pflows[day], pentries[day] = [], []
    for h in HOURS:
        pe = [round(L.get((day, h, s), 0)) for s in st]
        pentries[day].append(pe)
        sh = share[share.hour == h].copy()
        sh['pred'] = sh.o.map(lambda s: L.get((day, h, s), 0)) * sh.share
        sh = sh[sh.o != sh.dst].nlargest(TOP, 'pred')
        pflows[day].append([[si[a], si[b], int(round(p))] for a, b, p in sh[['o', 'dst', 'pred']].values])
flow['pflows'] = pflows; flow['pentries'] = pentries; flow['share_days'] = used
s = json.dumps(flow, ensure_ascii=False, separators=(',', ':'))
open(D + 'flow_week.json', 'w', encoding='utf-8').write(s)
chk = {d: (sum(map(sum, flow['entries'][d])), sum(map(sum, pentries[d]))) for d in WEEK}
open(D + 'pred_chk.txt', 'w', encoding='utf-8').write(f'size {len(s)}\nactual vs pred entries {chk}\nshare days {used}')
