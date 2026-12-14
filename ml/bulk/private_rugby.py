"""Private, local-only rugby downloads (round of 8 December 2026). Nothing built here is committed or published.

    python -m ml.bulk.private_rugby superleague      (download Super League match centre, 2025 and 2026)
    python -m ml.bulk.private_rugby nrlnet           (download NRL Network competitions missing from the v30.1 private tables)
    python -m ml.bulk.private_rugby build            (offline rebuild of tables, COVERAGE, RECEIPTS, PROVENANCE)

All raw bodies and tables go to ~/sports_private_data/rugby/ (outside the repository). Every request goes through
``ml.bulk_history.fetch`` via ``ml.bulk.rugby_league.Fetcher`` (cache by URL, one request at a time, at least 1.6 s apart,
back-off on 429/5xx). Rows captured now are history, never point-in-time evidence for an earlier forecast.

lnr.fr (Top 14, Pro D2) is deliberately NOT downloaded: only its terms page was read (see LNR_CLAUSE).
"""
from __future__ import annotations

import argparse
import csv
import re
import urllib.parse
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from ml.bulk import rugby_league as rl
from ml.bulk.rugby_league import Fetcher, clean, num, write_csv

BASE = (Path.home() / "sports_private_data/rugby")
RAW, TABLES = BASE / "raw", BASE / "tables"
ROOT = Path(__file__).resolve().parents[2]
RLP_GAMES = ROOT / "research" / "bulk_history" / "rugby_league" / "v30.1" / "GAMES.csv"
DELAY = 1.6
SL = "https://www.superleague.co.uk"
SL_SOURCE = "superleague.co.uk match centre"
SL_COMP = "Rugby League/Super League"
YEARS = (2025, 2026)

# NRL Network competitions listed by nrl.com's own draw filter that the v30.1 private tables do not hold (youth sides left out)
NRL_EXTRA = {
    119: "Rugby League/NRL Pre-Season Challenge", 115: "Rugby League/NRL State Championship",
    145: "Rugby League/All Stars", 169: "Rugby League/Women's All Stars",
    135: "Rugby League/Women's Internationals", 196: "Rugby League/Women's Internationals",
    157: "Rugby League/Women's World Cup", 130: "Rugby League/Wheelchair World Cup",
    162: "Rugby League/NSW Women's Premiership", 179: "Rugby League/QRL Women's Premiership",
    167: "Rugby League/Women's National Championship",
}

# header codes of the player table, as expanded by the page's own "Stats Key"
SL_STATS = {
    "T": "tries", "TA": "try_assists", "TK": "tackles", "MT": "marker_tackles", "MI": "missed_tackles", "TB": "tackle_busts",
    "AT": "attacking_kicks", "C": "carries", "M": "metres", "AG": "average_gain", "CB": "clean_breaks",
    "DR": "dummy_half_runs", "E": "errors", "FT": "forty_twenties", "G": "goals", "MG": "missed_goals", "OF": "offloads",
    "P": "penalties_conceded_or_listed", "DG": "drop_goals", "KGP": "kicks_in_general_play", "YC": "yellow_cards",
    "RC": "red_cards",
}
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}

LNR_CLAUSE = ("https://www.lnr.fr/page/cgu section 4.1: reproduction is allowed only 'pour un usage personnel et strictement "
              "privé', but 'Il est également interdit ... d'utiliser des logiciels en vue notamment d'obtenir un accès non "
              "autorisé au Contenu et d'accéder aux Sites par un autre moyen que l'interface qui est fournie à l'Utilisateur "
              "des Sites par la LNR à cet effet.' Read as a ban on software/automated access: nothing else was requested.")
SL_TERMS = ("https://www.superleague.co.uk/terms 2.1: 'limited licence to download the materials contained on the Site to a "
            "single personal computer ... solely for personal, non-commercial use'; no clause on robots, scraping or databases.")
NRL_TERMS = ("https://www.nrl.com/terms-of-use/ (same text on qrl.com.au and nswrl.com.au) 12: users may 'download information "
             "from the NRL Network and print out that information, but only for their own private, non-commercial use'; no "
             "clause on robots, scraping or databases.")


# ------------------------------------------------------------------ Super League URLs
def sl_load_url() -> str:
    """The request the match-centre page makes on load (htmx hx-get="" with hx-vals {"load": true})."""
    return f"{SL}/match-centre?load=true"


def sl_season_url(season_id: str, comp_id: str = "1") -> str:
    """The request the page's filter form makes when a season is chosen."""
    return f"{SL}/match-centre?compId={comp_id}&seasonId={season_id}&teamId=&filter=matches&cat=men"


def sl_week_url(week_id: str) -> str:
    """The request the week carousel makes (the slide's own data- attributes as query values)."""
    q = [("week", week_id), ("swap", "#row-matches-men"), ("target", "#holder-matches-men"), ("cat", "men"),
         ("hidden", "holder-matches-men"), ("shown", "tab-pane-placeholder")]
    return f"{SL}/match-centre?" + urllib.parse.urlencode(q)


def sl_report_url(mid: str) -> str:
    return f"{SL}/match-centre/report/{mid}"


# ------------------------------------------------------------------ Super League parsers
def sl_seasons(page: str) -> dict[int, str]:
    sel = re.search(r'<select[^>]*name="seasonId"[^>]*>(.*?)</select>', page, re.S)
    out = {}
    for val, label in re.findall(r'<option value="(\d+)"[^>]*>\s*(\d{4})\s*<', sel.group(1) if sel else ""):
        out[int(label)] = val
    return out


def sl_weeks(page: str) -> list[tuple[str, str]]:
    """(week id, label) from the carousel, in order."""
    out = []
    for chunk in re.split(r'<div class="carousel-item ', page)[1:]:
        wid = re.search(r'data-week="(\d+)"', chunk)
        lab = re.search(r'class="carousel-text">(.*?)</span>', chunk, re.S)
        if wid:
            out.append((wid.group(1), clean(lab.group(1)) if lab else ""))
    return out


def sl_cards(page: str) -> list[dict]:
    """Match cards of one week page: id, short names, scores, half-time, venue."""
    out = []
    for chunk in re.split(r'<div class="card match-card', page)[1:]:
        m = re.search(r'href="/match-centre/(report|preview)/(\d+)"', chunk)
        if not m:
            continue
        names = [clean(x) for x in re.findall(r'<span class="d-none d-md-block">(.*?)</span>', chunk, re.S)]
        logos = re.findall(r'frontend/_img/(\d+)_full\.png', chunk)
        score = re.search(r'full-time-score[^"]*">(.*?)</p>', chunk, re.S)
        digits = re.findall(r'<span class="digit">\s*(\d+)\s*</span>', score.group(1)) if score else []
        ht = re.search(r"HT(?:&nbsp;|\s)*(\d+)\s*-\s*(\d+)", chunk)
        ven = re.search(r'<p class="text-center (?:venue|detail timezone\s*)">(.*?)</p>', chunk, re.S)
        state = re.search(r'class="fulltime-text[^"]*">(.*?)</span>', chunk, re.S)
        out.append(dict(kind=m.group(1), match_id=m.group(2), home=names[0] if names else "",
                        away=names[1] if len(names) > 1 else "", home_team_id=logos[0] if logos else "",
                        away_team_id=logos[1] if len(logos) > 1 else "", home_score=int(digits[0]) if digits else "",
                        away_score=int(digits[1]) if len(digits) > 1 else "", ht_home=int(ht.group(1)) if ht else "",
                        ht_away=int(ht.group(2)) if ht else "", venue=clean(ven.group(1)) if ven else "",
                        state=clean(state.group(1)) if state else ""))
    return out


def _date(text: str) -> tuple[str, str]:
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)\s+([A-Z][a-z]{2})[a-z]*\s+(\d{4})(?:[\s|]*(\d{1,2}:\d{2}))?", text)
    if not m or m.group(2) not in MONTHS:
        return "", ""
    return date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1))).isoformat(), m.group(4) or ""


def _names(cell: str) -> list[tuple[str, int]]:
    """'A Player x2<br /> B Player' -> [('A Player', 2), ('B Player', 1)]."""
    out = []
    for part in re.split(r"<br\s*/?>", cell):
        t = clean(part)
        if not t:
            continue
        m = re.match(r"(.*?)\s+x\s*(\d+)$", t)
        out.append((m.group(1), int(m.group(2))) if m else (t, 1))
    return out


def _pid(chunk: str) -> str:
    m = re.search(r"/images/(\d+)\.png", chunk)
    return f"slweb-img:{m.group(1)}" if m else ""


def parse_sl_report(t: str) -> dict | None:
    """One match report page -> header, scorers, lineups, events, player stats."""
    if "matchreportheader" not in t:
        return None
    g: dict = {}
    comp = clean((re.search(r'<h3 class="competition[^"]*">(.*?)</h3>', t, re.S) or [None, ""])[1])
    g["competition_title"] = comp
    g["round"] = (re.search(r"\bRD:\s*(.+)$", comp) or [None, ""])[1]
    detail = (re.search(r'<p class="detail d-block text-center">(.*?)</p>', t, re.S) or [None, ""])[1]
    g["date"], g["kickoff_local"] = _date(clean(detail))
    scores = [clean(x) for x in re.findall(r'<p class="score">(.*?)</p>', t, re.S)][:2]
    g["home_score"], g["away_score"] = (num(scores[0]), num(scores[1])) if len(scores) == 2 else ("", "")
    g["status"] = clean((re.search(r'<p class="full-time">(.*?)</p>', t, re.S) or [None, ""])[1])
    g["venue"] = clean((re.search(r'<p class="venue my-2">(.*?)</p>', t, re.S) or [None, ""])[1])
    g["home_team"] = clean((re.search(r'<h2 class="home text-center pt-2">(.*?)</h2>', t, re.S) or [None, ""])[1])
    g["away_team"] = clean((re.search(r'<h2 class="text-center pt-2 away">(.*?)</h2>', t, re.S) or [None, ""])[1])

    scorers = []
    head = t[t.find('class="row scorers'):t.find("end match report header")]
    for chunk in re.split(r'<p class="score-type[^"]*">', head)[1:]:
        kind = clean(chunk.split("</p>")[0])
        cells = re.findall(r'<div class="col-6 text-(?:end|left) p[rl]-2">\s*<p>(.*?)</p>', chunk, re.S)
        for side, cell in zip(("home", "away"), cells):
            for name, n in _names(cell):
                scorers.append(dict(side=side, score_type=kind, player_name=name, count=n))

    lineups = []
    a, b = t.find('id="lineup"'), t.find('id="livestats"', t.find('id="lineup"'))
    block = t[a:b] if a >= 0 else ""
    columns = re.split(r'<div class="col-6 col-sm-6 col-md-6 (home|away)">', block)
    for side, col in zip(columns[1::2], columns[2::2]):
        ul = re.search(r'<ul class="teamhold">(.*?)</ul>', col, re.S)
        for order, li in enumerate(re.findall(r"<li[^>]*>(.*?)</li>", ul.group(1) if ul else "", re.S), 1):
            pos = re.search(r'<div class="position">\s*<p[^>]*><span>(.*?)</span>', li, re.S)
            slot = re.search(r"<h3[^>]*>(.*?)</h3>", li, re.S)
            name = re.search(r'<p class="player-name[^"]*">(.*?)</p>', li, re.S)
            if not name or not clean(name.group(1)):
                continue
            lineups.append(dict(side=side, order=order, slot=clean(slot.group(1)) if slot else "",
                                position=clean(pos.group(1)) if pos else "", player_name=clean(name.group(1)),
                                player_id=_pid(li)))
    # the page prints one shared position column (inside the home list): the away list takes it by the same order
    home = {x["order"]: x for x in lineups if x["side"] == "home"}
    for x in lineups:
        if x["side"] == "away" and not x["position"] and x["order"] in home:
            x["position"], x["slot"] = home[x["order"]]["position"], home[x["order"]]["slot"]

    events = []
    a = t.find('id="commentary"')
    b = t.find('id="player-stats"', a)
    for seq, chunk in enumerate(re.split(r'<div class="row hold ', t[a:b] if a >= 0 else "")[1:], 1):
        mins = re.search(r'class="d-inline-block mins">\s*<span>(.*?)</span>', chunk, re.S)
        badge = re.search(r'<p class="d-inline-block badge[^"]*">(.*?)</p>', chunk, re.S)
        sc = re.findall(r'<p class="d-block score">\s*<span>(.*?)</span>', chunk, re.S)
        det = re.search(r'<p class="py-3">(.*?)</p>', chunk, re.S)
        events.append(dict(page_order=seq, minute=clean(mins.group(1)) if mins else "",
                           event_type=clean(badge.group(1)) if badge else "", home_score=clean(sc[0]) if sc else "",
                           away_score=clean(sc[1]) if len(sc) > 1 else "", detail=clean(det.group(1)) if det else "",
                           player_id=_pid(chunk)))

    players = []
    for side in ("home", "away"):
        tab = re.search(rf'<table class="[^"]*\b{side}-team">(.*?)</table>', t, re.S)
        if not tab:
            continue
        codes = [clean(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", tab.group(1), re.S)]
        codes = [c for c in codes if c in SL_STATS]
        body = (re.search(r"<tbody>(.*?)</tbody>", tab.group(1), re.S) or [None, ""])[1]
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
            cells = re.findall(r"<td([^>]*)>(.*?)</td>", tr, re.S)
            if len(cells) != len(codes) + 2:
                continue
            values = [clean(v) for _, v in cells[2:]]
            row = dict(side=side, player_name=clean(cells[1][1]), player_id=_pid(cells[0][1]),
                       has_any_stat="Y" if any(v not in ("-", "") for v in values) else "N")
            for code, v in zip(codes, values):
                row[SL_STATS[code]] = "" if v in ("-", "") else num(v)
            players.append(row)
    g.update(scorers=scorers, lineups=lineups, events=events, players=players)
    return g


# ------------------------------------------------------------------ Super League download / build
def _complete(table_rows: int, named: int, derived: int, points) -> str:
    """The site drops some players from older player tables: a side's sums count only when nobody is visibly missing."""
    return "Y" if table_rows >= named > 0 and derived == points else "N"


def sl_walk(f: Fetcher, log=print):
    """Yield (season, week label, week id, card) for every card; downloads only when the fetcher is online."""
    front = f.text(sl_load_url()) or ""
    seasons = sl_seasons(front)
    for year in YEARS:
        if year not in seasons:
            log(f"season {year} not offered by the page")
            continue
        weeks = sl_weeks(f.text(sl_season_url(seasons[year])) or "")
        log(f"Super League {year}: season id {seasons[year]}, {len(weeks)} match weeks")
        for wid, label in weeks:
            for card in sl_cards(f.text(sl_week_url(wid)) or ""):
                yield year, label, wid, card


def download_superleague(log=print) -> dict:
    f = Fetcher(RAW, "private_rugby", delay=DELAY, index_name="url_index_sl.json")
    n = 0
    try:
        for _, _, _, card in sl_walk(f, log):
            if card["kind"] == "report":
                f.get(sl_report_url(card["match_id"]))
                n += 1
                if n % 25 == 0:
                    log(f"  {n} reports")
    finally:
        f.close()
    return dict(reports=n, fetched=f.fetched)


def build_superleague(f: Fetcher) -> dict:
    out = defaultdict(list)
    seen = set()
    for year, label, wid, card in sl_walk(f, log=lambda s: None):
        mid = card["match_id"]
        if mid in seen:
            continue
        seen.add(mid)
        if card["kind"] != "report":
            out["not_played"].append(dict(season=str(year), match_id=mid, week=label, home=card["home"], away=card["away"]))
            continue
        url = sl_report_url(mid)
        t = f.text(url)
        r = parse_sl_report(t) if t else None
        if not r:
            out["gaps"].append(dict(season=str(year), url=url, why=f.status(url) or "not downloaded"))
            continue
        gid = f"slweb:{mid}"
        base = dict(competition=SL_COMP, season=str(year), game_id=gid, date=r["date"])
        tail = dict(source=SL_SOURCE, source_url=url)
        home, away = r["home_team"] or card["home"], r["away_team"] or card["away"]
        teams = {"home": home, "away": away}
        out["games"].append(dict(base, match_week=label, round=r["round"], competition_title=r["competition_title"],
                                 kickoff_local=r["kickoff_local"], home_team=home, away_team=away,
                                 home_team_id=card["home_team_id"], away_team_id=card["away_team_id"],
                                 home_score=r["home_score"], away_score=r["away_score"], ht_home=card["ht_home"],
                                 ht_away=card["ht_away"], status=r["status"] or card["state"],
                                 venue=r["venue"] or card["venue"], **tail))
        for x in r["lineups"]:
            out["lists"].append(dict(base, team=teams[x["side"]], **x, **tail))
        for x in r["events"]:
            out["events"].append(dict(base, **x, **tail))
        for x in r["scorers"]:
            out["scorers"].append(dict(base, team=teams[x["side"]], **x, **tail))
        for x in r["players"]:
            out["players"].append(dict(base, team=teams[x["side"]], opponent=teams["away" if x["side"] == "home" else "home"],
                                       **x, **tail))
        for side in ("home", "away"):
            rows = [x for x in r["players"] if x["side"] == side]
            if not any(x["has_any_stat"] == "Y" for x in rows):
                continue
            tot = {k: sum(x.get(k) or 0 for x in rows) for k in SL_STATS.values() if k != "average_gain"}
            pts = r[f"{side}_score"]
            derived = 4 * tot["tries"] + 2 * tot["goals"] + tot["drop_goals"]
            named = sum(1 for x in r["lineups"] if x["side"] == side)
            out["teams"].append(dict(base, team=teams[side], side=side, points=pts, player_table_rows=len(rows),
                                     lineup_players=named, **tot, points_from_player_table=derived,
                                     reconciles="Y" if derived == pts else "N",
                                     player_table_complete=_complete(len(rows), named, derived, pts),
                                     derivation="sum of the player table (the page's team-stats feed was refused)", **tail))
    return out


# ------------------------------------------------------------------ NRL Network gaps
@contextmanager
def nrl_comps(comps: dict):
    """Run the committed nrl.com reader over another competition list without editing it."""
    old = rl.NRL_COMPS
    rl.NRL_COMPS = comps
    try:
        yield
    finally:
        rl.NRL_COMPS = old


def download_nrlnet(log=print) -> dict:
    f = Fetcher(RAW, "private_rugby", delay=DELAY, index_name="url_index_nrlnet.json")
    try:
        with nrl_comps(NRL_EXTRA):
            return rl.download_nrlcom(f, YEARS, log=log)
    finally:
        f.close()


def build_nrlnet(f: Fetcher) -> dict:
    with nrl_comps(NRL_EXTRA):
        built = rl.build_nrlcom(f, YEARS)
        listed = []
        for year in YEARS:
            for comp, label in NRL_EXTRA.items():
                fx = rl.nrl_fixtures(f, comp, year)
                if fx:
                    done = [x for x in fx if x["mode"] == "Post" or x["state"] == "FullTime"]
                    listed.append((label, str(year), len(fx), len(done)))
    games = {g["game_id"]: g for g in built["games"]}
    for g in built["games"]:
        g["date"] = g["start_utc"][:10]
    for key, rows in built.items():
        if key == "games":
            continue
        for r in rows:
            g = games[r["game_id"]]
            r.update(date=g["date"], source=g["source"], source_url=g["source_url"])
    built["listed"] = listed
    return built


# ------------------------------------------------------------------ build
def _rlp_check(sl_games: list[dict]) -> list[str]:
    """Compare date and score pairs with the Rugby League Project table already in the repository (second source)."""
    if not RLP_GAMES.exists():
        return ["Rugby League Project table not found"]
    with open(RLP_GAMES, newline="", encoding="utf-8") as fh:
        rlp = [r for r in csv.DictReader(fh) if r["competition"] == SL_COMP and r["season"] in {str(y) for y in YEARS}]
    lines = []
    for year in map(str, YEARS):
        a = Counter((g["date"], str(g["home_score"]), str(g["away_score"])) for g in sl_games if g["season"] == year)
        b = Counter((r["date"], r["home_score"], r["away_score"]) for r in rlp if r["season"] == year)
        both = sum((a & b).values())
        lines.append(f"{year}: site {sum(a.values())} games, RLP {sum(b.values())}, same date+score {both}; "
                     f"site only {sorted((a - b).elements())[:6]}; RLP only {sorted((b - a).elements())[:6]}")
    return lines


def _cover(coverage, competition, season, table, rows, expected, note=""):
    coverage.append(dict(competition=competition, season=season, table=table, rows=len(rows), games_expected=expected,
                         games_found=len({r["game_id"] for r in rows}), note=note))


def build() -> dict:
    f = Fetcher(RAW, "private_rugby", offline=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    sl = build_superleague(f)
    nrl = build_nrlnet(f)
    coverage: list[dict] = []
    summary = {}
    sl_tables = (("SL_GAMES", "games"), ("SL_TEAM_GAME_STATS", "teams"), ("SL_PLAYER_GAME_STATS", "players"),
                 ("SL_TEAM_LISTS", "lists"), ("SL_EVENTS", "events"), ("SL_SCORERS", "scorers"))
    for name, key in sl_tables:
        write_csv(TABLES / f"{name}.csv", sl[key])
        summary[name] = len(sl[key])
        for year in map(str, YEARS):
            expected = sum(1 for g in sl["games"] if g["season"] == year) + sum(1 for g in sl["gaps"] if g["season"] == year)
            _cover(coverage, SL_COMP, year, name, [r for r in sl[key] if r["season"] == year], expected,
                   "expected = match-centre cards with a report link")
    nrl_tables = (("NRLNET_GAMES", "games"), ("NRLNET_TEAM_GAME_STATS_LONG", "teamstats"),
                  ("NRLNET_PLAYER_GAME_STATS", "players"), ("NRLNET_TEAM_LISTS", "lists"), ("NRLNET_TIMELINE", "timeline"),
                  ("NRLNET_OFFICIALS", "officials"), ("NRLNET_COACH_GAMES", "coaches"))
    for name, key in nrl_tables:
        write_csv(TABLES / f"{name}.csv", nrl[key])
        summary[name] = len(nrl[key])
        for label in sorted({x[0] for x in nrl["listed"]}):
            for year in map(str, YEARS):
                listed = [x for x in nrl["listed"] if x[0] == label and x[1] == year]
                if listed:
                    _cover(coverage, label, year, name, [r for r in nrl[key] if r["competition"] == label and r["season"] == year],
                           sum(x[3] for x in listed), f"completed of {sum(x[2] for x in listed)} listed in the draw")
    for comp in ("Rugby Union/Top 14", "Rugby Union/Pro D2"):
        for season in ("2025-26", "2026-27"):
            coverage.append(dict(competition=comp, season=season, table="ALL", rows=0, games_expected="", games_found=0,
                                 note="not downloaded: lnr.fr terms bar software access (PROVENANCE.md)"))
    write_csv(BASE / "COVERAGE.csv", coverage, ("competition", "season", "table", "rows", "games_expected", "games_found", "note"))
    write_csv(BASE / "RECEIPTS.csv", f.receipts(), ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"))
    attempts = [
        dict(url_or_host="www.lnr.fr", status="TERMS_REFUSED", note=LNR_CLAUSE),
        dict(url_or_host=f"{SL}/plugins/match_report/load_match_stats.php", status="REFUSED_BY_SERVER",
             note="the report page's own script calls it; the server answered 'No Access' (one request); not retried"),
        dict(url_or_host=f"{SL}/match-centre (women, wheelchair tabs)", status="NO_DATA",
             note="the tabs offer no season or match"),
        dict(url_or_host="www.qrl.com.au/draw/ and www.nswrl.com.au/draw/", status="NO_DATA",
             note="their competition filters list no pre-season trial competition for Queensland Cup or NSW Cup"),
    ]
    attempts += [dict(url_or_host=a["url"], status=a["status"], note=a.get("note", ""))
                 for a in f.attempts() if f.cached(a["url"]) is None]
    write_csv(BASE / "SOURCE_ATTEMPTS.csv", attempts, ("url_or_host", "status", "note"))
    checks = []
    for label, rows in (("SL", sl["games"]), ("NRLNET", nrl["games"])):
        ids = Counter(r["game_id"] for r in rows)
        checks.append(f"{label} games {len(rows)}, duplicate game ids {sum(1 for v in ids.values() if v > 1)}")
    bad = [r for r in sl["teams"] if r["reconciles"] != "Y"]
    checks.append(f"SL team-games with stats {len(sl['teams'])}; player-table points differ from the score in {len(bad)}: "
                  + "; ".join(f"{r['game_id']} {r['team']} {r['points_from_player_table']}!={r['points']}" for r in bad[:10]))
    for year in map(str, YEARS):
        rows = [r for r in sl["teams"] if r["season"] == year]
        checks.append(f"SL {year}: player_table_complete=Y for {sum(r['player_table_complete'] == 'Y' for r in rows)} of "
                      f"{len(rows)} team-games; the rest are lower bounds (the site omits players from its table)")
    with_stats = {r["game_id"] for r in sl["teams"]}
    checks.append("SL games with an all-blank player table: "
                  + (", ".join(g["game_id"] for g in sl["games"] if g["game_id"] not in with_stats) or "none"))
    checks.append(f"SL report gaps {len(sl['gaps'])}; unplayed/preview cards {len(sl['not_played'])}")
    checks += _rlp_check(sl["games"])
    (BASE / "PROVENANCE.md").write_text("\n".join([
        "# Rugby: private local copies (round of 8 December 2026)", "",
        "Personal, non-commercial, local use only. Never commit or publish these rows or raw bodies.",
        "Rows captured now are history, never point-in-time evidence for an earlier forecast.",
        "No odds or prices are stored. Code: ml/bulk/private_rugby.py (fetcher: ml.bulk_history.fetch).", "",
        "## Terms relied on", f"- Super League: {SL_TERMS}", f"- NRL Network: {NRL_TERMS}", f"- LNR (STOPPED): {LNR_CLAUSE}", "",
        "## Notes",
        "- SL_TEAM_GAME_STATS is the sum of the published player table, not the site's team feed. Use sums only where",
        "  player_table_complete=Y: many 2025 tables leave out players who are in the lineup and scorer list.",
        "- A blank stat is the page's '-'. Away-team position and slot copy the page's single shared position column.",
        "- SL pages publish no referee, attendance or coaches. slweb-img ids come from player image names.",
        "- The v30.1 private nrl.com tables (~/sports_bulk_cache/rugby_league/private_nrlcom_tables/) already",
        "  hold NRL, NRLW, Origin, NSW Cup, Queensland Cup, internationals 2025-2026 with finals; NRLNET_* adds only the rest.", "",
        "## Checks", *[f"- {c}" for c in checks], ""]), encoding="utf-8")
    summary["checks"] = checks
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("superleague", "nrlnet", "build"))
    a = ap.parse_args(argv)
    log = lambda s: print(s, flush=True)
    if a.stage == "superleague":
        log(download_superleague(log))
    elif a.stage == "nrlnet":
        log(download_nrlnet(log))
    else:
        for k, v in build().items():
            log(f"{k}: {v}")


if __name__ == "__main__":
    main()
