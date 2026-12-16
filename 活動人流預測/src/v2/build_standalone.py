"""Pack the event-day page (deliverables/event_flows/index.html) and its data into ONE html file that opens
offline in any browser: no Claude account, no server, no internet.

The page is written for the Claude dashboard (dash.data / dash.draw); here a small stand-in `dash` serves the
CSV files embedded as JSON, and the theme variables get plain light/dark values.
Output: deliverables/event_flows/活動日捷運路段人流.html
Usage: python src/v2/build_standalone.py
"""
import base64
import gzip
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "deliverables" / "event_flows"
OUT = SRC / "活動日捷運路段人流.html"
DATASETS = {"event_types": SRC / "event_types.csv", "segment_hour": SRC / "segment_hour.csv",
            "segments": SRC / "segments.csv", "venue_od": SRC / "venue_od.csv", "instances": SRC / "instances.csv",
            "check": SRC / "check.csv", "line_capacity": SRC / "line_capacity.csv",
            "line_headway": SRC / "line_headway_cal.csv", "segment_normal": SRC / "segment_normal.csv",
            "timeline": SRC / "timeline.csv", "model_days": SRC / "model_days.csv", "line_plan": SRC / "line_plan.csv", "day_segments": SRC / "day_segments.csv", "day_base": SRC / "day_base.csv",
            "seg_check": ROOT / "results" / "v2" / "segment_forecast_summary.csv",
            "surge_top": ROOT / "results" / "v2" / "surge_top.csv"}

THEME = """
:root{--font-anthropic-sans:system-ui,-apple-system,"Segoe UI","Noto Sans TC","Microsoft JhengHei",sans-serif;
--font-anthropic-serif:Georgia,"Noto Serif TC","PMingLiU",serif;
--cds-font-size-title:28px;--cds-font-size-heading:19px;--cds-font-size-body:15px;--cds-font-size-caption:13px;
--cds-font-weight-medium:600;--cds-gap-xs:6px;--cds-gap-sm:10px;--cds-gap-md:16px;--cds-gap-xl:36px;
--cds-pad-md:12px;--cds-pad-lg:18px;--cds-radius:8px;
--color-bg:#faf9f5;--color-fg:#1f1e1d;--color-fg-muted:#6b6862;--color-panel:#ffffff;--color-border-line:#e3e0d8;
--color-bad:#b42318;--color-warn:#b54708;--cds-chart-status-critical:#d92d20;
--cds-surface-popover:#ffffff;--cds-border:#d6d2c8;--cds-shadow-popover:0 4px 16px rgba(0,0,0,.12)}
@media (prefers-color-scheme:dark){:root{--color-bg:#1f1e1d;--color-fg:#f0eee8;--color-fg-muted:#a8a49b;
--color-panel:#2a2927;--color-border-line:#3d3b37;--color-bad:#f97066;--color-warn:#fdb022;
--cds-chart-status-critical:#f97066;--cds-surface-popover:#2a2927;--cds-border:#4a4843}}
html,body{margin:0;background:var(--color-bg);color:var(--color-fg)}
.ef-wrap{padding:24px clamp(12px,4vw,40px)}
.ef select{font:inherit;padding:6px 8px;border-radius:var(--cds-radius);border:1px solid var(--color-border-line);
background:var(--color-bg);color:var(--color-fg)}
.ef-foot{margin-top:28px;color:var(--color-fg-muted);font:13px var(--font-anthropic-sans)}
"""

# the data is stored gzip-compressed (base64) to keep the file small; LOADER unpacks it in the browser
# (DecompressionStream), builds the dash stand-in, then runs the page script (kept as type="text/ef" until then)
LOADER = """
(async () => {
  try {
    const bin = Uint8Array.from(atob(window.EF_GZ), (c) => c.charCodeAt(0));
    const txt = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
    window.EF_DATA = JSON.parse(txt);
  } catch (e) {
    document.body.insertAdjacentHTML("afterbegin", '<p style="padding:16px;color:#fff;background:#b42318">這個瀏覽器無法讀取頁面的資料，請改用新版 Chrome、Edge、Safari 或 Firefox。</p>');
    return;
  }
  delete window.EF_GZ;
  __SHIM__
  document.querySelectorAll('script[type="text/ef"]').forEach((s) => {
    const n = document.createElement("script"); n.textContent = s.textContent; s.replaceWith(n);
  });
})();
"""

SHIM = """
window.dash = (() => {
  const store = {}, draws = new Map();
  Object.entries(window.EF_DATA).forEach(([id, t]) =>
    store[id] = t.rows.map((r) => Object.fromEntries(t.cols.map((c, i) => [c, r[i]]))));
  const run = (name) => {
    const fn = draws.get(name);
    if (fn) document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => fn(el));
  };
  let w = window.innerWidth;
  window.addEventListener("resize", () => {            // redraw the map when the width changes
    if (Math.abs(window.innerWidth - w) > 40) { w = window.innerWidth; run("map"); }
  });
  return {
    data(id) {
      const rows = store[id];
      return rows ? { status: "ok", data: rows, columns: rows.length ? Object.keys(rows[0]) : [], meta: {} }
                  : { status: "missing", data: [], message: "沒有這份資料：" + id };
    },
    draw(name, fn) { if (typeof fn === "function") draws.set(name, fn); run(name); },
    onData(fn) { fn(); },
    colors: ["#2f6fdb", "#d9480f", "#2b8a3e", "#ae3ec9", "#c2255c"],
  };
})();
"""


def rows(path):
    """columns + rows of cell text (empty cell = null): about half the size of one object per row"""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return {"cols": list(df.columns), "rows": [[v if v != "" else None for v in r] for r in df.itertuples(index=False)]}


def main():
    page = (SRC / "index.html").read_text(encoding="utf-8")
    page = re.sub(r'<meta name="dash-[^"]*"[^>]*>\s*', "", page)
    page = re.sub(r"<!--src-note-->.*?<!--/src-note-->\s*", "", page, flags=re.S)   # notice for opening index.html directly
    data = {k: rows(p) for k, p in DATASETS.items()}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    gz = base64.b64encode(gzip.compress(blob.encode("utf-8"), compresslevel=9, mtime=0)).decode("ascii")
    assert page.count("<script>\n") == 1, "expected exactly one main page script"
    page = page.replace("<script>\n", '<script type="text/ef">\n')
    foot = (f'<p class="ef-foot">離線版，{date.today():%Y/%m/%d} 由 <code>src/v2/build_standalone.py</code> 產生。'
            "資料：臺北捷運各站點起訖量（2023/1–2026/10，政府資料開放平臺）、場館行事曆與活動報導。"
            "列車載客量：北捷與新北捷運局公開資料；班距：部分來自新聞報導，其餘為估計值。</p>")
    html = ("<!DOCTYPE html>\n<html lang=\"zh-Hant\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title>捷運調度監控室</title>\n"
            f"<style>{THEME}</style>\n</head>\n<body>\n<div class=\"ef-wrap\">\n"
            f"{page}\n{foot}\n</div>\n"
            f"<script>window.EF_GZ = \"{gz}\";</script>\n<script>{LOADER.replace('__SHIM__', SHIM)}</script>\n"
            "</body>\n</html>\n")
    OUT.write_text(html, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.2f} MB, "
          + ", ".join(f"{k} {len(v['rows']):,}" for k, v in data.items()))


if __name__ == "__main__":
    main()
