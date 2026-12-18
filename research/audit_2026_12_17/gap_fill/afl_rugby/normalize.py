#!/usr/bin/env python3
"""Gap-fill normaliser for agent afl_rugby. Deterministic. Run:  python3 -I normalize.py

Reads   ~/sports_private_data/audit_20261217/gap_fill/afl_rugby/raw/<source_id>/...   (written by capture.py)
Writes  ~/sports_private_data/audit_20261217/gap_fill/afl_rugby/matches.csv           (private)
        coverage.csv, conflicts.csv, crosscheck.csv, sources.csv                      (next to this script)

Rules kept here: no score, date or team is invented. Every source keeps its own source_id. Cross-source
comparison uses a comparison key for team names only (the names written to matches.csv are the source's own).
No source used here carries betting prices, so nothing had to be dropped.
"""
import csv, datetime, glob, hashlib, html, json, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/afl_rugby")
RAW = os.path.join(OUT, "raw")
WIN_LO, WIN_HI = "2011-12-16", "2026-12-15"
HEADER = ["scope", "sport", "season", "date", "home", "away", "home_score", "away_score", "neutral", "stage",
          "endpoint", "source_id", "source_ref"]
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                          "nov", "dec"])}
DOW = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# gap years per scope (from GAPS.csv); rows outside these calendar years are not written
GAP_YEARS = {
    "Australian Football/AFL": {2011, 2012, 2013, 2014},
    "Australian Football/AFLW": set(range(2011, 2021)),
    "Rugby League/Men's Rugby League World Cup": set(range(2011, 2027)),
    "Rugby League/NRL": {2011, 2012, 2013, 2014},
    "Rugby League/NRLW": set(range(2011, 2022)),
    "Rugby Union/Bledisloe Cup": set(range(2011, 2021)) | {2026},
    "Rugby Union/In Extenso SuperSevens": set(range(2011, 2027)),
    "Rugby Union/NPC": set(range(2011, 2021)),
}
SPORT = {s: s.split("/")[0] for s in GAP_YEARS}

rows = []          # normalised rows (dicts)
problems = []      # parse-level oddities, written to conflicts.csv with kind PARSE_NOTE / LINK_LABEL_MISMATCH


def rd(path, enc="utf-8"):
    with open(path, encoding=enc, errors="replace") as f:
        return f.read()


def add(scope, season, date, home, away, hs, as_, stage, endpoint, sid, ref, neutral=""):
    rows.append(dict(scope=scope, sport=SPORT[scope], season=str(season), date=date, home=home.strip(),
                     away=away.strip(), home_score=str(hs), away_score=str(as_), neutral=neutral, stage=stage,
                     endpoint=endpoint, source_id=sid, source_ref=ref))


def mkdate(y, m, d):
    return datetime.date(int(y), int(m), int(d)).isoformat()


# ----------------------------------------------------------------------------------------- wikitext helpers
def strip_comments(t):
    return re.sub(r"<!--.*?-->", "", t, flags=re.S)


def find_templates(t, names):
    """Yield (pos, body) for each {{name ...}} with brace matching; names are lower-case."""
    out = []
    for m in re.finditer(r"\{\{\s*([^|{}\n]+?)\s*(?=[|}\n])", t):
        if m.group(1).strip().lower() not in names:
            continue
        i, depth = m.start(), 0
        while i < len(t):
            if t.startswith("{{", i):
                depth += 1; i += 2
            elif t.startswith("}}", i):
                depth -= 1; i += 2
                if depth == 0:
                    break
            else:
                i += 1
        out.append((m.start(), t[m.start() + 2:i - 2]))
    return out


def split_top(body, sep="|"):
    parts, cur, i, d1, d2 = [], [], 0, 0, 0
    while i < len(body):
        if body.startswith("{{", i):
            d1 += 1; cur.append("{{"); i += 2
        elif body.startswith("}}", i):
            d1 -= 1; cur.append("}}"); i += 2
        elif body.startswith("[[", i):
            d2 += 1; cur.append("[["); i += 2
        elif body.startswith("]]", i):
            d2 -= 1; cur.append("]]"); i += 2
        elif body[i] == sep and d1 == 0 and d2 == 0:
            parts.append("".join(cur)); cur = []; i += 1
        else:
            cur.append(body[i]); i += 1
    parts.append("".join(cur))
    return parts


def params(body):
    named, pos = {}, []
    for p in split_top(body)[1:]:
        m = re.match(r"\s*([A-Za-z0-9_ ]+?)\s*=(.*)\Z", p, flags=re.S)
        if m:
            named[m.group(1).strip().lower()] = m.group(2).strip()
        else:
            pos.append(p.strip())
    return named, pos


def plain(s):
    """Reduce a wikitext cell to its visible text."""
    s = re.sub(r"<ref[^>]*/>", "", s)
    s = re.sub(r"<ref.*?</ref>", "", s, flags=re.S)
    s = html.unescape(s).replace("\u00a0", " ")
    for _ in range(4):
        s = re.sub(r"\{\{\s*(?:nowrap|nobr|small)\s*\|([^{}]*)\}\}", r"\1", s, flags=re.I)
        s = re.sub(r"\{\{\s*score link\s*\|[^{}|]*\|([^{}|]*)\}\}", r"\1", s, flags=re.I)
        s = re.sub(r"\{\{\s*(?:nbsp|snd|spaces)\s*\}\}", " ", s, flags=re.I)
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"'{2,}", "", s)                       # bold / italic markup
    return re.sub(r"\s+", " ", s).strip()


def headings(t):
    return [(m.start(), len(m.group(1)), m.group(2).strip()) for m in
            re.finditer(r"^(={2,5})\s*(.*?)\s*=+\s*$", t, flags=re.M)]


def section_path(hs, pos):
    path = {}
    for p, lvl, title in hs:
        if p > pos:
            break
        path = {k: v for k, v in path.items() if k < lvl}
        path[lvl] = plain(title)
    return [path[k] for k in sorted(path)]


def parse_day_month(s, default_year):
    """'Friday, 7 September' / '1 March 2012, 7:30pm' / '14 Sep 2019' -> (iso date, weekday or None)."""
    s = plain(s)
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([A-Za-z]{3,9})\.?(?:,?\s+(\d{4}))?", s)
    if m and m.group(2)[:3].lower() in MONTHS:
        day, mon, yr = m.group(1), m.group(2), m.group(3)
    else:
        m = re.search(r"([A-Za-z]{3,9})\.?\s+(\d{1,2})(?!\d|:)(?:,?\s+(\d{4}))?", s)   # 'March 21'
        if not m or m.group(1)[:3].lower() not in MONTHS:
            return None, None
        day, mon, yr = m.group(2), m.group(1), m.group(3)
    y = int(yr) if yr else default_year
    wd = re.match(r"\s*([A-Za-z]{3})[a-z]*,?\s", s)
    wd = wd.group(1).lower() if wd and wd.group(1).lower() in DOW else None
    return mkdate(y, MONTHS[mon[:3].lower()], day), wd


def parse_score(s):
    s = plain(s)
    m = re.match(r"\s*(\d{1,3})\s*[–\-—]\s*(\d{1,3})", s)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), ("a.e.t" in s.lower() or "extra time" in s.lower())


def check_weekday(date, wd, sid, ref):
    if wd and DOW[datetime.date.fromisoformat(date).weekday()] != wd:
        problems.append(dict(kind="PARSE_NOTE_WEEKDAY", scope="", date=date, source_a=sid, a=ref, source_b="",
                             b="source weekday '%s' does not match the calendar date" % wd))


def wiki_rows(table_text):
    """Split one wikitable into rows of cell strings (attributes removed)."""
    out = []
    for r in re.split(r"^\|-.*$", table_text, flags=re.M):
        cells = []
        for line in r.split("\n"):
            if line.startswith("|}") or line.startswith("{|") or line.startswith("|+"):
                continue
            if line.startswith("!"):
                continue
            if line.startswith("|"):
                for c in split_top(line[1:].replace("||", "\x00"), "\x00"):
                    parts = split_top(c)
                    cells.append(parts[-1] if len(parts) > 1 and ("=" in parts[0] or not parts[0].strip())
                                 else c)
            elif cells:
                cells[-1] += "\n" + line
        if cells:
            out.append(cells)
    return out


# ----------------------------------------------------------------------------------------- AFL (originals)
def afl_squiggle():
    for y in (2012, 2013, 2014):
        fn = "squiggle_afl/games_%d.json" % y
        for g in json.load(open(os.path.join(RAW, fn)))["games"]:
            if g.get("complete") != 100:
                continue
            fin = g.get("is_final") or 0
            stage = "FINAL" if g.get("is_grand_final") else ("PLAYOFF" if fin else "REG")
            add("Australian Football/AFL", y, g["localtime"][:10], g["hteam"], g["ateam"], g["hscore"], g["ascore"],
                stage, "FT_REG" if stage == "REG" else "UNKNOWN_ET", "squiggle_afl",
                "%s#id=%s | %s | venue=%s" % (fn, g["id"], g["roundname"], g["venue"]))


def afl_afltables():
    pat = re.compile(
        r"<tr[^>]*><td width=16%><a href=\"[^\"]*\">([^<]+)</a></td><td[^>]*><tt>([^<]*)</tt></td>"
        r"<td width=5% align=center>\s*(\d+)</td><td>\w{3} (\d{2})-(\w{3})-(\d{4}) [^<]*(?:<b>Att:.*?)?</td></tr>\s*"
        r"<tr[^>]*><td width=16%><a href=\"[^\"]*\">([^<]+)</a></td><td[^>]*><tt>([^<]*)</tt></td>"
        r"<td width=5% align=center>\s*(\d+)</td><td>(?:[^\n]*?href=\"\.\./stats/games/(\d{4}/\w+)\.html\")?[^\n]*</td></tr>",
        re.S)
    for y in (2012, 2013, 2014):
        fn = "afltables_afl/seas_%d.html" % y
        h = rd(os.path.join(RAW, fn), "latin-1")
        heads = [(m.start(), m.group(1).strip()) for m in
                 re.finditer(r"<td align=center[^>]*><b>([^<]+)</td>", h)]
        n = 0
        for m in pat.finditer(h):
            label = [t for p, t in heads if p < m.start()][-1]
            q1 = [x for x in html.unescape(m.group(2)).replace("\xa0", " ").split() if "." in x]
            q2 = [x for x in html.unescape(m.group(8)).replace("\xa0", " ").split() if "." in x]
            hs, as_ = int(m.group(3)), int(m.group(9))

            def pts(q):
                g, b = q.split("."); return int(g) * 6 + int(b)
            four = len(q1) == 4 and len(q2) == 4 and pts(q1[-1]) == hs and pts(q2[-1]) == as_
            if label.startswith("Round"):
                stage = "REG"
            elif label == "Grand Final":
                stage = "FINAL"
            else:
                stage = "PLAYOFF"
            add("Australian Football/AFL", y, mkdate(m.group(6), MONTHS[m.group(5).lower()], m.group(4)),
                html.unescape(m.group(1)), html.unescape(m.group(7)), hs, as_, stage,
                "FT_REG" if four else "FINAL_INCL_OT", "afltables_afl",
                "%s#%s | %s | q=%s/%s" % (fn, m.group(10) or "", label, q1[-1] if q1 else "", q2[-1] if q2 else ""))
            n += 1
        if n != h.count("Match stats"):
            problems.append(dict(kind="PARSE_NOTE", scope="Australian Football/AFL", date=str(y),
                                 source_a="afltables_afl", a="parsed %d games" % n, source_b="",
                                 b="page has %d 'Match stats' links" % h.count("Match stats")))


# ----------------------------------------------------------------------------------------- rugbyleagueproject
def rlp(fn, scope, sid, season, endpoint="FINAL_INCL_OT"):
    h = rd(os.path.join(RAW, fn))
    h = h[h.find('<div id="content">'):]
    label, group, month = "", "", None
    for m in re.finditer(r"<h3[^>]*>(.*?)</h3>|<tr[^>]*>(.*?)</tr>", h, flags=re.S):
        if m.group(1) is not None:
            t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip()
            group = t if (t.startswith("Group") or t == "Finals") else group
            continue
        tr = m.group(2)
        if "<td" not in tr and "<th" in tr:
            t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", tr))).strip()
            if t and not t.startswith("Year") and not t.startswith("Home"):
                label = t
            continue
        if 'class="team"' not in tr or "/matches/" not in tr:
            continue
        tds = re.findall(r"<td([^>]*)>(.*?)</td>", tr, flags=re.S)
        txt = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip() for a, c in tds]
        teams = [(i, txt[i]) for i, (a, c) in enumerate(tds) if 'class="team"' in a]
        slugs = re.findall(r'class="team"><a href="([^"]+)"', tr)
        (i1, t1), (i2, t2) = teams
        s1, s2 = txt[i1 + 1], txt[i2 + 1]
        mid = re.search(r"/matches/(\d+)", tr).group(1)
        if not (s1.isdigit() and s2.isdigit()):
            continue                                     # fixture without a score
        wd = None
        if re.fullmatch(r"\d{4}", txt[0]):               # world cup layout: year | date | game
            year, dtxt, extra = int(txt[0]), txt[1], txt[2]
            dm = re.match(r"(?:([A-Za-z]{3}) )?(\d{1,2})$", dtxt)
            if dm.group(1):
                month = MONTHS[dm.group(1).lower()]
            date = mkdate(year, month, dm.group(2))
            lab = (group + " " + label).strip()
            if not extra.startswith("Game") and extra.lower() not in lab.lower():
                lab = (lab + " " + extra).strip()          # 'Quarter Final', 'Semi Final', 'Final' in the game column
        else:                                             # league layout: comp | date | 'Thu 7:30pm'
            dm = re.match(r"(?:([A-Za-z]{3}) )?(\d{1,2})$", txt[1])
            if dm.group(1):
                month = MONTHS[dm.group(1).lower()]
            wd = txt[2][:3].lower()
            cands = [mkdate(yy, month, dm.group(2)) for yy in (season, season + 1)]
            ok = [c for c in cands if DOW[datetime.date.fromisoformat(c).weekday()] == wd]
            date = ok[0] if ok else cands[0]
            if len(ok) != 1:
                problems.append(dict(kind="PARSE_NOTE_WEEKDAY", scope=scope, date=date, source_a=sid,
                                     a="match %s" % mid, source_b="", b="weekday '%s' fits %d candidate years"
                                     % (wd, len(ok))))
            extra, lab = txt[2], label
        ll = re.sub(r"^finals\b", "", lab.lower()).strip()
        if "quarter" in ll:
            stage = "QF" if scope.endswith("World Cup") else "PLAYOFF"
        elif "semi" in ll:
            stage = "SF" if scope.endswith("World Cup") else "PLAYOFF"
        elif "grand final" in ll or ll in ("final", "final final") or ll.endswith("- final"):
            stage = "FINAL"
        elif "final" in ll:
            stage = "PLAYOFF"
        elif scope.endswith("World Cup"):
            stage = "GROUP"
        else:
            stage = "REG"
        add(scope, season, date, t1, t2, s1, s2, stage, endpoint, sid,
            "%s#matches/%s | %s | %s | %s v %s" % (fn, mid, lab, extra, slugs[0], slugs[1]))


# ----------------------------------------------------------------------------------------- GitHub tables
def gh_useless():
    for comp, scope, years in (("nrl", "Rugby League/NRL", (2012, 2013, 2014)),
                               ("nrlw", "Rugby League/NRLW", (2018, 2019, 2020, 2021))):
        fn = "gh_uselessnrlstats/%s_match_data.csv" % comp
        for r in csv.DictReader(open(os.path.join(RAW, fn), encoding="utf-8")):
            cm = re.fullmatch(r"(NRLW?) (\d{4})", r["competition_year"])
            if not cm or cm.group(1) != comp.upper() or int(cm.group(2)) not in years:
                continue
            cy = cm.groups()
            if not (r["home_team_score"].isdigit() and r["away_team_score"].isdigit()):
                continue
            rl = r["round"].lower()
            stage = "FINAL" if "grand final" in rl else ("PLAYOFF" if "final" in rl else "REG")
            add(scope, cy[1], r["date"], r["home_team"], r["away_team"], r["home_team_score"], r["away_team_score"],
                stage, "FINAL_INCL_OT", "gh_uselessnrlstats", "%s#match_id=%s | %s" % (fn, r["match_id"], r["round"]))


def gh_intl():
    fn = "gh_intl_rugby_results/results.csv"
    for i, r in enumerate(csv.DictReader(open(os.path.join(RAW, fn), encoding="utf-8")), start=2):
        if {r["home_team"], r["away_team"]} != {"Australia", "New Zealand"}:
            continue
        if r["world_cup"] == "True":
            continue                                     # the 2015 World Cup final is not a Bledisloe Cup match
        add("Rugby Union/Bledisloe Cup", r["date"][:4], r["date"], r["home_team"], r["away_team"], r["home_score"],
            r["away_score"], "", "FT_REG", "gh_intl_rugby_results",
            "%s#line=%d | %s | %s, %s" % (fn, i, r["competition"], r["stadium"], r["city"]),
            neutral="1" if r["neutral"] == "True" else "0")


# ----------------------------------------------------------------------------------------- Wikipedia
AFLW_CODES = {"Ade": "Adelaide", "Bri": "Brisbane", "Car": "Carlton", "Col": "Collingwood", "Fre": "Fremantle",
              "GC": "Gold Coast", "GWS": "Greater Western Sydney", "Gee": "Geelong", "Mel": "Melbourne",
              "NM": "North Melbourne", "Ric": "Richmond", "StK": "St Kilda", "WB": "Western Bulldogs",
              "WC": "West Coast"}


def wiki_aflw():
    for y in (2017, 2018, 2019, 2020):
        fn = "wikipedia_aflw/%d_AFL_Women_s_season.wikitext" % y
        t = strip_comments(rd(os.path.join(RAW, fn)))
        heads = [(p, params(b)[0].get("title", "")) for p, b in find_templates(t, {"aflgameheader"})]
        for p, b in find_templates(t, {"aflgame"}):
            named, pos = params(b)
            title = [x for q, x in heads if q < p][-1]
            date, wd = parse_day_month(pos[0], y)
            c1 = re.search(r"\{\{AFLW\|([^}|]+)", pos[1]); c2 = re.search(r"\{\{AFLW\|([^}|]+)", pos[4])
            m1 = re.search(r"\((\d+)\)", pos[2]); m2 = re.search(r"\((\d+)\)", pos[5])
            if not (date and c1 and c2 and m1 and m2):
                problems.append(dict(kind="PARSE_NOTE", scope="Australian Football/AFLW", date=str(y),
                                     source_a="wikipedia_aflw", a=b[:120], source_b="", b="row not parsed"))
                continue
            check_weekday(date, wd, "wikipedia_aflw", fn + " " + pos[0])
            tl = title.lower()
            stage = "REG" if tl.startswith("round") else ("FINAL" if "grand final" in tl else "PLAYOFF")
            add("Australian Football/AFLW", y, date, AFLW_CODES[c1.group(1).strip()], AFLW_CODES[c2.group(1).strip()],
                m1.group(1), m2.group(1), stage, "FT_REG" if stage == "REG" else "UNKNOWN_ET", "wikipedia_aflw",
                "%s | %s | %s %s | venue=%s" % (fn, title, plain(pos[2]), plain(pos[5]), plain(pos[6])))


NPC_TEAMS = ["Auckland", "Bay of Plenty", "Canterbury", "Counties Manukau", "Hawke's Bay", "Manawatu",
             "North Harbour", "Northland", "Otago", "Southland", "Taranaki", "Tasman", "Waikato", "Wellington"]


def npc_key(s):
    s = s.replace("\u2019", "'").replace("ū", "u").strip().lower()
    hits = [t for t in NPC_TEAMS if s.startswith(t.lower())]
    return max(hits, key=len) if hits else None


def wiki_npc():
    for fn in sorted(glob.glob(os.path.join(RAW, "wikipedia_npc", "*.wikitext"))):
        rel = "wikipedia_npc/" + os.path.basename(fn)
        y = int(os.path.basename(fn)[:4])
        t = strip_comments(rd(fn))
        hs = headings(t)
        for p, b in find_templates(t, {"rugbybox", "rugbybox collapsible"}):
            named, _ = params(b)
            path = section_path(hs, p)
            if path and path[0] == "Ranfurly Shield":
                continue                                  # pre-season shield challenges are not NPC matches
            date, wd = parse_day_month(named.get("date", ""), y)
            sc = parse_score(named.get("score", ""))
            names = []
            for k in ("home", "away"):
                raw = named.get(k, "")
                lm = re.search(r"\[\[([^\]|]*)(?:\|([^\]]*))?\]\]", raw)
                target = lm.group(1) if lm else plain(raw)
                label = (lm.group(2) or lm.group(1)) if lm else plain(raw)
                kt, kl = npc_key(target), npc_key(label)
                if kt != kl:
                    problems.append(dict(kind="LINK_LABEL_MISMATCH", scope="Rugby Union/NPC", date=date or "",
                                         source_a="wikipedia_npc", a="%s %s link target: %s" % (rel, k, target),
                                         source_b="wikipedia_npc", b="link label: %s (row written with the link "
                                         "target; label kept in source_ref)" % label))
                names.append((kt or plain(raw), label))
            if not (date and sc):
                problems.append(dict(kind="PARSE_NOTE", scope="Rugby Union/NPC", date=date or str(y),
                                     source_a="wikipedia_npc", a="%s %s v %s score=%s" % (rel, names[0][0],
                                     names[1][0], plain(named.get("score", ""))), source_b="", b="no date or score"))
                continue
            sect = " / ".join(path)
            if "Regular season" in path:
                stage, ep = "REG", "FT_REG"
            else:
                stage = "FINAL" if "Finals" in path else "PLAYOFF"
                ep = "AET" if sc[2] else "UNKNOWN_ET"
            add("Rugby Union/NPC", y, date, names[0][0], names[1][0], sc[0], sc[1], stage, ep, "wikipedia_npc",
                "%s | %s | labels=%s v %s" % (rel, sect, names[0][1], names[1][1]))


def wiki_bledisloe():
    fn = "wikipedia_bledisloe/Bledisloe_Cup.wikitext"
    t = strip_comments(rd(os.path.join(RAW, fn)))
    seg = t[t.find("==Results=="):t.find("==Matches and statistics==")]
    year = None
    for cells in wiki_rows(seg):
        c = [plain(x) for x in cells]
        if c and re.fullmatch(r"\d{4}", c[0]):
            year = int(c[0]); c = c[1:]; cells = cells[1:]
        if year is None or year < 2011 or len(c) < 5:
            continue
        m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]+)", c[0])
        if not m:
            continue
        teams = [re.search(r"\{\{ru(?:-rt)?\|([^}|]+)", x, flags=re.I) for x in cells[2:5]]
        sc = parse_score(cells[3])
        if not (teams[0] and teams[2] and sc):
            problems.append(dict(kind="PARSE_NOTE", scope="Rugby Union/Bledisloe Cup", date=str(year),
                                 source_a="wikipedia_bledisloe", a=" | ".join(c[:5]), source_b="", b="row not parsed"))
            continue
        add("Rugby Union/Bledisloe Cup", year, mkdate(year, MONTHS[m.group(2)[:3].lower()], m.group(1)),
            teams[0].group(1).strip(), teams[2].group(1).strip(), sc[0], sc[1], "", "FT_REG", "wikipedia_bledisloe",
            "%s#Results | %s" % (fn, c[1]))


def wiki_bledisloe_boxes():
    """NZ v AUS boxes on the Rugby Championship / Tri Nations / 2026 pages: used for comparison only."""
    out = []
    RU = {"AUS": "Australia", "NZL": "New Zealand", "NZ": "New Zealand", "AUSTRALIA": "Australia",
          "NEW ZEALAND": "New Zealand"}
    for fn in sorted(glob.glob(os.path.join(RAW, "wikipedia_bledisloe", "*.wikitext"))):
        base = os.path.basename(fn)
        if not base[:4].isdigit():
            continue
        t = strip_comments(rd(fn))
        for p, b in find_templates(t, {"rugbybox", "rugbybox collapsible"}):
            named, _ = params(b)
            tt = []
            for k in (("team1", "home"), ("team2", "away")):
                raw = named.get(k[0], named.get(k[1], ""))
                m = re.search(r"\{\{ru(?:-rt)?\|([^}|]+)", raw, flags=re.I)
                tt.append(RU.get(m.group(1).strip().upper()) if m else None)
            if set(tt) != {"Australia", "New Zealand"}:
                continue
            date, _ = parse_day_month(named.get("date", ""), int(base[:4]))
            sc = parse_score(named.get("score", ""))
            if date and sc:
                out.append(dict(date=date, home=tt[0], away=tt[1], home_score=str(sc[0]), away_score=str(sc[1]),
                                source_id="wikipedia_bledisloe(match boxes)", source_ref=base))
    return out


NRL_KEYS = [("souths", ["south sydney", "souths", "rabbitohs"]), ("broncos", ["brisbane"]), ("raiders", ["canberra"]),
            ("bulldogs", ["canterbury", "bulldogs"]), ("sharks", ["cronulla", "sharks"]), ("titans", ["gold coast"]),
            ("manly", ["manly"]), ("storm", ["melbourne"]), ("knights", ["newcastle"]),
            ("cowboys", ["north q", "cowboys"]), ("eels", ["parramatta"]), ("panthers", ["penrith"]),
            ("dragons", ["st geo", "st. geo", "dragons", "illawarra"]), ("warriors", ["warriors"]),
            ("tigers", ["tigers"]), ("roosters", ["roosters", "sydney"])]


def nrl_key(s):
    s = s.lower()
    for k, subs in NRL_KEYS:
        if any(x in s for x in subs):
            return k
    return s


def wiki_league_tables(fn, scope, sid, y, force_stage=None):
    """Round tables (Home | Score | Away | Date ...) and rugbyleaguebox finals on NRL/NRLW results pages."""
    t = strip_comments(rd(os.path.join(RAW, fn)))
    if force_stage:
        # grand final page: only the labelled scoreboard section (the page also lists curtain-raiser games)
        m = re.search(r"<section begin=\"?scoreboard\"?\s*/>(.*?)<section end=\"?scoreboard\"?\s*/>", t, flags=re.S)
        t = m.group(1) if m else ""
    hs = headings(t)
    seen = 0
    for tm in re.finditer(r"^\{\|.*?^\|\}", t, flags=re.S | re.M):
        tab = tm.group(0)
        if not re.search(r"!\s*[^\n]*\|\s*Home|!\s*Home", tab):
            continue
        path = section_path(hs, tm.start())
        for cells in wiki_rows(tab):
            if len(cells) < 4:
                continue
            sc = parse_score(cells[1])
            date, wd = parse_day_month(cells[3], y)
            home, away = plain(cells[0]), plain(cells[2])
            if not sc or not date:
                if home and away and "bye" not in home.lower():
                    problems.append(dict(kind="PARSE_NOTE", scope=scope, date=date or str(y), source_a=sid,
                                         a="%s | %s v %s | %s | %s" % (fn, home, away, plain(cells[1]),
                                         plain(cells[3])), source_b="", b="no date or score in the table row"))
                continue
            check_weekday(date, wd, sid, fn + " " + plain(cells[3]))
            add(scope, y, date, home, away, sc[0], sc[1], "REG", "FINAL_INCL_OT", sid,
                "%s | %s" % (fn, " / ".join(path)))
            seen += 1
    for p, b in find_templates(t, {"rugbyleaguebox"}):
        named, _ = params(b)
        path = section_path(hs, p)
        date, wd = parse_day_month(named.get("date", ""), y)
        sc = parse_score(named.get("score", ""))
        home, away = plain(named.get("team1", "")), plain(named.get("team2", ""))
        if not (date and sc and home and away):
            problems.append(dict(kind="PARSE_NOTE", scope=scope, date=date or str(y), source_a=sid,
                                 a="%s | %s v %s" % (fn, home, away), source_b="", b="box without date or score"))
            continue
        check_weekday(date, wd, sid, fn + " " + plain(named.get("date", "")))
        lab = (plain(named.get("event", "")) + " " + " / ".join(path)).lower()
        if force_stage:
            stage = force_stage
        elif "grand final" in lab:
            stage = "FINAL"
        elif "final" in lab:
            stage = "PLAYOFF"
        else:
            stage = "REG"
        add(scope, y, date, home, away, sc[0], sc[1], stage, "FINAL_INCL_OT", sid,
            "%s | %s %s" % (fn, plain(named.get("event", "")), " / ".join(path)))


RL_CODES = {"AUS": "Australia", "ENG": "England", "FIJ": "Fiji", "FRA": "France", "IRE": "Ireland", "ITA": "Italy",
            "NZL": "New Zealand", "NZ": "New Zealand", "PNG": "Papua New Guinea", "SAM": "Samoa", "SCO": "Scotland",
            "TON": "Tonga", "USA": "United States", "WAL": "Wales", "COK": "Cook Islands", "LBN": "Lebanon",
            "LIB": "Lebanon", "JAM": "Jamaica", "GRE": "Greece", "NIU": "Niue", "MLT": "Malta"}
RL_NAMES = {v.upper(): v for v in RL_CODES.values()}
RL_NAMES["MALTA"] = "Malta"


def rl_team(raw):
    m = re.search(r"\{\{\s*rl(?:-rt)?\s*\|\s*([^}|]+)", raw, flags=re.I)
    if not m:
        return None
    c = m.group(1).strip().upper()
    return RL_CODES.get(c) or RL_NAMES.get(c)


def wiki_rlwc():
    # edition label -> (calendar year of play, page-name prefixes)
    editions = {"2013": (2013, ["2013_Rugby_League_World_Cup"]), "2017": (2017, ["2017_Rugby_League_World_Cup"]),
                "2021": (2022, ["2021_Men_s_Rugby_League_World_Cup", "2021_Rugby_League_World_Cup"]),
                "2026": (2026, ["2026_Men_s_Rugby_League_World_Cup", "2026_Rugby_League_World_Cup"])}
    for ed, (year, prefs) in editions.items():
        seen = {}
        files = sorted(f for f in glob.glob(os.path.join(RAW, "wikipedia_rlwc", "*.wikitext"))
                       if any(os.path.basename(f).startswith(p) for p in prefs))
        # sub-pages first so that the row keeps the most specific page reference
        files.sort(key=lambda f: (os.path.basename(f) in [p + ".wikitext" for p in prefs], f))
        for f in files:
            rel = "wikipedia_rlwc/" + os.path.basename(f)
            t = strip_comments(rd(f))
            hs = headings(t)
            for p, b in find_templates(t, {"rugbyleaguebox"}):
                named, _ = params(b)
                path = section_path(hs, p)
                pl = " / ".join(path).lower()
                if "warm" in pl or "friendl" in pl or "pre-tournament" in pl or "qualif" in pl:
                    continue
                h, a = rl_team(named.get("team1", "")), rl_team(named.get("team2", ""))
                if not (h and a):
                    continue                              # club or representative side: a warm-up, not the cup
                date, wd = parse_day_month(named.get("date", ""), year)
                sc = parse_score(named.get("score", ""))
                if not (date and sc):
                    problems.append(dict(kind="PARSE_NOTE", scope="Rugby League/Men's Rugby League World Cup",
                                         date=date or str(year), source_a="wikipedia_rlwc", a="%s | %s v %s" %
                                         (rel, h, a), source_b="", b="box without date or score"))
                    continue
                key = (date, h, a)
                if key in seen:
                    if seen[key] != (sc[0], sc[1]):
                        problems.append(dict(kind="SAME_SOURCE_PAGES_DISAGREE", scope="Rugby League/Men's Rugby "
                                             "League World Cup", date=date, source_a="wikipedia_rlwc",
                                             a="%s %s v %s %s-%s" % (rel, h, a, sc[0], sc[1]),
                                             source_b="wikipedia_rlwc", b="earlier page %s-%s" % seen[key]))
                    continue
                seen[key] = (sc[0], sc[1])
                base = os.path.basename(f).lower()
                if base.endswith("_final.wikitext"):
                    stage = "FINAL"
                elif "knockout" in base or "knockout" in pl or "final" in pl:
                    last = path[-1].lower() if path else ""
                    if "quarter" in pl:
                        stage = "QF"
                    elif "semi" in pl:
                        stage = "SF"
                    elif re.search(r"\bfinal\b", last) or last.endswith(" vs " + a.lower()) and "final" in pl:
                        stage = "FINAL"
                    else:
                        stage = "PLAYOFF"
                else:
                    stage = "GROUP"
                add("Rugby League/Men's Rugby League World Cup", ed, date, h, a, sc[0], sc[1], stage,
                    "FINAL_INCL_OT", "wikipedia_rlwc", "%s | %s" % (rel, " / ".join(path)))


# ----------------------------------------------------------------------------------------- cross-checks
def comp_key(scope, name):
    n = name.lower().replace("\u2019", "'").strip()
    if scope in ("Rugby League/NRL", "Rugby League/NRLW"):
        return nrl_key(n.replace("(w)", ""))
    if scope == "Australian Football/AFL":
        return {"gw sydney": "greater western sydney", "footscray": "western bulldogs",
                "kangaroos": "north melbourne"}.get(n, n)
    return {"usa": "united states"}.get(n, n)


def crosscheck(rows, extra):
    conflicts, summary = [], []
    by = defaultdict(lambda: defaultdict(list))
    for r in rows + extra:
        by[r.get("scope", "Rugby Union/Bledisloe Cup")][r["source_id"]].append(r)
    for scope in sorted(by):
        sids = sorted(by[scope])
        for i in range(len(sids)):
            for j in range(i + 1, len(sids)):
                A, B = by[scope][sids[i]], by[scope][sids[j]]
                years = sorted({r["date"][:4] for r in A} & {r["date"][:4] for r in B})
                for y in years:
                    a = [r for r in A if r["date"][:4] == y]; b = [r for r in B if r["date"][:4] == y]

                    def k(r):
                        return (r["date"], frozenset((comp_key(scope, r["home"]), comp_key(scope, r["away"]))))
                    bi = defaultdict(list)
                    for r in b:
                        bi[k(r)].append(r)
                    agree = disagree = 0
                    unmatched_a, used = [], set()
                    for r in a:
                        c = bi.get(k(r))
                        if not c:
                            unmatched_a.append(r); continue
                        o = c[0]; used.add(id(o))
                        same_order = comp_key(scope, r["home"]) == comp_key(scope, o["home"])
                        sa = (r["home_score"], r["away_score"])
                        sb = (o["home_score"], o["away_score"]) if same_order else (o["away_score"], o["home_score"])
                        if sa == sb and same_order:
                            agree += 1
                        else:
                            disagree += 1
                            conflicts.append(dict(kind="SCORE_DIFF" if sa != sb else "HOME_AWAY_ORDER_DIFF",
                                                  scope=scope, date=r["date"], source_a=r["source_id"],
                                                  a="%s %s-%s %s" % (r["home"], r["home_score"], r["away_score"],
                                                  r["away"]), source_b=o["source_id"],
                                                  b="%s %s-%s %s" % (o["home"], o["home_score"], o["away_score"],
                                                  o["away"])))
                    unmatched_b = [r for r in b if id(r) not in used]
                    # same teams and score one day apart = date disagreement
                    for r in list(unmatched_a):
                        for o in list(unmatched_b):
                            d = abs((datetime.date.fromisoformat(r["date"]) -
                                     datetime.date.fromisoformat(o["date"])).days)
                            if d <= 2 and k(r)[1] == k(o)[1]:
                                conflicts.append(dict(kind="DATE_DIFF", scope=scope, date=r["date"],
                                                      source_a=r["source_id"], a="%s %s %s-%s %s" % (r["date"],
                                                      r["home"], r["home_score"], r["away_score"], r["away"]),
                                                      source_b=o["source_id"], b="%s %s %s-%s %s" % (o["date"],
                                                      o["home"], o["home_score"], o["away_score"], o["away"])))
                                unmatched_a.remove(r); unmatched_b.remove(o); disagree += 1
                                break
                    if sids[j].endswith("(match boxes)"):
                        unmatched_a = []      # the boxes cover only the Rugby Championship tests, by design
                    for r, (sa_, sb_) in [(r, (r["source_id"], sids[j])) for r in unmatched_a] + \
                                         [(r, (r["source_id"], sids[i])) for r in unmatched_b]:
                        conflicts.append(dict(kind="ONLY_IN_ONE_SOURCE", scope=scope, date=r["date"], source_a=sa_,
                                              a="%s %s-%s %s" % (r["home"], r["home_score"], r["away_score"],
                                              r["away"]), source_b=sb_, b="no row for this date and pair"))
                    summary.append(dict(scope=scope, year=y, source_a=sids[i], source_b=sids[j], rows_a=len(a),
                                        rows_b=len(b), agree=agree, disagree=disagree,
                                        only_a=len(unmatched_a), only_b=len(unmatched_b)))
    return conflicts, summary


# ----------------------------------------------------------------------------------------- sources.csv
SRC_META = {
    "squiggle_afl": ("Squiggle API (api.squiggle.com.au)", "TERMS_OF_SITE", "original",
                     "AFL games feed by year; score, teams, local start time, round, finals flag"),
    "afltables_afl": ("AFL Tables (afltables.com)", "TERMS_OF_SITE", "original",
                      "season page with every game: quarter-by-quarter scores, date, venue"),
    "rlp_nrl": ("Rugby League Project (rugbyleagueproject.org)", "TERMS_OF_SITE", "original",
                "NRL season results page; robots.txt allows /seasons/ pages, query strings not used"),
    "rlp_nrlw": ("Rugby League Project (rugbyleagueproject.org)", "TERMS_OF_SITE", "original",
                 "NRLW season results page"),
    "rlp_rlwc": ("Rugby League Project (rugbyleagueproject.org)", "TERMS_OF_SITE", "original",
                 "men's World Cup results page per tournament"),
    "gh_uselessnrlstats": ("GitHub uselessnrlstats/uselessnrlstats", "NONE_STATED", "workaround",
                           "cleaned match table; README says it is scraped from Rugby League Project, so it is "
                           "NOT independent of rlp_*"),
    "gh_intl_rugby_results": ("GitHub parker-torgersen/Rugby-Statistics-App", "NONE_STATED", "workaround",
                              "international rugby union results 1871-2024; origin of the table not stated"),
    "wikipedia_aflw": ("English Wikipedia", "CC BY-SA 4.0", "secondary", "AFL Women's season pages 2017-2020"),
    "wikipedia_npc": ("English Wikipedia", "CC BY-SA 4.0", "secondary", "ITM Cup / Mitre 10 Cup season pages"),
    "wikipedia_bledisloe": ("English Wikipedia", "CC BY-SA 4.0", "secondary",
                            "Bledisloe Cup results table; Rugby Championship pages used for comparison"),
    "wikipedia_nrl": ("English Wikipedia", "CC BY-SA 4.0", "secondary", "NRL season results pages 2012-2014"),
    "wikipedia_nrlw": ("English Wikipedia", "CC BY-SA 4.0", "secondary", "NRL Women's season results pages"),
    "wikipedia_rlwc": ("English Wikipedia", "CC BY-SA 4.0", "secondary", "Rugby League World Cup pages"),
    "wikipedia_supersevens": ("English Wikipedia", "CC BY-SA 4.0", "secondary",
                              "competition overview only: no match results on the page; nothing normalised"),
}


def write_sources():
    rec = list(csv.DictReader(open(os.path.join(RAW, "receipts.csv"), encoding="utf-8")))
    out = []
    for r in rec:
        if r["http_status"] != "200":
            continue
        p = os.path.join(RAW, r["source_id"], r["file"])
        body = open(p, "rb").read()
        prov, lic, typ, note = SRC_META[r["source_id"]]
        tag = ""
        m = re.search(r"raw\.githubusercontent\.com/[^/]+/[^/]+/([0-9a-f]{40})/", r["url"])
        if m:
            tag = m.group(1)
        out.append([r["source_id"], prov, r["url"], tag, r["file"], len(body), hashlib.sha256(body).hexdigest(),
                    r["retrieved_utc"], lic, typ, note])
    out.sort()
    with open(os.path.join(HERE, "sources.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["source_id", "provider", "repo_or_url", "commit_or_tag", "file", "bytes", "sha256",
                    "retrieved_utc", "licence", "source_type", "notes"])
        w.writerows(out)


# ----------------------------------------------------------------------------------------- main
def main():
    afl_squiggle()
    afl_afltables()
    for y in (2012, 2013, 2014):
        rlp("rlp_nrl/nrl-%d_results.html" % y, "Rugby League/NRL", "rlp_nrl", y)
        wiki_league_tables("wikipedia_nrl/%d_NRL_season_results.wikitext" % y, "Rugby League/NRL", "wikipedia_nrl", y)
        # the season page for some years only transcludes the grand final box from its own page
        has_gf = any(r["source_id"] == "wikipedia_nrl" and r["season"] == str(y) and r["stage"] == "FINAL"
                     for r in rows)
        gf = "wikipedia_nrl/%d_NRL_Grand_Final.wikitext" % y
        if not has_gf and os.path.exists(os.path.join(RAW, gf)):
            wiki_league_tables(gf, "Rugby League/NRL", "wikipedia_nrl", y, force_stage="FINAL")
    for y in (2018, 2019, 2020, 2021):
        rlp("rlp_nrlw/nrlw-%d_results.html" % y, "Rugby League/NRLW", "rlp_nrlw", y)
    for y in (2018, 2019, 2020):
        wiki_league_tables("wikipedia_nrlw/%d_NRL_Women_s_season_results.wikitext" % y, "Rugby League/NRLW",
                           "wikipedia_nrlw", y)
    for y in (2013, 2017, 2022, 2026):
        rlp("rlp_rlwc/world-cup-%d_results.html" % y, "Rugby League/Men's Rugby League World Cup", "rlp_rlwc",
            {2022: 2021}.get(y, y))
    wiki_rlwc()
    gh_useless()
    gh_intl()
    wiki_aflw()
    wiki_npc()
    wiki_bledisloe()

    # keep only rows in the window and in a gap year of their scope; count what is set aside
    kept, aside = [], Counter()
    for r in rows:
        if not (WIN_LO <= r["date"] <= WIN_HI):
            aside[(r["scope"], r["source_id"], "outside window")] += 1
        elif int(r["date"][:4]) not in GAP_YEARS[r["scope"]]:
            aside[(r["scope"], r["source_id"], "calendar year %s is not a gap year" % r["date"][:4])] += 1
        else:
            kept.append(r)
    kept.sort(key=lambda r: (r["scope"], r["source_id"], r["date"], r["home"], r["away"]))

    # checks 1-3
    seen = Counter((r["scope"], r["date"], r["home"], r["away"], r["source_id"]) for r in kept)
    dups = [k for k, v in seen.items() if v > 1]
    bad = [r for r in kept if not (r["home_score"].isdigit() and r["away_score"].isdigit())]
    print("rows kept", len(kept), "| duplicates", len(dups), "| non-numeric scores", len(bad))
    for d in dups[:20]:
        print("  DUP", d)
    for k, v in sorted(aside.items()):
        print("  set aside:", k, v)

    with open(os.path.join(OUT, "matches.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        w.writeheader(); w.writerows(kept)

    cov = defaultdict(list)
    for r in kept:
        cov[(r["scope"], r["date"][:4], r["source_id"])].append(r)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["scope", "year", "source_id", "rows", "first_date", "last_date", "endpoint_mix"])
        for k in sorted(cov):
            v = cov[k]
            mix = ";".join("%s=%d" % kv for kv in sorted(Counter(r["endpoint"] for r in v).items()))
            w.writerow(list(k) + [len(v), min(r["date"] for r in v), max(r["date"] for r in v), mix])

    extra = [dict(r, scope="Rugby Union/Bledisloe Cup") for r in wiki_bledisloe_boxes()
             if int(r["date"][:4]) in GAP_YEARS["Rugby Union/Bledisloe Cup"] and r["date"] >= WIN_LO]
    conflicts, summary = crosscheck(kept, extra)
    allc = conflicts + [p for p in problems]
    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "scope", "date", "source_a", "a", "source_b", "b"],
                           lineterminator="\n")
        w.writeheader()
        for c in sorted(allc, key=lambda c: (c["scope"], c["date"], c["kind"], c["source_a"], c["a"])):
            w.writerow(c)
    with open(os.path.join(HERE, "crosscheck.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["scope", "year", "source_a", "source_b", "rows_a", "rows_b", "agree",
                                          "disagree", "only_a", "only_b"], lineterminator="\n")
        w.writeheader(); w.writerows(summary)
    write_sources()
    print("conflict rows", len(conflicts), "| parse notes", len(problems))
    return 1 if (dups or bad) else 0


if __name__ == "__main__":
    sys.exit(main())
