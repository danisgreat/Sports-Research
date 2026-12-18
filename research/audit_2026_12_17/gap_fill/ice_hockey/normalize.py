#!/usr/bin/env python3
"""Ice hockey gap-fill normaliser, 17 December 2026.   Run:  python3 -I normalize.py

raw/<source_id>/...  ->  matches.csv, undated.csv, extra_not_in_gaps.csv, doubleheader_second_games.csv  (private folder)
                     ->  coverage.csv, conflicts.csv, crosscheck.csv       (this folder)
Deterministic: reads only the cached raw files, never the network. Nothing is invented: a game with no
score or no exact date is skipped (or sent to undated.csv). No odds/prices exist in any raw file read here.

Endpoint labels (what home_score/away_score mean):
  FINAL_REG            game ended in 60 minutes
  FINAL_INCL_OT        final score, decided in overtime (overtime goal included)
  FINAL_INCL_SO        final score, decided by shootout (the winner is credited one extra goal)
  FINAL_INCL_OT_OR_SO  Liiga before 2014-15: source says only "ended in extended time", shootouts not separated
  AWARDED              hokej.cz "Kontumace": result awarded by the league, not the score played
"""
import csv, glob, json, os, re, sys, collections, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/ice_hockey")
RAW = os.path.join(BASE, "raw")
WIN_LO, WIN_HI = "2011-12-16", "2026-12-15"
HEADER = ["scope", "sport", "season", "date", "home", "away", "home_score", "away_score", "neutral", "stage",
          "endpoint", "source_id", "source_ref"]

# Missing calendar years per scope, copied from GAPS.csv (Ice Hockey rows). Only these scope-years are written.
ALL = list(range(2011, 2027))
GAPS = {
    "Ice Hockey/AHL": list(range(2011, 2022)),
    "Ice Hockey/AIHL Goodall Cup": ALL,
    "Ice Hockey/Czech Extraliga": list(range(2011, 2020)),
    "Ice Hockey/Czech U20 Extraliga": ALL,
    "Ice Hockey/Denmark Metal Ligaen": list(range(2011, 2020)),
    "Ice Hockey/Finland U20 SM-sarja": ALL,
    "Ice Hockey/HockeyAllsvenskan": list(range(2011, 2020)),
    "Ice Hockey/Jastar Hokei Ligasy": ALL,
    "Ice Hockey/Kazakhstan Pro Hokei Ligasy": ALL,
    "Ice Hockey/Latvia Premjerliga": ALL,
    "Ice Hockey/Liiga": list(range(2011, 2020)),
    "Ice Hockey/NHL Preseason": ALL,
    "Ice Hockey/SHL": list(range(2011, 2020)),
}
rows, undated, extra, skipped = [], [], [], collections.Counter()


def add(scope, season, date, home, away, hs, as_, neutral, stage, endpoint, sid, ref, target=None):
    r = [scope, "Ice Hockey", season, date, home, away, int(hs), int(as_), neutral, stage, endpoint, sid, ref]
    (rows if target is None else target).append(r)


# ------------------------------------------------------------------ NHL preseason
def norm_nhl():
    sid, seen = "nhl_api_web", {}
    for f in sorted(glob.glob(os.path.join(RAW, sid, "schedule_*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        for wk in d.get("gameWeek", []):
            for g in wk.get("games", []):
                if g.get("gameType") == 1:
                    seen[g["id"]] = (wk["date"], g)

    def name(t):
        place = (t.get("placeName") or {}).get("default", "")
        common = (t.get("commonName") or {}).get("default", "")
        return common if (not place or place.lower() in common.lower()) else (place + " " + common)

    for gid in sorted(seen):
        date, g = seen[gid]
        if g.get("gameState") not in ("FINAL", "OFF") or "score" not in g["homeTeam"] or "score" not in g["awayTeam"]:
            skipped["nhl_not_played_%s" % g.get("gameScheduleState")] += 1
            continue
        last = (g.get("gameOutcome") or {}).get("lastPeriodType")
        ep = {"REG": "FINAL_REG", "OT": "FINAL_INCL_OT", "SO": "FINAL_INCL_SO"}.get(last)
        if ep is None:
            skipped["nhl_no_outcome"] += 1
            continue
        s = str(g["season"])
        ref = "gameId=%d" % gid
        if g["homeTeam"].get("homeSplitSquad") or g["awayTeam"].get("awaySplitSquad"):
            ref += " | split_squad"
        add("Ice Hockey/NHL Preseason", "%s-%s" % (s[:4], s[6:]), date, name(g["homeTeam"]), name(g["awayTeam"]),
            g["homeTeam"]["score"], g["awayTeam"]["score"], 1 if g.get("neutralSite") else 0, "PRESEASON", ep, sid, ref)


# ------------------------------------------------------------------ Liiga
def norm_liiga():
    sid, seen = "liiga_api_v2", set()
    for f in sorted(glob.glob(os.path.join(RAW, sid, "games_*.json"))):
        tour = re.search(r"games_(\w+?)_\d+\.json", f).group(1)
        if tour not in ("runkosarja", "playoffs"):
            continue
        for g in json.load(open(f, encoding="utf-8")):
            key = (g["season"], g["id"], tour)
            if key in seen:
                continue
            seen.add(key)
            if not g.get("ended"):
                skipped["liiga_not_ended"] += 1
                continue
            local = g["homeTeam"].get("gameStartDateTime") or ""
            if not re.match(r"\d{4}-\d\d-\d\d", local):
                skipped["liiga_no_local_date"] += 1
                continue
            ft = g.get("finishedType")
            if ft == "ENDED_DURING_REGULAR_GAME_TIME":
                ep = "FINAL_REG"
            elif ft == "ENDED_DURING_WINNING_SHOT_COMPETITION":
                ep = "FINAL_INCL_SO"
            elif ft == "ENDED_DURING_EXTENDED_GAME_TIME":
                # before season 2015 the feed has no shootout type; playoffs never use shootouts
                ep = "FINAL_INCL_OT" if (g["season"] >= 2015 or tour == "playoffs") else "FINAL_INCL_OT_OR_SO"
            else:
                skipped["liiga_unknown_finish"] += 1
                continue
            add("Ice Hockey/Liiga", "%d-%02d" % (g["season"] - 1, g["season"] % 100), local[:10],
                g["homeTeam"]["teamName"], g["awayTeam"]["teamName"], g["homeTeam"]["goals"], g["awayTeam"]["goals"],
                0, "REG" if tour == "runkosarja" else "PLAYOFF", ep, sid, "season=%d id=%d" % (g["season"], g["id"]))


# ------------------------------------------------------------------ hokej.cz
def cz_stage(comp):
    c = comp.lower()
    if "baráž" in c:
        return None                      # promotion/relegation round with lower-league clubs: not this scope
    if "finále" in c or "závěrečný turnaj" in c:
        return "FINAL_TOURNAMENT"
    if "play off" in c and "o účast" not in c and "o play off" not in c and "o pořadí" not in c:
        return "PLAYOFF"
    if "o umístění" in c or "o udržení" in c or "o baráž" in c:
        return "PLACEMENT"
    if re.search(r"o účast v play off|o play off|o pořadí|ii\. část|iii|elj ii", c):
        return "REG_PHASE2"
    return "REG"


def norm_hokejcz(sid, scope):
    seen = set()
    for cf in sorted(glob.glob(os.path.join(RAW, sid, "season_*_competitions.json"))):
        s = int(re.search(r"season_(\d+)_", cf).group(1))
        for comp_id, comp in json.load(open(cf, encoding="utf-8")):
            stage = cz_stage(comp)
            p = os.path.join(RAW, sid, "season_%d_comp_%s.html" % (s, comp_id))
            if not os.path.exists(p):
                skipped[sid + "_missing_page"] += 1
                continue
            h = open(p, encoding="utf-8").read()
            for b in h.split('<div class="body-match">')[1:]:
                ids = re.findall(r'href="/zapas/(\d+)"', b)
                if not ids:
                    continue
                mid = ids[0]
                if stage is None:
                    skipped[sid + "_baraz_excluded"] += 1
                    continue
                sc = re.findall(r'<div class="match-score">\s*(\d+)\s*</div>', b)
                res = [re.sub(r"\s+", " ", x).strip() for x in re.findall(r'match-date__result">([^<]*)<', b)]
                tm = [re.sub(r"\s+", " ", x).strip() for x in re.findall(r'match-date__time">([^<]*)<', b)]
                if len(sc) != 2 or not res:
                    skipped[sid + "_no_result"] += 1
                    continue
                dm = next((re.match(r"(\d{1,2})\. (\d{1,2})\. (\d{4})", t) for t in tm if re.match(r"\d{1,2}\. \d", t)), None)
                if not dm:
                    skipped[sid + "_no_date"] += 1
                    continue
                date = "%04d-%02d-%02d" % (int(dm.group(3)), int(dm.group(2)), int(dm.group(1)))
                parts = re.split(r'class="match-team match-team--right"', b)
                left = parts[0]
                right = parts[1] if len(parts) > 1 else ""

                def team(seg):
                    a = re.findall(r'alt="([^"]+)" width="26"', seg)
                    n = re.findall(r'<h3 class="shortName">([^<]*)</h3>', seg)
                    return (a[0] if a else (n[0] if n else "")).strip()
                home, away = team(left), team(right)
                if not home or not away:
                    skipped[sid + "_no_team"] += 1
                    continue
                ep = {"Konec": "FINAL_REG", "Po prodloužení": "FINAL_INCL_OT", "Po nájezdech": "FINAL_INCL_SO",
                      "Kontumace": "AWARDED"}.get(res[0])
                if ep is None:
                    skipped[sid + "_status_" + res[0]] += 1
                    continue
                if mid in seen:
                    skipped[sid + "_dup_id"] += 1
                    continue
                seen.add(mid)
                ref = "zapas=%s | %s" % (mid, comp)
                if ep == "AWARDED" and len(res) > 1:
                    ref += " | periods_as_played=" + res[1]
                add(scope, "%d-%02d" % (s, (s + 1) % 100), date, home, away, sc[0], sc[1], 0, stage, ep, sid, ref)


# ------------------------------------------------------------------ Wikipedia (secondary)
MONTHS = {m: i + 1 for i, m in enumerate(
    "January February March April May June July August September October November December".split())}
SCORE = re.compile(r"^\s*(\d+)\s*[\u2013\u2014-]\s*(\d+)\s*(.*)$")
MRE = "|".join(MONTHS)


def txt(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def parse_date(s):
    m = re.search(r"(\d{1,2})\s+(%s)(?:\s+(\d{4}))?" % MRE, s)
    if m:
        return int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)) if m.group(3) else None
    m = re.search(r"(%s)\s+(\d{1,2})(?:,?\s+(\d{4}))?" % MRE, s)
    if m:
        return int(m.group(2)), MONTHS[m.group(1)], int(m.group(3)) if m.group(3) else None
    return None


def wiki_boxes(path):
    """One dict per IceHockeybox-style game table (first row: date | team1 | score | team2 | venue)."""
    import bs4
    soup = bs4.BeautifulSoup(open(path, encoding="utf-8"), "lxml")
    heads = {"h2": "", "h3": "", "h4": ""}
    for el in soup.find_all(["h2", "h3", "h4", "table"]):
        if el.name in heads:
            heads[el.name] = txt(el)
            if el.name == "h2":
                heads["h3"] = heads["h4"] = ""
            if el.name == "h3":
                heads["h4"] = ""
            continue
        cls = el.get("class") or []
        if not ("vevent" in cls or "mw-collapsible" in cls):
            continue
        tr = el.find("tr")
        if tr is None:
            continue
        cells = [txt(c) for c in tr.find_all(["td", "th"], recursive=False)]
        si = next((i for i, c in enumerate(cells) if i > 0 and SCORE.match(c)), None)
        if si is None or si < 2:
            continue
        d = parse_date(cells[0])
        if not d:
            continue
        m = SCORE.match(cells[si])
        before = [c for c in cells[1:si] if c]
        after = [c for c in cells[si + 1:] if c]
        marks = [c for c in before[1:] + after if re.fullmatch(r"\(?\s*(\d?OT|SO|GWS|PS|OT\d?|SD)\s*\)?", c, re.I)]
        after = [c for c in after if c not in marks]
        if not before or not after:
            continue
        yield dict(day=d[0], month=d[1], year=d[2], team1=before[0], team2=after[0], s1=int(m.group(1)),
                   s2=int(m.group(2)), extra=(m.group(3) + " " + " ".join(marks)).strip(),
                   venue=re.sub(r"\s*Attendance:.*$", "", after[1]) if len(after) > 1 else "",
                   h2=heads["h2"], h3=heads["h3"], h4=heads["h4"])


def wiki_endpoint(extra):
    e = extra.upper()
    if re.search(r"\b(SO|GWS|PS)\b", e):
        return "FINAL_INCL_SO"
    if re.search(r"\d?OT\d?\b", e):
        return "FINAL_INCL_OT"
    return "FINAL_REG"


def wp(name):
    return os.path.join(RAW, "wikipedia_en", name)


def norm_wiki_ahl():
    """Calder Cup playoff game boxes. The pages do not label home/away. Which side is the home club was
    checked per page against the venue column (see NOTES.md): 2012-2018 pages list the home club first,
    the 2019 page lists it second. The 2021 page (Pacific Division playoff) is mixed and is written as listed."""
    for y in list(range(2012, 2020)) + [2021]:
        p = wp("%d_Calder_Cup_playoffs.html" % y)
        if not os.path.exists(p):
            continue
        for i, b in enumerate(wiki_boxes(p), 1):
            date = "%04d-%02d-%02d" % (y, b["month"], b["day"])
            t1, t2, s1, s2 = b["team1"], b["team2"], b["s1"], b["s2"]
            ref = "%d Calder Cup playoffs #%d | %s | venue=%s" % (y, i, (b["h2"] + " / " + b["h3"]).strip(" /"), b["venue"])
            neutral = 0
            if y == 2019:
                t1, t2, s1, s2 = t2, t1, s2, s1
            if y == 2021:
                neutral = ""
                ref += " | home_as_listed_unverified"
            add("Ice Hockey/AHL", "%d-%02d" % (y - 1, y % 100), date, t1, t2, s1, s2, neutral, "PLAYOFF",
                wiki_endpoint(b["extra"]), "wikipedia_en", ref)


def norm_wiki_sweden():
    pages = [("2011-12_Elitserien_season.html", 2012), ("2012-13_Elitserien_season.html", 2013)] + \
            [("%d-%02d_SHL_season.html" % (y - 1, y % 100), y) for y in range(2014, 2020)]
    for name, y in pages:                       # SHL / Elitserien playoffs
        if not os.path.exists(wp(name)):
            continue
        for i, b in enumerate(wiki_boxes(wp(name)), 1):
            if b["h2"] != "Playoffs":
                skipped["wiki_shl_other_section"] += 1
                continue
            yy = b["year"] or y                 # playoff boxes are March-May of the season's second year
            if b["month"] > 6:
                skipped["wiki_shl_odd_month"] += 1
                continue
            add("Ice Hockey/SHL", name[:7], "%04d-%02d-%02d" % (yy, b["month"], b["day"]), b["team1"], b["team2"],
                b["s1"], b["s2"], 0, "PLAYOFF", wiki_endpoint(b["extra"]), "wikipedia_en",
                "%s #%d | %s | venue=%s" % (name[:-5], i, b["h3"], b["venue"]))
    for y in range(2012, 2020):                 # HockeyAllsvenskan post-season between HockeyAllsvenskan clubs
        name = "%d-%02d_HockeyAllsvenskan_season.html" % (y - 1, y % 100)
        if not os.path.exists(wp(name)):
            continue
        for i, b in enumerate(wiki_boxes(wp(name)), 1):
            h3 = b["h3"].lower()
            if not (h3 in ("finals", "hockeyallsvenskan finals", "playoff to the shl qualifiers")):
                skipped["wiki_ha_qualifier_excluded"] += 1      # SHL qualifiers / qualifiers to HockeyAllsvenskan
                continue
            add("Ice Hockey/HockeyAllsvenskan", name[:7], "%04d-%02d-%02d" % (b["year"] or y, b["month"], b["day"]),
                b["team1"], b["team2"], b["s1"], b["s2"], 0, "PLAYOFF", wiki_endpoint(b["extra"]), "wikipedia_en",
                "%s #%d | %s | venue=%s" % (name[:-5], i, b["h3"], b["venue"]))
    # 2011-12 page: "Playoff round" game log table (Round | Date | Home | Result | Away | Venue | Attendance)
    p = wp("2011-12_HockeyAllsvenskan_season.html")
    if os.path.exists(p):
        import bs4
        soup = bs4.BeautifulSoup(open(p, encoding="utf-8"), "lxml")
        for t in soup.find_all("table", class_="wikitable"):
            trs = t.find_all("tr")
            if [txt(c) for c in trs[0].find_all(["th", "td"])][:5] != ["Round", "Date", "Home", "Result", "Away"]:
                continue
            cur = None
            for n, tr in enumerate(trs[1:], 1):
                c = [txt(x) for x in tr.find_all(["th", "td"])]
                if len(c) >= 7:
                    cur = parse_date(c[1])
                    c = c[2:]
                if cur is None or len(c) < 3:
                    continue
                m = SCORE.match(c[1])
                if not m:
                    continue
                add("Ice Hockey/HockeyAllsvenskan", "2011-12", "2012-%02d-%02d" % (cur[1], cur[0]), c[0], c[2],
                    m.group(1), m.group(2), 0, "PLAYOFF_ROUND", wiki_endpoint(m.group(3)), "wikipedia_en",
                    "2011-12_HockeyAllsvenskan_season playoff round game log row %d | venue=%s" % (n, c[3] if len(c) > 3 else ""))


def norm_wiki_aihl():
    """Goodall Cup playoff boxes go to matches.csv. They are played at one finals venue, so `neutral` is left
    blank and home/away are simply the order the page lists. Regular-season tables (2012-2019 pages) are NOT the
    Goodall Cup scope: they go to extra_not_in_gaps.csv for whoever wants them."""
    import bs4
    for y in range(2012, 2026):
        p = wp("%d_AIHL_season.html" % y)
        if not os.path.exists(p):
            continue
        for i, b in enumerate(wiki_boxes(p), 1):
            if not b["h2"].lower().startswith("goodall cup"):
                skipped["wiki_aihl_other_box"] += 1
                continue
            st = b["h3"].upper().replace("-", "_").replace(" ", "_")
            add("Ice Hockey/AIHL Goodall Cup", str(y), "%04d-%02d-%02d" % (b["year"] or y, b["month"], b["day"]),
                b["team1"], b["team2"], b["s1"], b["s2"], "", st, wiki_endpoint(b["extra"]), "wikipedia_en",
                "%d_AIHL_season box %d | %s | venue=%s | order_as_listed" % (y, i, b["h3"], b["venue"]))
        soup = bs4.BeautifulSoup(open(p, encoding="utf-8"), "lxml")
        n = 0
        for t in soup.find_all("table", class_="wikitable"):
            trs = t.find_all("tr")
            hdr = [txt(c) for c in trs[0].find_all(["th", "td"])]
            if "Away" not in hdr or "Home" not in hdr or "Score" not in hdr or "Date" not in hdr:
                continue
            ia, ih, isc, idt = hdr.index("Away"), hdr.index("Home"), hdr.index("Score"), hdr.index("Date")
            for tr in trs[1:]:
                c = [txt(x) for x in tr.find_all(["th", "td"])]
                if len(c) != len(hdr):
                    skipped["wiki_aihl_reg_short_row"] += 1
                    continue
                d, m = parse_date(c[idt]), SCORE.match(c[isc])
                if not d or not m:
                    skipped["wiki_aihl_reg_unparsed"] += 1
                    continue
                n += 1
                # the Score column is away-home (checked against the page's Home \ Away grid, see NOTES.md)
                add("Ice Hockey/AIHL (regular season, not a GAPS scope)", str(y), "%04d-%02d-%02d" % (d[2] or y, d[1], d[0]),
                    c[ih], c[ia], m.group(2), m.group(1), 0, "REG", wiki_endpoint(m.group(3)), "wikipedia_en",
                    "%d_AIHL_season regular-season table row %d | venue=%s" % (y, n, c[hdr.index("Location")] if "Location" in hdr else ""),
                    target=extra)


# ------------------------------------------------------------------ undated: SHL 2019-20 (GitHub, no dates)
def norm_undated_shl():
    p = os.path.join(RAW, "gh_tlondahl_shl19", "games.csv")
    if not os.path.exists(p):
        return
    for r in csv.DictReader(open(p, encoding="utf-8")):
        undated.append(["Ice Hockey/SHL", "Ice Hockey", "2019-20", "", r["home"], r["away"], int(r["home_goals"]),
                        int(r["away_goals"]), 0, "REG", "FINAL_INCL_OT_OR_SO" if r["tie?"] == "y" else "FINAL_REG",
                        "gh_tlondahl_shl19", "row=%s | tie_after_60=%s" % (r[""], r["tie?"])])


# ------------------------------------------------------------------ cross-check original feeds v Wikipedia
def _tok(name):
    import unicodedata
    n = unicodedata.normalize("NFKD", name.lower())
    n = "".join(ch for ch in n if not unicodedata.combining(ch))
    drop = {"hc", "bk", "hk", "psg", "hockey", "club", "the", "praha", "brno", "berani", "pirati", "bili", "tygri",
            "ocelari", "skoda", "verva", "dynamo", "energie", "aukro", "cez", "motor", "ridera", "steel"}
    return {t for t in re.findall(r"[a-z0-9]+", n) if t not in drop and len(t) > 1}


def crosscheck(final):
    """Compare playoff game boxes on Wikipedia season pages with the original-feed rows (date + teams + score)."""
    jobs = [("Ice Hockey/Liiga", "liiga_api_v2", ["%d-%02d_Liiga_season.html" % (y - 1, y % 100) for y in range(2014, 2020)]),
            ("Ice Hockey/Czech Extraliga", "hokejcz_elh", ["2015-16_Czech_Extraliga_season.html"])]
    summary, confl = [], []
    for scope, sid, pages in jobs:
        by_date = collections.defaultdict(list)
        for r in final:
            if r[0] == scope and r[11] == sid:
                by_date[r[3]].append(r)
        for page in pages:
            if not os.path.exists(wp(page)):
                continue
            y = int(page[:4]) + 1
            agree = n = 0
            for b in wiki_boxes(wp(page)):
                date = "%04d-%02d-%02d" % (b["year"] or y, b["month"], b["day"])
                if not (WIN_LO <= date <= WIN_HI) or int(date[:4]) not in GAPS[scope]:
                    continue
                n += 1
                h, a = _tok(b["team1"]), _tok(b["team2"])
                hit = None
                for off in (0, -1, 1):
                    dd = (datetime.date.fromisoformat(date) + datetime.timedelta(days=off)).isoformat()
                    for r in by_date.get(dd, []):
                        rh, ra = _tok(r[4]), _tok(r[5])
                        if h & rh and a & ra:
                            hit = (r, "same", off)
                        elif h & ra and a & rh:
                            hit = (r, "swapped", off)
                        if hit:
                            break
                    if hit:
                        break
                wiki_desc = "%s %d-%d %s" % (b["team1"], b["s1"], b["s2"], b["team2"])
                if not hit:
                    confl.append([scope, date, b["team1"], b["team2"], "wikipedia_en", page, "%d-%d" % (b["s1"], b["s2"]),
                                  sid, "", "", "game on Wikipedia page not found in original feed within one day"])
                    continue
                r, orient, off = hit
                ok = orient == "same" and off == 0 and (r[6], r[7]) == (b["s1"], b["s2"])
                if ok:
                    agree += 1
                else:
                    why = []
                    if off:
                        why.append("date differs by %+d day" % off)
                    if orient == "swapped":
                        why.append("home/away order differs")
                    sc = (r[6], r[7]) if orient == "same" else (r[7], r[6])
                    if sc != (b["s1"], b["s2"]):
                        why.append("score differs")
                    confl.append([scope, r[3], r[4], r[5], sid, r[12], "%d-%d" % (r[6], r[7]), "wikipedia_en",
                                  page + " | " + wiki_desc + " on " + date, "%d-%d" % (b["s1"], b["s2"]),
                                  "; ".join(why) + " (original feed row kept; not adjudicated)"])
            summary.append([scope, page, sid, n, agree, n - agree])
    return summary, confl


def main():
    norm_nhl(); norm_liiga()
    norm_hokejcz("hokejcz_elh", "Ice Hockey/Czech Extraliga")
    norm_hokejcz("hokejcz_elj", "Ice Hockey/Czech U20 Extraliga")
    norm_wiki_ahl(); norm_wiki_sweden(); norm_wiki_aihl(); norm_undated_shl()

    out, dropped = [], collections.Counter()
    for r in rows:
        if not (WIN_LO <= r[3] <= WIN_HI):
            dropped["outside_window"] += 1
            continue
        try:
            datetime.date.fromisoformat(r[3])
        except ValueError:
            dropped["bad_date"] += 1
            continue
        if int(r[3][:4]) not in GAPS.get(r[0], []):
            dropped["year_not_a_gap:" + r[0]] += 1
            continue
        if r[10] in ("FINAL_INCL_OT", "FINAL_INCL_SO", "FINAL_INCL_OT_OR_SO") and abs(r[6] - r[7]) != 1:
            # source says overtime/shootout but the margin is not one goal: keep the score, flag the meaning
            r[12] += " | source_status=" + r[10]
            r[10] = "UNKNOWN_OT_SO"
        out.append(r)
    out.sort(key=lambda r: (r[0], r[3], r[4], r[5], r[11], r[12]))
    # same-day duplicates inside one source are reported, first kept
    conflicts, seen, final, second = [], {}, [], []
    for r in out:
        k = (r[0], r[3], r[4], r[5], r[11])
        if k in seen:
            second.append(r)
            conflicts.append([r[0], r[3], r[4], r[5], r[11], seen[k][12], "%s-%s" % (seen[k][6], seen[k][7]),
                              r[11], r[12], "%s-%s" % (r[6], r[7]),
                              "same teams twice on one date in one source (both are real games: split-squad doubleheader); first kept in matches.csv, second in doubleheader_second_games.csv"])
            continue
        seen[k] = r
        final.append(r)
    xsum, xconf = crosscheck(final)
    conflicts += xconf

    def write(path, data, header=HEADER):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(data)
    write(os.path.join(BASE, "matches.csv"), final)
    write(os.path.join(BASE, "undated.csv"), undated)
    # real second games of same-day doubleheaders (NHL split squads); left out of matches.csv only to keep its key unique
    write(os.path.join(BASE, "doubleheader_second_games.csv"), second)
    extra.sort(key=lambda r: (r[3], r[4], r[5]))
    write(os.path.join(BASE, "extra_not_in_gaps.csv"), [r for r in extra if WIN_LO <= r[3] <= WIN_HI])
    write(os.path.join(HERE, "conflicts.csv"), conflicts,
          ["scope", "date", "home", "away", "source_a", "ref_a", "score_a", "source_b", "ref_b", "score_b", "note"])
    cov = collections.OrderedDict()
    for r in final:
        k = (r[0], r[3][:4], r[11])
        c = cov.setdefault(k, [0, r[3], r[3], collections.Counter()])
        c[0] += 1; c[1] = min(c[1], r[3]); c[2] = max(c[2], r[3]); c[3][r[10]] += 1
    write(os.path.join(HERE, "coverage.csv"),
          [[k[0], k[1], k[2], c[0], c[1], c[2], ";".join("%s=%d" % kv for kv in sorted(c[3].items()))]
           for k, c in sorted(cov.items())],
          ["scope", "year", "source_id", "rows", "first_date", "last_date", "endpoint_mix"])
    write(os.path.join(HERE, "crosscheck.csv"), xsum,
          ["scope", "wikipedia_page", "original_source_id", "games_compared", "agree_date_teams_score", "disagree"])
    for x in xsum:
        print("crosscheck", x)
    print("matches", len(final), "undated", len(undated), "extra", len(extra), "conflicts", len(conflicts))
    print("dropped", dict(dropped))
    print("skipped", dict(skipped))


if __name__ == "__main__":
    main()
