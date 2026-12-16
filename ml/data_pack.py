"""Per-game data pack and frozen repository reference (DATA-PACK-v1, TEAM-CENTRE-v2; v30.0, CR-2026.12.03-R1).

``python -m ml one-chat prepare`` calls this for every game. From the repository's own history (the learning store, the
openfootball soccer history and the Cricsheet innings, ``ml.team_strength.history``) it gives the research chat:

- each side's season, last-5, last-10 and last-20 scoring for and against, games played, rest days and back-to-back,
  from games dated strictly before the game (the date taken in UTC and in US Eastern time, whichever is earlier);
- the competition's average and the date of the latest game the repository holds (a pack older than three days is STALE);
- the repository reference: TEAM-CENTRE-v2 expected scores turned into a probability for every supplied line by the
  same kit arithmetic the cards use (SR-KIT-v30.0).

The reference probability is frozen into the request's CONTRACTS.csv as ``baseline_p`` (the registered plan's
sporting-data-only comparator), so every card is also scored against it on identical rows. It is arithmetic from public
results, not a fitted or promoted model (ML-SEP-v1): it is the card's starting point, which sourced research then moves.

No price, line movement or tip is read. Nothing is guessed: a competition or team the history cannot name exactly, or a
side with fewer than five earlier games, gives no reference and says why.
"""
from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ml import team_strength as TS
from ml import timing as T

VERSION = "DATA-PACK-v1"
REFERENCE = "TEAM-CENTRE-v2"
EASTERN = ZoneInfo("America/New_York")
STALE_DAYS = 3                    # latest held game older than this before the game: the pack is marked STALE
MIN_TEAM_GAMES, MIN_LEAGUE_GAMES = 5, 100
SEASON_GAP_DAYS = 60              # a break this long in a competition's calendar starts a new season
PACK_FIELDS = ("card_key", "side", "field", "value", "basis")
KIT_SPORT = {"Australian Rules": "AFL"}
STOP = {"fc", "cf", "sc", "afc", "ac", "the", "club", "de", "cd", "sv", "vfb", "vfl", "fk", "if", "bk", "cp", "ca", "sd"}
NBA_NHL_LEAGUES = {"Basketball/NBA": "NBA", "Ice Hockey/NHL": "NHL"}


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower().replace("&", " and ")) if w not in STOP]


ALIASES_FILE = Path(__file__).resolve().parents[1] / "research/one_chat/COMPETITION_ALIASES.csv"


def _aliases() -> dict:
    """Exact request names that name a league after its country (COMPETITION_ALIASES.csv, 6 December 2026)."""
    import csv
    if not ALIASES_FILE.exists():
        return {}
    with ALIASES_FILE.open(newline="", encoding="utf-8") as fh:
        return {(r["sport"], tuple(_words(r["request_competition"]))): r["history_competition"] for r in csv.DictReader(fh)}


def history_competition(sport: str, competition: str, competitions) -> str | None:
    """The history's competition for a request: same sport, and its league name is the whole request name or its first
    words ("NBA Cup group stage" is Basketball/NBA; "NHL Regular Season" is Ice Hockey/NHL). The longest such name wins,
    so "NBA G League" is never read as the NBA. A request name listed exactly in COMPETITION_ALIASES.csv ("Germany
    Bundesliga 1") reads its listed competition when the history holds it. None when nothing matches exactly."""
    sport = KIT_SPORT.get(sport, sport)
    if sport == "Cricket":
        from ml import cricket_history
        return cricket_history.resolve(competition, competitions)
    want = _words(competition)
    alias = _aliases().get((sport, tuple(want)))
    if alias and alias in set(competitions):
        return alias
    best = None
    for comp in competitions:
        head, _, league = comp.partition("/")
        if not league or not (head == sport or head.startswith(sport + " ") or (sport == "Cricket" and head.startswith("Cricket"))):
            continue
        name = _words(league)
        if name and want[:len(name)] == name and (best is None or len(name) > len(_words(best.partition("/")[2]))):
            best = comp
    return best


def resolve_team(name: str, competition: str, teams) -> str | None:
    """The history's name for a side, or None. Exact, then the reviewed NBA/NHL codes, then a unique side whose words
    contain the request's words (or the reverse); never a nearest guess."""
    teams = sorted(set(teams))
    if name in teams:
        return name
    low = {t.lower(): t for t in teams}
    if name.lower() in low:
        return low[name.lower()]
    if competition in NBA_NHL_LEAGUES:
        from ml import baseline_compare as B
        hit = B.team(name, NBA_NHL_LEAGUES[competition])
        if hit in teams:
            return hit
    want = set(_words(name))
    if not want:
        return None
    hits = [t for t in teams if want <= set(_words(t)) or (set(_words(t)) and set(_words(t)) <= want)]
    if len(hits) == 1:
        return hits[0]
    nick = [t for t in teams if _words(t) and _words(t)[-1] == _words(name)[-1]]
    return nick[0] if len(nick) == 1 else None


def horizon_date(scheduled_start: str) -> str:
    """Games on or after this date are never used: the earlier of the game's UTC and US Eastern dates (the store files
    North American games under their Eastern date; v29.9 review)."""
    t = T.clock(scheduled_start, "scheduled_start")
    return min(t.astimezone(ZoneInfo("UTC")).date(), t.astimezone(EASTERN).date()).isoformat()


def _mean(values):
    return round(sum(values) / len(values), 3) if values else "MISSING"


def side_facts(prior: list[dict], team: str, horizon: str, season_start: str, innings: bool) -> dict:
    """One side's figures from games dated before the horizon (for innings: that side batting first)."""
    if innings:
        games = [r for r in prior if r["home"] == team]
        bowling = [r for r in prior if r["away"] == team]
        out = {}
        for n in (5, 10, 20):
            out[f"last{n}_first_innings_avg"] = _mean([r["hs"] for r in games[-n:]])
            out[f"last{n}_bowling_first_conceded_avg"] = _mean([r["hs"] for r in bowling[-n:]])
            for role, sample in (("bat", games), ("bowl", bowling)):
                values = [r["six"] for r in sample[-n:] if r.get("six") is not None]
                if values:
                    out[f"last{n}_{role}_six_over_avg"] = _mean(values)
                    out[f"last{n}_{role}_six_over_n"] = len(values)
        out["first_innings_games"] = len(games)
        out["bowling_first_games"] = len(bowling)
        return out
    games = [r for r in prior if team in (r["home"], r["away"])]
    pf = lambda r: r["hs"] if r["home"] == team else r["as_"]
    pa = lambda r: r["as_"] if r["home"] == team else r["hs"]
    season = [r for r in games if r["date"] >= season_start]
    out = dict(season_games=len(season), season_score_for_pg=_mean([pf(r) for r in season]),
               season_score_against_pg=_mean([pa(r) for r in season]))
    for n in (5, 10, 20):
        out[f"last{n}_score_for_pg"] = _mean([pf(r) for r in games[-n:]])
        out[f"last{n}_score_against_pg"] = _mean([pa(r) for r in games[-n:]])
    if games:
        from datetime import date
        rest = (date.fromisoformat(horizon) - date.fromisoformat(games[-1]["date"])).days
        # The horizon is the game's date, so a game the previous calendar day is one day of rest: a back-to-back.
        out.update(rest_days=rest, back_to_back="YES" if rest <= 1 else "NO", last_game_date=games[-1]["date"])
    else:
        out.update(rest_days="MISSING", back_to_back="MISSING", last_game_date="MISSING")
    return out


def season_start_of(prior: list[dict], horizon: str) -> str:
    """First date of the competition's current season: the first game after the last break of 60 days or more."""
    from datetime import date
    dates = sorted({r["date"] for r in prior})
    start = dates[0] if dates else horizon
    for a, b in zip(dates, dates[1:]):
        if (date.fromisoformat(b) - date.fromisoformat(a)).days >= SEASON_GAP_DAYS:
            start = b
    return start


def centre_v2(prior: list[dict], home: str, away: str, sport: str, season_start: str | None = None) -> dict:
    """TEAM-CENTRE-v2 expected scores from the side's last 20 games in the competition.

    Points sports (basketball, American football, Australian rules, rugby): the additive form, own attack plus opponent
    defence minus the league average, each shrunk by ten games to the league average. On 3,682 NBA games walked forward
    it scored a home-win Brier of 0.2140 with a margin calibration slope of 1.06, against 0.2211 and 1.76 for v1's average
    form (audit of 3 December 2026). Goal and run sports keep TEAM-CENTRE-v1 (average of own attack and opponent
    defence, five-game shrink), which was the better form there. The league average is the current season's once it holds
    150 games (scoring levels move between seasons), else the last 2,000 games'; the home edge uses the last 2,000 games."""
    if sport == "Ice Hockey":
        # The kit's hockey engine takes regulation scoring rates and adds the deciding overtime or shootout goal itself, so
        # final scores (which already carry that goal) would count it twice: about 0.21 goals a game in the NHL, which put
        # the reference's Over 5.5 three points high (Codex review of PR #21, confirmed walking forward over 336 games).
        prior = [dict(r, hs=r["reg_hs"], as_=r["reg_as"]) if "reg_hs" in r else r for r in prior]
    recent = prior[-2000:]
    season = [r for r in prior if season_start and r["date"] >= season_start]
    base = season if len(season) >= 150 else recent
    league = sum(r["hs"] + r["as_"] for r in base) / (2 * len(base))
    edge = sum(r["hs"] - r["as_"] for r in recent) / (len(recent) + 50)
    additive = sport in ("Basketball", "American Football", "Australian Rules", "AFL", "Rugby League", "Rugby Union")
    k = 10 if additive else TS.SHRINK

    def rates(team):
        games = [r for r in prior if team in (r["home"], r["away"])][-TS.WINDOW:]
        att = sum(r["hs"] if r["home"] == team else r["as_"] for r in games)
        dfn = sum(r["as_"] if r["home"] == team else r["hs"] for r in games)
        return (att + k * league) / (len(games) + k), (dfn + k * league) / (len(games) + k), len(games)

    oh, dh, hn = rates(home)
    oa, da, an = rates(away)
    if additive:
        mh, ma = oh + da - league + edge / 2, oa + dh - league - edge / 2
    else:
        mh, ma = (oh + da) / 2 + edge / 2, (oa + dh) / 2 - edge / 2
    mh, ma = max(mh, 0.05), max(ma, 0.05)
    return dict(mean_home=mh, mean_away=ma, total=mh + ma, margin=mh - ma, home_n=hn, away_n=an, league_mean=league,
                home_edge=edge, form="ADDITIVE_K10" if additive else "AVERAGE_K5", recipe=REFERENCE)


def _kit_lines(contracts: list[dict], sport: str) -> list[dict]:
    """Kit line definitions for the contracts the repository reference can price: full-game winner, handicap and total;
    soccer full-time and first-half goal totals. Everything else (corners, cricket, regulation-only, team totals, props)
    keeps no reference."""
    out = []
    for c in contracts:
        fam, side, period = c["family"].upper(), c["side"].upper(), c["period"].upper()
        kind = None
        if fam == "WINNER" and period in ("FULL_GAME", "FULL_MATCH"):
            kind = "winner"
        elif fam == "HANDICAP" and period in ("FULL_GAME", "FULL_MATCH"):
            kind = "handicap"
        elif fam == "TOTAL" and period in ("FULL_GAME", "FULL_MATCH"):
            kind = "total"
        elif fam == "PERIOD" and sport == "Soccer" and period == "FIRST_HALF":
            kind = "first_half_total"
        if kind is None or "REGULATION" in c["endpoint"].upper() and sport != "Soccer":
            continue
        ln = dict(label=f"{c['label']}|{side}", family=kind, side=side)
        if kind != "winner":
            try:
                ln["line"] = float(c["line"])
            except ValueError:
                continue
        out.append(ln)
    return out


def reference_probabilities(sport: str, competition: str, centre: dict, contracts: list[dict], params: dict) -> dict:
    """{(label, side): p given a decision} from the kit's engine for the sport; {} where the sport has no engine."""
    from ml.kit import sr_kit as K
    lines = _kit_lines(contracts, sport)
    if not lines:
        return {}
    kit_sport = KIT_SPORT.get(sport, sport)
    row = K.row(params, competition if competition.startswith(kit_sport + "/") else f"{kit_sport}/{competition.partition('/')[2]}")
    if sport in ("Basketball", "American Football", "Australian Rules", "Rugby League", "Rugby Union"):
        res = K.points_from_centre(row, centre["total"], centre["margin"], lines)
    elif sport == "Ice Hockey":
        res = K.hockey_from_means(row, centre["mean_home"], centre["mean_away"], lines)
    elif sport == "Soccer":
        res = K.soccer_from_means(row, centre["mean_home"], centre["mean_away"], lines)
    elif sport == "Baseball":
        res = K.baseball_from_means(row, centre["mean_home"], centre["mean_away"], lines,
                                    ties_allowed=competition.split("/")[-1].upper() in ("KBO", "NPB"))
    else:
        return {}
    return {tuple(r["label"].split("|")): r["final_p"] for r in res["rows"] if r["final_p"] == r["final_p"]}


def build(key: str, game: dict, contracts: list[dict], history: list[dict], params: dict | None) -> dict:
    """The data pack for one game: contracts with the frozen reference, the pack rows and the packet text."""
    sport = game["sport"]
    rows, notes = [], []
    comp = history_competition(sport, game["competition"], sorted({r["competition"] for r in history}))
    out = dict(contracts=[dict(c) for c in contracts], rows=rows, status="NO_HISTORY", competition=comp or "", text=[])
    add = lambda side, field, value, basis: rows.append(dict(card_key=key, side=side, field=field, value=value, basis=basis))
    if comp is None:
        reason = "NO_HISTORY_FOR_COMPETITION"
        for c in out["contracts"]:
            c["baseline_id"] = f"UNAVAILABLE:{reason}"
        out["text"] = [f"Repository data pack ({VERSION}): the repository holds no history for '{game['competition']}'. "
                       "Research every figure yourself."]
        add("GAME", "pack_status", reason, "")
        return out
    horizon = horizon_date(game["scheduled_start"])
    prior = sorted((r for r in history if r["competition"] == comp and r["date"] < horizon), key=lambda r: (r["date"], r["event_id"]))
    endpoints = {r["endpoint"] for r in prior}
    if len(endpoints) > 1:
        prior = [r for r in prior if r["endpoint"] == sorted(endpoints)[0]]
    innings = bool(prior) and prior[0]["kind"] == "INNINGS"
    teams = {r["home"] for r in prior} | {r["away"] for r in prior}
    home, away = resolve_team(game["home"], comp, teams), resolve_team(game["away"], comp, teams)
    latest = prior[-1]["date"] if prior else ""
    from datetime import date
    stale = not latest or (date.fromisoformat(horizon) - date.fromisoformat(latest)).days > STALE_DAYS
    out["status"] = "STALE" if stale else "CURRENT"
    add("GAME", "pack_status", out["status"], f"latest {comp} game held: {latest or 'none'}; game date {horizon}")
    add("GAME", "history_competition", comp, "the repository history this pack reads")
    season_start = season_start_of(prior, horizon)
    if prior and not innings:
        season = [r for r in prior if r["date"] >= season_start]
        base = season if len(season) >= 150 else prior[-2000:]
        add("GAME", "league_score_per_team_game", round(sum(r["hs"] + r["as_"] for r in base) / (2 * len(base)), 3),
            f"{comp}: " + (f"this season's {len(base)} games" if base is season else f"last {len(base)} games"))
    for side, name, resolved in (("HOME", game["home"], home), ("AWAY", game["away"], away)):
        if resolved is None:
            add(side, "team", "UNRESOLVED", f"'{name}' is not named exactly in the {comp} history")
            notes.append(f"{side} '{name}' not found in the {comp} history")
            continue
        add(side, "team", resolved, f"{comp} history name for '{name}'")
        for field, value in side_facts(prior, resolved, horizon, season_start, innings).items():
            add(side, field, value, f"{comp} games dated before {horizon}" + (f"; season from {season_start}" if field.startswith("season") else ""))
    reason = ""
    if home is None or away is None:
        reason = "TEAM_NOT_RESOLVED"
    elif innings:
        reason = "NO_KIT_ENGINE_FOR_INNINGS_LINES"
    elif len(prior) < MIN_LEAGUE_GAMES:
        reason = "FEWER_THAN_100_LEAGUE_GAMES"
    else:
        c = centre_v2(prior, home, away, sport, season_start)
        if min(c["home_n"], c["away_n"]) < MIN_TEAM_GAMES:
            reason = "FEWER_THAN_5_TEAM_GAMES"
        else:
            for f in ("mean_home", "mean_away", "total", "margin"):
                add("GAME", f"reference_{f}", round(c[f], 3), f"{REFERENCE} ({c['form']}), home n {c['home_n']}, away n {c['away_n']}")
            probs = reference_probabilities(sport, comp, c, out["contracts"], params) if params else {}
            for ct in out["contracts"]:
                p = probs.get((ct["label"], ct["side"].upper()))
                if p is None:
                    ct["baseline_id"] = "UNAVAILABLE:NO_REFERENCE_FOR_THIS_CONTRACT"
                    continue
                ct["baseline_p"] = f"{p:.6f}"
                ct["baseline_id"] = f"{REFERENCE}+SR-KIT-v30.0|{comp}|history_to={latest}|n={c['home_n']}/{c['away_n']}" + ("|STALE" if stale else "")
                add("GAME", f"reference_p_{ct['label']}_{ct['side'].upper()}", round(p, 4), "given a decision; kit arithmetic on the reference centre")
            out["reference"] = c
    if reason:
        for ct in out["contracts"]:
            ct["baseline_id"] = f"UNAVAILABLE:{reason}"
        add("GAME", "reference_status", reason, "; ".join(notes))
    out["text"] = packet_text(key, game, rows, out["status"], comp)
    return out


def packet_text(key: str, game: dict, rows: list[dict], status: str, comp: str) -> list[str]:
    head = (f"Repository data pack ({VERSION}, {comp}, {status}). Figures come from the repository's history of games dated "
            "before this game. Cite them in FACTS with the address of this request's published DATA_PACK.csv. Check them "
            "against an official page where you can; a pack marked STALE is missing the latest games, so research those yourself.")
    lines = [head, "", "| side | field | value |", "|---|---|---|"]
    lines += [f"| {r['side']} | {r['field']} | {r['value']} |" for r in rows if r["field"] not in ("pack_status",)]
    if any(r["field"].startswith("reference_p_") for r in rows):
        lines += ["", f"The reference ({REFERENCE}) is your starting point. Move it only with sourced research, sized: a "
                  "measured absence (MEASURED), a confirmed starter, goalie or pitcher, rest. A move of more than 0.06 on a "
                  "line whose availability is not MEASURED leaves that line unranked (RANK-v6)."]
    return lines


_CACHE: dict = {}


def _signature(paths) -> tuple:
    return tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else (str(p), 0, 0) for p in map(Path, paths))


def history() -> list[dict]:
    """``team_strength.history()`` rows, read once per process and re-read when an input file changes."""
    from ml import research_intake as I
    root = Path(I.ROOT)
    from ml import cricket_history
    sig = _signature([root / "research/bulk_history/soccer/MATCHES.csv", root / "research/learning_store/EVENTS.csv",
                      root / "research/learning_store/RESULTS.csv", *cricket_history.files(root), *cricket_history.additions(root)])
    if _CACHE.get("history_sig") != sig:
        rows = TS.history(root)[0]
        # Regulation scores, where the store has them (ice hockey: the kit adds the overtime or shootout goal itself).
        reg = {}
        results = root / "research/learning_store/RESULTS.csv"
        if results.exists():
            import csv
            with results.open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    if r["event_uid"] not in reg or int(r["revision"]) > reg[r["event_uid"]][0]:
                        reg[r["event_uid"]] = (int(r["revision"]), r["reg_hs"], r["reg_as"])
        for r in rows:
            found = reg.get(r["event_id"])
            try:
                r["reg_hs"], r["reg_as"] = float(found[1]), float(found[2])
            except (TypeError, ValueError):     # no row, or a regulation score NOT_OBSERVED: keep the final only
                r.pop("reg_hs", None)
                r.pop("reg_as", None)
        _CACHE["history"], _CACHE["history_sig"] = rows, sig
    return _CACHE["history"]


def load_params():
    """The current kit's parameter rows (read once per process), or None when the package is absent."""
    from ml.kit import cli as KC
    from ml.kit import sr_kit as K
    path = KC.KIT_DIR / f"KIT_PARAMETERS_{KC.VERSION}.csv"
    if not Path(path).exists():
        return None
    sig = _signature([path])
    if _CACHE.get("params_sig") != sig:
        _CACHE["params"], _CACHE["params_sig"] = K.load_params(path), sig
    return _CACHE["params"]
