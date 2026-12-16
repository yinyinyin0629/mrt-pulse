"""Pack actuals, predictions and metrics into the interactive demo page (demo/mrt-pulse.html)."""
import json
import shutil

import numpy as np
import pandas as pd

from config import DEMO, DEMO_MONTHS, EVENT_LABELS, PROCESSED, RESULTS, ROOT


def to_cube(df, col, si, di, missing=-1.0):
    """station x day x hour array; `missing` marks hours with no value (-1 = no prediction, 0 = no riders)."""
    cube = np.full((len(si), len(di), 24), missing)
    df = df[df[col].notna()]
    cube[df.o.map(si).values, df.date.map(di).values, df.hour.values] = np.round(df[col].values)
    return cube.astype(int).tolist()


def main():
    e = pd.read_csv(PROCESSED / "entries.csv")
    e = e[e.date.str[:7].str.replace("-", "").isin(DEMO_MONTHS)]
    p = pd.read_csv(PROCESSED / "predictions.csv")
    dates, stations = sorted(e.date.unique()), sorted(e.o.unique())
    si, di = {s: i for i, s in enumerate(stations)}, {d: i for i, d in enumerate(dates)}
    p = p[p.o.isin(si) & p.date.isin(di)]

    x = pd.read_csv(PROCESSED / "exits.csv")
    x = x[x.date.str[:7].str.replace("-", "").isin(DEMO_MONTHS)]
    x = x[x.o.isin(si) & x.date.isin(di)]

    od = pd.read_csv(PROCESSED / "od_daily.csv")
    od = od[od.o != od.dst]
    top_od = {d: grp.nlargest(12, "n")[["o", "dst", "n"]].values.tolist() for d, grp in od.groupby("date")}

    data = {"dates": dates, "stations": stations,
            "A": to_cube(e, "n", si, di, missing=0.0),
            "X": to_cube(x, "n", si, di, missing=0.0),
            "P": to_cube(p, "med4", si, di), "L": to_cube(p, "lgbm", si, di),
            "od": top_od, "events": EVENT_LABELS,
            "metrics": json.load(open(RESULTS / "metrics.json", encoding="utf-8")),
            "importance": json.load(open(RESULTS / "feature_importance.json", encoding="utf-8"))}
    page = (DEMO / "template.html").read_text(encoding="utf-8")
    page = page.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    page = page.replace("__FLOW__", (PROCESSED / "flow_week.json").read_text(encoding="utf-8"))  # from 04_flow_week.py
    # The template is a page body (claude.ai artifacts add their own skeleton). Wrap it so the file also
    # opens correctly on its own in a browser or any static host; without the charset, Chinese shows garbled.
    head = ('<!doctype html>\n<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n</head>\n<body>\n')
    full_html = head + page + "\n</body>\n</html>\n"
    (DEMO / "mrt-pulse.html").write_text(full_html, encoding="utf-8")
    (ROOT / "index.html").write_text(full_html, encoding="utf-8")
    print(f"wrote demo/mrt-pulse.html and index.html ({len(page) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
