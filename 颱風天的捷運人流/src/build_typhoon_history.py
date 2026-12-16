"""Historical typhoon day-off list (2017-2019, 2023) and CWA typhoon attributes (2017-2019, 2023-2026).

Outputs (data/external/typhoon_history/):
  dayoff_2017_2023.csv  - citywide typhoon 停止上班上課 days for 臺北市 / 新北市
  typhoons.csv          - every CWA-warned typhoon in 2017-2019 and 2023-2026
  raw/                  - cached source snapshots (downloaded if missing)

Sources (see data/external/typhoon_history/README.md):
  - DGPA 歷次天然災害停止上班上課訊息 archive (https://www.dgpa.gov.tw/informationlist?uid=374);
    each entry's attached nds.html snapshot is cached as raw/dgpa_nds/<pid>_<k>.html
  - 臺北市歷次天然災害停止上班上課訊息 (data.taipei CSV, cached by src/build_calendar.py) for cross-check
  - CWA 颱風資料庫 有發警報颱風列表 + typhoon_detail pages (rdc28.cwa.gov.tw/TDB)
Approach mirrors src/build_calendar.py. Re-runnable; network is only used for missing raw files.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date

import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "external", "typhoon_history")
RAW = os.path.join(OUT, "raw")
NDS = os.path.join(RAW, "dgpa_nds")
TPE_CSV = os.path.join(ROOT, "data", "external", "calendar", "raw", "taipei_typhoon_off.csv")
UA = {"User-Agent": "Mozilla/5.0"}
YEARS_OFF = ("106", "107", "108", "112")          # ROC years 2017, 2018, 2019, 2023
CWA_YEARS = (2017, 2018, 2019, 2023, 2024, 2025, 2026)
DGPA_LIST = "https://www.dgpa.gov.tw/informationlist?uid=374&page={}"
DGPA_ITEM = "https://www.dgpa.gov.tw/information?uid=374&pid={}"
CWA_LIST = "https://rdc28.cwa.gov.tw/TDB/public/warning_typhoon_list/get_warning_typhoon"
CWA_DETAIL = "https://rdc28.cwa.gov.tw/TDB/public/typhoon_detail?typhoon_id={}"


def decode(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp950", "big5"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "replace")


def get(url: str, path: str) -> bytes:
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
        with open(path, "wb") as f:
            f.write(r.content)
        time.sleep(0.3)
    with open(path, "rb") as f:
        return f.read()


# ---------------------------------------------------------------- 1. DGPA archive
def dgpa_index() -> list[tuple[str, str]]:
    path = os.path.join(RAW, "dgpa_index.json")
    if not os.path.exists(path):
        out = []
        for p in range(1, 60):
            t = requests.get(DGPA_LIST.format(p), headers=UA, timeout=60).text
            items = re.findall(r'pid=(\d+)"[^>]*>(.*?)</a>', t, flags=re.S)
            if not items:
                break
            out += [(pid, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()) for pid, s in items]
            time.sleep(0.3)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=0)
    return [tuple(x) for x in json.load(open(path, encoding="utf-8"))]


def clean(t: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S | re.I)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</tr>|</div>|</h\d>", "\n", t)
    t = re.sub(r"(?i)</td>|</th>", " | ", t)
    t = re.sub(r"<[^>]+>", "", t).replace("&nbsp;", " ").replace("&amp;", "&")
    t = re.sub(r"[ \t\r\u3000]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t)


def snapshot(pid: str) -> str:
    """Download (if needed) the entry page and its nds attachment(s); return cleaned attachment text."""
    page = decode(get(DGPA_ITEM.format(pid), os.path.join(NDS, f"{pid}.html")))
    links = [l.replace("&amp;", "&") for l in re.findall(r'href="(/FileConversion\?[^"]+)"', page)]
    links = [l for l in links if "ndsE" not in l]
    return "\n".join(clean(decode(get("https://www.dgpa.gov.tw" + l, os.path.join(NDS, f"{pid}_{k}.html"))))
                     for k, l in enumerate(links))


def city_cells(t: str) -> dict:
    res = {}
    for part in re.split(r"Directorate-General of Personnel", t):
        cells = [c.strip() for c in part.split("|")]
        for i, c in enumerate(cells[:-1]):
            last = c.split("\n")[-1].strip()
            if last in ("臺北市", "新北市") and last not in res:
                res[last] = re.sub(r"\s*\n\s*", " / ", cells[i + 1])
    return res


def snapshot_table() -> pd.DataFrame:
    rows = []
    for pid, title in dgpa_index():
        m = re.search(r"(\d{2,3})年0?(\d+)月0?(\d+)日", title)
        if not m or m.group(1) not in YEARS_OFF:
            continue
        t = snapshot(pid)
        cc = city_cells(t)
        upd = re.findall(r"更新時間：\s*([\d/: ]+)", t)
        rows.append({"snapshot_date": date(int(m.group(1)) + 1911, int(m.group(2)), int(m.group(3))).isoformat(),
                     "pid": pid, "updated": upd[0].strip() if upd else "",
                     "tpe": cc.get("臺北市", ""), "ntpc": cc.get("新北市", "")})
    return pd.DataFrame(rows).sort_values("snapshot_date").reset_index(drop=True)


# Day-offs read from the snapshots above (every snapshot with a 臺北市/新北市 row was reviewed; see
# raw/dgpa_snapshots_2017_2023.csv). Only citywide statuses are coded; school/district closures stay 0.
# (date, tpe, ntpc, half_day_part, name, name_en, announced, pids, check-strings, verified, note)
DAYOFF = [
    (date(2017, 7, 29), 0.5, 0.5, "evening", "尼莎", "NESAT", "unknown", ["7711"],
     ["今天晚上已達停止上班及上課標準"], 1,
     "Saturday (non-workday): 'today evening reached the standard' for both cities (DGPA snapshot 2017/07/29 18:31). "
     "Announced on the day itself (7/28 snapshot shows 照常); exact time not in source. data.taipei agrees."),
    (date(2017, 7, 30), 1, 1, "", "尼莎", "NESAT", "prev_evening", ["7712"],
     ["今天已達停止上班及上課標準"], 1,
     "Sunday (non-workday): 已達停止上班及上課標準 both cities. 海棠 (HAITANG) warnings also issued 7/30 11:30; "
     "data.taipei attributes the day to 尼莎. Announcement: not in DGPA 7/29 18:31 snapshot; techbang.com/posts/52852 "
     "lists 7/30 island-wide suspension in its 7/29-midnight update -> announced 7/29 evening (secondary source)."),
    (date(2018, 7, 10), 0.5, 0.5, "afternoon", "瑪莉亞", "MARIA", "unknown", ["8162"],
     ["下午04:00起停止上班、停止上課"], 1,
     "Tuesday: both cities stopped from 16:00 (DGPA snapshot 2018/07/10 16:20). Announcement time not in source; "
     "TPE mayor said on 7/9 the city would decide before 10:00 on 7/10 (news.tvbs.com.tw/life/952181), and the rule "
     "requires afternoon closures be announced by 10:30 -> most likely same morning, not confirmed. "
     "TVBS (life/953266) reports a Taipei MRT crowd surge 16:00-17:00."),
    (date(2018, 7, 11), 0, 1, "", "瑪莉亞", "MARIA", "prev_evening", ["8169"],
     ["照常上班、照常上課", "今天停止上班、停止上課"], 1,
     "Wednesday: TPE normal, NTPC full-day off (first break of the 北北基 joint decision). NTPC announced 7/10 21:00 "
     "per CNA https://www.cna.com.tw/news/firstnews/201807100400.aspx. DGPA 7/10 snapshot (16:20) predates it."),
    (date(2019, 8, 9), 1, 1, "", "利奇馬", "LEKIMA", "prev_evening", ["9802", "9803"],
     ["明天停止上班、停止上課", "今天停止上班、停止上課"], 1,
     "Friday. DGPA 8/8 snapshot (23:58) lists 'tomorrow stop' for both cities; 8/9 snapshot confirms."),
    (date(2019, 9, 30), 1, 1, "", "米塔", "MITAG", "unknown", ["9889"],
     ["今天停止上班、停止上課"], 1,
     "Monday. No DGPA snapshot for 9/29 is archived, so the announcement time is unconfirmed (news describes a "
     "北北基 joint decision led by NTPC; likely 9/29 evening but not verified). data.taipei agrees on the status."),
    (date(2023, 8, 3), 1, 1, "", "卡努", "KHANUN", "prev_evening", ["11468", "11469"],
     ["明天停止上班、停止上課", "今天停止上班、停止上課"], 1,
     "Thursday. DGPA 8/2 snapshot (20:25) lists 'tomorrow stop' for both cities; 8/3 snapshot confirms."),
]


def build_dayoff(snaps: pd.DataFrame) -> pd.DataFrame:
    by_pid = snaps.set_index("pid")
    rows = []
    for d, tpe, ntpc, part, nm, en, ann, pids, checks, ver, note in DAYOFF:
        text = " ".join(by_pid.loc[p, "tpe"] + " " + by_pid.loc[p, "ntpc"] for p in pids if p in by_pid.index)
        missing = [c for c in checks if c not in text]
        if missing:
            ver = 0
            note += f" | CHECK FAILED: {missing} not found in snapshot(s) {pids}"
        rows.append({"date": d.isoformat(), "weekday": d.weekday(), "typhoon_name": nm, "typhoon_name_en": en,
                     "off_tpe": tpe, "off_ntpc": ntpc, "half_day_part": part, "announced": ann,
                     "source_url": "; ".join(DGPA_ITEM.format(p) for p in pids), "verified": ver, "note": note})
    return pd.DataFrame(rows)


def cross_check_taipei(df: pd.DataFrame) -> list[str]:
    """Compare TPE column against data.taipei CSV (covers 2017+)."""
    if not os.path.exists(TPE_CSV):
        return ["data.taipei CSV not found; cross-check skipped"]
    msgs, ours = [], dict(zip(df["date"], df["off_tpe"]))
    for line in decode(open(TPE_CSV, "rb").read()).splitlines()[1:]:
        p = line.split(",")
        if len(p) < 5 or p[0].strip() not in YEARS_OFF:
            continue
        d = date(int(p[0]) + 1911, int(p[1]), int(p[2])).isoformat()
        st = ",".join(p[4:])
        off = ("停止上班及上課" in st and "照常" not in st and "未達" not in st) or "已達停止上班及上課標準" in st
        if off != bool(ours.get(d, 0)):
            msgs.append(f"MISMATCH {d}: data.taipei={st!r} ours={ours.get(d, 0)}")
    return msgs


# ---------------------------------------------------------------- 2. CWA typhoon database
INTENSITY = {"w": "輕度", "m": "中度", "s": "強烈"}


def cwa_table(dayoff_names: set) -> pd.DataFrame:
    path = os.path.join(RAW, "cwa_warning_typhoon_list.json")
    if not os.path.exists(path):
        s = requests.Session(); s.headers.update(UA)
        lst = []
        for y in CWA_YEARS:
            r = s.post(CWA_LIST, data={"year": y}, timeout=60, headers={"X-Requested-With": "XMLHttpRequest"})
            lst += json.loads(r.content.decode("utf-8-sig"))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(lst, f, ensure_ascii=False, indent=1)
    lst = json.load(open(path, encoding="utf-8"))
    recs = []
    for t in lst:
        h = decode(get(CWA_DETAIL.format(t["id"]), os.path.join(RAW, "cwa_detail", t["id"] + ".html")))
        h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
        h = re.sub(r"(?i)<br\s*/?>", " ; ", h)
        h = re.sub(r"(?i)</td>|</th>", " | ", h)
        h = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h))

        def field(k):
            m = re.search(k + r"\s*\|\s*(.*?)\s*\|", h)
            return m.group(1).strip() if m else ""
        times = {}
        for kind, lab in (("issue", "發布時間"), ("lift", "解除時間")):
            for w, ts in re.findall(r"(海上|陸上) (\d{4}-\d\d-\d\d \d\d:\d\d)", field(lab)):
                times[("sea" if w == "海上" else "land") + "_" + kind] = ts
        path_d = field("侵臺路徑分類")
        land = field("登陸地段")
        wind = re.match(r"(\d+)", field("近中心最大風速"))
        notes, verified = [], 1
        if land in ("", "---"):
            landfall = 0
            if times.get("land_issue"):
                verified = 0
                notes.append("landfall unconfirmed: CWA 登陸地段 shown as '---' (not '無登陸') -> coded 0")
        elif land == "無登陸":
            landfall = 0
        else:
            landfall = 1
            notes.append(f"landfall: {land}")
        path_c = path_d if path_d not in ("", "---") else (t.get("official_path_category") or "")
        if not path_c:
            notes.append("no CWA 侵臺路徑分類 (typhoon did not qualify as 侵臺 path)")
        if field("最大強度") and field("最大強度") != INTENSITY.get(t["max_intensity"], ""):
            notes.append(f"intensity mismatch list={t['max_intensity']} detail={field('最大強度')}")
        y = int(t["id"][:4])
        recs.append({
            "typhoon_name": t["cht_name"], "typhoon_name_en": t["eng_name"], "year": y,
            "sea_issue": times.get("sea_issue", t["sea_start_datetime"][:16]),
            "sea_lift": times.get("sea_lift", t["sea_end_datetime"][:16]),
            "land_issue": times.get("land_issue", ""), "land_lift": times.get("land_lift", ""),
            "intensity_class": INTENSITY.get(t["max_intensity"], t["max_intensity"]),
            "min_pressure_hpa": t["min_pressure"],
            "max_wind_ms": int(wind.group(1)) if wind else t["max_wind_speed"],
            "path_class": path_c, "landfall_taiwan": landfall,
            "had_tpe_dayoff": int((y, t["cht_name"]) in dayoff_names),
            "source_url": CWA_DETAIL.format(t["id"]), "verified": verified,
            "note": "; ".join(notes), "typhoon_id": t["id"],
        })
    df = pd.DataFrame(recs).sort_values("sea_issue").reset_index(drop=True)
    extra = {
        ("2017", "尼莎"): "TPE day-off only on non-workdays (Sat 7/29 evening, Sun 7/30)",
        ("2017", "海棠"): "warned 7/30-7/31 overlapping 尼莎; TPE 7/30 off attributed to 尼莎 by data.taipei; 7/31 normal",
        ("2018", "瑪莉亞"): "TPE only 7/10 from 16:00; NTPC also full day 7/11",
    }
    for (y, n), msg in extra.items():
        m = (df["year"] == int(y)) & (df["typhoon_name"] == n)
        df.loc[m, "note"] = df.loc[m, "note"].apply(lambda s: (s + "; " if s else "") + msg)
    return df


def main():
    os.makedirs(OUT, exist_ok=True)
    snaps = snapshot_table()
    snaps.to_csv(os.path.join(RAW, "dgpa_snapshots_2017_2023.csv"), index=False, encoding="utf-8-sig")
    off = build_dayoff(snaps)
    off.to_csv(os.path.join(OUT, "dayoff_2017_2023.csv"), index=False, encoding="utf-8-sig")

    names = {(int(r.date[:4]), r.typhoon_name) for r in off.itertuples() if r.off_tpe > 0}
    names |= {(2024, "凱米"), (2024, "山陀兒"), (2024, "康芮"), (2026, "巴威"), (2026, "薔琵")}  # from calendar/
    typ = cwa_table(names)
    typ.to_csv(os.path.join(OUT, "typhoons.csv"), index=False, encoding="utf-8-sig")

    for m in cross_check_taipei(off):
        print(m)
    print(f"snapshots {len(snaps)} | day-off rows {len(off)} (unverified {int((off.verified == 0).sum())}) | "
          f"typhoons {len(typ)} | with TPE day-off {int(typ.had_tpe_dayoff.sum())}")


if __name__ == "__main__":
    main()
