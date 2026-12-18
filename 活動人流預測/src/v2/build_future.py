"""Build the stand-alone 「未來預測」 page: deliverables/future/未來預測.html (one file, data inside, works offline).
It looks and works like the dispatch page (捷運調度監控室): the CSS is read from deliverables/event_flows/index.html
and the theme from build_standalone.py at build time, and the components (route bar, dispatch board, network map,
train slider, line lamps, all-day grid) use the same markup. Nothing of the old page is written; the event tables
(segment_hour, timeline, event_types, line_capacity, line_headway_cal, segments) are only read.
Input: data/processed/future/page_data.json (src/v2/build_future_data.py)
"""
import base64
import gzip
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from build_standalone import THEME            # noqa: E402  (read only)

ROOT = Path(__file__).resolve().parents[2]
EF = ROOT / "deliverables" / "event_flows"
OUT_DIR = ROOT / "deliverables" / "future"
OUT = OUT_DIR / "未來預測.html"


def table(path, cols=None, query=None):
    d = pd.read_csv(path, encoding="utf-8-sig")
    if query:
        d = d.query(query)
    if cols:
        d = d[cols]
    d = d.astype(object).where(d.notna(), None)
    return {"cols": list(d.columns), "rows": d.values.tolist()}


def old_css():
    src = (EF / "index.html").read_text(encoding="utf-8")
    m = re.search(r"<style>\n(.*?)</style>", src, re.S)
    return m.group(1)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "data" / "processed" / "future" / "page_data.json").read_text(encoding="utf-8"))
    data["ev"] = {
        "types": table(EF / "event_types.csv", ["type", "label", "stations", "days", "avg_attendance", "start_median",
                                                "days_work", "days_off"]),
        "seg": table(EF / "segment_hour.csv", ["type", "cls", "hour", "seg", "extra", "extra_lo", "extra_hi"]),
        "st": table(EF / "timeline.csv", ["type", "cls", "name", "hour", "extra", "extra_lo", "extra_hi"], "kind == 'station'"),
        "cap": table(EF / "line_capacity.csv", ["line", "capacity"]),
        "hw": table(EF / "line_headway_cal.csv", ["line", "day", "hour_from", "hour_to", "headway_min"]),
        "segs": table(EF / "segments.csv", ["seg", "from", "to", "line", "color", "fx", "fy", "tx", "ty"]),
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    gz = base64.b64encode(gzip.compress(blob.encode("utf-8"), compresslevel=9, mtime=0)).decode("ascii")
    html = (PAGE.replace("__THEME__", THEME).replace("__OLDCSS__", old_css()).replace("__EXTRA__", EXTRA_CSS)
            .replace("__BUILT__", f"{date.today():%Y/%m/%d}").replace("__GZ__", gz))
    OUT.write_text(html, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.2f} MB")


EXTRA_CSS = r"""
[hidden]{display:none!important}
.ef .badge{display:inline-block;font-size:12px;font-weight:700;border-radius:6px;padding:1px 8px;vertical-align:middle;white-space:nowrap}
.ef .b-model{background:rgba(57,208,255,.15);color:#39d0ff;border:1px solid rgba(57,208,255,.5)}
.ef .b-formula{background:rgba(248,182,28,.14);color:#f8b61c;border:1px solid rgba(248,182,28,.5)}
.ef .b-ev{background:rgba(255,107,138,.14);color:#ff6b8a;border:1px solid rgba(255,107,138,.5)}
.ef .srcline{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin:10px 0 0;font-size:14px}
.ef .fkind{display:inline-flex}
.ef .stbars{display:flex;align-items:flex-end;gap:2px;height:90px;margin-top:6px}
.ef .stbars i{flex:1;background:#39d0ff;border-radius:2px 2px 0 0;opacity:.85}
.ef .stbars i.ev{background:#ff6b8a}
.ef .stbars i.cur{outline:2px solid #fff;opacity:1}
.ef .cols2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px}
@media (max-width:860px){.ef .cols2{grid-template-columns:1fr}}
.ef .lamp .src{margin-top:2px}
.ef .daycard{margin:0 0 18px}
.ef .dhead{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 16px}
.ef .dhead h3{margin:0}
.ef .dlegend i{display:inline-block;width:18px;height:0;border-top:3px solid #39d0ff;vertical-align:middle;margin:0 4px 0 10px}
.ef .dchart2 svg{width:100%;height:auto;display:block}
.ef .netmap .stdot{cursor:pointer}
/* query-tool layout (17bf): sticky query bar -> verdict band -> map + chart/grid */
/* query-tool layout (17bf, 17bi): left query panel -> verdict band -> map + chart/grid */
.ef .app{width:min(calc(100vw - 24px),1640px);margin:12px auto 0;padding:0 0 10px;display:grid;grid-template-columns:300px minmax(0,1fr);gap:12px;align-items:stretch}
.ef .main,.ef .app > .qbar{min-width:0}
.ef .qacc .srcline,.ef .qtitle{overflow-wrap:anywhere}
.ef .qbar{position:relative!important;z-index:40;display:flex;flex-direction:column;gap:10px;padding:14px 16px 14px;margin:0!important;min-height:0;overflow:hidden auto;
  background:linear-gradient(180deg,#123052 0%,#0c1d31 55%,#0a1626 100%);border:1.5px solid rgba(57,208,255,.6);border-top:4px solid #39d0ff;border-radius:14px;
  box-shadow:0 10px 30px rgba(0,0,0,.5),0 0 24px rgba(57,208,255,.12)}
.ef .qtitle{display:flex;flex-direction:column;gap:2px;line-height:1.25;padding-bottom:8px;border-bottom:1px solid rgba(57,208,255,.25)}
.ef .qtitle b{font-size:22px;letter-spacing:.05em;color:#f2f8fd}
.ef .qtitle small{font-size:12.5px;color:#9fb4c8}
.ef .qtitle a{font-size:12.5px;color:#9fd9ff}
.ef .qhead{display:flex;align-items:center;gap:8px;font-size:16px;font-weight:800;color:#f2f8fd;letter-spacing:.04em;margin-top:2px}
.ef .qhead small{font-size:12px;color:#9fb4c8;font-weight:600}
.ef .qn{display:inline-grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#39d0ff;color:#04121c;font-size:13px;font-weight:900}
.ef .qfields{display:flex;flex-direction:column;gap:9px}
.ef .qrow{display:grid;grid-template-columns:1fr 1fr;gap:8px}.ef .qrow:not(:has(label:not([hidden]))){display:none}
.ef .qrow input{font-size:15px!important;padding:6px 8px!important}
.ef .qfields label{display:flex;flex-direction:column;align-items:stretch;gap:4px;font-size:13.5px;font-weight:700;letter-spacing:.05em;color:#7fe3ff;margin:0}
.ef .qfields input,.ef .qfields select{font-size:17px;font-weight:600;padding:6px 12px;min-height:42px;margin:0;width:100%;box-sizing:border-box;color:#f2f8fd;background:#08121d;
  border:1.5px solid #3a6488;border-radius:10px;transition:border-color .15s,box-shadow .15s}
.ef .qfields input:hover,.ef .qfields select:hover{border-color:#5fa3d6}
.ef .qfields input:focus,.ef .qfields select:focus{outline:none;border-color:#39d0ff;box-shadow:0 0 0 3px rgba(57,208,255,.25)}
.ef .qkn{font-size:12.5px;font-weight:600;color:#cfe0ee;letter-spacing:0}
.ef .qfields .segtog{display:flex;border:1.5px solid #3a6488;border-radius:10px;overflow:hidden;background:#08121d}
.ef .qfields .segtog button{flex:1;min-height:38px;padding:6px 10px;font-size:16px;font-weight:700;border:0;border-radius:0}
.ef .qgo{min-height:48px;font-size:19px;font-weight:900;letter-spacing:.3em;border:0;border-radius:12px;cursor:pointer;color:#04121c;background:linear-gradient(180deg,#5fe0ff,#22b8e8);box-shadow:0 4px 14px rgba(57,208,255,.35)}
.ef .qgo:hover{filter:brightness(1.08)}
.ef .qgo.pend{animation:qpulse 1.1s ease-in-out infinite;background:linear-gradient(180deg,#ffd166,#f8a91c)}
@keyframes qpulse{50%{box-shadow:0 0 0 6px rgba(248,182,28,.25),0 4px 14px rgba(248,182,28,.4)}}
.ef .qpend{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.ef .qgo.pend{letter-spacing:.04em;font-size:17px}
.ef .qacc{border-top:1px solid rgba(57,208,255,.25);padding-top:10px;display:flex;flex-direction:column;gap:4px}
.ef .qacc .errv{font-size:15px;color:#e8f2fb}
.ef .qacc .errv b{font-size:22px;color:#7fe3ff}
.ef .qmore summary{cursor:pointer;font-size:13px;color:#9fd9ff}
.ef .qmore[open] summary{margin-bottom:6px}
.ef .qacc .srcline{display:block;margin:0;font-size:12.5px;line-height:1.6;color:#b9cadb}
.ef .app > .qbar{height:0;min-height:100%;box-sizing:border-box}
.ef .qbar{scrollbar-width:thin;scrollbar-color:#2b4560 transparent}   /* the panel takes the results' height, never sets it */
@media (max-width:1000px){.ef .app{grid-template-columns:minmax(0,1fr)}.ef .app > .qbar{position:static!important;height:auto;min-height:0;overflow:visible}}
.ef .errb{position:relative;margin-left:auto;align-self:center;font-size:14px;color:#cfe6f7;border:1px solid #3a6488;border-radius:999px;padding:7px 14px;cursor:help;white-space:nowrap;background:#0d1824}
.ef .errb .errv b{color:#7fe3ff}
.ef .errtip{display:none;position:absolute;right:0;top:calc(100% + 8px);width:min(560px,90vw);white-space:normal;background:#0b141e;border:1px solid #2b4560;border-radius:10px;padding:12px 14px;box-shadow:0 10px 28px rgba(0,0,0,.5);z-index:60;cursor:auto}
.ef .errb:hover .errtip,.ef .errb:focus .errtip,.ef .errb:focus-within .errtip{display:block}
.ef .errtip .srcline{margin:0;font-size:13px;line-height:1.6;color:#dbe7f2}
.ef .verdict{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:stretch;gap:0;margin:0 0 12px;border:1px solid #1c2d40;border-radius:12px;overflow:hidden;background:#0b131c}
.ef .verdict .pids-state{display:flex;flex-direction:column;justify-content:center;align-items:center;min-width:92px;padding:8px 14px;color:#fff}
.ef .verdict .pids-state b{font-size:26px;line-height:1.05;letter-spacing:.08em}
.ef .verdict .pids-state small{font-size:10px;letter-spacing:.14em;opacity:.85}
.ef .verdict .pids-state.keep{background:#0a7a4f}.ef .verdict .pids-state.add{background:#c8102e}.ef .verdict .pids-state.light{background:#1f5f9f}
.ef .vmain{padding:8px 16px;display:flex;flex-direction:column;justify-content:center;min-width:0}
.ef .vq{font-size:12.5px;color:var(--color-fg-muted)}
.ef .vq b{color:#cfe6f7;font-weight:700}
.ef .verdict .dheadline{margin:2px 0 0;font-size:17px;font-weight:800;color:#f2f8fd;line-height:1.35}
.ef .verdict .kpis{display:flex;margin:0;gap:0}
.ef .verdict .kpi{margin:0;border:0;border-left:1px solid #1c2d40;border-radius:0;padding:8px 16px;min-width:150px;background:transparent;box-shadow:none}
.ef .verdict .kpi::before,.ef .verdict .kpi::after{display:none}
.ef .verdict .kpi .lab{font-size:11.5px}
.ef .verdict .kpi .val{font-size:24px;line-height:1.15}
.ef .verdict .kpi .muted{font-size:11.5px;line-height:1.35}
@media (max-width:1180px){.ef .verdict{grid-template-columns:auto minmax(0,1fr)}.ef .verdict .kpis{grid-column:1/-1;border-top:1px solid #1c2d40}.ef .verdict .kpi{flex:1}.ef .verdict .kpi:first-child{border-left:0}}

@media (max-width:640px){.ef .verdict .kpis{flex-direction:column}.ef .verdict .kpi{border-left:0;border-top:1px solid #1c2d40}}
.ef .b3d{margin-left:auto;font-size:12.5px;padding:4px 10px;border-radius:999px;border:1px solid #39d0ff;background:rgba(57,208,255,.1);color:#bfefff;cursor:pointer;white-space:nowrap}
.ef .b3d:hover{background:rgba(57,208,255,.22)}
.ef .b3d + .clock{margin-left:6px}
.ef .vtog{margin-left:auto;display:inline-flex;border:1.5px solid #39d0ff;border-radius:999px;overflow:hidden}
.ef .vtog button{min-height:30px;padding:3px 14px;font-size:14px;font-weight:800;border:0;border-radius:0;background:transparent;color:#bfefff;cursor:pointer}
.ef .vtog button[aria-pressed="true"]{background:#39d0ff;color:#04121c}
.ef .vtog + .b3d{margin-left:0}
.ef .mapcard{position:relative}
.ef .mapcard .chead .csub{order:9;flex:1 1 100%;white-space:normal;overflow:visible;margin-top:-6px}   /* full hint on its own line, never cut */
.ef .m3in{position:absolute;left:16px;right:16px;border-radius:10px;overflow:hidden;background:radial-gradient(ellipse at 50% 40%,#0f2236 0%,#070b12 75%)}
.ef .m3in canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab;touch-action:none}
.ef .m3in canvas.drag{cursor:grabbing}
.ef .mapcard.is3d .netmap{visibility:hidden}
.ef .m3in .m3tip{white-space:normal;max-width:80%;z-index:2}
.ef .maplegend .lg3{display:none;color:#cfe0ee}
.ef .mapcard.is3d .maplegend .mk{display:none}.ef .mapcard.is3d .maplegend .lg3{display:inline}
.ef .selx{font-size:12px;padding:3px 10px;border-radius:999px;border:1px solid #ffd666;background:rgba(255,214,102,.12);color:#ffe7a3;cursor:pointer}
.ef .netmap .stdot.sel{stroke:#fff!important;stroke-width:2.5px!important}
.ef .m3d{position:fixed;inset:0;z-index:100;background:radial-gradient(ellipse at 50% 35%,#0f2236 0%,#070b12 70%)}
.ef .m3d canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab;touch-action:none}
.ef .m3d canvas.drag{cursor:grabbing}
.ef .m3top{position:absolute;left:16px;right:16px;top:12px;display:flex;align-items:center;gap:14px;pointer-events:none}
.ef .m3h{display:flex;flex-direction:column;gap:2px;min-width:0}.ef .m3top b{font-size:18px;color:#e8f2fb;white-space:nowrap}.ef .m3top .m3day{color:#9fb4c8;font-size:13px}
.ef .m3top .m3clock{margin-left:auto;font-size:34px;font-weight:800;color:#7fe3ff;font-variant-numeric:tabular-nums}
.ef .m3top button{pointer-events:auto;font-size:13px;padding:6px 14px;border-radius:999px;border:1px solid #556;background:#111b27;color:#e8f2fb;cursor:pointer}
.ef .m3lg{position:absolute;left:16px;top:72px;display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:#cfe0ee;pointer-events:none}
.ef .m3lg .m3ramp{display:inline-block;width:110px;height:9px;border-radius:5px;align-self:center;background:linear-gradient(90deg,rgb(47,128,209),rgb(150,160,170) 28%,rgb(248,182,28) 50%,rgb(227,0,44) 63%,rgb(150,0,30))}
.ef .m3lg b{color:#ff6b8a}
.ef .m3bot{position:absolute;left:50%;transform:translateX(-50%);bottom:18px;display:flex;align-items:center;gap:12px;background:rgba(9,15,23,.9);border:1px solid #1c2d40;border-radius:999px;padding:8px 16px;width:min(720px,92vw)}
.ef .m3bot input{flex:1}.ef .m3bot .m3tot{font-size:13px;color:#cfe6f7;white-space:nowrap;font-variant-numeric:tabular-nums}
.ef .m3bot button{font-size:13px;padding:6px 14px;border-radius:999px;border:0;background:#39d0ff;color:#04121c;font-weight:700;cursor:pointer;white-space:nowrap}
.ef .m3tip{position:absolute;pointer-events:none;background:#0b141e;border:1px solid #2b4560;border-radius:8px;padding:6px 10px;font-size:12.5px;color:#e8f2fb;white-space:nowrap}
.ef .ctabs{display:flex;align-items:flex-end;gap:4px;margin:0;padding:0 4px;border-bottom:1px solid #22384f}
.ef .ctabs button{font:inherit;font-size:15px;font-weight:700;color:#8ea3b8;background:#0b131c;border:1px solid #1c2d40;border-bottom:0;border-radius:10px 10px 0 0;padding:9px 20px;cursor:pointer;display:flex;align-items:baseline;gap:8px;margin-bottom:-1px}
.ef .ctabs button:hover{color:#dce9f5}
.ef .ctabs button[aria-selected="true"]{color:#04121c;background:#39d0ff;border-color:#39d0ff}
.ef .ctabs button small{font-size:12px;font-weight:600;opacity:.85}
.ef .ctabs button small.add{color:#ff4d6d}.ef .ctabs button[aria-selected="true"] small.add{color:#7a0018}
.ef .ctabs .ctabhint{margin-left:auto;font-size:12px;color:var(--color-fg-muted);padding-bottom:8px}
@media (max-width:640px){.ef .ctabs .ctabhint{display:none}.ef .ctabs button{padding:8px 12px;font-size:14px}}
.ef .console > .card[hidden]{display:none!important}
.ef .console > .card{border-top-left-radius:0}
.ef .console{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;margin:0;align-items:stretch;scroll-margin-top:64px}
.ef .console .card{margin:0;padding:14px 16px;display:flex;flex-direction:column;min-width:0}
.ef .console .mapcard::before{display:none}
.ef .chead{display:flex;align-items:center;gap:10px 14px;flex-wrap:wrap;min-height:40px}
.ef .chead h3{margin:0;font-size:16px;letter-spacing:.02em}
.ef .chead .csub{font-size:12px;color:var(--color-fg-muted);flex:1 1 0;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ef .console .clock{font-size:30px;margin-left:auto}
.ef .console .netmap{flex:1;display:flex;align-items:center;justify-content:center;margin:4px 0;min-width:0}
.ef .console .netmap{position:relative}
.ef .zoomc{position:absolute;right:6px;top:6px;display:flex;gap:4px;align-items:center;z-index:2}
.ef .zoomc button{font:inherit;font-size:13px;font-weight:700;min-width:30px;height:28px;padding:0 8px;border-radius:7px;border:1px solid #2b4560;background:rgba(11,20,30,.9);color:#dce9f5;cursor:pointer}
.ef .zoomc button:hover:not(:disabled){border-color:#39d0ff;color:#7fe3ff}.ef .zoomc button:disabled{opacity:.4;cursor:default}
.ef .zoomc span{font-size:11.5px;color:var(--color-fg-muted);margin-left:4px;background:rgba(7,11,16,.7);padding:2px 6px;border-radius:5px}
.ef .mbody{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px;align-items:stretch}
.ef .mside{display:flex;flex-direction:column;gap:12px;min-width:0;border-left:1px solid #1a2a3a;padding-left:16px}
.ef .mside .mfoot{margin-top:auto}
.ef .hot h4{margin:0 0 6px;font-size:13px;color:#cfe0ee;font-weight:700}.ef .hot h4 small,.ef .hot h4 span{font-weight:400;color:var(--color-fg-muted);font-size:11.5px;margin-left:4px}
.ef .hot ol{list-style:none;margin:0;padding:0;display:grid;gap:4px}
.ef .hot li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 8px;align-items:center;font-size:12.5px;padding:3px 6px;border-radius:6px;background:#0d1824}
.ef .hot li .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#e8f2fb}.ef .hot li .nm .code{margin-right:6px;transform:scale(.82);transform-origin:left center;vertical-align:middle}
.ef .hot li .v{font-variant-numeric:tabular-nums;font-weight:700}
.ef .hot li .bar{grid-column:1/-1;height:4px;border-radius:2px;background:#1a2a3a;overflow:hidden}.ef .hot li .bar i{display:block;height:100%}
.ef .hotst li{cursor:pointer}.ef .hotst li:hover{background:#15263a}.ef .hotst li.sel{box-shadow:inset 0 0 0 1px #39d0ff}
.ef .hot .ev{color:#ff6b8a;font-size:11px;margin-left:4px}
@media (max-width:1000px){.ef .mbody{grid-template-columns:minmax(0,1fr)}.ef .mside{border-left:0;padding-left:0;border-top:1px solid #1a2a3a;padding-top:10px}}
.ef .console .mfoot{display:flex;flex-direction:column;gap:8px;border-top:1px solid #1a2a3a;padding-top:10px}
.ef .mside .mfoot{border-top:0;padding-top:0}
.ef .console .player{margin:0;gap:10px}
.ef .console .player .play{font-size:14px;padding:6px 16px;min-height:34px}
.ef .console .maplegend{flex-wrap:wrap;gap:6px 14px;font-size:12px;margin:0}
.ef .console .maplegend .ramp{width:84px;height:8px}
.ef .console .maplegend .mk i{display:inline-block;width:10px;height:10px;border-radius:50%;background:rgba(255,214,102,.5);border:1px solid #ffd666;vertical-align:-1px;margin-right:4px}
.ef .console .maplegend em{font-style:normal;color:#ff6b8a}
.ef .opsboard .lgridwrap{padding:4px 6px 2px 0;position:relative}
@media (min-width:1001px){.ef .opsboard .lgridwrap{overflow:visible}}   /* no inner scrollbar on desktop (a hover tip used to push one in) */
.ef .opsboard .chartrow{position:relative}
.ef .opsboard .nowbox{position:absolute;left:0;top:0;bottom:0;width:186px;display:flex;flex-direction:column;justify-content:center;gap:4px;font-size:12.5px;color:var(--color-fg-muted);padding:0 0 10px}
.ef .opsboard .nowbox .nh{font-size:12px;letter-spacing:.04em}
.ef .opsboard .nowbox .nv{font-size:32px;font-weight:800;color:#7fe3ff;line-height:1.05;font-variant-numeric:tabular-nums}
.ef .opsboard .nowbox .nv small{font-size:13px;margin-left:3px;color:var(--color-fg-muted)}
.ef .opsboard .nowbox .nvs{color:#e8f2fb}
.ef .opsboard .play2{font:inherit;font-size:14px;font-weight:700;padding:6px 16px;min-height:34px;border-radius:999px;border:0;background:#39d0ff;color:#04121c;cursor:pointer;white-space:nowrap}
.ef .opsboard .clock2{font-size:26px;margin-left:4px}
.ef .chead .clg{margin-left:auto;display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--color-fg-muted)}
.ef .chead .clg i{display:inline-block;width:18px;height:0;border-top:3px solid #39d0ff;vertical-align:middle;margin-right:5px}
.ef .opsboard .nowbox .nlg{margin-top:auto;display:grid;gap:3px;font-size:11.5px}
.ef .opsboard .nowbox .nlg i{display:inline-block;width:18px;height:0;border-top:3px solid #39d0ff;vertical-align:middle;margin-right:6px}
.ef .opsboard .lgrid{min-width:0;gap:3px}
.ef .opsboard .dchart2{min-width:0}
.ef .opsboard .grow{grid-template-columns:186px repeat(21,minmax(0,1fr));gap:3px}
.ef .opsboard .gname{display:block;white-space:nowrap;overflow:hidden;font-size:13px;line-height:1.3;padding-right:8px}
.ef .opsboard .gname::before{display:none}
.ef .opsboard .gname .gl{display:flex;align-items:center;gap:6px}
.ef .opsboard .gname .gst{margin-left:auto;font-size:12.5px;font-weight:800}
.ef .opsboard .gname .gst.add{color:#ff4d6d}.ef .opsboard .gname .gst.light{color:#5fb2ff}.ef .opsboard .gname .gst.keep{color:#8aa0b3;font-weight:600}
.ef .opsboard .gname small{display:block;color:var(--color-fg-muted);font-weight:400;font-size:11px;overflow:hidden;text-overflow:ellipsis}
.ef .opsboard .gc{height:clamp(30px,calc((100vh - 470px) / 8),46px);font-size:12px;border-radius:5px}
.ef .opsboard .gc:hover{transform:none;filter:brightness(1.25)}
.ef .gc.full,.ef .glegend .c.full{background:repeating-linear-gradient(135deg,#e3002c 0 5px,#7a0018 5px 10px)!important;box-shadow:inset 0 0 0 1.5px #ffd0d8,0 0 10px rgba(227,0,44,.7)}
.ef .opsboard .gc.now{outline:none;box-shadow:inset 0 0 0 2px #39d0ff,0 0 10px rgba(57,208,255,.35)}
.ef .opsboard .ghdr .gh{font-size:11px;text-align:center}
.ef .opsboard .gfoot{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;font-size:12px;border-top:1px solid #1a2a3a;padding-top:10px;margin-top:auto}
.ef .opsboard .gfoot .glegend{margin:0;font-size:12px;gap:12px}
.ef .opsboard .gfoot .dplannote{margin:0;font-size:11px;flex-basis:100%}
@media (max-width:1000px){.ef .console{grid-template-columns:minmax(0,1fr);width:auto;margin-left:0}.ef .opsboard .lgrid,.ef .opsboard .chartrow{min-width:700px}}
.ef .step{flex-wrap:wrap}.ef .step b{white-space:nowrap}
@media (max-width:640px){.ef .step .kindnote{flex-basis:100%;padding-left:2px}}
"""

PAGE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>捷運未來預測</title>
<style>__THEME__</style>
<style>
__OLDCSS__
__EXTRA__
</style>
</head>
<body>
<div class="ef-wrap">
<div class="ef" data-read lang="zh-Hant">
  <div class="boot" aria-hidden="true">
    <div class="door l"><i></i></div><div class="door r"><i></i></div>
    <div class="boot-in">
      <div class="b-badges"><span style="--c:#c48c31">BR</span><span style="--c:#e3002c">R</span><span style="--c:#008659">G</span><span style="--c:#f8b61c" class="dk">O</span><span style="--c:#0070bd">BL</span><span style="--c:#ffdb00" class="dk">Y</span></div>
      <div class="b-title">捷運未來預測</div>
      <div class="b-sub">TAIPEI METRO FORECAST CONSOLE</div>
      <div class="b-track"><div class="b-rail"></div><div class="b-stops"><i></i><i></i><i></i><i></i><i></i><i></i></div><svg class="b-train" viewBox="0 0 120 40" aria-hidden="true"><rect x="2" y="6" width="112" height="24" rx="9" fill="#e8f2fb"/><path d="M104 6h4a10 10 0 0 1 10 10v4a10 10 0 0 1-10 10h-4z" fill="#39d0ff"/><rect x="2" y="22" width="112" height="4" fill="#0070bd"/><rect x="12" y="11" width="16" height="8" rx="2" fill="#1d3448"/><rect x="34" y="11" width="16" height="8" rx="2" fill="#1d3448"/><rect x="56" y="11" width="16" height="8" rx="2" fill="#1d3448"/><rect x="78" y="11" width="16" height="8" rx="2" fill="#1d3448"/><circle cx="24" cy="34" r="4" fill="#8aa0b3"/><circle cx="92" cy="34" r="4" fill="#8aa0b3"/><rect x="116" y="15" width="3" height="6" rx="1.5" fill="#fff6b0"/></svg></div>
      <div class="b-pids">
        <p>載入路網　119 站 · 260 路段 <b>OK</b></p>
        <p>載入預測模型　2026/11 起的未來預測 <b>OK</b></p>
        <p>同步班表　6 條路線 <b>OK</b></p>
        <p class="go">列車即將進站　請勿超越黃線<span class="cur">▌</span></p>
      </div>
    </div>
  </div>
  <script>try{if(sessionStorage.getItem("fdBoot")||matchMedia("(prefers-reduced-motion: reduce)").matches)document.querySelector(".ef .boot").remove();else sessionStorage.setItem("fdBoot","1")}catch(e){}</script>
  <div class="app">
  <aside class="qbar" id="dayCard" aria-label="查詢條件">
    <div class="qtitle"><b>捷運未來預測</b><small>資料到 2026/10/31，這一頁全是預測</small><a href="../event_flows/活動日捷運路段人流.html">看過去的回測（預測 vs 實際）→</a></div>
    <div class="qhead"><span class="qn">1</span>查詢條件</div>
    <div class="qfields">
      <label>日期<input type="date" id="fDate" min="2026-11-01" max="2028-12-31"></label>
      <label>這天<span class="qkn"></span><span class="segtog fkind" id="fKind" role="group" aria-label="上班日或放假" title="平常依日期與行事曆自動判斷；臨時放假或補班時改這裡"><button type="button" data-v="work">上班</button><button type="button" data-v="off">放假</button></span></label>
      <label>颱風<select id="fTy"><option value="none">無</option><option value="warn">颱風警報（照常上班上課）</option><option value="off">颱風停班停課</option></select></label>
      <label>活動（選填）<select id="fEv"><option value="">（無）</option></select></label>
      <div class="qrow"><label id="startWrap" hidden>開始時間<input type="time" id="fStart"></label>
      <label id="attWrap" hidden>入場人數<input type="number" id="fAtt" min="0" step="1000"></label></div>
    </div>
    <button type="button" class="qgo">查詢</button>
    <p class="qpend" hidden>條件改了，按「查詢」更新右邊的結果</p>
    <div class="qhead"><span class="qn">2</span>看一個車站<small>（選填）</small></div>
    <div class="qfields"><label class="qfind"><input type="search" aria-label="車站名稱" id="fFind" list="stList" placeholder="例：西門、台北車站" autocomplete="off"><datalist id="stList"></datalist></label></div>
    <div class="qacc"><div class="qhead"><span class="qn">i</span>這個預測有多準</div><div class="errv"></div><details class="qmore"><summary>這天的人數怎麼算的</summary><p class="srcline"></p></details></div>
  </aside>
  <div class="main">
  <p class="nodata note" hidden></p>

  <div class="verdict" id="roomAnchor">
    <div class="pids-state"><b>—</b><small>—</small></div>
    <div class="vmain"><div class="vq"></div><p class="dheadline"></p></div>
    <div class="kpis"></div>
  </div>
  <div class="ctabs" role="tablist" aria-label="切換畫面"><button type="button" role="tab" data-t="map" aria-selected="true">路網地圖<small class="tb-map"></small></button><button type="button" role="tab" data-t="ops" aria-selected="false">每小時人數與各線班次<small class="tb-ops"></small></button><span class="ctabhint">兩頁看的是同一個小時，換頁不會重設</span></div>
  <div class="console" id="console">
    <div class="card mapcard">
      <div class="chead"><h3>路網</h3><span class="csub">滑鼠移上去看數字，點車站＝「每小時人數與各線班次」改看這一站</span><span class="segtog vtog" role="group" aria-label="平面或立體"><button type="button" data-v="2d" aria-pressed="false" title="平面路網：線的粗細與顏色＝路段人數與擠的程度，圓點＝車站進站">2D</button><button type="button" data-v="3d" aria-pressed="true" title="立體路網：每個路段一道牆，高度＝路段上的人數，顏色＝用掉現有班次容量的比例；可拖曳旋轉">3D</button></span><button type="button" class="b3d" title="全畫面 3D">⛶ 全畫面</button><span class="clock">--:--</span></div>
      <div class="mbody">
      <div class="netmap" role="img" aria-label="各路段人數與現有班次容量的比例、各站進站人數"></div>
      <div class="mside">
        <div class="hot"><h4>這個小時最擠的路段 <span class="hoth"></span></h4><ol class="hotsg"></ol></div>
        <div class="hot"><h4>進站最多的車站 <small>點一下看整天</small></h4><ol class="hotst"></ol></div>
      <div class="mfoot">
        <div class="player"><button type="button" class="play">▶ 播放一天</button><input type="range" class="hr" min="0" max="20" step="1" aria-label="時段"></div>
        <div class="maplegend"><span>路段</span><span class="ramp"></span><span>很空 → <b>載不下</b>，越粗人越多</span><span class="mk"><i></i>車站進站，越大越多（<em>粉紅</em>＝有活動）</span><span class="lg3">3D：牆的高度＝路段上的人數，顏色同左；拖曳旋轉、滾輪縮放、滑到牆頂看數字</span></div>
      </div>
      </div>
      </div>
      <div class="m3in" hidden></div>
    </div>
    <div class="card opsboard" hidden>
      <div class="chead"><h3 class="dtitle">全網每小時進站 ＋ 各線班次</h3><button type="button" class="selx" hidden title="回到全網">✕ 回到全網</button><button type="button" class="play play2" title="從現在這個小時一路播到深夜；也可以按空白鍵">▶ 播放一天</button><span class="clock clock2">--:--</span><span class="clg"></span></div>
      <div class="lgridwrap">
        <div class="chartrow"><div class="nowbox"></div><div class="dchart2" role="img" aria-label="全網每小時進站的預測、合理範圍與平常"></div></div>
        <div class="lgrid"></div>
      </div>
      <div class="gfoot"><div class="glegend"><span><b class="c add"></b>加開幾班</span><span><b class="c keep"></b>照平常</span><span><b class="c light"></b>少開幾班</span><span><b class="c add full"></b>已到上限（開到最密仍要排隊）</span></div><span class="muted">左欄＝亮框那個小時各線怎麼排（加開時列出最擠的一段）；上下對齊同一個小時，點圖或格子換小時</span><p class="muted dplannote"></p></div>
    </div>
  </div>
  </div>
  </div>
  <div class="m3d" hidden role="dialog" aria-label="3D 立體路網">
    <canvas></canvas>
    <div class="m3top"><div class="m3h"><b>3D 立體路網</b><span class="m3day"></span></div><span class="m3clock">--:--</span><button type="button" class="m3x" title="關閉（Esc）">✕ 關閉</button></div>
    <div class="m3lg"><span>路段</span><span class="ramp m3ramp"></span><span>很空 → <b>載不下</b>（用掉現有班次容量的比例，跟平面地圖同色）</span><span class="muted">牆的高度＝這小時路段上的人數；拖曳旋轉、滾輪縮放、← → 換小時</span></div>
    <div class="m3tip" hidden></div>
    <div class="m3bot"><button type="button" class="m3play">▶ 播放一天</button><input type="range" class="m3hr" min="0" max="20" step="1" aria-label="時段"><span class="m3tot"></span></div>
  </div>

  <section class="band more">
    <div class="wrap">
      <h2 id="more" class="sh">更多資訊</h2>
      <div class="tiles">
        <details class="fold tile"><summary><span class="ttext"><b>準不準？</b><span class="evalshort">假裝資料只到 2026/7/31，用同樣方法預測 8–10 月再對答案</span></span></summary><div class="card" id="evalBox"></div></details>
        <details class="fold tile" id="detail"><summary><span class="ttext"><b>各站、各路段明細</b><span>這個小時各站、最擠路段的表</span></span></summary>
          <div class="card">
            <div class="cols2">
              <div><h3>這個小時各站進站 <span class="muted stHourLbl"></span></h3><div class="scroll"><table id="stTable"></table></div></div>
              <div><h3>這個小時最擠的路段 <span class="muted sgHourLbl"></span></h3><div class="scroll"><table id="sgTable"></table></div></div>
            </div>
          </div></details>
        <details class="fold tile"><summary><span class="ttext"><b>怎麼算的、限制</b><span>模型、歷史推估、活動分析、加開規則</span></span></summary><div class="card" id="methodBox"></div></details>
      </div>
    </div>
  </section>
</div>
<p class="ef-foot">捷運未來預測（離線版），__BUILT__ 由 <code>src/v2/build_future.py</code> 產生。判斷規則與 <a href="../event_flows/活動日捷運路段人流.html">捷運調度監控室</a> 相同。</p>
</div>
<script>window.FD_GZ = "__GZ__";</script>
<script>
(async () => {
  let D;
  try {
    const bin = Uint8Array.from(atob(window.FD_GZ), (c) => c.charCodeAt(0));
    D = JSON.parse(await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
  } catch (e) {
    const n = document.querySelector(".nodata"); n.hidden = false; n.textContent = "這個瀏覽器無法讀取頁面的資料，請改用新版 Chrome、Edge、Safari 或 Firefox。"; return;
  }
  delete window.FD_GZ;
  window.FD = D;
  const T = (t) => t.rows.map((r) => Object.fromEntries(t.cols.map((c, i) => [c, r[i]])));
  const M = D.meta, ORDER = M.order, H = ORDER.length, ST = M.stations, NS = ST.length;
  const SEGS = T(D.ev.segs).map((r) => ({ ...r, seg: +r.seg })), NE = SEGS.length;
  const TYPES = T(D.ev.types), EVSEG = T(D.ev.seg), EVST = T(D.ev.st), CAP = T(D.ev.cap), HW = T(D.ev.hw);
  const LINES = ["淡水信義線", "板南線", "文湖線", "松山新店線", "中和新蘆線", "環狀線"].filter((l) => SEGS.some((s) => s.line === l));
  const COLOR = { "淡水信義線": "#e3002c", "松山新店線": "#008659", "中和新蘆線": "#f8b61c", "板南線": "#0070bd", "文湖線": "#c48c31", "環狀線": "#ffdb00" };
  const CODE = { "淡水信義線": "R", "板南線": "BL", "文湖線": "BR", "松山新店線": "G", "中和新蘆線": "O", "環狀線": "Y" };
  const badge = (ln) => { const b = document.createElement("span"); const c = CODE[ln] || ""; b.className = "code" + (c === "O" || c === "Y" ? " dk" : ""); b.style.setProperty("--c", COLOR[ln] || "#888"); b.textContent = c; return b; };
  const badgeHTML = (ln) => { const c = CODE[ln] || ""; return `<span class="code${c === "O" || c === "Y" ? " dk" : ""}" style="--c:${COLOR[ln]}">${c}</span>`; };
  const num = (s, k = 1) => s.split(" ").map((v) => +v * k);
  const fmt = (v) => Math.round(v).toLocaleString("zh-TW");
  const svc = (h) => (h < 5 ? h + 24 : h);
  const hh = (h) => (h < 5 ? "翌日 " : "") + String(h).padStart(2, "0") + ":00";
  const blk = (h) => { const s = svc(h); return s <= 9 ? "05-09" : s <= 16 ? "10-16" : s <= 20 ? "17-20" : "21-01"; };
  const A = D.A, AIDX = A ? new Map(A.dates.map((d, i) => [d, i])) : new Map();
  const AFIRST = A ? A.dates[0] : null, ALAST = A ? A.dates[A.dates.length - 1] : null;
  const B = { st: {}, sg: {} };
  Object.entries(D.B.st).forEach(([k, v]) => (B.st[k] = num(v)));
  Object.entries(D.B.sg).forEach(([k, v]) => (B.sg[k] = num(v, 10)));
  const R = (arr) => arr.map((s) => num(s, 0.001));            // [median, p10, p90] ratios
  const TY = { st: R(D.B.ty_st), sg: R(D.B.ty_sg) }, WN = { st: R(D.B.wn_st), sg: R(D.B.wn_sg) };
  // time-of-year factor of the formula baseline per date and baseline kind (17bd), one value per hour
  const SEA = new Map(Object.entries(D.B.sea || {}).map(([d, e]) => [d, Object.fromEntries(Object.entries(e).map(([k, v]) => [k, num(v, 0.001)]))]));
  const NYE = D.B.nye_st ? { st: num(D.B.nye_st), sg: num(D.B.nye_sg, 10) } : null;
  const HOL = { st: {}, sg: {} };
  Object.entries(D.B.hol_st).forEach(([k, v]) => (HOL.st[k] = num(v, 0.001)));
  Object.entries(D.B.hol_sg).forEach(([k, v]) => (HOL.sg[k] = num(v, 0.001)));
  const E365 = ((M.future_eval || {}).runs || {}).bt365 || null, E92 = ((M.future_eval || {}).runs || {}).bt92 || null;
  const qA = (M.bt365 || M.bt92 || {}).range_quantiles || {}, qB = (E365 || E92 || {}).formula_range_quantiles || {};
  const CAL = new Map(D.cal.map((r) => [r[0], { off: r[1], key: r[2], name: r[3], label: r[4], est: r[5] }]));
  const $ = (id) => document.getElementById(id), q = (s) => document.querySelector(".ef " + s);
  const utilColor = (u) => {                // same scale as the dispatch page: blue (empty) -> grey -> amber -> red
    const stops = [[0, [47, 128, 209]], [0.45, [150, 160, 170]], [0.8, [248, 182, 28]], [1.0, [227, 0, 44]], [1.6, [150, 0, 30]]];
    const x = Math.max(0, Math.min(1.6, u));
    for (let i = 1; i < stops.length; i++) if (x <= stops[i][0]) {
      const [a, ca] = stops[i - 1], [b, cb] = stops[i], f = (x - a) / (b - a);
      return `rgb(${ca.map((v, k) => Math.round(v + (cb[k] - v) * f)).join(",")})`;
    }
    return "rgb(150,0,30)";
  };
  const md = (d) => d.slice(5).replace("-", "/").replace(/^0/, "").replace("/0", "/");

  // ---------- inputs
  TYPES.forEach((t) => { const o = document.createElement("option"); o.value = t.type; o.textContent = `${t.label}（過去 ${t.days} 場）`; $("fEv").appendChild(o); });
  ST.forEach((s) => { const o = document.createElement("option"); o.value = s; $("stList").appendChild(o); });
  const state = { date: "2026-11-18", kind: null, ty: "none", ev: "", start: "", att: null, hour: 5, sel: null, tab: "map" };
  $("fDate").value = state.date;
  const calOf = (d) => CAL.get(d) || null;
  const calKind = (d) => { const c = calOf(d); if (c) return c.off ? "off" : "work"; return new Date(d + "T00:00").getDay() % 6 === 0 ? "off" : "work"; };
  const CNYK = new Set(["小年夜", "除夕", "春節初一", "春節初二", "春節初三", "春節初四", "春節初五"]);
  const calLabel = (d) => { const c = calOf(d); if (!c) return d.endsWith("-12-31") ? "跨年" : ""; if (CNYK.has(c.key)) return c.key + (c.name === "補假" ? "（補假）" : "");
    return c.name ? c.name : c.key === "nye" ? "跨年" : ""; };
  const MAXHW = { "板南線": 2, "淡水信義線": 3, "文湖線": 80 / 60, "中和新蘆線": 2.5, "松山新店線": 3, "環狀線": 5 };
  const MAXSRC = { "板南線": "北捷實際開過", "淡水信義線": "北捷實際開過（跨年）", "文湖線": "北捷實際開過", "中和新蘆線": "估計", "松山新店線": "估計", "環狀線": "估計" };
  const hwTxt = (m) => (m < 2 ? Math.round(m * 60) + " 秒" : (+m.toFixed(1)) + " 分鐘");
  const capOf = (ln) => +(CAP.find((r) => r.line === ln) || { capacity: 1680 }).capacity;
  const daysAfter = (d) => Math.round((new Date(d + "T00:00") - new Date("2026-10-31T00:00")) / 864e5);
  // the error measured in the full-year "pretend" test at the same distance from the data end (month 1..12)
  // and, on a holiday or with an event, the error of that kind of day in the same test when it is larger (17be)
  const KLAB = { holiday: "國定假日、連假、春節、跨年這類日子", event: "活動日" };
  const expErr = (d, model, ty, kind) => {
    const E = E365 || E92;
    if (!E) return { v: null, k: null };
    if (ty === "off") return { v: (E.by_type.typhoon || {}).formula, k: "typhoon" };
    const ms = Object.keys(E.by_month).map(Number), m = Math.min(Math.max(...ms), Math.max(1, Math.ceil(daysAfter(d) / 30.5)));
    const r = E.by_month[m] || E.by_month[String(m)], vm = r ? (model ? r.model : r.formula) : null;
    const t = kind && E.by_type[kind] ? (model ? E.by_type[kind].page : E.by_type[kind].formula) : null;
    return t != null && (vm == null || t > vm) ? { v: t, k: kind } : { v: vm, k: null };
  };

  // ---------- the forecast for the chosen inputs
  function compute() {
    const d = state.date, wd = (new Date(d + "T00:00").getDay() + 6) % 7, ck = calKind(d), kind = state.kind || ck, cal = calOf(d);
    const off = kind === "off" || state.ty === "off";
    const ai = AIDX.get(d);
    const useModel = ai != null && kind === ck && state.ty !== "off";   // a warning-only day = the normal forecast x the warning ratio
    // 12/31 is 跨年 every year, also after the calendar ends (2028)
    const dkey = cal ? cal.key : d.endsWith("-12-31") ? "nye" : "";
    const holKey = !state.kind && dkey && (HOL.st[dkey] || (dkey === "nye" && NYE)) ? dkey : "";
    const baseKey = off && wd < 5 ? "6" : !off && wd >= 5 ? "wk" : String(wd);
    const plainSt = B.st[state.ty === "off" ? "6" : baseKey], plainSg = B.sg[state.ty === "off" ? "6" : baseKey];
    let st, sg, b0st = plainSt, b0sg = plainSg;
    if (useModel) { st = num(A.st[ai]); sg = num(A.sg[ai], 10); }
    else {
      st = plainSt.slice(); sg = plainSg.slice();
      const sf = (SEA.get(d) || {})[state.ty === "off" ? "6" : baseKey];
      if (sf) { st = st.map((v, i) => v * sf[Math.floor(i / NS)]); sg = sg.map((v, i) => v * sf[Math.floor(i / NE)]); }
      b0st = st.slice(); b0sg = sg.slice();          // the typhoon range starts from the same adjusted baseline
      if (state.ty === "off") { st = st.map((v, i) => v * TY.st[0][i]); sg = sg.map((v, i) => v * TY.sg[0][i]); }
      else if (holKey === "nye" && NYE) { st = st.map((v, i) => Math.max(0, v + NYE.st[i])); sg = sg.map((v, i) => Math.max(0, v + NYE.sg[i])); }
      else if (holKey) { st = st.map((v, i) => v * HOL.st[holKey][i]); sg = sg.map((v, i) => v * (HOL.sg[holKey] ? HOL.sg[holKey][i] : 1)); }
    }
    // typhoon warning without a day off: the forecast for this day (model, or the formula with its holiday ratio)
    // x the median actual / usual over the past warning-only days, per station-hour and segment-hour
    // an event layer: past events of a type (segment_hour.csv / timeline.csv), shifted by start, scaled by attendance
    const ty = TYPES.find((t) => t.type === state.ev);
    const layer = (t, useInputs) => {
      const L = { x: new Float64Array(H * NE), lo: new Float64Array(H * NE), hi: new Float64Array(H * NE), st: new Float64Array(H * NS) };
      let shift = 0, scale = 1;
      if (useInputs && state.start && +t.start_median > 0) { const [a, b] = state.start.split(":").map(Number); shift = Math.round(a + b / 60 - +t.start_median); }
      if (useInputs && state.att && +t.avg_attendance > 0) scale = state.att / +t.avg_attendance;
      const cls = off ? "off" : "work";
      const pick = (rows) => { const a = rows.filter((r) => r.type === t.type && r.cls === cls); return a.length ? a : rows.filter((r) => r.type === t.type && r.cls === "all"); };
      const hidx = (h) => { const s = svc(+h) + shift; if (s < 5 || s > 25) return -1; return ORDER.indexOf(s >= 24 ? s - 24 : s); };
      pick(EVSEG).forEach((r) => { const j = hidx(r.hour); if (j < 0) return; const k = j * NE + +r.seg;
        L.x[k] += Math.max(0, +r.extra) * scale; L.lo[k] += Math.max(0, +r.extra_lo) * scale; L.hi[k] += Math.max(0, +r.extra_hi) * scale; });
      pick(EVST).forEach((r) => { const j = hidx(r.hour); if (j < 0) return; const s = ST.indexOf(String(r.name).replace("（進站）", "")); if (s < 0) return;
        L.st[j * NS + s] += Math.max(0, +r.extra) * scale; });
      return L;
    };
    // 12/31 (17bl): the model learned 跨年 only for the whole day - late at night it was 28-47 % low on the past two 12/31s.
    // So on 12/31 the 跨年 crowd of past years is added like an event, without being chosen: the day's own forecast
    // without its crowd (at least the usual) + the past 跨年 extra, i.e. max(forecast, usual + extra), and the extra
    // counts as an event crowd (concentrated when people leave)
    const NYET = TYPES.find((t) => t.type === "nye");
    const autoNye = !!(NYET && dkey === "nye" && !state.kind && state.ty !== "off");
    const NL = autoNye ? layer(NYET, ty && ty.type === "nye") : null;
    if (NL) {
      sg = sg.map((v, k) => (NL.x[k] > 0 ? Math.max(plainSg[k], v - NL.x[k]) : v));
      st = st.map((v, k) => (NL.st[k] > 0 ? Math.max(plainSt[k], v - NL.st[k]) : v));
    }
    const wst = st, wsg = sg;
    if (state.ty === "warn") { st = st.map((v, i) => v * WN.st[0][i]); sg = sg.map((v, i) => v * WN.sg[0][i]); }
    // range: full-year backtest quantiles of actual / predicted (model or formula, by kind of day and hour block);
    // typhoon / warning: the spread over the past typhoon / warning days
    const isHol = cal && cal.off && (cal.name || cal.key) && !state.kind;
    const rk = (h) => (useModel ? (off ? "off" : "work") : (isHol ? "holiday" : off ? "off" : "work")) + "|" + blk(h);
    const band = (arr, n, typ, side) => arr.map((v, i) => { const h = ORDER[Math.floor(i / n)], b0 = typ === "st" ? b0st : b0sg;
      if (state.ty === "off") return b0[i] * TY[typ][side + 1][i];
      const m = v * ((useModel ? qA : qB)[rk(h)] || [0.85, 1.15])[side];
      if (state.ty !== "warn") return m;
      // warning: the wider of (this day's usual range x the warning median) and (the spread over past warning days)
      const w = (typ === "st" ? wst : wsg)[i] * WN[typ][side + 1][i];
      return side === 0 ? Math.min(m, w) : Math.max(m, w); });
    const stLo = band(st, NS, "st", 0), stHi = band(st, NS, "st", 1), sgLo = band(sg, NE, "sg", 0), sgHi = band(sg, NE, "sg", 1);
    const evx = new Float64Array(H * NE), evLo = new Float64Array(H * NE), evHi = new Float64Array(H * NE), evst = new Float64Array(H * NS);
    const addL = (L) => { for (let k = 0; k < H * NE; k++) { evx[k] += L.x[k]; evLo[k] += L.lo[k]; evHi[k] += L.hi[k]; } for (let k = 0; k < H * NS; k++) evst[k] += L.st[k]; };
    // 春節初一 on 初一 is already in the day itself (the model and the formula learned it), so the chosen event is not added
    // again; 跨年 on 12/31 is added once by the rule above (with the chosen start / attendance if 跨年 is chosen)
    const inDay = !!(ty && !state.kind && dkey && dkey === ({ nye: "nye", cny1: "春節初一" })[ty.type]);
    if (NL) addL(NL);
    if (ty && !inDay) addL(layer(ty, true));
    // dispatch: same rule as the dispatch page (busiest segment, 80 % of a full train, event crowd within 15 minutes)
    const day = off ? "off" : "work", pct = 0.8, conc = 30, boost = 60 / conc - 1;
    // densest headway each line can run (17bh): 板南 2, 淡水信義 3, 文湖 80 s = the densest Taipei Metro has run;
    // 中和新蘆, 松山新店, 環狀 have no published figure -> our densest weekday headway (估計)
    const hwOf = (ln, h) => { const s = svc(h); const r = HW.find((x) => x.line === ln && x.day === day && s >= +x.hour_from && s <= +x.hour_to); return r ? +r.headway_min : 5; };
    const usual = B.sg[baseKey];
    const plan = {};
    LINES.forEach((ln) => {
      const c = capOf(ln), cap = c * pct;
      plan[ln] = ORDER.map((h, j) => {
        const hw = hwOf(ln, h), sched = 60 / hw, hwl = state.ty === "off" ? 12 : Math.min(hw * 2, 12), light = 60 / hwl;
        let v = -1, x = 0, vi = -1, ref = 0;
        SEGS.forEach((s, i) => { if (s.line !== ln) return; const k = j * NE + i; const e = sg[k] + evx[k] + evx[k] * boost;
          if (e > v) { v = e; x = evx[k]; vi = i; } ref = Math.max(ref, usual[k]); });
        const need = Math.ceil(v / cap), cut = Math.floor(sched - Math.max(need, Math.ceil(light)));
        // extra trains per hour, at most up to the line's densest headway; above it the rest queue (17bh)
        const top = Math.max(60 / MAXHW[ln], sched), full = need > top;
        const add = Math.ceil(Math.min(need, top) - sched);
        const wait = full ? (v - top * cap) * (x > 0 ? conc / 60 : 1) : 0;
        const okLight = cut >= 1 && (v <= 0.6 * ref || state.ty === "off") && ![5, 0, 1].includes(h);
        const a = need > sched ? add : okLight ? -cut : 0;
        return { a, v, vi, sched, hw, x, ref, base: sg[j * NE + vi], capHr: sched * cap, full, wait, top, need };
      });
    });
    const ek = expErr(d, useModel, state.ty, state.ty === "off" ? null : isHol || (dkey === "nye" && !state.kind) ? "holiday" : ty && !inDay ? "event" : null), err = ek.v;
    return { d, wd, kind, ck, off, useModel, holKey, cal, inDay, autoNye, errK: ek.k, st, sg, stLo, stHi, sgLo, sgHi, evx, evLo, evHi, evst, ty, plan, plainSt, err };
  }

  // ---------- drawing (same markup as the dispatch page)
  let C = null, PEAK = 0;
  const srcBadge = (model) => (model ? '<span class="badge b-model">模型</span>' : '<span class="badge b-formula">歷史推估</span>');
  const spanTxt = (js) => { const sp = []; js.forEach((j) => { const L = sp[sp.length - 1]; if (L && j === L[1] + 1) L[1] = j; else sp.push([j, j]); });
    const t = (j) => (ORDER[j] < 5 ? "翌" : "") + String(ORDER[j]).padStart(2, "0"); return sp.map(([a, b]) => (a === b ? t(a) : t(a) + "–" + t(b))).join("、") + " 時"; };
  let KN = "";
  function drawInputs() {
    const ck0 = calKind(state.date), lab0 = calLabel(state.date), c0 = calOf(state.date);
    q(".qkn").textContent = state.kind ? "（你改過）" : `（自動：${lab0 ? lab0 + "，" : ""}${ck0 === "off" ? "放假" : "上班日"}${!c0 ? "，依星期判斷" : c0.est ? "，行事曆推定" : ""}）`;
    $("fKind").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === (state.kind || calKind(state.date)))));
    const c = calOf(state.date), lab = calLabel(state.date), ck = calKind(state.date), k = state.kind || ck;
    const dd = new Date(state.date + "T00:00"), wk = "日一二三四五六"[dd.getDay()];
    KN = `${dd.getMonth() + 1}/${dd.getDate()}（週${wk}）・`
      + (state.kind ? (k === "off" ? "改成放假" : "改成上班日") : (lab ? lab + (ck === "off" ? "（放假）" : "") : ck === "off" ? "放假" : "上班日"))
      + (!c ? "（2028 年起沒有行事曆，依星期判斷，不知道國定假日）" : c.est ? "（2027 年行事曆為推定）" : "");
    const ty = TYPES.find((t) => t.type === state.ev);
    $("startWrap").hidden = !(ty && +ty.start_median > 0);
    $("attWrap").hidden = !(ty && +ty.avg_attendance > 0);
    if (ty && +ty.avg_attendance > 0) $("fAtt").placeholder = `不填 = 過去平均 ${fmt(+ty.avg_attendance)} 人`;
  }
  function drawSource() {
    const f = (v) => (v == null ? "—" : (+v).toFixed(1) + "%");
    const rng = AFIRST ? `${md(AFIRST)}–${ALAST.slice(0, 4) !== AFIRST.slice(0, 4) ? ALAST.slice(0, 4) + "/" : ""}${md(ALAST)}` : "";
    const nO = M.occurrences || {}, parts = [];
    if (C.useModel) parts.push(`模型預先算好 ${AFIRST.slice(0, 4)}/${rng}`);
    else {
      if (!AIDX.has(C.d)) parts.push("超出模型預先算好的範圍"); else if (C.kind !== C.ck) parts.push("你改了上班日／放假");
      if (state.ty === "off") parts.push(`颱風停班停課：週日的人數乘上過去 ${nO.typhoon || "—"} 個颱風停班日的比例`);
      else if (C.holKey === "nye") parts.push("這天是跨年：平常的人數加上往年跨年多出的人（用加的，不用乘的，免得週五跨年被放大）");
      else if (C.holKey) parts.push(`這天是「${D.meta.key_labels[C.holKey] || C.holKey}」，乘上往年同類假日的比例`);
    }
    if (state.ty === "warn") parts.push(`颱風警報：再乘上過去 ${nO.warn || "—"} 個有警報、照常上班上課的日子的比例（這種日子全網人數一半落在平常的 0.97–1.01 倍，幾乎不會少）`);
    const why = "（" + parts.join("；") + "）";
    q(".errv").innerHTML = C.err == null ? "誤差：—" : `各站每小時誤差約 <b>±${Math.round(C.err)}%</b><br><small>${C.errK ? KLAB[C.errK] + "，過去測試" : state.ty === "off" ? "颱風停班日，過去測試" : daysAfter(C.d) > 365 ? "超過一年，實際可能更大" : `資料結束後第 ${daysAfter(C.d)} 天，過去測試`}</small>`;
    q(".srcline").innerHTML = `這天的人數來自 ${srcBadge(C.useModel)} ${why}${C.autoNye ? `；12/31 自動加上往年跨年多出的人 <span class="badge b-ev">活動分析</span>（模型只學到全天，深夜偏低：過去兩年 21 時–翌 01 時低估 28–47%；取「預測」與「平常＋往年跨年多出」較大的，散場以 30 分鐘集中計）` : ""}${C.ty && C.inDay && C.ty.type !== "nye" ? `；你選的「${C.ty.label}」就是這一天本身，往年這天的人潮已經學進去了，不再另外加 <span class="badge b-ev">活動分析</span>（否則會算兩次）` : C.ty && !C.inDay ? "，加上 <span class=\"badge b-ev\">活動分析</span>" : ""}。`
      + (C.err == null ? "" : state.ty === "off" ? `假裝資料提早結束的測試裡，颱風停班日的各站每小時誤差約 <b>${f(C.err)}</b>（颱風之間差很多）。`
        : C.errK ? `假裝資料提早結束的全年測試裡，${KLAB[C.errK]}的各站每小時誤差約 <b>${f(C.err)}</b>（比一般日子大）${daysAfter(C.d) > 365 ? "；這天離資料結束已超過一年，實際可能更大" : ""}。`
        : daysAfter(C.d) > 365 ? `這天離資料結束已超過一年（第 ${daysAfter(C.d)} 天），測試只做到一年；第 12 個月的誤差約 <b>${f(C.err)}</b>，實際可能更大。`
        : `假裝資料提早結束的測試裡，同樣距離（資料結束後第 ${daysAfter(C.d)} 天）的各站每小時誤差約 <b>${f(C.err)}</b>。`);
  }
  function drawBoard() {
    const w = "一二三四五六日"[C.wd];
    const adds = LINES.map((ln) => ({ ln, js: C.plan[ln].map((p, j) => (p.a > 0 || p.full ? j : -1)).filter((j) => j >= 0) })).filter((x) => x.js.length);
    const fulls = LINES.map((ln) => ({ ln, js: C.plan[ln].map((p, j) => (p.full ? j : -1)).filter((j) => j >= 0) })).filter((x) => x.js.length);
    const cuts = LINES.filter((ln) => C.plan[ln].some((p) => p.a < 0));
    const [lab, en, cls] = adds.length ? ["加開", "ADD TRAINS", "add"] : cuts.length ? ["少開", "FEWER TRAINS", "light"] : ["照常", "NORMAL", "keep"];
    const box = q(".pids-state"); box.className = "pids-state " + cls; box.querySelector("b").textContent = lab; box.querySelector("small").textContent = en;
    // echo the query in one line, so the answer always says what was asked
    const qs = [`<b>${KN}</b>`, state.ty === "off" ? "<b>颱風停班停課</b>" : state.ty === "warn" ? "<b>颱風警報</b>" : "無颱風",
      C.ty ? (C.inDay ? `活動：${C.ty.label}（已含在這天裡）` : `<b>＋ ${C.ty.label}</b>${state.start ? " " + state.start + " 開始" : ""}${state.att ? "，" + fmt(state.att) + " 人" : ""}`) : "無活動"];
    q(".vq").innerHTML = "你查的是：" + qs.join("・");
    const allCut = cuts.length === LINES.length && !adds.length && LINES.every((ln) => C.plan[ln].filter((p) => p.a < 0).length >= H - 3);
    q(".dheadline").textContent = adds.length ? adds.map((x) => `${x.ln} ${spanTxt(x.js)}要加開`).join("；") + "。"
      + (fulls.length ? `其中 ${fulls.map((x) => `${x.ln.replace("線", "")} ${spanTxt(x.js)}`).join("、")}開到最密仍載不下，要排隊（需月台管制、疏導）。` : "")
      : allCut ? "6 條線全天都可以少開（各線各時段見下方格子）。" : cuts.length ? "照平常，部分離峰時段可以少開（藍色格子）。" : "照平常班次即可。";
    const sum = (arr, from = 0, n = arr.length) => { let s = 0; for (let i = from; i < from + n; i++) s += arr[i]; return s; };
    const tot = sum(C.st), lo = sum(C.stLo), hi = sum(C.stHi), ev = sum(C.evst);
    const peak = ORDER.reduce((b, h, j) => (sum(C.st, j * NS, NS) > sum(C.st, b * NS, NS) ? j : b), 0);
    const nAdd = LINES.reduce((s, ln) => s + C.plan[ln].reduce((a, p) => a + Math.max(0, p.a), 0), 0);
    const nFull = LINES.reduce((s, ln) => s + C.plan[ln].filter((p) => p.full).length, 0);
    const nWait = Math.max(0, ...LINES.flatMap((ln) => C.plan[ln].map((p) => p.wait)));   // the longest queue (queues carry over hours, so not a sum)
    const nCut = LINES.reduce((s, ln) => s + C.plan[ln].reduce((a, p) => a + Math.max(0, -p.a), 0), 0);
    const plain = sum(C.plainSt), vs = plain > 0 ? ((tot + ev) / plain - 1) * 100 : null;
    PEAK = peak;
    q(".kpis").innerHTML = `
      <div class="card kpi"><div class="lab">全天進站</div><div class="val">${fmt((tot + ev) / 1e4)}<small>萬人次</small></div><div class="muted">範圍 ${fmt((lo + ev) / 1e4)}–${fmt((hi + ev) / 1e4)} 萬${vs != null ? `・比平常${vs >= 0 ? "多" : "少"} ${Math.abs(vs).toFixed(0)}%` : ""}${ev > 0 ? "<br>含活動多出約 " + fmt(ev) + " 人" : ""}</div></div>
      <div class="card kpi"><div class="lab">最擠的小時</div><div class="val">${hh(ORDER[peak])}</div><div class="muted">${fmt((sum(C.st, peak * NS, NS) + sum(C.evst, peak * NS, NS)) / 1e4)} 萬人次／時</div></div>
      <div class="card kpi"><div class="lab">建議加開（六線、各小時合計）</div><div class="val" style="color:${nAdd || nFull ? "#ff4d6d" : "#5fd39a"}">${nAdd ? "+" + nAdd : "0"}<small>班</small></div><div class="muted">${nFull ? `<b style="color:#ff8fa3">${nFull} 個時段已到上限，最多約 ${nWait >= 1e4 ? (nWait / 1e4).toFixed(1) + " 萬" : fmt(nWait)} 人要排隊</b>` : nCut ? "可少開 " + nCut + " 班" : "沒有少開"}・班距多為估計</div></div>`;
  }
  function drawGrid() {
    const grid = q(".lgrid"); grid.replaceChildren();
    const hdr = document.createElement("div"); hdr.className = "grow ghdr";
    hdr.appendChild(Object.assign(document.createElement("span"), { className: "gname" }));
    ORDER.forEach((h, i) => { const c = document.createElement("span"); c.className = "gh"; c.textContent = i % 2 === 0 ? (h < 5 ? "翌" : "") + String(h).padStart(2, "0") : ""; hdr.appendChild(c); });
    grid.appendChild(hdr);
    const wrap = q(".lgridwrap");
    const gtip = q(".gtip") || (() => { const x = document.createElement("div"); x.className = "tip gtip"; x.hidden = true; wrap.appendChild(x); return x; })();
    LINES.forEach((ln) => {
      const row = document.createElement("div"); row.className = "grow";
      const nm = document.createElement("span"); nm.className = "gname"; nm.dataset.ln = ln;
      const gl = document.createElement("span"); gl.className = "gl"; gl.append(badge(ln), ln.replace("線", ""), Object.assign(document.createElement("b"), { className: "gst" }));
      nm.append(gl, document.createElement("small")); row.appendChild(nm);
      C.plan[ln].forEach((p, j) => {
        const c = document.createElement("span");
        c.className = "gc " + (p.a > 0 || p.full ? "add" : p.a < 0 ? "light" : "keep") + (p.full ? " full" : "");
        if (p.a > 0) c.textContent = "+" + p.a; else if (p.full) c.textContent = "滿"; else if (p.a < 0) c.textContent = "−" + (-p.a);
        c.dataset.h = ORDER[j];
        c.addEventListener("pointerenter", () => {
          const s = SEGS[p.vi];
          const t = [`${ln}　${hh(ORDER[j])}`, p.a > 0 ? `每小時 ${+p.sched.toFixed(1)} → ${+(p.sched + p.a).toFixed(1)} 班（加開 ${p.a} 班）${p.x > 0 ? "，活動人潮以 30 分鐘集中計" : ""}` : p.full ? "已經是最密班距，不能再加" : p.a < 0 ? `少開 ${-p.a} 班` : "照平常",
            p.full ? `上限：每 ${hwTxt(MAXHW[ln])}一班（${+p.top.toFixed(1)} 班/時，${MAXSRC[ln]}），仍約 ${fmt(p.wait)} 人要排隊等下一班` : "",
            `最擠一段 ${s ? s.from + "→" + s.to : ""}：${fmt(p.base + p.x)} 人/時；現有 ${p.sched.toFixed(1)} 班/時`].filter(Boolean);
          gtip.replaceChildren(...t.map((x) => { const d = document.createElement("div"); d.textContent = x; return d; }));
          gtip.hidden = false;
          const wb = wrap.getBoundingClientRect(), cb = c.getBoundingClientRect();
          let lx = cb.left - wb.left + wrap.scrollLeft + 18; if (lx + gtip.offsetWidth > wb.width + wrap.scrollLeft) lx -= gtip.offsetWidth + 30;
          gtip.style.left = Math.max(0, lx) + "px"; gtip.style.top = (cb.top - wb.top + 26) + "px";
        });
        c.addEventListener("pointerleave", () => { gtip.hidden = true; });
        c.addEventListener("click", () => setHour(ORDER[j]));
        row.appendChild(c);
      });
      grid.appendChild(row);
    });
    q(".dplannote").textContent = "每條線每小時看最擠的一段：每班車以滿載的 80% 計，活動人潮以 30 分鐘集中計；格子是每小時多開幾班，最多開到該線最密的班距（板南 2 分、淡水信義 3 分、文湖 80 秒＝北捷實際開過；中和新蘆 2.5 分、松山新店 3 分、環狀 5 分＝估計）；少開最少保留原本班距的兩倍（颱風停班日每 12 分鐘一班）。";
  }
  // network map: same drawing as the dispatch page (halo + heat + flowing dots, station dots, a few names)
  let MAP = null;
  // 2D zoom: s = scale, (cx, cy) = the point of the whole-network drawing shown at the box centre.
  // Zooming re-draws the map at the new scale (lines, circles and names keep their size), so the centre really spreads out.
  const ZM = { s: 1, cx: null, cy: null };
  function buildMap(hT) {
    const el = q(".netmap");
    const W = Math.max(300, el.clientWidth || 560), Hh = Math.round(hT || Math.min(W * 0.92, Math.max(340, window.innerHeight - 220)));
    if (MAP && MAP.W === W && MAP.H === Hh) return;
    el.replaceChildren();
    const NSV = "http://www.w3.org/2000/svg";
    const mk = (tag, attrs, style) => { const x = document.createElementNS(NSV, tag); Object.entries(attrs).forEach(([a, v]) => x.setAttribute(a, v)); Object.assign(x.style, style || {}); return x; };
    const S = SEGS.map((r) => ({ ...r, fx: +r.fx, fy: +r.fy, tx: +r.tx, ty: +r.ty }));
    const k = Math.cos(25.05 * Math.PI / 180);
    const xs = S.flatMap((r) => [r.fx, r.tx]), ys = S.flatMap((r) => [r.fy, r.ty]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const sc = Math.min((W - 24) / ((x1 - x0) * k), (Hh - 24) / (y1 - y0));
    const ox = (W - (x1 - x0) * k * sc) / 2, oy = (Hh - (y1 - y0) * sc) / 2;      // centre the network in the box
    if (ZM.cx == null || ZM.s <= 1) { ZM.s = 1; ZM.cx = W / 2; ZM.cy = Hh / 2; }
    const hw = W / 2 / ZM.s, hh2 = Hh / 2 / ZM.s;                                   // keep the view on the network
    ZM.cx = Math.max(hw, Math.min(W - hw, ZM.cx)); ZM.cy = Math.max(hh2, Math.min(Hh - hh2, ZM.cy));
    const px = (x) => W / 2 + (ox + (x - x0) * k * sc - ZM.cx) * ZM.s, py = (y) => Hh / 2 + (oy + (y1 - y) * sc - ZM.cy) * ZM.s;
    const svg = mk("svg", { viewBox: `0 0 ${W} ${Hh}`, height: Hh }, { overflow: "hidden", touchAction: "none", cursor: ZM.s > 1 ? "grab" : "default" }); el.appendChild(svg);
    const zc = document.createElement("div"); zc.className = "zoomc";
    zc.innerHTML = `<button type="button" data-z="in" title="放大">＋</button><button type="button" data-z="out" title="縮小"${ZM.s > 1 ? "" : " disabled"}>－</button><button type="button" data-z="city" title="放大到市中心">市中心</button><button type="button" data-z="all" title="看全部路網"${ZM.s > 1 ? "" : " disabled"}>全部</button><span>${ZM.s > 1 ? "拖曳移動・" : ""}滾輪縮放</span>`;
    el.appendChild(zc);
    S.filter((r) => r.seg < S.length / 2).forEach((r) => svg.appendChild(mk("line", { x1: px(r.fx), y1: py(r.fy), x2: px(r.tx), y2: py(r.ty) },
      { stroke: "#3a5068", strokeOpacity: 0.35, strokeWidth: 8, strokeLinecap: "round" })));
    const tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true; el.appendChild(tip);
    const paths = S.map((r, i) => {
      const ax = px(r.fx), ay = py(r.fy), bx = px(r.tx), by = py(r.ty), len = Math.hypot(bx - ax, by - ay) || 1, off = 3;
      const ox = -(by - ay) / len * off, oy = (bx - ax) / len * off;
      const halo = mk("line", { x1: ax + ox, y1: ay + oy, x2: bx + ox, y2: by + oy, class: "halo" }, { strokeLinecap: "round" });
      const heat = mk("line", { x1: ax + ox, y1: ay + oy, x2: bx + ox, y2: by + oy, class: "heat" }, { strokeLinecap: "round" });
      svg.appendChild(halo); svg.appendChild(heat); heat._halo = halo;
      const ln = mk("line", { x1: ax + ox, y1: ay + oy, x2: bx + ox, y2: by + oy, class: "flow" }, { strokeLinecap: "round", stroke: "#fff", strokeWidth: 1.6 });
      ln._heat = heat;
      heat.addEventListener("pointermove", (ev) => {
        const j = ORDER.indexOf(state.hour), kk = j * NE + i, p = C.plan[r.line][j];
        const v = C.sg[kk] + C.evx[kk], u = (C.sg[kk] + C.evx[kk] * 4) / p.capHr;
        const t = [`${r.from} → ${r.to}（${r.line}）　${hh(state.hour)}`,
          `預測 ${fmt(v)} 人/時（合理範圍 ${fmt(C.sgLo[kk] + C.evLo[kk])}–${fmt(C.sgHi[kk] + C.evHi[kk])}）`,
          C.evx[kk] > 0 ? `含活動多出 ${fmt(C.evx[kk])}，集中在 30 分鐘內` : "",
          `現有班次載得下 ${fmt(p.capHr)} 人/時 → 用掉 ${Math.round(u * 100)}%`].filter(Boolean);
        tip.replaceChildren(...t.map((x) => { const d = document.createElement("div"); d.textContent = x; return d; }));
        tip.hidden = false;
        const b = el.getBoundingClientRect(); let lx = ev.clientX - b.left + 12; if (lx + tip.offsetWidth > b.width) lx -= tip.offsetWidth + 24;
        tip.style.left = Math.max(0, lx) + "px"; tip.style.top = (ev.clientY - b.top + 12) + "px";
      });
      heat.addEventListener("pointerleave", () => { tip.hidden = true; });
      svg.appendChild(ln); return ln;
    });
    const deg = new Map(); S.forEach((r) => { [r.from, r.to].forEach((n) => { if (!deg.has(n)) deg.set(n, new Set()); deg.get(n).add(r.line); }); });
    const pts = new Map(); S.forEach((r) => { pts.set(r.from, [px(r.fx), py(r.fy)]); pts.set(r.to, [px(r.tx), py(r.ty)]); });
    const dots = mk("g", {}, { pointerEvents: "none" });
    deg.forEach((ls, n) => { const [cx, cy] = pts.get(n);
      dots.appendChild(mk("circle", { cx, cy, r: ls.size > 1 ? 4.2 : 2.4 }, { fill: "#070b10", stroke: ls.size > 1 ? "#e8f2fb" : "#9fb4c8", strokeWidth: ls.size > 1 ? 1.8 : 1.2 })); });
    // station names: most important first; each tries a few spots around its dot and takes the first one that
    // overlaps no name already placed (and stays in the box); a name with no free spot is left out
    // (names go in their own layer drawn above the station bubbles; first try spots that also cover no other station,
    //  then — only for 台北車站/市政府/西門/南港展覽館 — any spot clear of other names; a thin tick joins name and dot)
    const placed = [], lg = mk("g", {}, { pointerEvents: "none" }), CAND = [["start", 8, -6], ["start", 8, 14], ["end", -8, -6], ["end", -8, 14], ["middle", 0, -10], ["middle", 0, 20]];
    const hit = (b, p) => b.l < p.r && b.r > p.l && b.t < p.b && b.b > p.t;
    ["台北車站", "市政府", "西門", "淡水", "南港展覽館", "動物園", "新店", "板橋", "蘆洲", "台北小巨蛋", "忠孝復興", "國父紀念館"].filter((n) => pts.has(n)).forEach((n, rank) => {
      const [cx, cy] = pts.get(n), w = n.length * 12 + 6;
      const others = [...pts].filter(([m]) => m !== n).map(([, [x, y]]) => ({ l: x - 4, r: x + 4, t: y - 4, b: y + 4 }));
      const tryAt = (strict) => {
        for (const [an, dx, dy] of CAND) {
          const x = cx + dx, y = cy + dy, l = an === "start" ? x - 3 : an === "end" ? x - w + 3 : x - w / 2, b = { l, r: l + w, t: y - 12, b: y + 4 };
          if (b.l < 2 || b.r > W - 2 || b.t < 2 || b.b > Hh - 2) continue;
          if (placed.some((p) => hit(b, p))) continue;
          if (strict && others.some((p) => hit(b, p))) continue;
          return { an, x, y, b };
        }
        return null;
      };
      const s = tryAt(true) || (rank < 3 || n === "南港展覽館" ? tryAt(false) : null);   // minor names: only where they cover no other station
      if (!s) return;
      placed.push(s.b);
      const nx = Math.max(s.b.l, Math.min(cx, s.b.r)), ny = Math.max(s.b.t, Math.min(cy, s.b.t + 16));
      lg.appendChild(mk("line", { x1: cx, y1: cy, x2: nx, y2: ny }, { stroke: "#dce9f5", strokeWidth: 1, strokeOpacity: 0.8 }));
      lg.appendChild(mk("rect", { x: s.b.l, y: s.b.t, width: w, height: 16, rx: 3 }, { fill: "rgba(7,11,16,.78)", stroke: "#2a3d52", strokeWidth: 0.8 }));
      const t = mk("text", { x: s.x, y: s.y, "text-anchor": s.an }, { fill: "#dce9f5", fontSize: "12px", fontWeight: 600 });
      t.textContent = n; lg.appendChild(t);
    });
    svg.appendChild(dots);
    // every station as a circle sized by its entries this hour (drawn by stationDots)
    const sd = mk("g", {}, {}); const stTip = tip;
    const sdots = ST.map((name, i) => { const xy = pts.get(name); if (!xy) return null;
      const c = mk("circle", { cx: xy[0], cy: xy[1], r: 3, class: "stdot" }, { fill: "rgba(255,214,102,.55)", stroke: "#ffd666", strokeWidth: 1 });
      c.addEventListener("pointermove", (ev) => {
        const j = ORDER.indexOf(state.hour), k = j * NS + i;
        const t = [`${name}　${hh(state.hour)}`, `預測進站 ${fmt(C.st[k] + C.evst[k])} 人（合理範圍 ${fmt(C.stLo[k] + C.evst[k])}–${fmt(C.stHi[k] + C.evst[k])}）`,
          C.evst[k] > 0 ? `含活動多出 ${fmt(C.evst[k])} 人` : "", `平常 ${fmt(C.plainSt[k])} 人`].filter(Boolean);
        stTip.replaceChildren(...t.map((x) => { const d = document.createElement("div"); d.textContent = x; return d; }));
        stTip.hidden = false;
        const b = el.getBoundingClientRect(); let lx = ev.clientX - b.left + 12; if (lx + stTip.offsetWidth > b.width) lx -= stTip.offsetWidth + 24;
        stTip.style.left = Math.max(0, lx) + "px"; stTip.style.top = (ev.clientY - b.top + 12) + "px";
      });
      c.addEventListener("pointerleave", () => { stTip.hidden = true; });
      c.addEventListener("click", () => selectStation(i));
      sd.appendChild(c); return c; });
    svg.appendChild(sd); svg.appendChild(lg);
    MAP = { W, H: Hh, paths, S, dots, sd, sdots, lg, pts };
  }
  let zRaf = 0;
  function zoomRedraw() { if (zRaf) return; zRaf = requestAnimationFrame(() => { zRaf = 0; const H0 = MAP.H; MAP = null; buildMap(H0); drawHour(); }); }
  function zoomAt(f, mx, my) {                       // mx,my = box pixel that stays put
    const W = MAP.W, Hh = MAP.H, s1 = Math.max(1, Math.min(6, ZM.s * f));
    const bx = ZM.cx + (mx - W / 2) / ZM.s, by = ZM.cy + (my - Hh / 2) / ZM.s;
    ZM.cx = bx - (mx - W / 2) / s1; ZM.cy = by - (my - Hh / 2) / s1; ZM.s = s1; zoomRedraw();
  }
  (function zoomInit() {
    const el = q(".netmap"); let drag = null;
    const local = (ev) => { const b = el.querySelector("svg").getBoundingClientRect(); return [(ev.clientX - b.left) * MAP.W / b.width, (ev.clientY - b.top) * MAP.H / b.height]; };
    el.addEventListener("wheel", (ev) => { if (!MAP) return; ev.preventDefault(); const [mx, my] = local(ev); zoomAt(Math.exp(-ev.deltaY * 0.0015), mx, my); }, { passive: false });
    el.addEventListener("dblclick", (ev) => { if (!MAP || ev.target.closest(".zoomc")) return; const [mx, my] = local(ev); zoomAt(1.8, mx, my); });
    el.addEventListener("pointerdown", (ev) => { if (!MAP || ZM.s <= 1 || ev.button !== 0 || ev.target.closest(".zoomc")) return; drag = { x: ev.clientX, y: ev.clientY, cx: ZM.cx, cy: ZM.cy, moved: false }; });
    window.addEventListener("pointermove", (ev) => { if (!drag) return; const b = el.querySelector("svg").getBoundingClientRect(), dx = (ev.clientX - drag.x) * MAP.W / b.width, dy = (ev.clientY - drag.y) * MAP.H / b.height;
      if (Math.hypot(dx, dy) > 4) drag.moved = true; if (!drag.moved) return;
      ZM.cx = drag.cx - dx / ZM.s; ZM.cy = drag.cy - dy / ZM.s; zoomRedraw(); });
    window.addEventListener("pointerup", () => { if (drag && drag.moved) { el.dataset.dragged = "1"; setTimeout(() => delete el.dataset.dragged, 0); } drag = null; });
    el.addEventListener("click", (ev) => { if (el.dataset.dragged) { ev.stopPropagation(); ev.preventDefault(); } }, true);   // a drag is not a click on a station
    el.addEventListener("click", (ev) => { const b = ev.target.closest(".zoomc button"); if (!b || !MAP) return;
      const z = b.dataset.z;
      if (z === "in") zoomAt(1.6, MAP.W / 2, MAP.H / 2); else if (z === "out") zoomAt(1 / 1.6, MAP.W / 2, MAP.H / 2);
      else if (z === "all") { ZM.s = 1; zoomRedraw(); }
      else if (z === "city") { const c = MAP.pts.get("台北車站"), d = MAP.pts.get("市政府"); if (!c) return;   // frame 台北車站–市政府
        const bx = ZM.cx + ((c[0] + (d ? d[0] : c[0])) / 2 - MAP.W / 2) / ZM.s, by = ZM.cy + ((c[1] + (d ? d[1] : c[1])) / 2 - MAP.H / 2) / ZM.s;
        ZM.s = 2.6; ZM.cx = bx; ZM.cy = by; zoomRedraw(); } });
  })();
  function drawHour() {
    const j = ORDER.indexOf(state.hour);
    document.querySelectorAll(".ef .clock").forEach((c) => { c.textContent = hh(state.hour); });
    q(".hr").value = j;
    document.querySelectorAll(".ef .gc").forEach((c) => c.classList.toggle("now", +c.dataset.h === state.hour));
    MAP.paths.forEach((ln, i) => {
      const r = MAP.S[i], p = C.plan[r.line][j], kk = j * NE + i;
      const load = C.sg[kk] + C.evx[kk], peak = C.evx[kk] * 3, u = (load + peak) / p.capHr;
      const hz = ln._heat, hl = hz._halo;
      hz.style.stroke = utilColor(u); hl.style.stroke = utilColor(u);
      if (u > 0.8) { hz.parentNode.appendChild(hl); hz.parentNode.appendChild(hz); hz.parentNode.appendChild(ln); }
      hz.style.strokeOpacity = load > 50 ? 0.9 : 0;
      hz.style.strokeWidth = (2 + (ZM.s > 1.3 ? 7 : 5) * Math.sqrt(Math.min(load, 45000) / 45000)).toFixed(1);
      hl.style.strokeOpacity = load > 50 ? (u > 1 ? 0.45 : u > 0.8 ? 0.3 : 0.14) : 0;
      hl.style.strokeWidth = (+hz.style.strokeWidth * (u > 1 ? 3.2 : 2.4)).toFixed(1);
      ln.style.strokeOpacity = load > 300 ? 0.75 : 0;
      ln.style.strokeDasharray = "1.5 10";
      ln.style.animationDuration = (u > 1 ? 0.7 : u > 0.6 ? 1.2 : 2.4) + "s";
    });
    MAP.dots.parentNode.appendChild(MAP.dots);
    stationDots(j);
    dayCursor(); nowBox();
    MAP.lg.parentNode.appendChild(MAP.lg);                       // names stay on top of the bubbles
    document.querySelectorAll(".ef .lgrid .gname[data-ln]").forEach((nm) => {
      const ln = nm.dataset.ln, p = C.plan[ln][j], sg = SEGS[p.vi], kk = j * NE + p.vi, st = nm.querySelector(".gst");
      st.className = "gst " + (p.a > 0 || p.full ? "add" : p.a < 0 ? "light" : "keep");
      st.textContent = p.full ? (p.a > 0 ? `+${p.a}・已滿` : "已滿") : p.a > 0 ? `加開 ${p.a} 班` : p.a < 0 ? `少開 ${-p.a} 班` : "照平常";
      const sm = nm.querySelector("small");
      sm.textContent = p.full ? `約 ${fmt(p.wait)} 人要排隊（${sg ? sg.from + "→" + sg.to : ""}）` : p.a > 0 ? `最擠 ${sg ? sg.from + "→" + sg.to : ""} ${fmt(p.base + p.x)}/時` + (p.x > 0 ? "（含活動）" : "") : "";
      nm.title = sm.title;
      sm.title = `${ln} ${hh(state.hour)}：最擠一段 ${sg ? sg.from + "→" + sg.to : ""} ${fmt(p.base + p.x)} 人/時（合理範圍 ${fmt(C.sgLo[kk] + C.evLo[kk])}–${fmt(C.sgHi[kk] + C.evHi[kk])}）；現有每小時 ${p.sched.toFixed(1)} 班`;
    });
    // side lists next to the map: the 5 tightest segments and the 5 busiest stations this hour
    q(".hoth").textContent = hh(state.hour);
    const hs = SEGS.map((s2, i) => { const p = C.plan[s2.line][j], kk = j * NE + i; return { s: s2, v: C.sg[kk] + C.evx[kk], u: (C.sg[kk] + C.evx[kk] * 4) / p.capHr, ev: C.evx[kk] }; })
      .sort((a, b) => b.u - a.u).filter((r, i, a) => a.findIndex((x) => x.s.line === r.s.line && [x.s.from, x.s.to].sort().join() === [r.s.from, r.s.to].sort().join()) === i).slice(0, 5);
    q(".hotsg").innerHTML = hs.map((r) => `<li title="${r.s.from}→${r.s.to}：${fmt(r.v)} 人/時，用掉現有班次容量 ${Math.round(r.u * 100)}%"><span class="nm">${badgeHTML(r.s.line)}${r.s.from}→${r.s.to}${r.ev > 0 ? '<span class="ev">活動</span>' : ""}</span><span class="v" style="color:${utilColor(r.u)}">${Math.round(r.u * 100)}%</span><span class="bar"><i style="width:${Math.min(100, r.u * 100).toFixed(0)}%;background:${utilColor(r.u)}"></i></span></li>`).join("");
    const hst = ST.map((n, i) => ({ n, i, v: C.st[j * NS + i] + C.evst[j * NS + i], ev: C.evst[j * NS + i] })).sort((a, b) => b.v - a.v).slice(0, 5), hmx = hst[0] ? hst[0].v : 1;
    q(".hotst").innerHTML = hst.map((r) => `<li data-i="${r.i}" class="${r.i === state.sel ? "sel" : ""}"><span class="nm">${r.n}${r.ev > 0 ? '<span class="ev">活動 +' + fmt(r.ev) + "</span>" : ""}</span><span class="v">${fmt(r.v)}</span><span class="bar"><i style="width:${(100 * r.v / hmx).toFixed(0)}%;background:${r.ev > 0 ? "#ff6b8a" : "#ffd666"}"></i></span></li>`).join("");
    // tables for this hour
    document.querySelector(".stHourLbl").textContent = hh(state.hour); document.querySelector(".sgHourLbl").textContent = hh(state.hour);
    const rows = ST.map((s2, i) => ({ s: s2, v: C.st[j * NS + i] + C.evst[j * NS + i], lo: C.stLo[j * NS + i] + C.evst[j * NS + i], hi: C.stHi[j * NS + i] + C.evst[j * NS + i], ev: C.evst[j * NS + i] })).sort((a, b) => b.v - a.v);
    $("stTable").innerHTML = `<thead><tr><th class="l">車站</th><th>預測進站</th><th>合理範圍</th></tr></thead><tbody>` +
      rows.map((r) => `<tr><td class="l">${r.s}${r.ev > 0 ? ' <span class="badge b-ev">活動</span>' : ""}</td><td>${fmt(r.v)}</td><td>${fmt(r.lo)}–${fmt(r.hi)}</td></tr>`).join("") + "</tbody>";
    const sr = SEGS.map((s2, i) => { const p = C.plan[s2.line][j], kk = j * NE + i;
      return { s: s2, v: C.sg[kk] + C.evx[kk], lo: C.sgLo[kk] + C.evLo[kk], hi: C.sgHi[kk] + C.evHi[kk], u: (C.sg[kk] + C.evx[kk] * 4) / p.capHr, ev: C.evx[kk] }; })
      .sort((a, b) => b.u - a.u).slice(0, 30);
    $("sgTable").innerHTML = `<thead><tr><th class="l">路段</th><th>預測/時</th><th>合理範圍</th><th>用掉容量</th></tr></thead><tbody>` +
      sr.map((r) => `<tr><td class="l">${badgeHTML(r.s.line)} ${r.s.from}→${r.s.to}${r.ev > 0 ? ' <span class="badge b-ev">活動</span>' : ""}</td><td>${fmt(r.v)}</td><td>${fmt(r.lo)}–${fmt(r.hi)}</td><td style="color:${utilColor(r.u)}">${Math.round(r.u * 100)}%</td></tr>`).join("") + "</tbody>";
    if (M3.open) { m3target(); m3kick(); }
  }
  q(".hotst").addEventListener("click", (ev) => { const li = ev.target.closest("li[data-i]"); if (li) { selectStation(+li.dataset.i); drawHour(); } });
  function stationDots(j) {
    const mx = Math.max(...ST.map((n, i) => C.st[j * NS + i] + C.evst[j * NS + i]), 1);
    MAP.sdots.forEach((c, i) => { if (!c) return; const v = C.st[j * NS + i] + C.evst[j * NS + i];
      c.setAttribute("r", (1.5 + (ZM.s > 1.3 ? 9 : 6.5) * Math.sqrt(v / mx)).toFixed(1));   // slimmer at full view, where downtown is dense
      c.classList.toggle("sel", i === state.sel);
      c.style.fill = C.evst[j * NS + i] > 0 ? "rgba(255,107,138,.7)" : "rgba(255,214,102,.5)"; c.style.stroke = C.evst[j * NS + i] > 0 ? "#ff6b8a" : "#ffd666"; });
    MAP.sd.parentNode.appendChild(MAP.sd);
  }
  // one station: the chart above the grid shows this station instead of the whole network (17bf)
  function selectStation(i) {
    state.sel = i == null || i < 0 ? null : i;
    $("fFind").value = state.sel == null ? "" : ST[state.sel];
    if (MAP) MAP.sdots.forEach((c, k) => c && c.classList.toggle("sel", k === state.sel));
    drawDayChart(); nowBox();
  }
  function drawEval() {
    const ER = (M.future_eval || {}).runs || {}, Y = ER.bt365, Q = ER.bt92;
    if (!Y && !Q) { $("evalBox").innerHTML = '<p class="muted">（測試結果尚未產生）</p>'; return; }
    const f = (v) => (v == null ? "—" : (+v).toFixed(1) + "%");
    const row = (name, x) => x ? `<tr><td class="l">${name}</td><td>${x.days}</td><td><b>${f(x.page)}</b></td><td>${f(x.model)}</td><td>${f(x.formula)}</td><td>${f(x.formula_plain)}</td></tr>` : "";
    const head = `<thead><tr><th class="l"></th><th>天數</th><th>這一頁</th><th>模型</th><th>歷史推估</th><th>只用平常（不學假日）</th></tr></thead>`;
    let chart = "";
    if (Y && Y.by_month) {                    // error by month after the data end: model vs formula
      const ms = Object.keys(Y.by_month).map(Number).sort((a, b) => a - b), W = 640, Hh = 210, pl = 44, pr = 10, pt = 12, pb = 28;
      const mx = Math.max(...ms.map((m) => Math.max(Y.by_month[m].model, Y.by_month[m].formula, Y.by_month[m].formula_plain))) * 1.15;
      const x = (k) => pl + (W - pl - pr) * (k + 0.5) / ms.length, y = (v) => pt + (Hh - pt - pb) * (1 - v / mx);
      const line = (key, col, dash) => `<path d="${ms.map((m, k) => (k ? "L" : "M") + x(k) + " " + y(Y.by_month[m][key])).join(" ")}" fill="none" stroke="${col}" stroke-width="2.4" ${dash ? 'stroke-dasharray="6 4"' : ""}/>` + ms.map((m, k) => `<circle cx="${x(k)}" cy="${y(Y.by_month[m][key])}" r="3.2" fill="${col}"><title>第 ${m} 個月：${f(Y.by_month[m][key])}</title></circle>`).join("");
      chart = `<svg viewBox="0 0 ${W} ${Hh}" style="width:100%;max-width:760px;display:block">` +
        [0, 5, 10, 15, 20].filter((t) => t < mx).map((t) => `<line x1="${pl}" x2="${W - pr}" y1="${y(t)}" y2="${y(t)}" stroke="#1d2c3d"/><text x="${pl - 6}" y="${y(t) + 4}" fill="#8ea3b8" font-size="11" text-anchor="end">${t}%</text>`).join("") +
        ms.map((m, k) => `<text x="${x(k)}" y="${Hh - 9}" fill="#8ea3b8" font-size="11" text-anchor="middle">${m}（${((10 + m) % 12) || 12} 月）</text>`).join("") +
        line("formula_plain", "#8ea3b8", true) + line("formula", "#f8b61c") + line("model", "#39d0ff") + `</svg>
        <p class="muted" style="margin:4px 0 0">橫軸：資料結束後第幾個月（假裝資料只到 2025/10/31，預測 2025/11–2026/10，不含颱風停班日；第 4 個月是 2026 年 2 月春節）。<span style="color:#39d0ff">━ 模型</span>　<span style="color:#f8b61c">━ 歷史推估（學往年假日）</span>　<span style="color:#8ea3b8">┅ 只用平常</span></p>`;
    }
    const hol = Y ? Object.entries(Y.by_holiday || {}).sort((a, b) => b[1].days - a[1].days) : [];
    $("evalBox").innerHTML = `
      <p>做法：假裝資料提早結束，用這一頁同樣的方法往後預測，再跟已經發生的實際人數比。數字是各站每小時的誤差（WAPE = 誤差加總 ÷ 實際加總），越低越準。「這一頁」= 頁面實際的做法：模型範圍內、沒有颱風用 <span class="badge b-model">模型</span>，颱風停班用 <span class="badge b-formula">歷史推估</span>；活動日都加上 <span class="badge b-ev">活動分析</span>。</p>
      <h3>離資料結束越遠，越不準</h3>${chart}
      ${Y ? `<div class="scroll" style="margin-top:10px"><table>${head}<tbody>
        ${row("第 1 週", Y.by_horizon.week1)}${row("第 1 個月", Y.by_horizon.month1)}${row("第 2–3 個月", Y.by_horizon.month2_3)}${row("第 4–6 個月", Y.by_horizon.month4_6)}${row("第 7–12 個月", Y.by_horizon.month7_12)}${row("全年", Y.by_horizon.all)}
      </tbody></table></div>` : ""}
      <h3 style="margin-top:16px">不同日子（全年測試）</h3>
      ${Y ? `<div class="scroll"><table>${head}<tbody>
        ${row("一般日（沒有大型活動）", Y.by_type.ordinary)}${row("活動日（含活動分析）", Y.by_type.event)}${row("國定假日、補假、春節", Y.by_type.holiday)}${row("颱風停班", Y.by_type.typhoon)}
      </tbody></table></div>` : ""}
      ${hol.length ? `<h3 style="margin-top:16px">各類假日（全年測試）</h3><div class="scroll"><table>${head}<tbody>${hol.map(([k, x]) => row(k, x)).join("")}</tbody></table></div>` : ""}
      <p class="muted">「只用平常」= 歷史推估不學往年假日（假日只用週日的人數）；兩者的差就是學往年假日的效果。颱風停班日：模型不知道颱風（全年測試 ${f(Y && Y.by_type.typhoon ? Y.by_type.typhoon.model : null)}），這一頁改用歷史推估。${Q ? `另一個較短的測試（假裝資料只到 2026/7/31、預測 8–10 月）：第 1 週 ${f(Q.by_horizon.week1.page)}、第 1 個月 ${f(Q.by_horizon.month1.page)}、第 2–3 個月 ${f(Q.by_horizon.month2_3.page)}。` : ""}對照：期末報告的模型在「前一晚」預測隔天，2026/8–10 的各站每小時誤差 ${f(((M.bt92 || {}).one_day_model_same_rows || {}).model_1day)}。活動分析的平均用了 2023–2026 全部場次，活動日的數字略偏樂觀。</p>`;
    const sh = Y ? `假裝資料提早結束再對答案：第 1 個月誤差 ${f(Y.by_horizon.month1.page)}、第 4–6 個月 ${f(Y.by_horizon.month4_6.page)}、第 7–12 個月 ${f(Y.by_horizon.month7_12.page)}、颱風停班日 ${f(Y.by_type.typhoon ? Y.by_type.typhoon.page : null)}` : "";
    document.querySelector(".evalshort").textContent = sh;
  }
  function drawMethod() {
    const nO = M.occurrences || {}, rng = AFIRST ? `${AFIRST.replaceAll("-", "/")}–${ALAST.replaceAll("-", "/")}` : "";
    $("methodBox").innerHTML = `<ol class="steps">
      <li style="--c:#0070bd"><b>模型（${rng}）</b><span>跟期末報告同一套 XGBoost 設定，用到 2026/10/31 的資料重新訓練，但拿掉「前一天的人數」和天氣預報（未來還不知道）；一天一天往後預測，用自己的預測當「前 1–4 週同星期幾」的歷史。國定假日、春節照行事曆（2026 年用政府辦公日曆；2027 年依《紀念日及節日實施條例》推定，週六放假前一天補、週日放假後一天補），也學了「往年同一個節日」的表現。<b>週末修正</b>：兩段獨立的「假裝未來」測試都發現模型從第 2 季起低估一般週末約一成（往後推的時候抓不到週末的成長），所以一般週末（沒有節日的週六、週日）乘上修正值的一半（第 1 季 ×1.02，之後約 ×1.06）；全年測試 8.9% → 8.6%。「一半」是看了測試結果才決定的（全額修正只有一段測試變準）。</span></li>
      <li style="--c:#f8b61c"><b>歷史推估（模型範圍外、改了上班日／放假、颱風停班停課）</b><span>最近 4 個同星期幾、沒有特殊狀況的日子（2026/10 以前）的中位數，再依「往年同一時期 ÷ 往年 10 月」調整季節（寒暑假、年底等，用往年前後兩週、每小時全網的比例）；放假照週日、週末上班照平日；再乘上往年同類日子的比例：春節（除夕、初一到初五、小年夜）各自學；跨年用「加上往年跨年多出的人」（全年測試誤差 15.6% → 10.1%）；其他假日依「連假第一天／中間／最後一天」「平日單日放假」學（同一個節日每年落在不同星期幾，依位置學比依名稱準，見準不準）；颱風停班停課：週日的人數乘上過去 ${nO.typhoon || "—"} 個颱風停班日的比例。<b>颱風警報（照常上班上課）</b>：這一天原本的預測（模型範圍內用模型，範圍外用歷史推估、含假日比例）再乘上過去 ${nO.warn || "—"} 個有警報照常上班的日子的比例。每站每小時、每路段每小時各自算。</span></li>
      <li style="--c:#e3002c"><b>活動分析</b><span>過去同類活動在附近路段、車站每小時多出的人（2023–2026 全部場次的平均，分平日假日），依開始時間平移、依入場人數放大縮小，跟調度監控室的試算相同。</span></li>
      <li style="--c:#008659"><b>加開／少開</b><span>每條線每小時看最擠的一段，每班車以滿載的 80% 計，活動人潮以 30 分鐘集中計（換算成每小時的速率）；加開是「每小時多開幾班」，最多開到該線實際能開的最密班距：板南線 2 分鐘、淡水信義線 3 分鐘（跨年當晚的最密班距）、文湖線約 80 秒，這三條是北捷實際開過的；中和新蘆線 2.5 分鐘、松山新店線 3 分鐘、環狀線 5 分鐘查不到公開數字，用資料裡的平日最密班距（估計）。超過上限的人只能排隊等下一班，頁面會寫「已滿」與約多少人要排隊（活動以 30 分鐘的人潮計）；少開要最擠一段不到平常的 6 成（颱風停班不看這條），最少保留每 12 分鐘一班（颱風停班）或原本班距的兩倍。<b>班距多數是估計值</b>，所以「加開」是比平常日還擠，不代表北捷現有容量真的不夠。</span></li>
      </ol>
      <p class="muted"><b>合理範圍</b>：全年回測裡「實際 ÷ 預測」的第 10–90 百分位（分上班日／假日／國定假日、時段），也就是 10 天裡約 8 天會落在範圍內；颱風是過去颱風日比例的第 10–90 百分位；活動多出的人是過去場次的第 25–75 百分位。路段沿用同樣的比例。</p>
      <p class="muted"><b>颱風隔天</b>：沒有另外調整，照一般日子預測。過去 6 個颱風停班停課（2023–2026）之後：第一個上班日（4 天）全網人數是平常的 0.96–1.05 倍（中位數 0.99），差距比預測本身的誤差（約 7%）還小；隔天剛好是週末或假日的（6 天）是 1.00–1.09 倍（中位數約 1.06），略多一些，但只有 6 天、跟假日本身的誤差（約 14%）差不多，資料太少，不足以另外學一個比例。</p>
      <p class="muted"><b>限制</b>：沒有天氣（大雨會讓人變少）；颱風之間差很多，只能用過去的比例；2027 年行事曆是推定的，政府公告後要更新；超過一年（2027/11 以後）的日子，歷史推估的季節調整會延續過去兩三年的成長（例：2023→2026 年 10 月的平日人數約每年 +3%），這部分沒有辦法測試；沒有北流、林口等場地；同一天兩場以上的活動只算一場；新站（廣慈/奉天宮）的歷史很短；離 2026/10/31 越遠越不準，見「準不準」。</p>`;
  }
  function drawDayChart() {
    if (q(".opsboard").hidden) return;           // measured against the grid: drawn when its tab is shown
    const el = q(".dchart2"), lg = q(".lgrid"), gb = lg.getBoundingClientRect();
    const cells = lg.querySelectorAll(".grow:not(.ghdr) .gc"), c0 = cells[0].getBoundingClientRect(), cN = cells[H - 1].getBoundingClientRect();
    const W = Math.max(300, Math.round(gb.width)), Hh = Math.round(Math.max(150, Math.min(250, window.innerHeight * 0.26))), padT = 8, padB = 4, cw = c0.width;
    const cx0 = c0.left - gb.left + cw / 2, cxN = cN.left - gb.left + cw / 2, padL = cx0 - cw / 2, padR = W - (cxN + cw / 2);
    const si = state.sel;
    const sumH = si == null ? (arr, n, j) => { let s = 0; for (let i = j * n; i < (j + 1) * n; i++) s += arr[i]; return s; } : (arr, n, j) => arr[j * n + si];
    const pred = ORDER.map((h, j) => sumH(C.st, NS, j)), ev = ORDER.map((h, j) => sumH(C.evst, NS, j));
    const lo = ORDER.map((h, j) => sumH(C.stLo, NS, j) + ev[j]), hi = ORDER.map((h, j) => sumH(C.stHi, NS, j) + ev[j]);
    const usual = ORDER.map((h, j) => sumH(C.plainSt, NS, j));
    const mx = Math.max(...hi, ...usual, ...pred.map((v, j) => v + ev[j]), 1) * 1.08;
    const pw = (cxN - cx0) / (H - 1), x = (j) => cx0 + pw * j, y = (v) => padT + (Hh - padT - padB) * (1 - v / mx);
    const path = (arr) => arr.map((v, j) => (j ? "L" : "M") + x(j).toFixed(1) + " " + y(v).toFixed(1)).join(" ");
    const area = `M${x(0)} ${y(hi[0])} ` + hi.map((v, j) => `L${x(j)} ${y(v)}`).join(" ") + " " + lo.slice().reverse().map((v, k) => `L${x(H - 1 - k)} ${y(v)}`).join(" ") + " Z";
    const evArea = ev.some((v) => v > 0) ? `M${x(0)} ${y(pred[0])} ` + pred.map((v, j) => `L${x(j)} ${y(v)}`).join(" ") + " " + pred.map((v, j) => v + ev[j]).reverse().map((v, k) => `L${x(H - 1 - k)} ${y(v)}`).join(" ") + " Z" : "";
    const rd = si == null ? 1e4 : mx > 2e4 ? 1e3 : 100, tl = (t) => (si == null ? fmt(t / 1e4) + " 萬" : fmt(t));
    const ticks = [...new Set([0, mx / 2 / 1.08, mx / 1.08].map((v) => Math.round(v / rd) * rd))];
    let g = `<svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}">`;
    ticks.forEach((t) => { g += `<line x1="${padL}" x2="${W - padR}" y1="${y(t)}" y2="${y(t)}" stroke="#1d2c3d"/><text x="${padL + 4}" y="${y(t) - 4}" fill="#6f8296" font-size="11">${tl(t)}</text>`; });
    // usual = grey bars (like "popular times"), forecast = the line, range = the band
    usual.forEach((v, j) => { g += `<rect x="${(x(j) - pw * 0.36).toFixed(1)}" y="${y(v).toFixed(1)}" width="${(pw * 0.72).toFixed(1)}" height="${Math.max(0, y(0) - y(v)).toFixed(1)}" rx="2" fill="rgba(142,163,184,.22)"/>`; });
    g += `<path d="${area}" fill="rgba(57,208,255,.14)"/>`;
    if (evArea) g += `<path d="${evArea}" fill="rgba(255,107,138,.45)"/>`;
    g += `<path d="${path(pred.map((v, j) => v + ev[j]))}" fill="none" stroke="#39d0ff" stroke-width="2.6"/>`;
    g += `<rect class="dcur" y="${padT}" height="${Hh - padT - padB}" width="${pw - 3}" rx="4" fill="rgba(57,208,255,.08)" stroke="rgba(57,208,255,.55)"/>`;
    ORDER.forEach((h, j) => { g += `<rect class="dhit" data-j="${j}" x="${x(j) - pw / 2}" y="${padT}" width="${pw}" height="${Hh - padT - padB}" fill="transparent"><title>${hh(h)}：預測 ${fmt(pred[j] + ev[j])}（範圍 ${fmt(lo[j])}–${fmt(hi[j])}）；平常 ${fmt(usual[j])}${ev[j] > 0 ? "；活動多出 " + fmt(ev[j]) : ""}</title></rect>`; });
    el.innerHTML = g + "</svg>";
    el.querySelectorAll(".dhit").forEach((r) => r.addEventListener("click", () => setHour(ORDER[+r.dataset.j])));
    DAY = { pred, ev, lo, hi, usual };
    q(".nowbox").innerHTML = '<div class="nh"></div><div class="nv"></div><div class="nr"></div><div class="nvs"></div>';
    q(".dtitle").textContent = si == null ? "全網每小時進站 ＋ 各線班次" : `${ST[si]} 每小時進站`;
    q(".selx").hidden = si == null;
    el.setAttribute("aria-label", (si == null ? "全網" : ST[si]) + "每小時進站的預測、合理範圍與平常");
    q(".clg").innerHTML = `<span><i></i>預測</span><span><i style="border-top:8px solid rgba(57,208,255,.3)"></i>合理範圍</span><span><i style="border-top:8px solid rgba(142,163,184,.4)"></i>平常</span>${ev.some((v) => v > 0) ? '<span><i style="border-top:8px solid rgba(255,107,138,.6)"></i>活動多出</span>' : ""}`;
    dayCursor();
  }
  let DAY = null;
  function nowBox() {
    if (!DAY) return;
    const j = ORDER.indexOf(state.hour), v = DAY.pred[j] + DAY.ev[j], u = DAY.usual[j], w = (x) => (state.sel == null && x >= 1e4 ? (x / 1e4).toFixed(1) + " 萬" : fmt(x));
    const box = q(".nowbox");
    box.querySelector(".nh").textContent = `${hh(state.hour)}　${state.sel == null ? "全網" : ST[state.sel]}進站`;
    box.querySelector(".nv").innerHTML = `${w(v).replace(" 萬", "")}<small>${state.sel == null && v >= 1e4 ? "萬人" : "人"}</small>`;
    box.querySelector(".nr").textContent = `合理範圍 ${w(DAY.lo[j])}–${w(DAY.hi[j])}`;
    const ev = DAY.ev[j] > 0 ? "（含活動 " + w(DAY.ev[j]) + "）" : "";
    box.querySelector(".nvs").textContent = !(u > 0) ? "" : v / u >= 2 ? `是平常的 ${(v / u).toFixed(v / u >= 10 ? 0 : 1)} 倍${ev}` : `比平常${v >= u ? "多" : "少"} ${Math.abs((v / u - 1) * 100).toFixed(0)}%${ev}`;
  }
  function dayCursor() {
    const r = q(".dchart2 .dcur"), j = ORDER.indexOf(state.hour); if (!r) return;
    const hit = q(`.dchart2 .dhit[data-j="${j}"]`); if (hit) r.setAttribute("x", +hit.getAttribute("x") + 1.5);
  }
  // ---------- full-screen 3D view (17bf/17bg): the 2D network map raised into 3D. Each segment (one per direction)
  // is a wall whose height = people on it this hour and whose colour = share of the current trains' capacity used,
  // the same colours as the 2D map. Drawn on a canvas, no library.
  const M3 = { open: false, yaw: -0.35, pitch: 0.95, zoom: 1, cur: null, tgt: null, raf: 0, hover: -1 };
  (function m3init() {
    const pos = new Map(); SEGS.forEach((r) => { pos.set(r.from, [+r.fx, +r.fy]); pos.set(r.to, [+r.tx, +r.ty]); });
    const k = Math.cos(25.05 * Math.PI / 180), xs = [...pos.values()].map((p) => p[0]), ys = [...pos.values()].map((p) => p[1]);
    const xc = (Math.min(...xs) + Math.max(...xs)) / 2, yc = (Math.min(...ys) + Math.max(...ys)) / 2;
    const span = Math.max((Math.max(...xs) - Math.min(...xs)) * k, Math.max(...ys) - Math.min(...ys));
    const P = (xy) => [(xy[0] - xc) * k / span, (xy[1] - yc) / span];        // about -0.5..0.5, north = +y
    M3.node = new Map([...pos.entries()].map(([n, xy]) => [n, P(xy)]));
    // both directions of a segment sit side by side (right-hand side of travel), like the 2D map
    M3.seg = SEGS.map((r) => { const a = P([+r.fx, +r.fy]), b = P([+r.tx, +r.ty]), L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const nx = (b[1] - a[1]) / L, ny = -(b[0] - a[0]) / L, o = 0.003, w = 0.0021;
      const A = [a[0] + nx * o, a[1] + ny * o], B = [b[0] + nx * o, b[1] + ny * o];
      return { a, b, c: COLOR[r.line] || "#888", line: r.line,
        q: [[A[0] - nx * w, A[1] - ny * w], [B[0] - nx * w, B[1] - ny * w], [B[0] + nx * w, B[1] + ny * w], [A[0] + nx * w, A[1] + ny * w]],
        m: [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2] }; });
    M3.cur = new Float64Array(NE); M3.tgt = new Float64Array(NE); M3.u = new Float64Array(NE);
  })();
  const m3el = q(".m3d"), m3cv = m3el.querySelector("canvas"), m3cx = m3cv.getContext("2d");
  function m3dayMax() { let m = 1; for (let i = 0; i < H * NE; i++) m = Math.max(m, C.sg[i] + C.evx[i]); return m; }
  function m3target() {
    const j = ORDER.indexOf(state.hour);
    for (let i = 0; i < NE; i++) { const kk = j * NE + i, p = C.plan[SEGS[i].line][j];
      M3.tgt[i] = C.sg[kk] + C.evx[kk]; M3.u[i] = (C.sg[kk] + C.evx[kk] * 4) / p.capHr; }      // same load rule as the 2D map
    M3.max = m3dayMax();
    m3el.querySelector(".m3clock").textContent = hh(state.hour);
    m3el.querySelector(".m3hr").value = j;
    let n = 0; for (let i = 0; i < NE; i++) if (M3.u[i] > 1) n++;
    m3el.querySelector(".m3tot").textContent = n ? `${n} 段載不下` : "沒有載不下的路段";
    m3el.querySelector(".m3day").textContent = q(".vq").textContent.replace("你查的是：", "");
    m3el.querySelector(".m3play").textContent = q(".play").textContent;
  }
  function m3proj(x, y, h, W, Hh) {
    const c = Math.cos(M3.yaw), s = Math.sin(M3.yaw), xr = x * c - y * s, yr = x * s + y * c;
    const S = Math.min(W * (M3.mode === "inline" ? 1.25 : 0.9), Hh * 1.25) * M3.zoom, p = 1 / (1 + yr * 0.35 * Math.sin(M3.pitch));   // mild perspective
    return [W / 2 + xr * S * p, Hh * 0.5 - yr * S * Math.cos(M3.pitch) * p - h * S * Math.sin(M3.pitch) * p, yr];
  }
  const rgbMul = (rgb, f) => { const v = rgb.match(/\d+/g).map(Number); return `rgb(${v.map((x) => Math.min(255, Math.round(x * f))).join(",")})`; };
  function m3draw() {
    const dpr = window.devicePixelRatio || 1, W = m3cv.clientWidth, Hh = m3cv.clientHeight;
    if (m3cv.width !== Math.round(W * dpr)) { m3cv.width = Math.round(W * dpr); m3cv.height = Math.round(Hh * dpr); }
    const g = m3cx; g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, Hh);
    g.strokeStyle = "rgba(57,208,255,.07)"; g.lineWidth = 1;                        // ground grid
    for (let t = -0.6; t <= 0.61; t += 0.1) { let a = m3proj(t, -0.6, 0, W, Hh), b = m3proj(t, 0.6, 0, W, Hh); g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke();
      a = m3proj(-0.6, t, 0, W, Hh); b = m3proj(0.6, t, 0, W, Hh); g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke(); }
    g.lineCap = "round";                                                             // the lines on the ground, in their own colour
    M3.seg.forEach((r, i) => { if (i >= NE / 2) return; const a = m3proj(r.a[0], r.a[1], 0, W, Hh), b = m3proj(r.b[0], r.b[1], 0, W, Hh);
      g.strokeStyle = r.c; g.globalAlpha = 0.5; g.lineWidth = 2; g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke(); });
    g.globalAlpha = 1;
    M3.node.forEach((p) => { const s = m3proj(p[0], p[1], 0, W, Hh); g.fillStyle = "rgba(220,235,248,.55)"; g.beginPath(); g.arc(s[0], s[1], 1.6, 0, 7); g.fill(); });
    let moving = false;
    for (let i = 0; i < NE; i++) { const d = M3.tgt[i] - M3.cur[i]; if (Math.abs(d) > M3.max * 0.002) { M3.cur[i] += d * 0.18; moving = true; } else M3.cur[i] = M3.tgt[i]; }
    const HMAX = 0.22, order = M3.seg.map((r, i) => [m3proj(r.m[0], r.m[1], 0, W, Hh)[2], i]).sort((a, b) => b[0] - a[0]);
    M3.tops = [];
    order.forEach(([cyr, i]) => {
      const r = M3.seg[i], h = (M3.cur[i] / M3.max) * HMAX; if (h < 0.002) return;
      const col = utilColor(M3.u[i]), hi = i === M3.hover;
      const base = r.q.map((c) => m3proj(c[0], c[1], 0, W, Hh)), top = r.q.map((c) => m3proj(c[0], c[1], h, W, Hh));
      g.globalAlpha = 0.8;
      for (let e = 0; e < 4; e++) { const n = (e + 1) % 4; if ((base[e][2] + base[n][2]) / 2 > cyr + 1e-9) continue;   // faces toward the viewer
        g.fillStyle = rgbMul(col, e % 2 ? 0.62 : 0.82); g.beginPath(); g.moveTo(base[e][0], base[e][1]); g.lineTo(base[n][0], base[n][1]); g.lineTo(top[n][0], top[n][1]); g.lineTo(top[e][0], top[e][1]); g.closePath(); g.fill(); }
      g.globalAlpha = 1; g.fillStyle = hi ? "#ffffff" : rgbMul(col, 1.25); g.beginPath(); top.forEach((t, e) => (e ? g.lineTo(t[0], t[1]) : g.moveTo(t[0], t[1]))); g.closePath(); g.fill();
      const tc = m3proj(r.m[0], r.m[1], h, W, Hh); M3.tops.push([tc[0], tc[1], i]);
    });
    // the busiest segments by share of capacity, as in the 2D map's table
    const lab = [...M3.tops].sort((a, b) => M3.u[b[2]] - M3.u[a[2]]).slice(0, M3.mode === "full" ? 7 : 5), boxes = [];
    g.font = "600 12.5px -apple-system, 'Noto Sans TC', sans-serif"; g.textAlign = "center";
    lab.forEach(([sx, sy, i]) => { const s = SEGS[i], t = `${s.from}→${s.to} ${Math.round(M3.u[i] * 100)}%`;
      const tw = g.measureText(t).width, bx = [sx - tw / 2 - 3, sy - 22, sx + tw / 2 + 3, sy - 4];
      if (boxes.some((b) => bx[0] < b[2] && bx[2] > b[0] && bx[1] < b[3] && bx[3] > b[1])) return; boxes.push(bx);
      g.lineWidth = 4; g.strokeStyle = "rgba(5,10,16,.9)"; g.strokeText(t, sx, sy - 8); g.fillStyle = "#f2f8fd"; g.fillText(t, sx, sy - 8); });
    if (M3.open && (moving || M3.drag)) M3.raf = requestAnimationFrame(m3draw); else M3.raf = 0;
  }
  const m3kick = () => { if (!M3.raf) M3.raf = requestAnimationFrame(m3draw); };
  // one canvas, shown either inside the map card (2D/3D switch) or full screen (17bj)
  const m3in = q(".m3in"), m3tip = m3el.querySelector(".m3tip");
  function m3place() {                      // the inline canvas covers the 2D map's box
    const nm = q(".netmap").getBoundingClientRect(), mc = q(".mapcard").getBoundingClientRect();   // place over the map only, measured against the card
    m3in.style.top = (nm.top - mc.top) + "px"; m3in.style.height = nm.height + "px"; m3in.style.left = (nm.left - mc.left) + "px"; m3in.style.right = "auto"; m3in.style.width = nm.width + "px";
  }
  function m3mode(mode) {                   // "2d" | "inline" | "full"
    const was = M3.mode || "2d"; M3.mode = mode; M3.open = mode !== "2d";
    q(".mapcard").classList.toggle("is3d", mode === "inline" || (mode === "full" && M3.back === "inline"));
    q(".vtog").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String((b.dataset.v === "3d") === (mode === "inline" || (mode === "full" && M3.back === "inline")))));
    m3in.hidden = mode !== "inline"; m3el.hidden = mode !== "full";
    document.body.style.overflow = mode === "full" ? "hidden" : "";
    if (mode === "inline") { m3place(); m3in.append(m3cv, m3tip); }
    if (mode === "full") { m3el.prepend(m3cv); m3el.append(m3tip); }
    m3tip.hidden = true; M3.hover = -1;
    if (M3.open) { m3target(); if (was === "2d") M3.cur.fill(0); m3cv.width = 0; m3kick(); }
  }
  q(".vtog").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; m3mode(b.dataset.v === "3d" ? "inline" : "2d"); });
  q(".b3d").addEventListener("click", () => { M3.back = M3.mode === "inline" ? "inline" : "2d"; m3mode("full"); m3el.querySelector(".m3x").focus(); });
  const m3close = () => { m3mode(M3.back || "2d"); q(".b3d").focus(); };
  m3el.querySelector(".m3x").addEventListener("click", m3close);
  m3el.querySelector(".m3play").addEventListener("click", () => q(".play").click());
  m3el.querySelector(".m3hr").addEventListener("input", (e) => { stop(); setHour(ORDER[+e.target.value]); });
  document.addEventListener("keydown", (e) => { if (M3.mode !== "full") return;
    if (e.key === "Escape") m3close();
    else if (e.key === " " && e.target.tagName !== "BUTTON") { e.preventDefault(); q(".play").click(); }
    else if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); stop(); const j = Math.max(0, Math.min(H - 1, ORDER.indexOf(state.hour) + (e.key === "ArrowRight" ? 1 : -1))); setHour(ORDER[j]); } });
  let m3p = null;
  m3cv.addEventListener("pointerdown", (e) => { m3p = [e.clientX, e.clientY, M3.yaw, M3.pitch]; M3.drag = true; m3cv.classList.add("drag"); m3cv.setPointerCapture(e.pointerId); });
  m3cv.addEventListener("pointerup", () => { m3p = null; M3.drag = false; m3cv.classList.remove("drag"); });
  m3cv.addEventListener("pointermove", (e) => {
    if (m3p) { M3.yaw = m3p[2] + (e.clientX - m3p[0]) * 0.006; M3.pitch = Math.max(0.35, Math.min(1.3, m3p[3] - (e.clientY - m3p[1]) * 0.004)); m3kick(); return; }
    const tip = m3tip, rc = m3cv.getBoundingClientRect(), mx = e.clientX - rc.left, my = e.clientY - rc.top; let best = -1, bd = 14;
    (M3.tops || []).forEach(([sx, sy, i]) => { const d = Math.hypot(sx - mx, sy - my); if (d < bd) { bd = d; best = i; } });
    if (best !== M3.hover) { M3.hover = best; m3kick(); }
    if (best < 0) { tip.hidden = true; return; }
    const j = ORDER.indexOf(state.hour), kk = j * NE + best, s = SEGS[best], p = C.plan[s.line][j];
    tip.textContent = `${s.from} → ${s.to}（${s.line}）${hh(state.hour)}：${fmt(C.sg[kk] + C.evx[kk])} 人/時（範圍 ${fmt(C.sgLo[kk] + C.evLo[kk])}–${fmt(C.sgHi[kk] + C.evHi[kk])}）；現有班次載得下 ${fmt(p.capHr)}，用掉 ${Math.round(M3.u[best] * 100)}%`;
    tip.hidden = false; tip.style.left = Math.max(4, Math.min(mx + 14, rc.width - tip.offsetWidth - 4)) + "px"; tip.style.top = Math.min(my + 14, rc.height - tip.offsetHeight - 4) + "px";
  });
  m3cv.addEventListener("wheel", (e) => { e.preventDefault(); M3.zoom = Math.max(0.6, Math.min(3, M3.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); m3kick(); }, { passive: false });
  window.addEventListener("resize", () => { if (M3.mode === "inline") m3place(); if (M3.open) m3kick(); });

  let timer = null;
  const playLabel = (t) => { document.querySelectorAll(".ef .play").forEach((b) => { b.textContent = t; }); m3el.querySelector(".m3play").textContent = t; };
  function stop() { if (timer) { clearInterval(timer); timer = null; } playLabel("▶ 播放一天"); }
  function fitMap() {                          // the map has its own row now: height from its width, 480–720 px
    const el = q(".netmap"); el.replaceChildren(); MAP = null;
    const w = el.clientWidth || 560, one = getComputedStyle(q(".mbody")).gridTemplateColumns.split(" ").length < 2;
    const top = el.getBoundingClientRect().top + window.scrollY;   // map + card fit in one screen below the tabs
    buildMap(Math.round(one ? w * 0.95 : Math.max(440, Math.min(720, w * 0.95, window.innerHeight - top - 24)))); drawHour();
    if (M3.mode === "inline") { m3place(); m3kick(); }
  }
  function setHour(h) { state.hour = h; drawHour(); }
  // a new question starts at the busiest hour, so the first number shown is the one that matters (17bf)
  function redraw(toPeak = true) { pend(false); C = compute(); drawInputs(); drawSource(); drawBoard(); drawGrid(); drawDayChart(); tabBadges(); if (toPeak && !timer) state.hour = ORDER[PEAK]; drawHour(); }

  // the panel works like a query form (17bi): a change marks the 查詢 button, the results change when it is pressed
  const pend = (on) => { const g = q(".qgo"); g.classList.toggle("pend", on); g.textContent = on ? "條件改了，按這裡查詢" : "查 詢"; q(".qpend").hidden = !on; };
  const changed = () => { stop(); drawInputs(); pend(true); };
  $("fDate").addEventListener("change", (e) => { if (!e.target.value) return; state.date = e.target.value; state.kind = null; changed(); });
  $("fKind").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; state.kind = b.dataset.v === calKind(state.date) ? null : b.dataset.v; changed(); });
  $("fTy").addEventListener("change", (e) => { state.ty = e.target.value; changed(); });
  $("fEv").addEventListener("change", (e) => { state.ev = e.target.value; state.start = ""; state.att = null; $("fStart").value = ""; $("fAtt").value = ""; changed(); });
  $("fStart").addEventListener("change", (e) => { state.start = e.target.value; changed(); });
  $("fAtt").addEventListener("change", (e) => { state.att = +e.target.value > 0 ? +e.target.value : null; changed(); });
  q(".qgo").addEventListener("click", () => { redraw();
    if (getComputedStyle(q(".app")).gridTemplateColumns.split(" ").length < 2) q(".verdict").scrollIntoView({ behavior: "smooth", block: "start" });
    q(".verdict").animate([{ boxShadow: "0 0 0 3px rgba(57,208,255,.8)" }, { boxShadow: "0 0 0 0 rgba(57,208,255,0)" }], { duration: 900 }); });
  q(".qbar").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.id !== "fFind" && e.target.matches("input,select")) { e.preventDefault(); e.target.dispatchEvent(new Event("change")); q(".qgo").click(); } });
  const findSt = () => { const v = $("fFind").value.trim().replace(/站$/, ""); if (!v) { selectStation(null); return; }
    let i = ST.indexOf(v); if (i < 0) i = ST.indexOf(v + "站"); if (i < 0) i = ST.findIndex((s) => s.includes(v));
    if (i >= 0) selectStation(i); };
  $("fFind").addEventListener("change", findSt);
  $("fFind").addEventListener("input", (e) => { if (ST.includes(e.target.value)) findSt(); if (!e.target.value) selectStation(null); });
  q(".selx").addEventListener("click", () => selectStation(null));
  q(".hr").addEventListener("input", (e) => { stop(); setHour(ORDER[+e.target.value]); });
  const playClick = () => {
    if (timer) { stop(); return; }
    let i = ORDER.indexOf(state.hour); if (i < 0 || i >= H - 1) i = -1;
    playLabel("❚❚ 暫停");
    timer = setInterval(() => { i++; if (i >= H) { stop(); setHour(ORDER[0]); return; } setHour(ORDER[i]); }, 550);
  };
  document.querySelectorAll(".ef .play").forEach((b) => b.addEventListener("click", playClick));
  // two tabs share one card slot: the map, or the hourly chart + line board (17bp)
  function showTab(t) {
    state.tab = t;
    document.querySelectorAll(".ef .ctabs [data-t]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.t === t)));
    q(".mapcard").hidden = t !== "map"; q(".opsboard").hidden = t !== "ops";
    if (t === "map") { fitMap(); if (M3.mode === "inline") { m3place(); m3kick(); } } else { drawGrid(); drawDayChart(); drawHour(); }
  }
  function tabBadges() {
    let n = 0, f = 0; Object.values(C.plan).forEach((arr) => arr.forEach((p) => { if (p.full) f++; else if (p.a > 0) n++; }));
    const b = q(".tb-ops"); b.textContent = f ? `${n + f} 格加開・${f} 格已滿` : n ? `${n} 格加開` : "照平常"; b.className = "tb-ops" + (n + f ? " add" : "");
  }
  document.querySelectorAll(".ef .ctabs [data-t]").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.t)));
  let rsz = 0; window.addEventListener("resize", () => { clearTimeout(rsz); rsz = setTimeout(() => { if (state.tab === "ops") drawDayChart(); else fitMap(); drawHour(); }, 120); });
  buildMap(); drawMethod(); drawEval(); redraw(); fitMap();
  m3mode("inline");                         // open on the 3D view by default (user request 2026-12-18)
  window.FDstate = state; window.FDcompute = () => C;
  window.FDset = (o) => { Object.assign(state, o); $("fDate").value = state.date; $("fTy").value = state.ty; $("fEv").value = state.ev; redraw(!("hour" in o)); return C; };
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
