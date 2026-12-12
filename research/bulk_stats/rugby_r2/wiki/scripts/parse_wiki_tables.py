"""Extra fields (12 Dec 2026): competition standings tables and leading-scorer tables from the saved Wikipedia
competition-season articles (raw/, via RECEIPTS.csv). New tables only; union_coaches.csv is untouched.
Values are the table cells as recorded (text, including signs such as '+153' and any marker such as '(C)'); nothing is
computed. Current-season articles are snapshots as of the retrieval date in `retrieved_at`.
Rerun: cd rugby_r2/wiki && python3 -I scripts/parse_wiki_tables.py
Also the "Rugbybox" match boxes of the same articles (the template parameters are stored in the page's data-mw JSON):
date, kick-off time, teams, score, stadium, referee, attendance, scorers with minutes, cards. Parameter text is the wikitext with
links/templates/refs reduced to plain text ("[[Page|Name]]" -> "Name"); nothing is computed.
Outputs: data/union_standings.csv, data/union_top_scorers.csv, data/union_match_boxes.csv"""
import csv, gzip, html, json, os, re, sys
from datetime import datetime
CUTOFF = '2026-12-09'   # nothing dated after 9 Dec 2026 (12 Dec 2026 extra-fields round); unplayed fixtures (no score) are not stored
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wikitables as W

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}
idx = list(csv.DictReader(open(os.path.join(ROOT, "data", "_wiki_index.csv"))))

STAND_MAP = {"pos": "pos", "team": "team", "teamvte": "team", "pld": "played", "w": "won", "d": "drawn", "l": "lost",
             "pf": "points_for", "pa": "points_against", "pd": "points_diff", "tf": "tries_for", "ta": "tries_against",
             "tb": "try_bonus", "lb": "losing_bonus", "b": "bonus_points", "pts": "points", "gs": "gs",
             "qualification": "qualification_note", "qualification or relegation": "qualification_note"}
STAND_COLS = ["pos", "team", "played", "won", "drawn", "lost", "points_for", "points_against", "points_diff", "tries_for",
              "tries_against", "gs", "try_bonus", "losing_bonus", "bonus_points", "points", "qualification_note"]
PARAM_COLS = ["id", "date", "time", "home", "team1", "score", "aet", "away", "team2", "stadium", "referee", "attendance", "report",
              "try1", "con1", "pen1", "drop1", "cards1", "try2", "con2", "pen2", "drop2", "cards2", "penalties1", "penalties2",
              "penaltyscore", "note", "lineup1"]


def wt_text(v):
    """wikitext parameter -> plain text (links reduced to their label; templates, refs and html removed)."""
    v = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", v, flags=re.S)
    v = re.sub(r"<br\s*/?>", "; ", v)
    for _ in range(4):
        v = re.sub(r"\{\{\s*(?:nowrap|small|nobr)\s*\|([^{}]*)\}\}", r"\1", v, flags=re.I)
        v = re.sub(r"\{\{[^{}]*\}\}", "", v)
    v = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", v)
    v = re.sub(r"\[(https?://\S+)(?:\s+([^\]]*))?\]", lambda m: m.group(2) or "", v)
    v = re.sub(r"''+", "", v)
    v = re.sub(r"<[^>]+>", "", v)
    return re.sub(r"\s+", " ", html.unescape(v)).strip(" ;")


def date_iso(txt):
    """ISO date when the box date text carries a year (e.g. '25 September 2026', 'May 9, 2026'); '' otherwise (no year is guessed)."""
    for fmt in ("%d %B %Y", "%B %d, %Y", "%d %b %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(re.sub(r"\s+", " ", txt.strip()), fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def report_url(v):
    m = re.search(r"\[(https?://\S+)", v or "")
    return m.group(1) if m else ""


S_OUT, T_OUT, MB_OUT = [], [], []
MB_SKIPPED = [0]
seen = set()
for row in idx:
    r = rec.get(row["url"])
    if not r:
        continue
    t = gzip.open(os.path.join(ROOT, r["raw_path"])).read().decode("utf-8", "replace")
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', t) or re.search(r'"wgPageName":"([^"]+)"', t)
    key = canon.group(1) if canon else row["url"]
    if key in seen:      # the index lists some articles twice under two spellings of the title
        continue
    seen.add(key)
    m = re.match(r"(\d{4})(?:[–-](\d{2}))?", row["title"])
    season = m.group(1) + ("-" + m.group(2) if m.group(2) else "")
    heads = W.headings(t)
    prov = {"source_url": row["url"], "retrieved_at": r["retrieved_at"], "source_sha256": r["sha256"]}
    for mm in re.finditer(r"data-mw=(['\"])(.*?)\1", t, re.S):
        try:
            dmw = json.loads(html.unescape(mm.group(2)))
        except ValueError:
            continue
        for part in dmw.get("parts", []):
            if not (isinstance(part, dict) and "template" in part):
                continue
            tg = (part["template"].get("target", {}).get("wt") or "").strip().lower()
            if not tg.startswith("rugbybox"):
                continue
            prm = {k: (v.get("wt") if isinstance(v, dict) else str(v)) for k, v in part["template"].get("params", {}).items()}
            sec = W.section_of(heads, mm.start())
            att = wt_text(prm.get("attendance", ""))
            out = {"competition": row["comp"], "season": season, "page_title": row["title"].replace("_", " "),
                   "section": sec.get(2, ""), "subsection": " / ".join(x for x in (sec.get(3, ""), sec.get(4, "")) if x),
                   "box_template": tg, "box_id": wt_text(prm.get("id", "")),
                   "date": wt_text(prm.get("date", "")), "time": wt_text(prm.get("time", "")),
                   "home": wt_text(prm.get("home") or prm.get("team1") or ""), "score": wt_text(prm.get("score", "")),
                   "away": wt_text(prm.get("away") or prm.get("team2") or ""), "aet": wt_text(prm.get("aet", "")),
                   "stadium": wt_text(prm.get("stadium", "")), "referee": wt_text(prm.get("referee", "")),
                   "attendance": att, "attendance_number": att.replace(",", "") if re.fullmatch(r"[\d,]+", att) else "",
                   "report_url": report_url(prm.get("report", ""))}
            for k in ("try1", "con1", "pen1", "drop1", "cards1", "try2", "con2", "pen2", "drop2", "cards2", "penalties1", "penalties2",
                      "penaltyscore", "note"):
                out[k + "_text"] = wt_text(prm.get(k, ""))
            out["params_present"] = "|".join(k for k in prm)
            out["date_iso"] = date_iso(out["date"])
            if not out["score"] or (out["date_iso"] and out["date_iso"] > CUTOFF):   # unplayed / future fixture
                MB_SKIPPED[0] += 1
                continue
            MB_OUT.append({**out, **prov})
    for tb in W.tables(t):
        g = tb["grid"]
        if len(g) < 3:
            continue
        h = [c["text"] for c in g[0]]
        sec = W.section_of(heads, tb["offset"])
        base = {"competition": row["comp"], "season": season, "page_title": row["title"].replace("_", " "),
                "section": sec.get(2, ""), "subsection": " / ".join(x for x in (sec.get(3, ""), sec.get(4, "")) if x)}
        if "Pld" in h and "PF" in h and "Pts" in h:
            for rr in g[1:]:
                c = [x["text"] for x in rr]
                if len(c) < len(h) or not c[1] or c[0] == h[0]:
                    continue
                out = {k: "" for k in STAND_COLS}; other = {}
                for i, name in enumerate(h):
                    k = STAND_MAP.get(name.lower().strip())
                    if k and out[k] == "":
                        out[k] = c[i]
                    elif k is None and c[i] != "":
                        other[name or f"col_{i}"] = c[i]
                S_OUT.append({**base, **out, "other_columns_json": json.dumps(other, ensure_ascii=False) if other else "",
                              "table_header": "|".join(h), **prov})
        elif "Player" in h and any(x in h for x in ("Tries", "Points")) and "Winner" not in h:
            stat = "Points" if "Points" in h else "Tries"
            ri = 0
            pi = h.index("Player")
            ti = next((i for i, x in enumerate(h) if x in ("Club", "Team")), None)
            vi = h.index(stat)
            for rr in g[1:]:
                c = [x["text"] for x in rr]
                if len(c) < len(h) or not c[pi]:
                    continue
                other = {name: c[i] for i, name in enumerate(h) if i not in (ri, pi, vi) and i != ti and c[i] != ""}
                T_OUT.append({**base, "rank": c[ri], "player": c[pi], "team": c[ti] if ti is not None else "",
                              "stat": stat.lower(), "value": c[vi],
                              "other_columns_json": json.dumps(other, ensure_ascii=False) if other else "",
                              "table_header": "|".join(h), **prov})


def write(name, rows_):
    keys = list(rows_[0].keys())
    with open(os.path.join(ROOT, "data", name), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows_)
    print(name, len(rows_))


write("union_standings.csv", S_OUT)
write("union_top_scorers.csv", T_OUT)
write("union_match_boxes.csv", MB_OUT)
print("match boxes skipped (no score = fixture not yet played, or dated after the cutoff):", MB_SKIPPED[0])
