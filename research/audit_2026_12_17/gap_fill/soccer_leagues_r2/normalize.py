#!/usr/bin/env python3
"""raw -> matches.csv for agent soccer_leagues_r2. Deterministic. Run: python3 -I normalize.py
Sources: espn (site.api.espn.com scoreboard JSON), rsssf (www.rsssf.org season pages), wiki (en.wikipedia.org).
No odds are read: only date, status, teams, scores, shoot-out score, neutral flag and season label are taken."""
import csv, glob, json, os, re, sys, collections, datetime, hashlib, html, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues_r2")
RAW = os.path.join(PRIV, "raw")
WIN0, WIN1 = "2011-12-16", "2026-12-15"
HEAD = ["scope", "sport", "season", "date", "home", "away", "home_score", "away_score", "neutral", "stage",
        "endpoint", "source_id", "source_ref"]

GAPS = {}
with open(os.path.join(HERE, "scope_gaps.csv"), newline="") as f:
    for r in csv.DictReader(f):
        GAPS[r["scope"]] = set(int(y) for y in r["missing_years"].split())

rows, excluded, undated = [], [], []


def admit(scope, season, date, home, away, hs, as_, neutral, stage, endpoint, sid, ref):
    home, away = home.strip(), away.strip()
    rec = [scope, "Soccer", season, date, home, away, hs, as_, neutral, stage, endpoint, sid, ref]
    if not (WIN0 <= date <= WIN1):
        excluded.append(rec + ["OUTSIDE_WINDOW"]); return
    if int(date[:4]) not in GAPS.get(scope, ()):
        excluded.append(rec + ["YEAR_NOT_A_GAP_YEAR"]); return
    if not home or not away or home == away:
        excluded.append(rec + ["BAD_TEAM"]); return
    rows.append(rec)


# ---------------------------------------------------------------- ESPN
ESPN = {"swe.1": "Soccer/Allsvenskan", "den.1": "Soccer/Denmark Superliga", "arg.1": "Soccer/Argentina Liga Profesional",
        "bel.1": "Soccer/Belgium First Division A", "bra.1": "Soccer/Brasileirao Serie A",
        "chn.1": "Soccer/Chinese Super League", "eng.2": "Soccer/EFL Championship", "ned.1": "Soccer/Eredivisie",
        "gua.1": "Soccer/Guatemala Liga Nacional", "ind.1": "Soccer/Indian Super League", "jpn.1": "Soccer/J1 League",
        "esp.1": "Soccer/La Liga", "mex.1": "Soccer/Liga MX", "mex.w.1": "Soccer/Liga MX Femenil",
        "fra.1": "Soccer/Ligue 1", "usa.1": "Soccer/MLS", "usa.nwsl": "Soccer/NWSL", "ksa.1": "Soccer/Saudi Pro League",
        "ita.1": "Soccer/Serie A", "ven.1": "Soccer/Venezuela Primera Division", "ger.2": "Soccer/2. Bundesliga"}
ESPN_STATUS = {"STATUS_FULL_TIME": "FT_90", "STATUS_FINAL_AET": "AET", "STATUS_FINAL_PEN": "UNKNOWN_ET;PENS_SEPARATE",
               "STATUS_FINAL": "UNKNOWN_ET"}
# season slugs that are a different competition from the league itself
SLUG_OUT = re.compile(r"promotion|promocion|relegation-playoff|relegationpromotion|all-star|concacaf-champions-league-playoff|^1$")
SLUG_PO = re.compile(r"(^|-)(finals?|semi-?finals?|quarter-?finals?|play-?offs?|playoff-final|knockout|round-of-16|"
                     r"reclassification|seed-game|place|wild-card|round-one|first-round|mls-cup|quadrangular|"
                     r"testmatch|championship|qualifiers|play-in-round|conf)($|-)")


def espn():
    for code in sorted(ESPN):
        scope = ESPN[code]
        files = sorted(glob.glob(os.path.join(RAW, "espn", code, "*.json")))
        events = {}
        for fn in files:
            for e in json.load(open(fn, encoding="utf-8")).get("events", []):
                events.setdefault(e["id"], (e, os.path.basename(fn)))
        # how often each team id appears in finished league events over all years (outsider test)
        seen = collections.Counter()
        for e, _ in events.values():
            if e["status"]["type"]["name"] in ESPN_STATUS and not SLUG_OUT.search(e["season"].get("slug") or ""):
                for c in e["competitions"][0]["competitors"]:
                    seen[c["team"]["id"]] += 1
        for eid in sorted(events, key=lambda k: (events[k][0]["date"], k)):
            e, fn = events[eid]
            comp = e["competitions"][0]
            st = e["status"]["type"]["name"]
            slug = e["season"].get("slug") or ""
            date = e["date"][:10]  # ESPN gives a UTC timestamp; the UTC date is written
            cs = {c["homeAway"]: c for c in comp["competitors"]}
            if set(cs) != {"home", "away"}:
                continue
            h, a = cs["home"], cs["away"]
            ref = f"espn:{code}:{eid} | utc={e['date']} | season_slug={slug} | status={st}"
            base = [scope, "Soccer", f"{e['season'].get('year')}:{slug}", date, h["team"]["displayName"],
                    a["team"]["displayName"], h.get("score"), a.get("score"), "", "", "", "espn", ref]
            if st not in ESPN_STATUS:
                if WIN0 <= date <= WIN1 and int(date[:4]) in GAPS.get(scope, ()):
                    excluded.append(base + ["STATUS_NOT_FINAL:" + st])
                continue
            if SLUG_OUT.search(slug):
                excluded.append(base + ["OTHER_COMPETITION_UNDER_LEAGUE_CODE"]); continue
            if seen[h["team"]["id"]] < 10 or seen[a["team"]["id"]] < 10:
                excluded.append(base + ["OUTSIDER_TEAM_UNDER_LEAGUE_CODE"]); continue
            try:
                hs, as_ = int(h["score"]), int(a["score"])
            except (TypeError, ValueError):
                excluded.append(base + ["NO_NUMERIC_SCORE"]); continue
            ep = ESPN_STATUS[st]
            if h.get("shootoutScore") is not None or a.get("shootoutScore") is not None:
                ref += f" | pens={h.get('shootoutScore')}-{a.get('shootoutScore')}"
                if "PENS" not in ep:
                    ep += ";PENS_SEPARATE"
            neutral = "1" if comp.get("neutralSite") is True else ("0" if comp.get("neutralSite") is False else "")
            stage = "PLAYOFF" if (SLUG_PO.search(slug) and not re.match(r"torneo-final-\d{4}$", slug)) else "REG"
            if re.search(r"championship-round|chinese-super-league|english-league-championship|relegation-round|"
                         r"relegation-stage|championship-stage", slug) and not re.search(r"final|semi|quarter", slug):
                stage = "REG" if "stage" not in slug else "PLAYOFF"
            admit(scope, f"{e['season'].get('year')}:{slug}", date, h["team"]["displayName"], a["team"]["displayName"],
                  hs, as_, neutral, stage, ep, "espn", ref)


# ---------------------------------------------------------------- RSSSF
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
RS_LINE = re.compile(r"^(?P<h>[^\s\[].*?)\s+(?P<hs>\d{1,2})-(?P<as>\d{1,2})(?:\s+(?P<rest>\S.*))?$")
RS_DATE = re.compile(r"\[(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+)?([A-Z][a-z]{2})\s+(\d{1,2})(?=[\]\.,;])")
RS_LABEL = re.compile(r"^(Round|Week|Matchday|First|Second|Third|Fourth|Fifth|Final|Semi|Quarter|Play|Championship|"
                      r"Relegation|Promotion|Group|Stage|Phase|Regular|Apertura|Clausura|Ninth|Seventh|Fifth|Top|"
                      r"Table|Replay|Title|Super|Prva|Qualif|[A-Z][A-Za-z /-]{2,40}(Playoffs?|Group|Stage|Phase|Legs?|Round|Table|Final)\b)", re.I)
RS_BAD = re.compile(r"award|awd|abandon|\babd\b|annull|w/o|walkover|forfeit|not played|\bn/p\b|void|cancel|"
                    r"unplayed|expelled|withdr", re.I)
RS_OTHER = re.compile(r"promotion|prom\.?/rel|barrage|qualif", re.I)
RS_PO = re.compile(r"play-?off|final|semi|quarter|place", re.I)
rs_report = []


def rs_text(path):
    b = open(path, "rb").read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        t = b.decode("utf-16", errors="replace")
    else:
        try:
            t = b.decode("utf-8")
        except UnicodeDecodeError:
            t = b.decode("cp1252", errors="replace")
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    return t.replace("\u2013", "-").replace("\u2014", "-").replace("\x96", "-").replace("\x97", "-")


def rs_sections(t):
    parts = re.split(r"(?is)<h4[^>]*>(.*?)</h4>", t)
    for i in range(1, len(parts), 2):
        head = html.unescape(re.sub(r"<[^>]+>", "", parts[i])).strip()
        body = re.split(r"(?is)<h2|<a name=\"?about", parts[i + 1])[0]
        yield head, html.unescape(re.sub(r"<[^>]+>", "", body))


def rs_expected(body):
    """games implied by the first league table of the section: sum of the 'played' column / 2"""
    tot, started = 0, False
    for line in body.split("\n"):
        m = re.match(r"^\s*\d+\.\s*\S.*?\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*-\s*(\d+)\s+(-?\d+)", line)
        if m:
            p, w, d, l = (int(m.group(k)) for k in (1, 2, 3, 4))
            if p == w + d + l:
                started = True
                tot += p
        elif started and (re.match(r"^\s*(Round|\[)", line) or (line.strip() and not re.match(r"^[\s\-\.]*$", line)
                                                                and not re.match(r"^\s*(NB|\[\*|\s)", line))):
            break
    return tot // 2 if started else None


def rs_parse(key, head, body, scope, y0, cross, sub=None):
    lines = body.split("\n")
    if key.startswith("oez"):  # these pages write scores as 3:1
        lines = [re.sub(r"^(\S.*?\S)\s+(\d{1,2}):(\d{1,2})(\s|$)", r"\1 \2-\3\4", l) for l in lines]
        body = "\n".join(lines)
    if sub:  # keep only the sub-block that starts at a line equal to `sub`
        idx = [i for i, l in enumerate(lines) if l.strip() == sub]
        if not idx:
            return
        lines = lines[idx[-1] + 1:]
        end = [i for i, l in enumerate(lines) if re.match(r"^(list of|About this)", l.strip())]
        lines = lines[:end[0]] if end else lines
        body = "\n".join(lines)
    first_mon = None
    for l in lines:
        m = RS_DATE.search(l)
        if m and m.group(1) in MON and not l.startswith((" ", "\t")):
            first_mon = MON[m.group(1)]; break
    season = f"{y0}/{str(y0 + 1)[2:]}" if cross else str(y0)
    if cross and first_mon and first_mon < 7 and not key.startswith("china"):
        first_mon = 7  # page has no opening rounds to anchor on: Jul-Dec = first year, Jan-Jun = second year
    cur, block, major, n, und, bad, other, dates = None, "", "", 0, 0, 0, 0, []
    prev = anchor = rnd = None
    max_rnd = 0
    for ln, line in enumerate(lines):
        s = line.rstrip()
        if not s.strip() or s[0] in " \t":
            continue  # indented lines are scorer notes / table rows
        mm = RS_LINE.match(s)
        if mm and re.match(r"^\d{1,2}\.\s*\S", mm.group("h")):
            continue  # numbered league-table row, not a match
        if mm and (":" in mm.group("h") or not mm.group("rest")
                   or re.match(r"^-?\d+(\s|$)", mm.group("rest"))):
            continue
        if not mm:
            md = RS_DATE.search(s)
            lab0 = re.sub(r"\[.*$", "", s.strip()).strip()
            is_label = bool(RS_LABEL.match(s.strip())) and len(lab0) <= 45 and "," not in lab0
            if is_label:
                lab = re.sub(r"\[.*$", "", s.strip()).strip()
                if re.match(r"^(Round|Week|Matchday|First Leg|Second Leg|Third Leg|Replay)", lab, re.I):
                    block = (major + " / " + lab) if major else lab
                    mr = re.match(r"^(?:Round|Week|Matchday)\s+(\d+)", lab, re.I)
                    rnd = int(mr.group(1)) if mr else None
                    if rnd is not None:
                        max_rnd = max(max_rnd, rnd)
                else:
                    major = "" if re.search(r"table|^top", lab, re.I) else lab
                    block = major
                cur = None
            if md and (s.startswith("[") or is_label):
                mon = MON.get(md.group(1))
                cur = None
                if mon and first_mon:
                    cand = []
                    for y in ((y0, y0 + 1) if cross else (y0,)):
                        try:
                            cand.append(datetime.date(y, mon, int(md.group(2))))
                        except ValueError:
                            pass
                    dt = None
                    if cand and prev is None:  # first date of the section anchors the season
                        want = y0 if (not cross or mon >= first_mon) else y0 + 1
                        dt = next((c for c in cand if c.year == want), None)
                        anchor = dt
                    elif cand:
                        want = y0 if (not cross or mon >= first_mon) else y0 + 1
                        dt = next((c for c in cand if c.year == want), None)
                        alt = next((c for c in cand if c.year == y0 + 1), None)
                        # a season that runs past its starting month (2018/19 and 2019/20 finishes): in the second half
                        # of the section, in the latest round so far, when the previous date line is already in the second year and the
                        # second-year reading follows it within 200 days, stay in that year
                        if (cross and alt and dt and dt.year == y0 and ln > 0.5 * len(lines) and prev.year == y0 + 1
                                and -45 <= (alt - prev).days <= 200
                                and ((rnd is not None and rnd >= max_rnd - 1) or (alt - prev).days <= 60)):
                            dt = alt
                        # a date more than three weeks before the first date of the season belongs to the second year
                        if cross and alt and dt and dt < anchor - datetime.timedelta(days=21):
                            dt = alt
                    if dt:
                        prev = dt
                        cur = dt.isoformat()
            elif s.startswith("[") and not md:
                if re.match(r"^\[[A-Z][a-z]{2}\b", s) or re.search(r"\d{4}", s[:12]):
                    cur = None  # a date-like line we cannot read: do not carry the previous date forward
            continue
        home = mm.group("h").strip()
        rest = mm.group("rest").strip()
        away = re.split(r"\s{2,}|\t|\s\[|\s\(", rest)[0].strip()
        note = rest[len(away):].strip()
        ref = f"rsssf:{key}:L{ln} | {head} | {block}" + (f" | {note}" if note else "")
        rec = [scope, "Soccer", season, cur or "", home, away, mm.group("hs"), mm.group("as"), "", "", "", "rsssf", ref]
        if RS_OTHER.search(block):
            excluded.append(rec + ["OTHER_COMPETITION:PROMOTION_RELEGATION_OR_QUALIFIER"]); other += 1; continue
        if RS_BAD.search(note):
            excluded.append(rec + ["AWARDED_OR_ABANDONED_OR_VOID"]); bad += 1; continue
        if re.search(r"also reported|or \d+-\d+\b|\?", note):
            excluded.append(rec + ["SCORE_UNCERTAIN_IN_SOURCE"]); bad += 1; continue
        if not cur:
            undated.append(rec + ["NO_DATE_LINE_IN_BLOCK"]); und += 1; continue
        low = note.lower()
        ep = "FT_90"
        if "aet" in low or "asdet" in low:
            ep = "AET"
        if "pen" in low:
            ep = ("AET" if "aet" in low else "UNKNOWN_ET") + ";PENS_SEPARATE"
        stage = "PLAYOFF" if RS_PO.search(block) else "REG"
        before = len(rows)
        admit(scope, season, cur, home, away, int(mm.group("hs")), int(mm.group("as")), "", stage, ep, "rsssf", ref)
        n += 1
        dates.append(cur)
    rs_report.append([key, head, scope, season, rs_expected(body), n, und, bad, other,
                      min(dates) if dates else "", max(dates) if dates else ""])


RS_CFG = [  # stem, years, heading regex, scope, sub-block
    ("alg", range(2012, 2027), 0, "Soccer/Algeria Ligue 1", None),
    ("tsje", range(2012, 2027), 0, "Soccer/Czech Chance Liga", None),
    ("uae", range(2012, 2027), 0, "Soccer/UAE Pro League", None),
    ("oeg", range(2012, 2028), 0, "Soccer/Uganda Premier League", None),
    ("kaz", range(2011, 2027), 0, "Soccer/Kazakhstan Premier League", None),
    ("skor", range(2011, 2027), 0, "Soccer/K League 1", None),
    ("china", range(2011, 2025), r"China Super League", "Soccer/Chinese Super League", None),
    ("china", range(2012, 2027), r"China League One", "Soccer/China League One", None),
    ("bhutan", range(2012, 2027), 0, "Soccer/Bhutan Premier League", None),
    ("lito", range(2011, 2027), r"^(Optibet |LFF )?(I|1) Lyga", "Soccer/Lithuania I Lyga", None),
    ("bih", range(2012, 2027), r"^Prva Liga", "Soccer/Prva Liga Republike Srpske", "Prva Liga RS"),
    ("egy", range(2012, 2027), r"^First Level", "Soccer/Egyptian Premier League", None),
    ("fran", range(2012, 2027), r"^National", "Soccer/France Ligue 3", None),
    ("oez", range(2018, 2027), r"^Pro Liga( A)?$", "Soccer/Uzbekistan Pro Liga", None),
    ("india", range(2015, 2027), r"^ISL", "Soccer/Indian Super League", None),
]


def rsssf():
    for stem, years, pat, scope, sub in RS_CFG:
        for y in years:
            fn = os.path.join(RAW, "rsssf", f"{stem}{y}.html")
            if not os.path.exists(fn):
                continue
            t = rs_text(fn)
            secs = list(rs_sections(t))
            if pat == 0:
                pick = secs[:1]
            else:
                pick = [s for s in secs if re.search(pat, s[0])][:1]
            if not pick:
                continue
            head, body = pick[0]
            h2 = re.search(r"(?is)<h2>(.*?)</h2>", t)
            title = html.unescape(re.sub(r"<[^>]+>", "", h2.group(1))) if h2 else ""
            m = re.search(r"(\d{4})(/\d{2,4})?", head) or re.search(r"(\d{4})(/\d{2,4})?", title)
            if not m:
                continue
            rs_parse(f"{stem}{y}", head, body, scope, int(m.group(1)), bool(m.group(2)), sub)


def write(path, head, data):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(data)


def main():
    espn()
    rsssf()
    if os.path.isdir(os.path.join(RAW, "wiki")):
        sys.path.insert(0, HERE)
        import wiki_parse
        wiki_parse.run(RAW, admit, excluded, undated)
    # de-duplicate exact repeats inside one source
    seen, out, dup = set(), [], 0
    for r in rows:
        k = (r[0], r[3], r[4], r[5], r[11])
        if k in seen:
            excluded.append(r + ["DUPLICATE_KEY_IN_SOURCE"]); dup += 1; continue
        seen.add(k); out.append(r)
    # ESPN lists a few matches twice under two event ids (club name spelt with / without accents): keep the lower id
    def fold(x):
        return unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
    seen2, tmp = {}, []
    for r in sorted(out, key=lambda r: (r[0], r[3], r[11], r[12])):
        k = (r[0], r[3], fold(r[4]), fold(r[5]), r[6], r[7], r[11])
        if r[11] == "espn" and k in seen2:
            excluded.append(r + ["DUPLICATE_EVENT_IN_SOURCE"]); dup += 1; continue
        seen2[k] = 1; tmp.append(r)
    out = tmp
    # a club with two matches on one date inside one source: at least one date is wrong, neither row is admitted
    cnt = collections.Counter()
    for r in out:
        cnt[(r[0], r[11], r[3], r[4])] += 1; cnt[(r[0], r[11], r[3], r[5])] += 1
    tmp, twice = [], 0
    for r in out:
        if cnt[(r[0], r[11], r[3], r[4])] > 1 or cnt[(r[0], r[11], r[3], r[5])] > 1:
            excluded.append(r + ["CLUB_TWICE_SAME_DAY_IN_SOURCE"]); twice += 1; continue
        tmp.append(r)
    out = tmp
    print("club-twice-same-day rows excluded", twice)
    out.sort(key=lambda r: (r[0], r[3], r[11], r[4], r[5]))
    for r in out:
        assert WIN0 <= r[3] <= WIN1 and int(r[6]) >= 0 and int(r[7]) >= 0
    write(os.path.join(PRIV, "matches.csv"), HEAD, out)
    write(os.path.join(PRIV, "excluded.csv"), HEAD + ["reason"], sorted(excluded, key=lambda r: [str(x) for x in r]))
    write(os.path.join(PRIV, "undated.csv"), HEAD + ["reason"], undated)
    cov = collections.OrderedDict()
    for r in out:
        k = (r[0], r[3][:4], r[11])
        c = cov.setdefault(k, [0, r[3], r[3], collections.Counter()])
        c[0] += 1; c[1] = min(c[1], r[3]); c[2] = max(c[2], r[3]); c[3][r[10]] += 1
    write(os.path.join(HERE, "coverage.csv"), ["scope", "year", "source_id", "rows", "first_date", "last_date", "endpoint_mix"],
          [[k[0], k[1], k[2], c[0], c[1], c[2], ";".join(f"{e}={n}" for e, n in sorted(c[3].items()))] for k, c in sorted(cov.items())])
    write(os.path.join(HERE, "rsssf_parse_report.csv"),
          ["page", "section", "scope", "season", "games_implied_by_table", "rows_parsed_with_date", "rows_without_date",
           "awarded_or_void", "other_competition", "first_date", "last_date"], rs_report)
    print("rows", len(out), "excluded", len(excluded), "undated", len(undated), "dups", dup)
    print("scope-years", len(set((r[0], r[3][:4]) for r in out)))


if __name__ == "__main__":
    main()
