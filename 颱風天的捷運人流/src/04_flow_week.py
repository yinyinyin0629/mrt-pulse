import json, re
import pandas as pd

from config import RAW, PROCESSED, ROOT
RAW = str(RAW / 'mrt_od_202610.csv')
D = str(PROCESSED) + '/'
GEO = str(ROOT / 'data' / 'geo' / 'osm_metro_lines.json')

d = pd.read_csv(RAW, encoding='utf-8-sig')
d.columns = ['date', 'hour', 'o', 'dst', 'n']
w = d[(d.date >= '2026-10-19') & (d.date <= '2026-10-25')].copy()
# Some transfer stations are spelled with a line prefix on the exit side only (e.g. G大坪林); merge them
origins = set(w.o)
w['dst'] = w.dst.map(lambda s: re.sub('^[A-Z]+', '', s)
                     if s not in origins and re.sub('^[A-Z]+', '', s) in origins else s)
w = w.groupby(['date', 'hour', 'o', 'dst'], as_index=False).n.sum()
geo = json.load(open(GEO, encoding='utf-8'))
st = sorted(set(w.o) | set(w.dst)); si = {s: i for i, s in enumerate(st)}
pref = [s for s in st if re.match('^[A-Z]+', s)]
days = sorted(w.date.unique())
hours = [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1]
ent = w.groupby(['date', 'hour', 'o']).n.sum(); ex = w.groupby(['date', 'hour', 'dst']).n.sum()
x = w[w.o != w.dst]
out = {'stations': st, 'days': days, 'hours': hours, 'entries': {}, 'exits': {}, 'flows': {}}
for dd in days:
    out['entries'][dd] = [[int(ent.get((dd, h, s), 0)) for s in st] for h in hours]
    out['exits'][dd] = [[int(ex.get((dd, h, s), 0)) for s in st] for h in hours]
    out['flows'][dd] = [[[si[a], si[b], int(c)] for a, b, c in
                         x[(x.date == dd) & (x.hour == h)].nlargest(600, 'n')[['o', 'dst', 'n']].values] for h in hours]
c = geo['coords']
c['廣慈/奉天宮'] = [25.0279, 121.5790]   # not in OSM extract; approximate position east of 象山
c['大橋頭站'] = c['大橋頭']
xy = {}
for s in st:
    la, lo = c[re.sub('^[A-Z]+', '', s)]
    if s.startswith('Y'):
        lo += 0.0022
    xy[s] = [round(la, 5), round(lo, 5)]
for l in geo['lines']:
    code, new = l['line'], []
    for s in l['stations']:
        s = {'大橋頭': '大橋頭站'}.get(s, s)
        if code + s in si:
            s = code + s
        new.append(s)
    if code == 'R' and new[-1] == '象山':
        new.append('廣慈/奉天宮')
    l['stations'] = new
bad = [s for l in geo['lines'] for s in l['stations'] if s not in si]
nolines = [s for s in st if not any(s in l['stations'] for l in geo['lines'])]
out['xy'] = xy; out['lines'] = geo['lines']
s = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
open(D + 'flow_week.json', 'w', encoding='utf-8').write(s)
open(D + 'flow_chk.txt', 'w', encoding='utf-8').write(
    f'prefixed: {pref}\nnot in data: {bad}\nnot on any line: {nolines}\nsize {len(s)}\n' + str(w.groupby("date").n.sum().to_dict()))
