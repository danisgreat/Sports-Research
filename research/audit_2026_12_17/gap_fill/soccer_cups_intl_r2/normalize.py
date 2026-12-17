#!/usr/bin/env python3
"""Second-pass normaliser (agent soccer_cups_intl_r2).  Run:  python3 -I normalize.py
raw (private) -> matches.csv, undated.csv, normalize_log.txt (private) and coverage.csv, crosscheck.csv,
crosscheck_secondary.csv, conflicts.csv, scope_evidence.csv (repository).  Deterministic; standard library only.
Nothing is inferred about a score, a date or a team.  Odds blocks present in the ESPN raw JSON are never read."""
import csv, glob, html, json, os, re, unicodedata, collections, datetime, difflib

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_cups_intl_r2")
RAW = os.path.join(PRIV, "raw")
FIRST = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_cups_intl/matches.csv")
GAPS = "/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv"
W0, W1 = "2011-12-16", "2026-12-15"
HDR = ["scope", "sport", "season", "date", "home", "away", "home_score", "away_score", "neutral", "stage", "endpoint",
       "source_id", "source_ref"]
LOG = []


def log(*a):
    LOG.append(" ".join(str(x) for x in a))


MY_SCOPES = ["AFC Champions League Elite", "AFC Champions League Two", "ASEAN Cup", "Armenian Cup", "Australia Cup",
             "Bolivia Copa de la Division Profesional", "Cambodia KCC Pre-Season Cup", "China FA Cup", "Copa Libertadores",
             "Coppa Italia", "Coupang Play Series", "Czech MOL Cup", "Denmark DBU Pokalen", "EFL Cup",
             "FIFA Intercontinental Cup", "Israel State Cup", "J.League Levain Cup", "Leagues Cup", "Men's club friendly",
             "Slovakia Slovnaft Cup", "UEFA Champions League", "UEFA Conference League Qualifying", "UEFA Europa League",
             "UEFA Europa League Qualifying", "UEFA Nations League", "UEFA Women's Champions League Qualifying",
             "UEFA Women's Europa Cup"]
MY_SCOPES = ["Soccer/" + s for s in MY_SCOPES]
gap_years = {}
for r in csv.DictReader(open(GAPS, encoding="utf8")):
    if r["competition"] in MY_SCOPES:
        gap_years[r["competition"]] = set(r["missing_slices"].split())
assert len(gap_years) == 27, len(gap_years)

# ---------------------------------------------------------------- ESPN
ESPN_SCOPE = {"ita.coppa_italia": "Soccer/Coppa Italia", "eng.league_cup": "Soccer/EFL Cup",
              "conmebol.libertadores": "Soccer/Copa Libertadores", "uefa.europa": "Soccer/UEFA Europa League",
              "uefa.europa_qual": "Soccer/UEFA Europa League Qualifying",
              "uefa.europa.conf_qual": "Soccer/UEFA Conference League Qualifying",
              "uefa.wchampions_qual": "Soccer/UEFA Women's Champions League Qualifying",
              "uefa.w.europa": "Soccer/UEFA Women's Europa Cup", "uefa.nations": "Soccer/UEFA Nations League",
              "uefa.champions": "Soccer/UEFA Champions League", "afc.champions": "Soccer/AFC Champions League Elite",
              "afc.cup": "Soccer/AFC Champions League Two", "aff.championship": "Soccer/ASEAN Cup",
              "bol.copa": "Soccer/Bolivia Copa de la Division Profesional",
              "fifa.intercontinental_cup": "Soccer/FIFA Intercontinental Cup", "concacaf.leagues.cup": "Soccer/Leagues Cup",
              "club.friendly": "Soccer/Men's club friendly"}
# stage slugs of ESPN's "uefa.europa" feed that are qualifying rounds (the feed mixes them in up to 2019)
UEL_QUAL = {"first-qualifying-round", "second-qualifying-round", "third-qualifying-round", "play-off-round",
            "preliminary-round", "qualifying-first-round", "qualifying-second-round", "qualifying-third-round", "playoffs"}
UCL_QUAL = {"qualifying-first-round", "qualifying-second-round", "qualifying-third-round", "play-off-round",
            "playoff-round", "playoffs", "preliminary-round"}
FINAL = {"STATUS_FULL_TIME": "FT_90", "STATUS_FINAL_AGT": "FT_90", "STATUS_FINAL_AET": "AET",
         "STATUS_FINAL_PEN": "UNKNOWN_ET+PENS_SEPARATE"}


def espn_rows():
    rows, seen, skipped = [], set(), collections.Counter()
    for code, scope in ESPN_SCOPE.items():
        for f in sorted(glob.glob(os.path.join(RAW, "espn", code, "*.json"))):
            for e in json.load(open(f, encoding="utf8")).get("events", []):
                if e["id"] in seen:
                    continue
                seen.add(e["id"])
                st = e["status"]["type"]["name"]
                if st not in FINAL:
                    skipped[(code, st)] += 1
                    continue
                c = e["competitions"][0]
                comp = {t["homeAway"]: t for t in c["competitors"]}
                if set(comp) != {"home", "away"}:
                    skipped[(code, "NO_HOME_AWAY")] += 1
                    continue
                h, a = comp["home"], comp["away"]
                hn, an = h["team"].get("displayName", "").strip(), a["team"].get("displayName", "").strip()
                hs, as_ = str(h.get("score", "")).strip(), str(a.get("score", "")).strip()
                if not hn or not an or not hs.isdigit() or not as_.isdigit():
                    skipped[(code, "MISSING_TEAM_OR_SCORE")] += 1
                    continue
                slug = e.get("season", {}).get("slug") or ""
                sc = scope
                if code == "uefa.europa" and slug in UEL_QUAL:
                    sc = "Soccer/UEFA Europa League Qualifying"
                if code == "uefa.champions" and slug in UCL_QUAL:
                    continue  # Champions League qualifying is not a scope of this group
                ref = f"espn:{code}:{e['id']} utc={e['date']}"
                if st == "STATUS_FINAL_PEN":
                    ref += f" pens={h.get('shootoutScore', '?')}-{a.get('shootoutScore', '?')}"
                if st == "STATUS_FINAL_AGT":
                    ref += " decided_on_aggregate"
                ns = c.get("neutralSite")
                rows.append(dict(scope=sc, sport="Soccer", season=str(e.get("season", {}).get("year", "")), date=e["date"][:10],
                                 home=hn, away=an, home_score=hs, away_score=as_,
                                 neutral="" if ns is None else ("1" if ns else "0"), stage=slug, endpoint=FINAL[st],
                                 source_id="espn_site_api", source_ref=ref))
    for k, v in sorted(skipped.items()):
        log("espn skipped", k[0], k[1], v)
    return rows


# ---------------------------------------------------------------- Wikipedia (secondary)
WIKI_SCOPE = {"svk": "Soccer/Slovakia Slovnaft Cup", "cze": "Soccer/Czech MOL Cup", "den": "Soccer/Denmark DBU Pokalen",
              "isr": "Soccer/Israel State Cup", "arm": "Soccer/Armenian Cup", "chn": "Soccer/China FA Cup",
              "aus": "Soccer/Australia Cup", "uwclq": "Soccer/UEFA Women's Champions League Qualifying",
              "bol": "Soccer/Bolivia Copa de la Division Profesional", "leaguescup": "Soccer/Leagues Cup",
              "uwec": "Soccer/UEFA Women's Europa Cup", "intercontinental": "Soccer/FIFA Intercontinental Cup"}
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"])}
MON3 = {m[:3]: i for m, i in MONTHS.items()}


def text(x):
    x = re.sub(r"<(style|sup)\b.*?</\1>", "", x, flags=re.S)
    x = re.sub(r"<[^>]+>", "", x)
    return re.sub(r"\s+", " ", html.unescape(x)).replace("\u200b", "").strip()


def full_date(s):
    m = re.search(r"\b(\d{1,2})\s+([A-Z][a-z]+)\s+(\d{4})\b", s)
    if m and m.group(2).lower() in MONTHS:
        d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()], int(m.group(3))
    else:
        m = re.search(r"\b([A-Z][a-z]+)\s+(\d{1,2}),\s*(\d{4})\b", s)
        if not (m and m.group(1).lower() in MONTHS):
            return None
        d, mo, y = int(m.group(2)), MONTHS[m.group(1).lower()], int(m.group(3))
    try:
        return datetime.date(y, mo, d).isoformat()
    except ValueError:
        return None


def clean_team(s):
    s = re.sub(r"\s*\((?:\d+|[A-Z]{1,3}\d?|a\.?e\.?t\.?|p)\)\s*", " ", " " + s + " ")  # tier / league markers such as (1), (2), (A)
    return re.sub(r"\s+", " ", s).strip()


def wiki_score(s):
    """'1–1 (a.e.t.)' -> (1, 1, flags) ; None when the cell is not a played score."""
    t = s.replace("−", "–").replace("-", "–").replace("—", "–")
    m = re.match(r"^\s*(\d{1,2})\s*–\s*(\d{1,2})\b(.*)$", t)
    if not m:
        return None
    rest = m.group(3).lower()
    return int(m.group(1)), int(m.group(2)), rest


def wiki_rows():
    rows, stats = [], collections.Counter()
    for f in sorted(glob.glob(os.path.join(RAW, "wiki", "*.html"))):
        key = os.path.basename(f)[:-5]
        pre = key.split("_")[0]
        if pre not in WIKI_SCOPE or "_" not in key:
            continue
        scope = WIKI_SCOPE[pre]
        season = key.split("_", 1)[1].replace("_", "-").rstrip("b")
        h = open(f, encoding="utf8").read()
        h = re.sub(r"<style\b.*?</style>", "", h, flags=re.S)
        h = re.sub(r"\sdata-mw='[^']*'", "", h)
        h = re.sub(r'\sdata-mw="[^"]*"', "", h)
        # tokens: headings and the two kinds of football box
        # year stated once for the whole tournament: infobox "Dates 8 January–27 November 2016" (both ends in one year)
        ib = h.find('class="infobox')
        mi = re.search(r"Dates\s*(\d{1,2}\s+[A-Z][a-z]+)\s*[–-]\s*(\d{1,2}\s+[A-Z][a-z]+)\s+(\d{4})", text(h[ib:h.find("</table>", ib)])) if ib >= 0 else None
        ibox_year = mi.group(3) if mi else None
        ibox_lo = full_date(mi.group(1) + " " + mi.group(3)) if mi else None
        ibox_hi = full_date(mi.group(2) + " " + mi.group(3)) if mi else None
        toks = [(m.start(), "H" + m.group(1), m.group(2)) for m in re.finditer(r"<h([234])\b[^>]*>(.*?)</h\1>", h, flags=re.S)]
        toks += [(m.start(), "FB", "") for m in re.finditer(r'<div[^>]*class="footballbox"', h)]
        toks += [(m.start(), "CB", "") for m in re.finditer(r'<table[^>]*class="[^"]*football-box-collapsible[^"]*"', h)]
        toks.sort()
        heads = {}
        for i, (pos, kind, val) in enumerate(toks):
            if kind[0] == "H":
                lvl = int(kind[1])
                heads[lvl] = text(val)
                for l2 in list(heads):
                    if l2 > lvl:
                        del heads[l2]
                continue
            end = toks[i + 1][0] if i + 1 < len(toks) else len(h)
            seg = h[pos:min(end, pos + 60000)]
            stats[(key, "boxes")] += 1
            if kind == "FB":
                md = re.search(r'class="fdate"[^>]*>(.*?)</div>', seg, flags=re.S)
                mh = re.search(r'<th[^>]*class="fhome"[^>]*>(.*?)</th>', seg, flags=re.S)
                ms = re.search(r'<th[^>]*class="fscore"[^>]*>(.*?)</th>', seg, flags=re.S)
                ma = re.search(r'<th[^>]*class="faway"[^>]*>(.*?)</th>', seg, flags=re.S)
                if not (md and mh and ms and ma):
                    stats[(key, "box_unparsed")] += 1
                    continue
                dt, hn, sc, an = text(md.group(1)), text(mh.group(1)), text(ms.group(1)), text(ma.group(1))
            else:
                mr = re.search(r"<tr\b[^>]*>(.*?)</tr>", seg, flags=re.S)
                tds = re.findall(r"<td\b[^>]*>(.*?)</td>", mr.group(1), flags=re.S) if mr else []
                if len(tds) < 4:
                    stats[(key, "box_unparsed")] += 1
                    continue
                dt, hn, sc, an = text(tds[0]), text(tds[1]), text(tds[2]), text(tds[3])
            date = full_date(dt)
            yflag = ""
            if not date and ibox_year and re.fullmatch(r"\d{1,2}\s+[A-Z][a-z]+", dt.strip()):
                date = full_date(dt.strip() + " " + ibox_year)
                if not (date and ibox_lo and ibox_hi and ibox_lo <= date <= ibox_hi):
                    date = None  # outside the stated tournament dates: the year is not certain
                yflag = " year_from_infobox_dates=" + ibox_year if date else ""
            ps = wiki_score(sc)
            hn, an = clean_team(hn), clean_team(an)
            if not date:
                stats[(key, "box_no_full_date")] += 1
                continue
            if not ps:
                stats[(key, "box_no_played_score")] += 1
                continue
            if not hn or not an:
                stats[(key, "box_no_team")] += 1
                continue
            rest = ps[2]
            low = text(seg).lower()
            pens = re.search(r"penalties\b.{0,400}?(\d{1,2})\s*[–-]\s*(\d{1,2})", low, flags=re.S)
            has_pens = bool(re.search(r"\bpenalties\b", low)) or bool(re.search(r"\bp\)|pen", rest))
            aet = bool(re.search(r"a\.?\s?e\.?\s?t", rest))
            if re.search(r"award|w/o|walkover|forfeit", rest):
                ep = "AWARDED"
            elif aet and has_pens:
                ep = "AET+PENS_SEPARATE"
            elif aet:
                ep = "AET"
            elif has_pens:
                ep = "UNKNOWN_ET+PENS_SEPARATE"
            else:
                ep = "FT_90"
            stage = " / ".join(heads[l] for l in sorted(heads))
            ref = f"wiki:{key} box#{stats[(key, 'boxes')]} score_cell='{sc}'"
            if has_pens and pens:
                ref += f" pens={pens.group(1)}-{pens.group(2)}"
            ref += yflag
            rows.append(dict(scope=scope, sport="Soccer", season=season, date=date, home=hn, away=an, home_score=str(ps[0]),
                             away_score=str(ps[1]), neutral="", stage=stage, endpoint=ep, source_id="wikipedia_en",
                             source_ref=ref, _key=key))
    for k, v in sorted(stats.items()):
        if k[1] != "boxes":
            log("wiki", k[0], k[1], v)
    return rows


def coupang_rows():
    """K League All-Star Game page: a box is admitted only when its own year section names the 'Coupang Play Series'."""
    f = os.path.join(RAW, "wiki", "x_kleague_allstar.html")
    rows = []
    if not os.path.exists(f):
        return rows
    h = open(f, encoding="utf8").read()
    h = re.sub(r"\sdata-mw='[^']*'", "", h)
    h = re.sub(r'\sdata-mw="[^"]*"', "", h)
    hs = [(m.start(), text(m.group(2))) for m in re.finditer(r"<h([234])\b[^>]*>(.*?)</h\1>", h, flags=re.S)]
    for i, (p, t) in enumerate(hs):
        if not re.fullmatch(r"20\d\d", t):
            continue
        seg = h[p:hs[i + 1][0] if i + 1 < len(hs) else len(h)]
        named = "Coupang Play Series" in text(seg)
        for n, b in enumerate(re.finditer(r'<div[^>]*class="footballbox"', seg), 1):
            s = seg[b.start():b.start() + 20000]
            g = lambda c, tag: text(re.search(r'class="%s"[^>]*>(.*?)</%s>' % (c, tag), s, flags=re.S).group(1))
            date, ps = full_date(g("fdate", "div")), wiki_score(g("fscore", "th"))
            if not (date and ps):
                continue
            if not named:
                log("coupang: box not admitted, section does not name the series", t, date, g("fhome", "th"), g("fscore", "th"), g("faway", "th"))
                continue
            rows.append(dict(scope="Soccer/Coupang Play Series", sport="Soccer", season=t, date=date, home=clean_team(g("fhome", "th")),
                             away=clean_team(g("faway", "th")), home_score=str(ps[0]), away_score=str(ps[1]), neutral="", stage="",
                             endpoint="FT_90" if not ps[2].strip() else "UNKNOWN_ET", source_id="wikipedia_en",
                             source_ref=f"wiki:x_kleague_allstar section {t} box#{n} score_cell='{g('fscore', 'th')}'", _key="x_kleague_allstar"))
    return rows


# ---------------------------------------------------------------- RSSSF (dates without a year -> undated.csv, used as cross-check)
RS_SCOPE = {"arme": ("Soccer/Armenian Cup", r"^(Cup\b|.*Cup of Armenia)"), "slow": ("Soccer/Slovakia Slovnaft Cup", r"Poh"),
            "tsje": ("Soccer/Czech MOL Cup", r"^Cup"), "isra": ("Soccer/Israel State Cup", r"State Cup"),
            "den": ("Soccer/Denmark DBU Pokalen", r"^Cup"), "aus": ("Soccer/Australia Cup", r"FFA Cup|Australia Cup"),
            "china": ("Soccer/China FA Cup", r"^FA Cup")}


def dec(b):
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16")
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", errors="replace")


def rsssf_rows():
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, "rsssf", "*.html"))):
        key = os.path.basename(f)[:-5]
        pre, yr = re.match(r"([a-z]+)(\d{4})", key).groups()
        scope, pat = RS_SCOPE[pre]
        t = dec(open(f, "rb").read()).replace("\r", "")
        parts = re.split(r"(?i)<h4>(.*?)</h4>", t, flags=re.S)
        for i in range(1, len(parts), 2):
            head = text(parts[i])
            if not re.search(pat, head):
                continue
            ms = re.search(r"(\d{4})/(\d{2})", head)
            season = ms.group(0) if ms else yr
            cur, stage = None, ""
            for ln in html.unescape(re.sub(r"<[^>]+>", "", parts[i + 1])).split("\n"):
                if not ln.strip():
                    continue
                dm = re.search(r"\[([A-Z][a-z]{2})\s+(\d{1,2})\b", ln)
                mm = re.match(r"^(\S.*?)\s+(\d{1,2})-(\d{1,2})\s+(\S.*?)\s*(\[.*\])?\s*$", ln)
                if mm and not ln.startswith(" "):
                    d = cur
                    if dm and dm.group(1).lower() in MON3:
                        d = (MON3[dm.group(1).lower()], int(dm.group(2)))
                    note = (mm.group(5) or "")
                    home, away = mm.group(1).strip(), mm.group(4).strip()
                    away = re.sub(r"\s*\[.*$", "", away)
                    rows.append(dict(scope=scope, season=season, md=d, home=home, away=away, hs=int(mm.group(2)),
                                     as_=int(mm.group(3)), stage=stage, note=note, key=key))
                    continue
                if dm and dm.group(1).lower() in MON3:
                    cur = (MON3[dm.group(1).lower()], int(dm.group(2)))
                    hd = ln[:dm.start()].strip(" [")
                    if hd:
                        stage = hd
                elif not ln.startswith(" ") and not re.search(r"\d-\d", ln) and len(ln.strip()) < 60:
                    stage = ln.strip()
                    cur = None if re.search(r"(?i)round|final|leg", ln) else cur
    return rows


# ---------------------------------------------------------------- matching helpers
STOP = set("fc cf afc sc ac as ss ssc us fk sk cd ca club de the calcio cp sv if bk fbc ec se cr sd ud rc rcd nk mfk fc. "
           "1 05 04 1905 tsv vfb vfl sv 1. kf ks ofk sfc tj oc ogc aj rb ifk united utd city".split()) - {"united", "utd", "city"}


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s = s.replace("ø", "o").replace("æ", "ae").replace("ß", "ss").replace("ł", "l").replace("đ", "d").replace("ı", "i")
    toks = [w for w in re.sub(r"[^a-z0-9]+", " ", s).split() if w not in STOP]
    return toks or re.sub(r"[^a-z0-9]+", " ", s).split()


def sim(a, b):
    ta, tb = norm(a), norm(b)
    r = difflib.SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio()
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    hit = sum(1 for w in short if len(w) >= 3 and any(x.startswith(w) or w.startswith(x) for x in long_ if len(x) >= 3))
    tok = hit / len(short) if short else 0
    return max(r, tok * 0.95)


def pair(A, B, tol, keyf=lambda r: r["date"]):
    """Greedy one-to-one pairing of rows of A and B whose dates differ by <= tol days. Returns (pairs, unmatched_A)."""
    byday = collections.defaultdict(list)
    for j, b in enumerate(B):
        byday[keyf(b)].append(j)
    cands = []
    for i, a in enumerate(A):
        d0 = datetime.date.fromisoformat(keyf(a))
        for k in range(-tol, tol + 1):
            for j in byday.get((d0 + datetime.timedelta(days=k)).isoformat(), []):
                b = B[j]
                s1 = min(sim(a["home"], b["home"]), sim(a["away"], b["away"]))
                s2 = min(sim(a["home"], b["away"]), sim(a["away"], b["home"]))
                if max(s1, s2) >= 0.55:
                    cands.append((max(s1, s2) - 0.001 * abs(k), i, j, s2 > s1, k))
    cands.sort(key=lambda x: (-x[0], x[1], x[2]))
    ua, ub, pairs = set(), set(), []
    for s, i, j, swapped, k in cands:
        if i in ua or j in ub:
            continue
        ua.add(i)
        ub.add(j)
        pairs.append((A[i], B[j], swapped, k))
    return pairs, [a for i, a in enumerate(A) if i not in ua]


CONF_HDR = ["scope", "date", "type", "source_a", "home_a", "away_a", "score_a", "endpoint_a", "source_b", "home_b", "away_b",
            "score_b", "endpoint_b", "settled_by", "note"]


def compare(scope, A, B, tol, conflicts, label_a, label_b):
    pairs, un = pair(A, B, tol)
    agree = dis = shift = 0
    for a, b, swapped, k in pairs:
        sa = (a["home_score"], a["away_score"])
        sb = (b["home_score"], b["away_score"]) if not swapped else (b["away_score"], b["home_score"])
        typ = None
        if sa != sb:
            typ = "SCORE_DIFF" + ("_AND_HOME_AWAY_REVERSED" if swapped else "")
        elif swapped:
            typ = "HOME_AWAY_REVERSED"
        if k:
            shift += 1
        if typ:
            dis += 1
            conflicts.append([scope, a["date"], typ, label_a, a["home"], a["away"], f"{a['home_score']}-{a['away_score']}",
                              a["endpoint"], label_b, b["home"], b["away"], f"{b['home_score']}-{b['away_score']}",
                              b["endpoint"], "", f"date_b={b['date']} ref_a={a['source_ref'][:60]} ref_b={b['source_ref'][:70]}"])
        else:
            agree += 1
    return len(pairs), agree, dis, len(un), shift


def main():
    espn = espn_rows()
    wiki = wiki_rows() + coupang_rows()
    # quarantine: a box dated after the same page's Final (and not itself in a Final section) has an impossible date
    fin = {}
    for r in wiki:
        if re.fullmatch(r"finals?", r["stage"].split(" / ")[-1].strip().lower()):
            fin[r["_key"]] = max(fin.get(r["_key"], ""), r["date"])
    keep, susp = [], []
    for r in wiki:
        last = r["stage"].split(" / ")[-1].strip().lower()
        if r["_key"] in fin and r["date"] > fin[r["_key"]] and "final" not in r["stage"].lower().replace("semi-final", "").replace("quarter-final", "").replace("semifinal", "").replace("quarterfinal", ""):
            susp.append(r)
        else:
            keep.append(r)
    with open(os.path.join(PRIV, "suspect_rows.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=HDR + ["reason"], extrasaction="ignore")
        w.writeheader()
        for r in susp:
            w.writerow(dict(r, reason="DATE_AFTER_FINAL_ON_SAME_PAGE final=" + fin[r["_key"]]))
    log("wiki rows quarantined (dated after the page's own Final)", len(susp), dict(collections.Counter(r["_key"] for r in susp)))
    wiki = keep
    rs = rsssf_rows()
    log("espn completed events parsed", len(espn), "| wiki boxes with full date+score", len(wiki), "| rsssf cup lines", len(rs))
    conflicts = []

    # ---- scope evidence: every ESPN/wiki row per scope and calendar year (all years, also outside the gap list)
    ev = collections.Counter()
    for r in espn + wiki:
        if W0 <= r["date"] <= W1:
            ev[(r["scope"], r["date"][:4], r["source_id"])] += 1
    with open(os.path.join(HERE, "scope_evidence.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["scope", "year", "source_id", "completed_matches_in_window"])
        for sc in MY_SCOPES:
            for y in range(2011, 2027):
                for sid in ("espn_site_api", "wikipedia_en"):
                    if any(k[0] == sc and k[2] == sid for k in ev):
                        w.writerow([sc, y, sid, ev.get((sc, str(y), sid), 0)])

    # ---- admitted rows: gap years of this group's scopes, inside the window
    out, seen, dup = [], set(), 0
    for r in espn + wiki:
        if r["scope"] not in gap_years or not (W0 <= r["date"] <= W1) or r["date"][:4] not in gap_years[r["scope"]]:
            continue
        k = (r["scope"], r["date"], r["home"], r["away"], r["source_id"])
        if k in seen:
            dup += 1
            log("duplicate dropped", k, r["source_ref"])
            continue
        seen.add(k)
        out.append(r)
    out.sort(key=lambda r: (r["scope"], r["source_id"], r["date"], r["home"], r["away"]))
    with open(os.path.join(PRIV, "matches.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=HDR, extrasaction="ignore")
        w.writeheader()
        w.writerows(out)
    log("matches.csv rows", len(out), "duplicates dropped", dup)

    # ---- undated.csv : RSSSF cup lines (day and month only; the page gives the season, not the year)
    with open(os.path.join(PRIV, "undated.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(HDR)
        for r in rs:
            md = f"--{r['md'][0]:02d}-{r['md'][1]:02d}" if r["md"] else ""
            w.writerow([r["scope"], "Soccer", r["season"], "", r["home"], r["away"], r["hs"], r["as_"], "", r["stage"],
                        "UNKNOWN_ET" if not r["note"] else "SEE_NOTE", "rsssf",
                        f"rsssf:{r['key']} month_day={md} note={r['note']}"])

    # ---- coverage.csv
    cov = collections.defaultdict(list)
    for r in out:
        cov[(r["scope"], r["date"][:4], r["source_id"])].append(r)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["scope", "year", "source_id", "rows", "first_date", "last_date", "endpoint_mix"])
        for k in sorted(cov):
            v = cov[k]
            mix = collections.Counter(r["endpoint"] for r in v)
            w.writerow(list(k) + [len(v), min(r["date"] for r in v), max(r["date"] for r in v),
                                  ";".join(f"{a}={b}" for a, b in sorted(mix.items()))])

    # ---- crosscheck.csv : first-pass rows against the original feed (ESPN), all overlapping games
    fp = collections.defaultdict(list)
    for r in csv.DictReader(open(FIRST, encoding="utf8")):
        fp[(r["scope"], r["source_id"])].append(r)
    espn_by = collections.defaultdict(list)
    for r in espn:
        espn_by[r["scope"]].append(r)
    WORKAROUND = {"worldfootballr_fbref"}
    with open(os.path.join(HERE, "crosscheck.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["scope", "first_pass_source", "original_source", "compared", "agree", "disagree",
                    "first_pass_rows_in_overlap", "not_paired", "paired_with_1_day_shift", "first_pass_source_type"])
        for (scope, sid) in sorted(fp, key=lambda k: (k[1] not in WORKAROUND, k[0], k[1])):
            B = espn_by.get(scope, [])
            if not B:
                continue
            years = {b["date"][:4] for b in B}
            A = [a for a in fp[(scope, sid)] if a["date"][:4] in years]
            if not A:
                continue
            n, ag, di, un, sh = compare(scope, A, B, 1, conflicts, "first_pass:" + sid, "espn_site_api")
            w.writerow([scope, sid, "espn_site_api", n, ag, di, len(A), un, sh, "workaround" if sid in WORKAROUND else "original"])

    # ---- crosscheck_secondary.csv : this pass's Wikipedia rows against ESPN (dated) and RSSSF (day+month)
    with open(os.path.join(HERE, "crosscheck_secondary.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["scope", "source_a", "source_b", "compared", "agree", "disagree", "a_rows", "not_paired", "note"])
        wk = collections.defaultdict(list)
        for r in wiki:
            wk[r["scope"]].append(r)
        for scope in sorted(wk):
            B = espn_by.get(scope, [])
            if B:
                years = {b["date"][:4] for b in B}
                A = [a for a in wk[scope] if a["date"][:4] in years]
                n, ag, di, un, sh = compare(scope, A, B, 1, conflicts, "wikipedia_en", "espn_site_api")
                w.writerow([scope, "wikipedia_en", "espn_site_api", n, ag, di, len(A), un, f"date+teams+score; {sh} pairs one day apart (ESPN date is UTC)"])
        # RSSSF: season + day + month + teams + score (RSSSF prints no year)
        rsb = collections.defaultdict(list)
        for r in rs:
            if r["md"]:
                rsb[r["scope"]].append(r)
        for scope in sorted(rsb):
            A = wk.get(scope, [])
            n = ag = di = 0
            used = set()
            for a in A:
                best = None
                for j, b in enumerate(rsb[scope]):
                    if j in used or (int(a["date"][5:7]), int(a["date"][8:10])) != b["md"]:
                        continue
                    yrs = re.findall(r"\d{4}", b["season"]) or [b["key"][-4:]]
                    y0 = int(yrs[0])
                    if int(a["date"][:4]) not in (y0, y0 + 1):
                        continue
                    s = min(sim(a["home"], b["home"]), sim(a["away"], b["away"]))
                    if s >= 0.55 and (best is None or s > best[0]):
                        best = (s, j)
                if best:
                    b = rsb[scope][best[1]]
                    used.add(best[1])
                    n += 1
                    if (int(a["home_score"]), int(a["away_score"])) == (b["hs"], b["as_"]):
                        ag += 1
                    else:
                        di += 1
                        conflicts.append([scope, a["date"], "SCORE_DIFF", "wikipedia_en", a["home"], a["away"],
                                          f"{a['home_score']}-{a['away_score']}", a["endpoint"], "rsssf", b["home"], b["away"],
                                          f"{b['hs']}-{b['as_']}", b["note"], "", f"rsssf page {b['key']} season {b['season']} ref_a={a['source_ref'][:60]}"])
            w.writerow([scope, "wikipedia_en", "rsssf", n, ag, di, len(A), len(A) - n,
                        f"season+day+month+teams+score; RSSSF cup lines with a date: {len(rsb[scope])}"])

    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(CONF_HDR)
        w.writerows(conflicts)
    log("conflicts", len(conflicts))
    open(os.path.join(PRIV, "normalize_log.txt"), "w", encoding="utf8").write("\n".join(LOG) + "\n")
    print("\n".join(LOG[-12:]))


if __name__ == "__main__":
    main()
