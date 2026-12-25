"""Parse the NBA's official injury-report PDFs (fetched by fetch.py) into one row per (report, game date, team,
player, status).  Pre-game timing: each PDF prints its own issue time ('Injury Report: 01/14/25 08:30 PM', ET); the
'eve' snapshot is the 8:30 PM ET report of the day before the game, the 'day' snapshot the 5:30 PM ET report of
game day (fallback slots in fetch.py).  Only games whose date is AFTER the report's issue date (eve) or equal to it
(day) are kept, so every row was public before tip-off (tips before 5:30 PM ET on game day are dropped from 'day').
"""
import re
import unicodedata
from pathlib import Path

import fitz  # pymupdf
import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
PDF = PRIV / "edge/raw/injury_pdf"
STATUS = ("Out", "Questionable", "Doubtful", "Probable", "Available")
HEAD = ("Game Date", "Game Time", "Matchup", "Team", "Player Name", "Current Status", "Reason")


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def report_name(s):
    """'Last Jr., First' -> normalized 'first last'"""
    if "," in s:
        last, first = s.split(",", 1)
        s = first.strip() + " " + last.strip()
    return norm_name(s)


def parse_pdf(path):
    doc = fitz.open(path)
    rows = []
    issued = None
    cur = {"gdate": None, "gtime": None, "match": None, "team": None}
    cols = None
    for page in doc:
        words = page.get_text("words")       # x0, y0, x1, y1, word, block, line, wno
        if page.rotation:                     # 2021-22 reports are rotated landscape pages
            M = page.rotation_matrix
            words = [tuple(fitz.Rect(w[:4]) * M) + tuple(w[4:]) for w in words]
        txt = " ".join(w[4] for w in words[:12])
        m = re.search(r"Injury Report:\s*(\d\d/\d\d/\d\d)\s+(\d\d:\d\d\s*[AP]M)", page.get_text())
        if m and issued is None:
            issued = pd.to_datetime(m.group(1) + " " + m.group(2), format="%m/%d/%y %I:%M %p")
        # header x positions
        hx = {}
        for w in words:
            if w[4] in ("Game", "Matchup", "Team", "Player", "Current", "Reason") and w[1] < 140:
                hx.setdefault(w[4], []).append(w[0])
        if "Matchup" in hx and "Player" in hx and "Current" in hx:
            g = sorted(hx["Game"])
            cols = {"gdate": g[0], "gtime": g[1] if len(g) > 1 else g[0] + 70, "match": hx["Matchup"][0],
                    "team": hx["Team"][0], "player": hx["Player"][0], "status": hx["Current"][0],
                    "reason": hx["Reason"][0]}
        if cols is None:
            continue
        order = sorted(cols.items(), key=lambda kv: kv[1])
        lines = {}
        for w in words:
            if w[1] < 60:
                continue
            key = round(w[1] / 3)
            lines.setdefault(key, []).append(w)
        for key in sorted(lines):
            ws = sorted(lines[key], key=lambda w: w[0])
            cell = {k: [] for k in cols}
            for w in ws:
                c = order[0][0]
                for k, x in order:
                    if w[0] >= x - 4:
                        c = k
                cell[c].append(w[4])
            cell = {k: " ".join(v).strip() for k, v in cell.items()}
            if cell["gdate"].startswith("Game") or cell["player"].startswith("Player"):
                continue
            if re.fullmatch(r"\d\d/\d\d/\d{4}", cell["gdate"]):
                cur["gdate"] = cell["gdate"]
            if re.search(r"\d\d:\d\d", cell["gtime"]):
                cur["gtime"] = cell["gtime"]
            if re.fullmatch(r"[A-Z]{2,3}@[A-Z]{2,3}", cell["match"]):
                cur["match"] = cell["match"]
            if cell["team"] and not cell["team"].startswith("Page"):
                cur["team"] = cell["team"]
            st = cell["status"].split(" ")[0] if cell["status"] else ""
            if st in STATUS and cell["player"] and "," in cell["player"]:
                rows.append({**cur, "player": cell["player"], "status": st})
    doc.close()
    d = pd.DataFrame(rows)
    if len(d):
        d["issued"] = issued
        d["file"] = Path(path).name
    return d


def parse_all():
    mp = pd.read_csv(PRIV / "edge/pdf_map.csv", names=["kind", "date", "file"]).dropna()
    mp = mp.drop_duplicates(["kind", "date"], keep="last")
    cache = {}
    out = []
    for r in mp.itertuples(index=False):
        if r.file not in cache:
            try:
                cache[r.file] = parse_pdf(PDF / r.file)
            except Exception as e:  # damaged PDF: skip, recorded by absence
                cache[r.file] = pd.DataFrame()
        d = cache[r.file]
        if not len(d):
            continue
        d = d.loc[pd.to_datetime(d.gdate, format="%m/%d/%Y").dt.strftime("%Y-%m-%d").eq(r.date)].copy()
        d["kind"], d["date"] = r.kind, r.date
        out.append(d)
    a = pd.concat(out, ignore_index=True)
    a["nname"] = a.player.map(report_name)
    a["w_avail"] = a.status.map({"Out": 0.0, "Doubtful": 0.0, "Questionable": 0.5, "Probable": 1.0, "Available": 1.0})
    a.to_parquet(PRIV / "edge/injury_reports.parquet", index=False)
    return a
