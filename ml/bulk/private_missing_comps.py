"""Private, local-only copies (8 December 2026): competitions on the owner's list that had no data (missing_comps).

    python -I ml/bulk/private_missing_comps.py soccer          openfootball, martj42, StatsBomb open data
    python -I ml/bulk/private_missing_comps.py greek           Greek Basket League (esake.gr)
    python -I ml/bulk/private_missing_comps.py ncaa-baseball   NCAA Division I line scores (warrennolan.com)
    python -I ml/bulk/private_missing_comps.py xleague         X-League 2026 (xleague.jp)
    python -I ml/bulk/private_missing_comps.py gfl             German Football League (statsnscore.online)
    python -I ml/bulk/private_missing_comps.py lfa             LFA Mexico (stats.lfa.mx)
    python -I ml/bulk/private_missing_comps.py rugby-league    internationals not already held (rugbyleagueproject.org)
    python -I ml/bulk/private_missing_comps.py wiki --wait-minutes 240     the shared one-downloader Wikipedia queue
    python -I ml/bulk/private_missing_comps.py report          coverage, receipts, checks and provenance (offline)
    python -I ml/bulk/private_missing_comps.py get URL ...     fetch and cache pages (used to read terms first)

Run from the repository root. Everything is written to ~/sports_private_data/missing_comps/, never inside the
repository. Every request goes through ``ml.bulk_history.fetch`` (robots checked for all AI agent names). Rows captured now
are history, never point-in-time evidence for an earlier forecast. No prices are read.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:               # python -I does not add the working directory
    sys.path.append(str(ROOT))

from ml.bulk_history import fetch  # noqa: E402

BASE = (Path.home() / "sports_private_data/missing_comps")
RAW = BASE / "raw"
TABLES = BASE / "tables"
TODAY = date(2026, 12, 8)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def write_csv(path: Path, rows: list, fields=None) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = []
        for r in rows:
            fields += [k for k in r if k not in fields]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fields), lineterminator="\n", extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def read_csv(path: Path) -> list:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class Cache:
    """URL-indexed cache over ml.bulk_history.fetch: one request per URL ever, at least 1.6 s apart per host, 3 tries on
    429/5xx. One index file per host, so one process per host can run safely beside others."""

    def __init__(self, gap: float = 1.6, offline: bool = False):
        RAW.mkdir(parents=True, exist_ok=True)
        self.gap, self.offline = gap, offline
        self.index: dict[str, dict] = {}
        self.last: dict[str, float] = {}
        self.new = 0

    @staticmethod
    def host(url: str) -> str:
        return urllib.parse.urlparse(url).netloc.lower()

    def _path(self, host: str) -> Path:
        return RAW / ("index_" + re.sub(r"[^a-z0-9.-]", "_", host) + ".json")

    def _index(self, host: str) -> dict:
        if host not in self.index:
            p = self._path(host)
            self.index[host] = json.loads(p.read_text("utf-8")) if p.exists() else {}
        return self.index[host]

    def _save(self, host: str) -> None:
        p = self._path(host)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.index[host], indent=0), "utf-8")
        for attempt in range(8):                      # OneDrive or a scanner can hold the file for a moment
            try:
                tmp.replace(p)
                return
            except PermissionError:
                time.sleep(0.5 * (attempt + 1))
        tmp.replace(p)

    def get(self, url: str, dataset: str):
        host = self.host(url)
        index = self._index(host)
        hit = index.get(url)
        if hit and "sha256" in hit:
            return (RAW / hit["sha256"]).read_bytes()
        if self.offline or (hit and "failed" in hit):
            return None
        gap = max(self.gap, 2.0) if "wikipedia.org" in host else self.gap
        for pause in (30, 120, 0):
            wait = gap - (time.monotonic() - self.last.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            receipts: list = []
            try:
                raw = fetch(url, RAW, dataset, receipts)
            except urllib.error.HTTPError as exc:
                self.last[host] = time.monotonic()
                if (exc.code == 429 or exc.code >= 500) and pause:
                    time.sleep(pause)
                    continue
                return self._fail(host, url, dataset, f"HTTP {exc.code}")
            except Exception as exc:                  # refusals are final; network errors are retried
                self.last[host] = time.monotonic()
                msg = str(exc)[:200]
                if "SOURCE_ACCESS_REFUSED" not in msg and isinstance(exc, (urllib.error.URLError, OSError)) and pause:
                    time.sleep(pause)
                    continue
                return self._fail(host, url, dataset, msg)
            self.last[host] = time.monotonic()
            index[url] = receipts[0]
            self.new += 1
            self._save(host)
            return raw
        return None

    def _fail(self, host: str, url: str, dataset: str, why: str):
        self.index[host][url] = dict(dataset=dataset, url=url, retrieved_at=_now(), failed=why)
        self._save(host)
        return None

    def why(self, url: str) -> str:
        hit = self._index(self.host(url)).get(url) or {}
        return hit.get("failed", "")


# ====================================================================================== soccer
GH = "https://raw.githubusercontent.com"
WC_FULL = f"{GH}/openfootball/worldcup.json/master/2026/worldcup-full.json"
EURO_JSON = f"{GH}/openfootball/euro.json/master/2024/euro.json"
INTL = f"{GH}/martj42/international_results/master/"
SB = f"{GH}/statsbomb/open-data/master/data/"
SB_COMPS = (("Soccer/UEFA Euro", "2024", 55, 282), ("Soccer/Copa America", "2024", 223, 282))


def _score(m: dict, key: str):
    pair = (m.get("score") or {}).get(key)
    return pair if pair and len(pair) == 2 else ["", ""]


def openfootball_match(m: dict, competition: str, season: str, url: str):
    """One openfootball tournament match -> (match, lineup rows, event rows). ``ft`` is the 90-minute score; ``et`` is the
    score after extra time; ``p`` is the shoot-out."""
    gid = f"of:{season}:{m.get('date')}:{m.get('team1')}-{m.get('team2')}"
    base = dict(competition=competition, season=season, game_id=gid, date=m.get("date", ""),
                source="openfootball (public domain)", source_url=url)
    ft, ht, et = _score(m, "ft"), _score(m, "ht"), _score(m, "et")
    pens = _score(m, "p")
    if pens == ["", ""] and isinstance(m.get("penalties"), dict):
        pens = _score({"score": m["penalties"]}, "ft")
    match = dict(base, round=m.get("round", ""), group=m.get("group", ""), kickoff=m.get("time", ""), home=m.get("team1"),
                 away=m.get("team2"), ht_home=ht[0], ht_away=ht[1], ft90_home=ft[0], ft90_away=ft[1], aet_home=et[0],
                 aet_away=et[1], pens_home=pens[0], pens_away=pens[1], venue=m.get("ground", ""),
                 attendance=m.get("attendance", ""), referee="; ".join(r.get("name", "") for r in m.get("referees") or []))
    teams = (m.get("team1"), m.get("team2"))
    lineups, events = [], []
    for side, lineup in enumerate((m.get("lineup") or [])[:2]):
        for role in ("starter", "bench"):
            for p in lineup.get(role) or []:
                lineups.append(dict(base, team=teams[side], player=p.get("name"), role=role,
                                    captain="Y" if p.get("captain") else ""))
        for s in lineup.get("subs") or []:
            events.append(dict(base, team=teams[side], type="substitution", minute=s.get("minute", ""),
                               player=s.get("on", ""), player_off=s.get("off", "")))
    for side, key in enumerate(("goals1", "goals2")):
        for g in m.get(key) or []:
            kind = "own_goal" if g.get("owngoal") else "penalty_goal" if g.get("penalty") else "goal"
            events.append(dict(base, team=teams[side], type=kind, minute=g.get("minute", ""), player=g.get("name", "")))
    for side, cards in enumerate((m.get("bookings") or [])[:2]):
        for c in cards:
            events.append(dict(base, team=teams[side], type="card_" + str(c.get("type", "")), minute=c.get("minute", ""),
                               player=c.get("name", "")))
    return match, lineups, events


def _clock(text) -> float | None:
    if text in (None, ""):
        return None
    mm, ss = str(text).split(":")[:2]
    return int(mm) + float(ss) / 60


STAT_KEYS = ("goals", "own_goals", "shots", "shots_on_target", "xg", "npxg", "set_piece_xg", "key_passes", "assists",
             "xa", "passes", "passes_completed", "progressive_passes", "progressive_carries", "final_third_passes",
             "crosses", "corners", "dribbles", "dribbles_completed", "tackles", "tackles_won", "interceptions",
             "clearances", "blocks", "recoveries", "pressures", "aerials_won", "aerials_lost", "fouls_committed",
             "fouls_won", "yellow_cards", "red_cards", "saves", "goals_conceded_gk", "penalties_taken")


def statsbomb_stats(events: list):
    """Team and player totals from one StatsBomb event list (shoot-out, period 5, excluded). Returns (teams, players,
    period_goals, match_minutes, ppda)."""
    teams: dict[str, dict] = {}
    players: dict[tuple, dict] = {}
    periods: dict[tuple, int] = {}
    shots_xg = {e["id"]: (e.get("shot") or {}).get("statsbomb_xg", 0.0) for e in events if e["type"]["name"] == "Shot"}
    zone_passes: dict[str, int] = {}
    def_actions: dict[str, int] = {}
    end_minute = 90.0
    for e in events:
        if e.get("period", 1) >= 5:
            continue
        team = (e.get("team") or {}).get("name")
        if not team:
            continue
        end_minute = max(end_minute, e.get("minute", 0) + e.get("second", 0) / 60)
        kind = e["type"]["name"]
        player = (e.get("player") or {}).get("name")
        rows = [teams.setdefault(team, dict.fromkeys(STAT_KEYS, 0))]
        if player:
            rows.append(players.setdefault((team, player), dict.fromkeys(STAT_KEYS, 0)))

        def add(key, value=1):
            for r in rows:
                r[key] += value

        x = (e.get("location") or [None])[0]
        card = ((e.get("foul_committed") or {}).get("card") or (e.get("bad_behaviour") or {}).get("card") or {}).get("name")
        if card:
            if card == "Yellow Card":
                add("yellow_cards")
            else:                                     # "Second Yellow" and "Red Card"
                add("red_cards")
        if kind == "Shot":
            shot = e["shot"]
            outcome, stype = shot["outcome"]["name"], shot.get("type", {}).get("name")
            xg = shot.get("statsbomb_xg", 0.0)
            add("shots")
            add("xg", xg)
            if stype == "Penalty":
                add("penalties_taken")
            else:
                add("npxg", xg)
                if e.get("play_pattern", {}).get("name") in ("From Corner", "From Free Kick") or stype == "Free Kick":
                    add("set_piece_xg", xg)
            if outcome in ("Goal", "Saved", "Saved To Post"):
                add("shots_on_target")
            if outcome == "Goal":
                add("goals")
                periods[(team, e["period"])] = periods.get((team, e["period"]), 0) + 1
        elif kind == "Own Goal For":
            periods[(team, e["period"])] = periods.get((team, e["period"]), 0) + 1
        elif kind == "Own Goal Against":
            add("own_goals")
        elif kind == "Pass":
            p = e["pass"]
            complete = "outcome" not in p
            add("passes")
            end_x = (p.get("end_location") or [None])[0]
            if complete:
                add("passes_completed")
                if x is not None and end_x is not None and end_x - x >= 10 and end_x >= 48:
                    add("progressive_passes")
                if end_x is not None and end_x >= 80:
                    add("final_third_passes")
            if x is not None and x <= 72:
                zone_passes[team] = zone_passes.get(team, 0) + 1
            if p.get("assisted_shot_id"):
                add("key_passes")
                add("xa", shots_xg.get(p["assisted_shot_id"], 0.0))
            if p.get("goal_assist"):
                add("assists")
            if p.get("cross"):
                add("crosses")
            if p.get("type", {}).get("name") == "Corner":
                add("corners")
            if p.get("aerial_won"):
                add("aerials_won")
        elif kind == "Carry":
            end_x = ((e.get("carry") or {}).get("end_location") or [None])[0]
            if x is not None and end_x is not None and end_x - x >= 10 and end_x >= 48:
                add("progressive_carries")
        elif kind == "Dribble":
            add("dribbles")
            if e["dribble"]["outcome"]["name"] == "Complete":
                add("dribbles_completed")
        elif kind == "Duel":
            duel = e.get("duel") or {}
            dtype = duel.get("type", {}).get("name")
            if dtype == "Tackle":
                add("tackles")
                if duel.get("outcome", {}).get("name") in ("Won", "Success", "Success In Play", "Success Out"):
                    add("tackles_won")
                if x is not None and x >= 48:
                    def_actions[team] = def_actions.get(team, 0) + 1
            elif dtype == "Aerial Lost":
                add("aerials_lost")
        elif kind == "Interception":
            add("interceptions")
            if x is not None and x >= 48:
                def_actions[team] = def_actions.get(team, 0) + 1
        elif kind == "Clearance":
            add("clearances")
            if (e.get("clearance") or {}).get("aerial_won"):
                add("aerials_won")
        elif kind == "Block":
            add("blocks")
        elif kind == "Ball Recovery":
            add("recoveries")
        elif kind == "Pressure":
            add("pressures")
        elif kind == "Foul Committed":
            add("fouls_committed")
            if x is not None and x >= 48:
                def_actions[team] = def_actions.get(team, 0) + 1
        elif kind == "Foul Won":
            add("fouls_won")
        elif kind == "Miscontrol" and (e.get("miscontrol") or {}).get("aerial_won"):
            add("aerials_won")
        elif kind == "Goal Keeper":
            gtype = (e.get("goalkeeper") or {}).get("type", {}).get("name")
            if gtype in ("Shot Saved", "Penalty Saved", "Shot Saved to Post", "Shot Saved Off T", "Penalty Saved to Post"):
                add("saves")
            if gtype in ("Goal Conceded", "Penalty Conceded"):
                add("goals_conceded_gk")
    ppda = {}
    for team in teams:
        opp = sum(v for t, v in zone_passes.items() if t != team)
        ppda[team] = round(opp / def_actions[team], 3) if def_actions.get(team) else ""
    for row in list(teams.values()) + list(players.values()):
        for k in ("xg", "npxg", "set_piece_xg", "xa"):
            row[k] = round(row[k], 4)
    return teams, players, periods, end_minute, ppda


def statsbomb_lineups(lineups: list, end_minute: float) -> list:
    out = []
    for team in lineups:
        for p in team.get("lineup") or []:
            spans, minutes, start = [], 0.0, ""
            for pos in p.get("positions") or []:
                a = _clock(pos.get("from")) or 0.0
                b = _clock(pos.get("to"))
                minutes += max(0.0, (end_minute if b is None else min(b, end_minute)) - a)
                spans.append(pos.get("position", ""))
                if pos.get("start_reason") == "Starting XI":
                    start = "Y"
            out.append(dict(team=team.get("team_name"), player=p.get("player_name"), shirt=p.get("jersey_number", ""),
                            country=(p.get("country") or {}).get("name", ""), starter=start,
                            position=spans[0] if spans else "", minutes=round(minutes, 1)))
    return out


def soccer(offline: bool = False) -> dict:
    cache = Cache(offline=offline)
    counts: dict[str, int] = {}
    # all men's full internationals (martj42, CC0), 2021 onwards
    raw = {n: cache.get(INTL + n + ".csv", "soccer") for n in ("results", "shootouts", "goalscorers")}
    today = TODAY.isoformat()
    for name, body in raw.items():
        if body is None:
            continue
        rows = []
        for r in csv.DictReader(body.decode("utf-8").splitlines()):
            if not ("2021-01-01" <= r["date"] < today) or r.get("home_score") in ("NA", ""):
                continue
            rows.append(dict(competition="Soccer/International: " + r["tournament"] if "tournament" in r else "Soccer/International",
                             season=r["date"][:4], game_id=f"intl:{r['date']}:{r['home_team']}-{r['away_team']}", **r,
                             source="martj42/international_results (CC0)", source_url=INTL + name + ".csv"))
        counts["soccer_international_" + name] = write_csv(TABLES / f"soccer_international_{name}.csv", rows)
    # World Cup 2026 and Euro 2024 (openfootball)
    matches, lineups, events = [], [], []
    for url, comp, season in ((WC_FULL, "Soccer/FIFA World Cup", "2026"), (EURO_JSON, "Soccer/UEFA Euro", "2024")):
        body = cache.get(url, "soccer")
        if body is None:
            continue
        for m in json.loads(body).get("matches", []):
            a, b, c = openfootball_match(m, comp, season, url)
            matches.append(a)
            lineups += b
            events += c
    counts["soccer_tournament_matches"] = write_csv(TABLES / "soccer_tournament_matches.csv", matches)
    counts["soccer_tournament_lineups"] = write_csv(TABLES / "soccer_tournament_lineups.csv", lineups)
    counts["soccer_tournament_events"] = write_csv(TABLES / "soccer_tournament_events.csv", events)
    # Euro 2024 and Copa America 2024 detail (StatsBomb open data; research use, no redistribution)
    counts.update(statsbomb_tournaments(cache, TABLES, SB_COMPS))
    return counts


def statsbomb_tournaments(cache, out: Path, competitions: tuple, *, include_coverage: bool = False) -> dict:
    """Normalize published StatsBomb fixtures, with missing event/lineup files left visible."""
    counts = {}
    sb_matches, sb_teams, sb_players = [], [], []
    for comp, season, cid, sid in competitions:
        url = f"{SB}matches/{cid}/{sid}.json"
        body = cache.get(url, "soccer")
        for m in sorted(json.loads(body or b"[]"), key=lambda x: (x["match_date"], x["match_id"])):
            mid = m["match_id"]
            ev = cache.get(f"{SB}events/{mid}.json", "soccer")
            lu = cache.get(f"{SB}lineups/{mid}.json", "soccer")
            home, away = m["home_team"]["home_team_name"], m["away_team"]["away_team_name"]
            base = dict(competition=comp, season=season, game_id=f"sb:{mid}", date=m["match_date"],
                        source="StatsBomb open data", source_url=f"{SB}events/{mid}.json")
            row = dict(base, stage=m.get("competition_stage", {}).get("name", ""), kickoff=m.get("kick_off", ""), home=home,
                       away=away, home_score=m["home_score"], away_score=m["away_score"],
                       venue=(m.get("stadium") or {}).get("name", ""), referee=(m.get("referee") or {}).get("name", ""),
                       home_coach="; ".join(x["name"] for x in m["home_team"].get("managers", [])),
                       away_coach="; ".join(x["name"] for x in m["away_team"].get("managers", [])))
            if include_coverage:
                row["events_available"] = ev is not None
                row["lineups_available"] = lu is not None
            if ev is None or lu is None:
                sb_matches.append(row)
                continue
            teams, players, periods, end, ppda = statsbomb_stats(json.loads(ev))
            for side, team in (("home", home), ("away", away)):
                for p in (1, 2, 3, 4):
                    row[f"{side}_p{p}"] = periods.get((team, p), 0) if p <= 2 or end > 100 else ""
            sb_matches.append(row)
            total_passes = sum(t["passes"] for t in teams.values()) or 1
            total_ft = sum(t["final_third_passes"] for t in teams.values()) or 1
            for team, stats in teams.items():
                sb_teams.append(dict(base, team=team, opponent=away if team == home else home,
                                     is_home="Y" if team == home else "N", **stats,
                                     pass_share_pct=round(100 * stats["passes"] / total_passes, 1),
                                     field_tilt_pct=round(100 * stats["final_third_passes"] / total_ft, 1), ppda=ppda[team]))
            for p in statsbomb_lineups(json.loads(lu), end):
                stats = players.get((p["team"], p["player"]), dict.fromkeys(STAT_KEYS, 0))
                sb_players.append(dict(base, **p, **stats))
    counts["soccer_statsbomb_matches"] = write_csv(out / "soccer_statsbomb_matches.csv", sb_matches)
    counts["soccer_statsbomb_team_stats"] = write_csv(out / "soccer_statsbomb_team_stats.csv", sb_teams)
    counts["soccer_statsbomb_player_stats"] = write_csv(out / "soccer_statsbomb_player_stats.csv", sb_players)
    return counts


def soup(body):
    from bs4 import BeautifulSoup
    return BeautifulSoup(body, "lxml")


def text(el) -> str:
    return clean(el.get_text(" ", strip=True)) if el is not None else ""


# ====================================================================================== Greek Basket League (esake.gr)
ESAKE = "https://www.esake.gr/el/action/"
ESAKE_SEASONS = (("2025-26", "44B80BEB"), ("2026-27", "184645B9"),   # newest first, then back to 2021-22
                 ("2024-25", "4820C134"), ("2023-24", "C1AF5EF5"), ("2022-23", "DC917125"), ("2021-22", "8C367D67"))
ESAKE_PHASES = (("00000001", "regular"), ("00000002", "phase B / playoffs"))
GREEK_MONTHS = ("ιαν", "φεβ", "μαρ", "απρ", "μαι", "ιουν", "ιουλ", "αυγ", "σεπ", "οκτ", "νοε", "δεκ")
ESAKE_BOX = ("pts", "2pm_a", "3pm_a", "ftm_a", "reb", "dreb", "oreb", "ast", "blk", "blk_against", "fouls_committed",
             "fouls_drawn", "stl", "tov", "minutes", "efficiency")


def greek_date(label: str, season: str) -> str:
    """'Σαβ 4 Οκτ - 16:00' in season '2025-26' -> '2025-10-04' (months from July belong to the first year)."""
    m = re.search(r"(\d{1,2})\s+(\S+)", label or "")
    if not m:
        return ""
    word = m.group(2).lower().translate(str.maketrans("άέήίόύώϊΐ", "αεηιουωιι"))
    month = next((i + 1 for i, k in sorted(enumerate(GREEK_MONTHS), key=lambda x: -len(x[1])) if word.startswith(k)), 0)
    if not month and word.startswith("μαϊ"):
        month = 5
    if not month:
        return ""
    year = int(season[:4]) + (0 if month >= 7 else 1)
    return f"{year}-{month:02d}-{int(m.group(1)):02d}"


def esake_games(body, season: str, phase: str, url: str) -> list:
    games = []
    for g in soup(body).select("div.esake-program-game"):
        link = g.find("a", href=re.compile(r"idgame="))
        if link is None:
            continue
        gid = re.search(r"idgame=([0-9A-Fa-f]+)", link["href"]).group(1)
        info = [text(x) for x in g.select("div.esake-program-game-info")]
        score_row = g.select_one("div.esake-program-game-final-score")
        cols = score_row.find_all("div", recursive=False) if score_row else []
        if len(cols) != 3:
            continue
        sm = re.match(r"(\d+)\s*-\s*(\d+)", text(cols[1]))
        row = dict(competition="Basketball/Greek Basket League", season=season, game_id="esake:" + gid,
                   date=greek_date(info[0] if info else "", season), phase=phase, round=text(g.find("h5")),
                   tipoff=(re.search(r"\d{1,2}:\d\d", info[0]).group(0) if info and re.search(r"\d{1,2}:\d\d", info[0]) else ""),
                   venue=info[1] if len(info) > 1 else "", home=text(cols[0]), away=text(cols[2]),
                   home_score=sm.group(1) if sm else "", away_score=sm.group(2) if sm else "",
                   source="esake.gr (private copy)", source_url=url)
        table = g.select_one("table.esake-program-game-half-scores")
        ot = 0
        for tr in table.find_all("tr") if table else []:
            cells = [text(td) for td in tr.find_all("td")]
            if len(cells) != 3 or not cells[0].isdigit():
                continue
            label = cells[1].upper()
            if re.fullmatch(r"Q[1-4]", label):
                key = label.lower()
            else:
                ot += 1
                key = f"ot{ot}"
            row["home_" + key], row["away_" + key] = cells[0], cells[2]
        row["referees"] = text(g.select_one("div.esake-program-game-referees")).replace("ΔΙΑΙΤΗΤΕΣ:", "").strip()
        games.append(row)
    return games


def esake_box(body, game: dict, url: str):
    """Team and player box rows from a game's statistics page (home table first)."""
    players, teams = [], []
    tables = soup(body).select("table.table-esake")
    for side, table in zip(("home", "away"), tables[:2]):
        base = {k: game[k] for k in ("competition", "season", "game_id", "date")}
        base.update(team=game[side], opponent=game["away" if side == "home" else "home"],
                    is_home="Y" if side == "home" else "N", source="esake.gr (private copy)", source_url=url)
        for tr in table.find_all("tr"):
            cells = [text(td) for td in tr.find_all(["td", "th"])]
            if len(cells) != len(ESAKE_BOX) + 1 or cells[0] == "ΠΑΙΚΤΗΣ":
                continue
            values = {}
            for key, v in zip(ESAKE_BOX, cells[1:]):
                v = "" if v in ("-", "--:--:--") else v
                if key.endswith("m_a"):
                    made, _, att = v.partition("-")
                    stem = {"2pm_a": "fg2", "3pm_a": "fg3", "ftm_a": "ft"}[key]
                    values[stem + "m"], values[stem + "a"] = made.strip(), att.strip()
                else:
                    values[key] = v
            if cells[0].startswith("ΣΥΝΟΛ"):
                teams.append(dict(base, **values))
            elif cells[0].startswith("ΟΜΑΔΙΚ"):
                players.append(dict(base, player="TEAM/BENCH", shirt="", **values))
            else:
                m = re.match(r"#(\d*|#)\s*(.*)", cells[0])
                players.append(dict(base, player=m.group(2) if m else cells[0],
                                    shirt=(m.group(1) if m and m.group(1) != "#" else ""), **values))
    return teams, players


def greek(offline: bool = False) -> dict:
    cache = Cache(offline=offline)
    games, teams, players = [], [], []
    seen = set()
    for season, champ in ESAKE_SEASONS:
        for phase_id, phase in ESAKE_PHASES:
            root = f"{ESAKE}EsakeResults?idchampionship={champ}&idteam=&idseason={phase_id}&series="
            body = cache.get(root, "greek")
            if body is None:
                continue
            codes = list(dict.fromkeys(re.findall(r"val\('(\d+)'\);ShowProgram", body.decode("utf-8", "replace"))))
            for code in codes + [""]:      # "": the default page, the only listing where no round links are given
                url = root + code
                page = cache.get(url, "greek")
                if page is None:
                    continue
                for g in esake_games(page, season, phase, url):
                    if g["game_id"] not in seen:
                        seen.add(g["game_id"])
                        games.append(g)
    for g in games:
        if not g["home_score"] or not g["date"] or g["date"] >= TODAY.isoformat():
            continue
        url = f"{ESAKE}EsakegameView?idgame={g['game_id'].split(':')[1]}&mode=3"
        body = cache.get(url, "greek")
        if body is not None:
            t, p = esake_box(body, g, url)
            teams += t
            players += p
    return dict(greek_games=write_csv(TABLES / "basketball_greek_games.csv", games),
                greek_team_stats=write_csv(TABLES / "basketball_greek_team_stats.csv", teams),
                greek_player_stats=write_csv(TABLES / "basketball_greek_player_stats.csv", players), new_requests=cache.new)


# ====================================================================================== NCAA Division I baseball
WN = "https://www.warrennolan.com"
WN_SEASONS = ("2026", "2025", "2024", "2023", "2022", "2021")
WN_STATS = ("offense-scoring-margin", "offense-runs-per-game", "offense-hits-per-game", "offense-opponent-errors-per-game",
            "defense-runs-per-game", "defense-hits-per-game", "defense-errors-per-game")
MONTHS = {m: i + 1 for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"))}
WN_SOURCE = "warrennolan.com (private copy)"


def wn_schedule(body, season: str, team: str, url: str) -> list:
    """Played games on one team's schedule page: date, venue and the inning-by-inning line score. Records, RPI, ratings and
    predictions on the page are never read. The first line of the box is the visiting (or first-listed) side."""
    games = []
    for li in soup(body).select("li.team-schedule"):
        gid = next((c[3:] for c in li.get("class", []) if c.startswith("id-")), "")
        box = li.select_one("table.team-schedule-bottom__box-score")
        date_el = li.select_one("div.game-date")
        if not gid or box is None or date_el is None:
            continue
        parts = text(date_el).split()
        if len(parts) < 2 or parts[0].upper() not in MONTHS:
            continue
        iso = f"{season}-{MONTHS[parts[0].upper()]:02d}-{int(parts[1]):02d}"
        heads = [text(th) for th in box.find_all("th")]
        rows = [[text(td) for td in tr.find_all("td")] for tr in box.find_all("tr") if tr.find("td")]
        if len(rows) != 2 or "R" not in heads or any(len(r) != len(heads) for r in rows):
            continue
        r_at = heads.index("R")
        if not rows[0][r_at].isdigit() or not rows[1][r_at].isdigit():
            continue
        row = dict(competition="Baseball/NCAA Division I", season=season, game_id=f"wn:{season}:{gid}", date=iso,
                   away=rows[0][0], home=rows[1][0], page_team=team,
                   site_note=text(li.select_one("div.game-site")),
                   venue=", ".join(x for x in (li.select_one("div.game-location") or li).stripped_strings)
                   if li.select_one("div.game-location") else "",
                   note=text(li.select_one("div.game-info")))
        for side, r in (("away", rows[0]), ("home", rows[1])):
            row[f"{side}_runs"], row[f"{side}_hits"], row[f"{side}_errors"] = r[r_at], r[r_at + 1], r[r_at + 2]
            row[f"{side}_innings"] = " ".join(v if v else "-" for v in r[1:r_at])
        row["innings_listed"] = r_at - 1
        row.update(source=WN_SOURCE, source_url=url)
        games.append(row)
    return games


def ncaa_baseball(offline: bool = False) -> dict:
    cache = Cache(offline=offline)
    games, stats, expected = {}, [], []
    for season in WN_SEASONS:
        base = f"{WN}/college-baseball/d1/{season}/"
        menu = cache.get(base + "team/menu", "ncaa_baseball")
        if menu is None:
            continue
        links = {}
        for a in soup(menu).find_all("a", href=re.compile(rf"/college-baseball/d1/{season}/team/schedule/")):
            links.setdefault(urllib.parse.urljoin(WN, a["href"]), text(a))
        expected.append((season, len(links)))
        for stat in WN_STATS:
            url = base + "stats/team/" + stat
            body = cache.get(url, "ncaa_baseball")
            if body is None:
                continue
            for tr in soup(body).find_all("tr"):
                cells = [text(x) for x in tr.find_all("td")]
                if len(cells) == 3 and cells[0].isdigit():
                    stats.append(dict(competition="Baseball/NCAA Division I", season=season, stat=stat, rank=cells[0],
                                      team=cells[1], value=cells[2], source=WN_SOURCE, source_url=url))
        for url, team in sorted(links.items()):
            body = cache.get(url, "ncaa_baseball")
            if body is None:
                continue
            for g in wn_schedule(body, season, team, url):
                games.setdefault(g["game_id"], g)
    rows = sorted(games.values(), key=lambda r: (r["season"], r["date"], r["game_id"]))
    return dict(ncaa_baseball_games=write_csv(TABLES / "baseball_ncaa_d1_games.csv", rows),
                ncaa_baseball_team_stats=write_csv(TABLES / "baseball_ncaa_d1_team_season_stats.csv", stats),
                team_pages=expected, new_requests=cache.new)


# ====================================================================================== X-League (Japan)
XL = "https://xleague.jp"
XL_SOURCE = "xleague.jp (private copy)"


def xl_list(body, url: str) -> list:
    """Result cards on the results page, grouped under round headings. The first team named is the home side."""
    games = []
    for section in soup(body).find_all("section"):
        heading = text(section.find(["h2", "h3"]))
        for a in section.find_all("a", href=re.compile(r"^/score/01")):
            card = a.parent
            label = re.sub(r"\s*の試合詳細$", "", a.get("aria-label", ""))
            home, _, away = label.partition(" 対 ")
            words = text(card)
            score = re.search(r"(中止|没収)?\s*(?:中止|没収)?\s*(\d+)\s*-\s*(\d+)", words.split(home, 1)[-1]) if home else None
            when = re.search(r"(\d\d)\.(\d\d)\s*\(\s*\S\s*\)\s*(\d\d?:\d\d)?", words)
            games.append(dict(competition="American Football/X-League", season="", game_id="xl:" + a["href"].rsplit("/", 1)[1],
                              date="", month_day=f"{when.group(1)}-{when.group(2)}" if when else "",
                              kickoff=(when.group(3) or "") if when else "", round=heading, home=home, away=away,
                              home_score=score.group(2) if score else "", away_score=score.group(3) if score else "",
                              status="forfeit" if "没収" in words else "cancelled" if "中止" in words else "played",
                              source=XL_SOURCE, source_url=urllib.parse.urljoin(url, a["href"])))
    return games


def xl_game(body, game: dict) -> tuple:
    """Date and venue, scoring plays and play-by-play from a game page; quarter scores are summed from the scoring plays."""
    page = soup(body)
    flat = text(page.find("main") or page)
    d = re.search(r"(20\d\d)/(\d\d)/(\d\d)\s*\(\s*\S\s*\)", flat)
    info = {}
    if d:
        info["date"] = f"{d.group(1)}-{d.group(2)}-{d.group(3)}"
        info["season"] = d.group(1) if int(d.group(2)) >= 4 else str(int(d.group(1)) - 1)
    v = re.search(r"キックオフ\s*\d\d?:\d\d\s*(\S+)", flat)
    info["venue"] = v.group(1) if v else ""
    scoring, plays = [], []
    base = dict(competition=game["competition"], season=info.get("season", ""), game_id=game["game_id"],
                date=info.get("date", ""), source=XL_SOURCE, source_url=game["source_url"])
    for table in page.find_all("table"):
        rows = table.find_all("tr")
        heads = [text(x) for x in rows[0].find_all(["th", "td"])] if rows else []
        for tr in rows[1:]:
            c = [text(x) for x in tr.find_all(["th", "td"])]
            if len(c) != len(heads):
                continue
            r = dict(zip(heads, c))
            if "得点者" in r:
                scoring.append(dict(base, quarter=r.get("Q"), clock=r.get("経過時間"), team=r.get("チーム"),
                                    type=r.get("種別"), scorers=r.get("得点者"), yards=r.get("ヤード"),
                                    extra_point=r.get("PAT"), drive=r.get("ドライブ"), home_score=r.get("ホーム"),
                                    away_score=r.get("ビジター")))
            elif "記述" in r:
                plays.append(dict(base, seq=r.get("#"), quarter=r.get("Q"), down_distance=r.get("D&D"),
                                  ball_on=r.get("ボール位置"), type=r.get("種別"), gain=r.get("獲得"),
                                  players=r.get("関与選手"), description=r.get("記述")))
    prev = (0, 0)
    quarters: dict[str, list] = {}
    for p in scoring:
        if str(p["home_score"]).isdigit() and str(p["away_score"]).isdigit():
            now = (int(p["home_score"]), int(p["away_score"]))
            q = quarters.setdefault(p["quarter"], [0, 0])
            q[0] += now[0] - prev[0]
            q[1] += now[1] - prev[1]
            prev = now
    if scoring and (str(prev[0]), str(prev[1])) == (game["home_score"], game["away_score"]):
        for q, label in (("1Q", "q1"), ("2Q", "q2"), ("3Q", "q3"), ("4Q", "q4")):
            info["home_" + label], info["away_" + label] = quarters.get(q, [0, 0])
    return info, scoring, plays


def xleague(offline: bool = False) -> dict:
    cache = Cache(offline=offline)
    url = XL + "/score"
    body = cache.get(url, "xleague")
    games, scoring, plays = xl_list(body, url) if body else [], [], []
    for g in games:
        page = cache.get(g["source_url"], "xleague")
        if page is None:
            continue
        info, a, b = xl_game(page, g)
        g.update(info)
        scoring += a
        plays += b
    return dict(xleague_games=write_csv(TABLES / "amfootball_xleague_games.csv", games),
                xleague_scoring=write_csv(TABLES / "amfootball_xleague_scoring_plays.csv", scoring),
                xleague_plays=write_csv(TABLES / "amfootball_xleague_play_by_play.csv", plays), new_requests=cache.new)


# ====================================================================================== German Football League
SNS = "https://statsnscore.online/stats/v2/"
SNS_SCHEDULE = SNS + "gameschedulejson"          # the request the site's own schedule page makes; no token
SNS_SOURCE = "statsnscore.online (private copy)"


def gfl_rows(schedule: list, seasons=("2023", "2024", "2025", "2026")) -> list:
    """Finished GFL, IFAF and CEFL games from the schedule feed (only sporting keys are read)."""
    out = []
    for g in schedule:
        league = g.get("league")
        if g.get("season") not in seasons or league not in ("GFL", "IFAF", "CEFL") or g.get("gamestatus") != "stop":
            continue
        if league == "GFL" and not g.get("leagueGame"):
            continue
        if not all(str(g.get(k, "")).isdigit() for k in ("hometeampoints", "guestteampoints")):
            continue                                  # marked finished but no score published
        row = dict(competition="American Football/" + {"IFAF": "IFAF games", "CEFL": "CEFL"}.get(league, league),
                   season=g["season"], game_id="sns:" + g["_id"], date=g.get("date", ""), game_type=g.get("gametype", ""),
                   home=g.get("hometeam"), away=g.get("guestteam"), home_score=g.get("hometeampoints"),
                   away_score=g.get("guestteampoints"), status=g.get("status", ""))
        quarters = any(f"{key}pointsqtr{q}" in g for key in ("hometeam", "guestteam") for q in (1, 2, 3, 4))
        for side, key in (("home", "hometeam"), ("away", "guestteam")):
            for q in ("qtr1", "qtr2", "qtr3", "qtr4"):
                row[f"{side}_{q}"] = g.get(key + "points" + q, 0) if quarters else ""
            row[f"{side}_ot"] = g.get(key + "pointsqtrOT", "")
        row.update(source=SNS_SOURCE, source_url=SNS + "gamedata?gameid=" + g["_id"])
        out.append(row)
    return out


def _table(page, table_id: str) -> list:
    table = page.find("table", id=table_id)
    return [[text(c) for c in tr.find_all(["td", "th"])] for tr in table.find_all("tr")] if table else []


def gfl_game(body, game: dict):
    """Venue, attendance, weather, officials, team statistics, rosters and starters printed in the game page itself. The
    page's player-statistic requests carry a token, so they are not made."""
    page = soup(body)
    info = {r[0]: r[1] for r in _table(page, "listGameInfos") if len(r) == 2}
    game.update(venue=info.get("City", ""), city=info.get("Stadium", ""), attendance=info.get("Attendance", ""),
                weather=info.get("Weather", ""),
                officials="; ".join(f"{r[0]}: {r[1]}" for r in _table(page, "listGameRefs") if len(r) == 2 and r[1]))
    scoring = _table(page, "scoringTable")
    if len(scoring) == 3 and game.get("home_qtr1") == "":     # seasons whose feed has no quarter keys
        heads = scoring[0]
        for side, r in (("home", scoring[1]), ("away", scoring[2])):
            values = {h: v for h, v in zip(heads[2:], r[2:])}
            if any(values.get(q) for q in "1234"):
                for q in "1234":
                    game[f"{side}_qtr{q}"] = values.get(q) or 0
                game[f"{side}_ot"] = values.get("OT", "")
    base = {k: game[k] for k in ("competition", "season", "game_id", "date", "source", "source_url")}
    stats = [r for r in _table(page, "statsTeams")[1:] if len(r) == 3]
    team_rows = []
    if stats:
        for idx, side in ((0, "home"), (2, "away")):
            row = dict(base, team=game[side], is_home="Y" if side == "home" else "N")
            for r in stats:
                row[re.sub(r"[^a-z0-9]+", "_", r[1].lower()).strip("_") or "stat"] = r[idx]
            team_rows.append(row)
    lineups = []
    for side, prefix in (("home", "Home"), ("away", "Guest")):
        starters = {}
        for unit in ("Offense", "Defense"):
            for r in _table(page, f"list{prefix}{unit}Starters")[1:]:
                if len(r) == 4 and r[3]:
                    starters[(r[0], r[3])] = (unit, r[2])
        for r in _table(page, f"list{prefix}Players")[1:]:
            if len(r) == 3 and r[2]:
                unit, pos = starters.pop((r[0], r[2]), ("", ""))
                lineups.append(dict(base, team=game[side], shirt=r[0], player=r[2], starter_unit=unit, position=pos))
        for (shirt, name), (unit, pos) in starters.items():
            lineups.append(dict(base, team=game[side], shirt=shirt, player=name, starter_unit=unit, position=pos))
    return team_rows, lineups


def gfl(offline: bool = False) -> dict:
    cache = Cache(offline=offline)
    body = cache.get(SNS_SCHEDULE, "gfl")
    games = gfl_rows(json.loads(body)) if body else []
    games.sort(key=lambda r: (r["season"], r["date"]), reverse=True)
    teams, lineups = [], []
    for g in games:
        page = cache.get(g["source_url"], "gfl")
        if page is None:
            continue
        a, b = gfl_game(page, g)
        teams += a
        lineups += b
    games.sort(key=lambda r: (r["season"], r["date"]))
    return dict(gfl_games=write_csv(TABLES / "amfootball_gfl_games.csv", games),
                gfl_team_stats=write_csv(TABLES / "amfootball_gfl_team_stats.csv", teams),
                gfl_lineups=write_csv(TABLES / "amfootball_gfl_lineups.csv", lineups), new_requests=cache.new)


# ====================================================================================== LFA (Mexico)
LFA = "https://stats.lfa.mx/"
LFA_SOURCE = "stats.lfa.mx (private copy)"


def lfa_games(body, season: str, url: str) -> list:
    """The season page's results table. The visitor column comes first and the printed score follows the same order."""
    out = []
    for table in soup(body).select("table.sp-event-list"):
        heads = [text(x) for x in table.find_all("th")]
        for tr in table.find_all("tr"):
            c = [text(x) for x in tr.find_all("td")]
            if len(c) != len(heads):
                continue
            r = dict(zip(heads, c))
            d = re.match(r"(\d{4}-\d\d-\d\d) (\d\d:\d\d)", r.get("FECHA", ""))
            sc = re.fullmatch(r"(\d+)\s*-\s*(\d+)", r.get("HORA | RESULTADOS", ""))
            if not d or not sc or d.group(1) >= TODAY.isoformat():
                continue
            away, home = r.get("VISITA", ""), r.get("LOCAL", "")
            out.append(dict(competition="American Football/LFA", season=season, game_id=f"lfa:{d.group(1)}:{away}-{home}",
                            date=d.group(1), kickoff=d.group(2), away=away, home=home, away_score=sc.group(1),
                            home_score=sc.group(2), stage=r.get("LIGA", ""), venue=r.get("ESTADIO", ""),
                            source=LFA_SOURCE, source_url=url))
    return out


def lfa(offline: bool = False) -> dict:
    cache = Cache(offline=offline)
    games = {}
    for season in ("2026", "2025", "2024", "2023", "2022"):
        url = f"{LFA}lfa-{season}/"
        body = cache.get(url, "lfa")
        for g in lfa_games(body, season, url) if body else []:
            if g["date"].startswith(season):
                games.setdefault(g["game_id"], g)
    rows = sorted(games.values(), key=lambda r: r["date"])
    return dict(lfa_games=write_csv(TABLES / "amfootball_lfa_games.csv", rows), new_requests=cache.new)


# ====================================================================================== rugby league internationals
RLP = "https://www.rugbyleagueproject.org"
RLP_SOURCE = "rugbyleagueproject.org (S. Dollin, A. Ferguson, T. Costello)"
# competition id on the site's own calendar -> (label, season). Men's internationals are already held in
# research/bulk_history/rugby_league; only matches whose id is not there are fetched.
RLP_COMPS = (("3337", "Rugby League/World Cup (men)", "2026"), ("3338", "Rugby League/World Cup (women)", "2026"),
             ("3735", "Rugby League/Pacific Championships (women)", "2025"),
             ("2949", "Rugby League/Pacific Championships (women)", "2025"),
             ("2948", "Rugby League/Pacific Championships (women)", "2025"),
             ("3079", "Rugby League/Internationals (women)", "2026"), ("2892", "Rugby League/Internationals (women)", "2025"),
             ("2345", "Rugby League/World Cup (women)", "2022"), ("2344", "Rugby League/World Cup (men)", "2022"))
RL_HELD = ROOT / "research" / "bulk_history" / "rugby_league" / "v30.1" / "GAMES.csv"


def rugby_league(offline: bool = False) -> dict:
    from ml.bulk import rugby_league as R
    cache = Cache(offline=offline)
    held = {r["game_id"].split(":")[-1] for r in read_csv(RL_HELD)}
    games, players, coverage, seen = [], [], [], set()

    def page(url):
        body = cache.get(url, "rugby_league")
        return body.decode("utf-8", "replace") if body else ""

    for cid, label, season in RLP_COMPS:
        comp_page = page(f"{RLP}/competitions/{cid}")
        canon = re.findall(r'<link rel="canonical" href="([^"]+)"', comp_page)
        rows = R.rlp_results(page(canon[0].replace("summary.html", "results.html"))) if canon else []
        if not rows:
            rows = [dict(rlp_id=i, round="", played=True)
                    for i in dict.fromkeys(re.findall(r'href="/matches/(\d+)"', comp_page))]
        played = [r for r in rows if r["played"]]
        coverage.append(dict(competition=label, season=season, rlp_competition=cid, listed_played=len(played),
                             already_in_repository=sum(r["rlp_id"] in held for r in played)))
        for r in played:
            rid = r["rlp_id"]
            if rid in held or rid in seen:
                continue
            url = f"{RLP}/matches/{rid}"
            g = R.parse_rlp_match(page(url), rid)
            if not g or (g.get("date") or "") >= TODAY.isoformat():
                continue
            seen.add(rid)
            base = dict(competition=label, season=season, game_id="rlp:" + rid, date=g["date"], source=RLP_SOURCE,
                        source_url=url)
            row = dict(base, home=g["home_team"], away=g["away_team"], round=g["round"] or r["round"])
            for key in ("home_score", "away_score", "ht_home", "ht_away", "extra_time", "status", "venue", "venue_city",
                        "attendance", "referee", "kickoff_local"):
                row[key] = g.get(key, "")
            for stat, pair in g["_stats"].items():
                k = re.sub(r"\W+", "_", stat.lower()).strip("_")
                row["home_" + k], row["away_" + k] = pair
            coach = {c["side"]: c["coach_name"] for c in g["_coaches"] if c["role"] == "head coach"}
            row["home_coach"], row["away_coach"] = coach.get("home", ""), coach.get("away", "")
            games.append(row)
            for item in g["_lists"]:
                sheet = g["_sheet"].get(item["side"], {}).get(item["player_id"], {})
                players.append(dict(base, team=g["home_team"] if item["side"] == "home" else g["away_team"],
                                    player=item["player_name"], player_id=item["player_id"], jersey=item["jersey"],
                                    position=item["position"], role=item["role"], captain=item["captain"],
                                    tries=sheet.get("tries", 0), goals=sheet.get("goals", 0),
                                    goal_attempts=sheet.get("goals_attempts", ""),
                                    field_goals=sheet.get("field_goals", 0), sin_bins=sheet.get("sin_bins", 0),
                                    send_offs=sheet.get("send_offs", 0)))
    write_csv(TABLES / "rugby_league_intl_coverage.csv", coverage)
    return dict(rl_games=write_csv(TABLES / "rugby_league_intl_games.csv", games),
                rl_players=write_csv(TABLES / "rugby_league_intl_player_stats.csv", players), coverage=coverage,
                new_requests=cache.new)


# ====================================================================================== Wikipedia (CC BY-SA 4.0)
WIKI = "https://en.wikipedia.org/wiki/"
WIKI_SOURCE = "wikipedia (CC BY-SA 4.0)"
WIKI_LOCK = (Path.home() / "sports_private_data/WIKI.lock")
D = "\u2013"
WC23 = "2023 FIBA Basketball World Cup"
OLY_BK = "Basketball at the 2024 Summer Olympics"
OLY_IH = "Ice hockey at the 2026 Winter Olympics"
# (competition, season, title). Sub-articles whose title extends the seed's, or that it names under "Main article", too.
WIKI_SEEDS = (
    ("Basketball/FIBA World Cup", "2023", WC23),
    ("Basketball/Olympics (men)", "2024", f"{OLY_BK} {D} Men's tournament"),
    ("Basketball/Olympics (women)", "2024", f"{OLY_BK} {D} Women's tournament"),
    ("Basketball/B.League", "2025-26", f"2025{D}26 B.League season"),
    ("Basketball/B.League", "2026-27", f"2026{D}27 B.League season"),
    ("Basketball/KBL", "2025-26", f"2025{D}26 KBL season"),
    ("Basketball/KBL", "2026-27", f"2026{D}27 KBL season"),
    ("Basketball/NBA G League", "2025-26", f"2025{D}26 NBA G League season"),
    ("Basketball/NBA G League", "2026-27", f"2026{D}27 NBA G League season"),
    ("Basketball/Greek Basket League", "2025-26", f"2025{D}26 Greek Basketball League"),
    ("Ice Hockey/Winter Olympics (men)", "2026", f"{OLY_IH} {D} Men's tournament"),
    ("Ice Hockey/Winter Olympics (women)", "2026", f"{OLY_IH} {D} Women's tournament"),
    ("Ice Hockey/AHL", "2025-26", f"2025{D}26 AHL season"),
    ("Ice Hockey/AHL", "2026-27", f"2026{D}27 AHL season"),
    ("Ice Hockey/AHL", "2025-26", "2026 Calder Cup playoffs"),
    ("Ice Hockey/AHL", "2024-25", "2025 Calder Cup playoffs"),
    ("Baseball/WBSC Premier12", "2024", "2024 WBSC Premier12"),
    ("Baseball/World Baseball Classic", "2026", "2026 World Baseball Classic"),
    ("Baseball/KBO", "2025", "2025 KBO League season"),
    ("Baseball/KBO", "2026", "2026 KBO League season"),
    ("Baseball/CPBL", "2025", "2025 Chinese Professional Baseball League season"),
    ("Baseball/CPBL", "2026", "2026 Chinese Professional Baseball League season"),
    ("Baseball/ABL", "2024-25", f"2024{D}25 Australian Baseball League season"),
    ("Baseball/ABL", "2025-26", f"2025{D}26 Australian Baseball League season"),
    ("Baseball/ABL", "2026-27", f"2026{D}27 Australian Baseball League season"),
    ("Baseball/LIDOM", "2025-26", f"2025{D}26 Dominican Professional Baseball League season"),
    ("Baseball/LIDOM", "2025-26", f"2025{D}26 LIDOM season"),
    ("Baseball/LIDOM", "all", "Dominican Professional Baseball League"),
    ("Baseball/Triple-A International League", "2025", "2025 International League season"),
    ("Baseball/Triple-A International League", "2026", "2026 International League season"),
    ("Baseball/Triple-A Pacific Coast League", "2025", "2025 Pacific Coast League season"),
    ("Baseball/Triple-A Pacific Coast League", "2026", "2026 Pacific Coast League season"),
    ("Baseball/Triple-A", "all", "Triple-A National Championship Game"),
    ("Baseball/NCAA Division I", "2025", "2025 NCAA Division I baseball tournament"),
    ("Baseball/NCAA Division I", "2026", "2026 NCAA Division I baseball tournament"),
    ("American Football/IFAF World Championship", "2015", "2015 IFAF World Championship"),
    ("American Football/IFAF Women's World Championship", "2022", "2022 IFAF Women's World Championship"),
    ("American Football/GFL", "2025", "2025 German Football League"),
    ("American Football/GFL", "2026", "2026 German Football League"),
    ("American Football/LFA", "2026", "2026 LFA season"),
    ("American Football/X-League", "2025", "2025 X League season"),
    ("Rugby League/Elite 1", "2024-25", f"2024{D}25 Super XIII season"),
    ("Rugby League/Elite 1", "2025-26", f"2025{D}26 Super XIII season"),
    ("Rugby League/Elite 1", "2025-26", f"2025{D}26 Elite One Championship"),
    ("Rugby League/Elite 1", "2026-27", f"2026{D}27 Super XIII season"),
    ("Rugby League/Elite 1", "all", "Elite One Championship"),
    ("Basketball/B.League", "all", "B.League"),
    ("Basketball/KBL", "all", "Korean Basketball League"),
    ("Baseball/CPBL", "all", "Chinese Professional Baseball League"),
    ("Baseball/Triple-A", "all", "Pacific Coast League"),
    ("Baseball/Triple-A", "all", "International League"),
    ("Baseball/ABL", "all", "Australian Baseball League"),
)
# main article -> pattern of the 2025 and 2026 season titles it may link to
SEASON_LINKS = {
    "B.League": r"^202[56].{0,3}\d\d B[. ]?(League|LEAGUE)( season)?$",
    "Korean Basketball League": r"^202[56].{0,3}\d\d (KBL|Korean Basketball League)( season)?$",
    "Chinese Professional Baseball League": r"^202[56] (CPBL|Chinese Professional Baseball League)( season)?$",
    "Pacific Coast League": r"^202[56] (PCL|Pacific Coast League)( season)?$",
    "International League": r"^202[56] International League( season)?$",
    "Australian Baseball League": r"^202[456].{0,3}\d\d (ABL|Australian Baseball League)( season)?$",
}
BOX_TEMPLATES = re.compile(r"(basketball ?box|ice ?hockey ?box|linescore|rugby ?league ?box|rugbybox|rugby box|"
                           r"american ?football ?box|football ?box)", re.I)
MONEY = re.compile(r"odds|betting|handicap|spread|wager|bookmaker|prize money|salary", re.I)


def wurl(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_()',.-")


def box_templates(body) -> list:
    """(template name, parameters, section path) for every match-box template, from the page's data-mw attributes."""
    page = soup(body)
    out, path = [], {}
    for el in page.find_all(True):
        if el.name in ("h2", "h3", "h4"):
            level = int(el.name[1])
            path = {k: v for k, v in path.items() if k < level}
            path[level] = text(el)
            continue
        raw = el.get("data-mw")
        if not raw:
            continue
        try:
            parts = json.loads(raw).get("parts", [])
        except (ValueError, AttributeError):
            continue
        for part in parts:
            tpl = part.get("template") if isinstance(part, dict) else None
            if not tpl:
                continue
            name = clean(tpl.get("target", {}).get("wt", ""))
            if BOX_TEMPLATES.search(name):
                prm = {k: v.get("wt", "") for k, v in tpl.get("params", {}).items()}
                out.append((name.lower(), prm, " / ".join(path[k] for k in sorted(path))))
    return out


def wiki_plain(value: str) -> str:
    """Wikitext -> plain text: links to labels, team templates such as {{ih|CAN}} to their code."""
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", value or "", flags=re.S)
    s = re.sub(r"\{\{\s*(?:nowrap|nobr)\s*\|([^{}]*)\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:start date|dts)\s*\|(\d{4})\|(\d{1,2})\|(\d{1,2})[^{}]*\}\}",
               lambda m: f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:flagicon|flag icon)\s*\|[^{}]*\}\}", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^|\]{}]*\|)?([^\]{}]*)\]\]", r"\1", s)
    for _ in range(3):
        s = re.sub(r"\{\{\s*[^{}|]+\|\s*([^{}|=]+)[^{}]*\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "; ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'" * 3, "").replace("'" * 2, "").replace("&nbsp;", " ")
    return clean(s).strip(" ;,*")


def hockey_box(prm: dict) -> dict:
    """{{icehockeybox}} parameters -> a game row (period pairs are read from the printed '(1-0, 0-1, 2-0)')."""
    score = re.search(r"(\d+)\s*[\u2013\-]\s*(\d+)", wiki_plain(prm.get("score", "")))
    if not score:
        return {}
    row = dict(date=wiki_plain(prm.get("date", "")), start=wiki_plain(prm.get("time", "")),
               home=wiki_plain(prm.get("team1", "")), away=wiki_plain(prm.get("team2", "")), home_score=score.group(1),
               away_score=score.group(2), venue=wiki_plain(prm.get("stadium", "")),
               attendance=wiki_plain(prm.get("attendance", "")))
    pairs = re.findall(r"(\d+)\s*[\u2013\-]\s*(\d+)", wiki_plain(prm.get("periods", "")))
    for label, pair in zip(("p1", "p2", "p3", "ot", "so"), pairs):
        row["home_" + label], row["away_" + label] = pair
    for key, label in (("goalie1", "home_goalie"), ("goalie2", "away_goalie"), ("official1", "referee"),
                       ("referee", "referee"), ("linesman", "linesmen"), ("official2", "linesmen"),
                       ("penalties1", "home_pim"), ("penalties2", "away_pim"), ("shots1", "home_shots"),
                       ("shots2", "away_shots"), ("goals1", "home_goal_events"), ("goals2", "away_goal_events")):
        if prm.get(key):
            row[label] = wiki_plain(prm[key])
    return row


def table_cells(body, comp: str, season: str, title: str, url: str) -> list:
    """Every wikitable as long rows (table, row, column header, value). Money and betting columns are dropped."""
    from ml.bulk.basketball import wiki_tables
    out = []
    for n, table in enumerate(wiki_tables(body.decode("utf-8", "replace")), 1):
        if "wikitable" not in table["cls"]:
            continue
        grid = [r for r in table["grid"] if r]
        head = 0
        while head < len(grid) and head < 3 and all(c["th"] for c in grid[head]):
            head += 1
        if head >= len(grid):
            continue
        width = max(len(r) for r in grid)
        names = []
        for i in range(width):
            parts = []
            for r in grid[:head]:
                if i < len(r) and clean(r[i]["text"]) and clean(r[i]["text"]) not in parts:
                    parts.append(clean(r[i]["text"]))
            names.append("|".join(parts) or f"col{i + 1}")
        for j, r in enumerate(grid[head:], 1):
            for i, cell in enumerate(r):
                value = clean(cell["text"])
                if value and not MONEY.search(names[i]) and not MONEY.search(table["heading"]):
                    out.append(dict(competition=comp, season=season, page=title, section=table["heading"], table=n,
                                    row=j, column=names[i], value=value, source=WIKI_SOURCE, source_url=url))
    return out


def sub_articles(body, seed: str) -> list:
    """Linked titles that continue the seed's own title (groups, knockout stage, play-offs of the same edition)."""
    page = body.decode("utf-8", "replace")
    stem = seed.replace(f"{D} Men's tournament", f"{D} Men's").replace(f"{D} Women's tournament", f"{D} Women's")
    found = []
    for href in re.findall(r'href="(?:https://en\.wikipedia\.org)?(?:/wiki/|\./)([^"#?]+)"', page):
        title = urllib.parse.unquote(href).replace("_", " ")
        if title == seed or ":" in title or not title.startswith(stem + " ") or title in found:
            continue
        if not re.search(r"qualif|squad|roster|venue|broadcast|medal|draft|3x3|officials|ceremon", title, re.I):
            found.append(title)
    return found[:30]


def season_links(body, seed: str) -> list:
    pattern = SEASON_LINKS.get(seed)
    if not pattern:
        return []
    page = body.decode("utf-8", "replace")
    titles = (urllib.parse.unquote(h).replace("_", " ")
              for h in re.findall(r'href="(?:https://en\.wikipedia\.org)?(?:/wiki/|\./)([^"#?]+)"', page))
    return list(dict.fromkeys(t for t in titles if re.match(pattern, t)))


def _titles(cache: Cache, seed: str) -> list:
    first = cache.get(wurl(seed), "wikipedia")
    if first is None:
        return []
    if seed in SEASON_LINKS:
        return [seed] + season_links(first, seed)
    return [seed] + sub_articles(first, seed)


def rendered_basketball(body, comp: str, season: str, title: str, url: str) -> list:
    """Basketball match boxes as rendered (this also reads boxes that a page only transcludes): date table, score table
    ('Scoring by quarter', leaders) and venue table inside one block."""
    out, heading = [], ""
    page = soup(body)
    for el in page.find_all(["h2", "h3", "h4", "table"]):
        if el.name != "table":
            heading = text(el)
            continue
        rows = el.find_all("tr")
        if len(rows) < 2 or el.find("table") or not text(rows[1]).startswith("Scoring by quarter"):
            continue
        top = [text(c) for c in rows[0].find_all(["td", "th"])]
        score = re.match(r"(\d+)\s*[\u2013\-]\s*(\d+)", top[1]) if len(top) == 3 else None
        if not score:
            continue
        tables = el.parent.find_all("table", recursive=False)
        words = [text(t) for t in tables]
        head = next((w for w in words if re.match(r"\d{1,2} \w+( \d{4})?|\w+ \d{1,2}, \d{4}", w)), "")
        d = re.match(r"(\d{1,2}) ([A-Za-z]+) (\d{4})", head)
        iso = ""
        if d and d.group(2)[:3].upper() in MONTHS:
            iso = f"{d.group(3)}-{MONTHS[d.group(2)[:3].upper()]:02d}-{int(d.group(1)):02d}"
        time_of = re.search(r"\d{1,2}:\d\d", head)
        row = dict(competition=comp, season=season, date=iso, date_as_printed=head, tipoff=time_of.group(0) if time_of else "",
                   round=heading.replace("[ edit ]", "").strip(), home_team=top[0].strip(), away_team=top[2].strip(),
                   home_pts=score.group(1), away_pts=score.group(2))
        quarters = re.findall(r"(\d+)\s*[\u2013\-]\s*(\d+)", text(rows[1]))
        for i, (a, b) in enumerate(quarters, 1):
            key = f"p{i}" if i <= 4 else f"ot{i - 4}"
            row["home_" + key], row["away_" + key] = a, b
        if len(rows) > 2:
            leaders = [text(c) for c in rows[2].find_all(["td", "th"])]
            row["home_leaders"], row["away_leaders"] = leaders[0], leaders[-1]
        info = next((w for w in words if "Attendance" in w or "Referees" in w), "")
        m = re.match(r"(.*?)\s*(?:Attendance:\s*([\d,]+))?\s*(?:Referees:\s*(.*))?$", info)
        row["venue"], row["attendance"], row["referees"] = (m.group(1), m.group(2) or "", m.group(3) or "") if m else (info, "", "")
        row["game_id"] = f"wiki:{iso or head}:{row['home_team']}-{row['away_team']}"
        row.update(page=title, source=WIKI_SOURCE, source_url=url)
        out.append(row)
    return out


def quarter_box(prm: dict) -> dict:
    """{{americanfootballbox}}: R1-R4 belong to the first (road) team, H1-H4 to the second; the final is their sum."""
    p = {k: wiki_plain(v) for k, v in prm.items()}
    away, home = p.get("Road") or p.get("team1"), p.get("Home") or p.get("team2")
    if not away or not home:
        return {}
    row = dict(date=p.get("date", ""), kickoff=p.get("time", ""), away=away, home=home, venue=p.get("stadium", ""),
               attendance=p.get("attendance", ""), weather=p.get("weather", ""), officials=p.get("referee", ""))
    for side, letter in (("away", "R"), ("home", "H")):
        values = [p.get(f"{letter}{i}", "") for i in (1, 2, 3, 4)]
        extra = p.get(f"{letter}OT", "")
        if not all(v.isdigit() for v in values):
            return {}
        for i, v in enumerate(values, 1):
            row[f"{side}_q{i}"] = v
        row[side + "_ot"] = extra
        row[side + "_score"] = sum(map(int, values)) + (int(extra) if extra.isdigit() else 0)
    return row


def bb_res(body, comp: str, season: str, title: str, url: str) -> list:
    """{{Bb res}} rows: date, time, first team, 'a-b', second team, innings, venue, duration, attendance."""
    out = []
    for el in soup(body).find_all(attrs={"data-mw": True}):
        try:
            parts = json.loads(el["data-mw"]).get("parts", [])
        except (ValueError, AttributeError):
            continue
        for part in parts:
            tpl = part.get("template") if isinstance(part, dict) else None
            if not tpl or clean(tpl.get("target", {}).get("wt", "")).lower() != "bb res":
                continue
            p = {k: wiki_plain(v.get("wt", "")) for k, v in tpl.get("params", {}).items()}
            score = re.match(r"(\d+)\s*[\u2013\-]\s*(\d+)", p.get("4", ""))
            if score:
                out.append(dict(competition=comp, season=season, game_id=f"wiki:{p.get('1')}:{p.get('3')}-{p.get('5')}",
                                date_as_printed=p.get("1", ""), start=p.get("2", ""), away=p.get("3", ""),
                                home=p.get("5", ""), away_runs=score.group(1), home_runs=score.group(2),
                                innings=p.get("6", ""), venue=p.get("7", ""), duration=p.get("8", ""),
                                attendance=p.get("9", ""), page=title, source=WIKI_SOURCE, source_url=url))
    return out


def wiki_build(cache: Cache) -> dict:
    from ml.bulk.baseball import parse_linescores
    from ml.bulk.basketball import box_game
    bk, ih, boxes, cells, pages, seen_sha = [], [], [], [], [], set()
    football, league, results = [], [], []
    bb: dict = dict(GAMES=[], TEAM_GAME_STATS=[])
    for comp, season, seed in WIKI_SEEDS:
        titles = _titles(cache, seed)
        if not titles:
            pages.append(dict(competition=comp, season=season, page=seed, found="N", why=cache.why(wurl(seed))))
            continue
        for title in titles:
            url = wurl(title)
            body = cache.get(url, "wikipedia")
            if body is None:
                continue
            sha = cache._index(cache.host(url))[url]["sha256"]
            if sha in seen_sha:                           # a redirect to a page already read
                pages.append(dict(competition=comp, season=season, page=title, found="duplicate"))
                continue
            seen_sha.add(sha)
            found = box_templates(body)
            cells += table_cells(body, comp, season, title, url)
            for n, (name, prm, section) in enumerate(found, 1):
                base = dict(competition=comp, season=season, page=title, section=section, box=n, template=name,
                            source=WIKI_SOURCE, source_url=url)
                for k, v in prm.items():
                    value = wiki_plain(v)
                    if value and not MONEY.search(k) and k.lower() not in ("report", "reference", "tv"):
                        boxes.append(dict(base, param=k, value=value))
                key = dict(base, season=season)
                if "american" in name:
                    row = quarter_box(prm)
                    if row:
                        football.append(dict(key, game_id=f"wiki:{season}:{row['date']}:{row['away']}-{row['home']}", **row))
                elif "rugby" in name:
                    p = {k: wiki_plain(v) for k, v in prm.items()}
                    score = re.match(r"(\d+)\s*[\u2013\-]\s*(\d+)", p.get("score", ""))
                    if score:
                        league.append(dict(key, game_id=f"wiki:{p.get('date')}:{p.get('team1')}-{p.get('team2')}",
                                           date_as_printed=p.get("date", ""), home=p.get("team1", ""),
                                           away=p.get("team2", ""), home_score=score.group(1), away_score=score.group(2),
                                           venue=p.get("stadium", ""), referee=p.get("referee", ""),
                                           attendance=p.get("attendance", ""), home_scoring=p.get("points1", ""),
                                           away_scoring=p.get("points2", "")))
                elif comp.startswith("Ice Hockey") and "hockey" in name:
                    row = hockey_box(prm)
                    if row:
                        ih.append(dict(base, game_id=f"wiki:{row['date']}:{row['home']}-{row['away']}", **row))
            if comp.startswith("Basketball"):
                rendered = rendered_basketball(body, comp, season, title, url)
                bk += rendered
                if not rendered:                          # US-style boxes are rendered differently: read the template
                    for name, prm, section in found:
                        row = box_game(comp, season, {k: wiki_plain(v) for k, v in prm.items()}, section, title, url)
                        if row:
                            row.update(source=WIKI_SOURCE, page=title,
                                       game_id=f"wiki:{row.get('date')}:{row['home_team']}-{row['away_team']}")
                            bk.append(row)
            if comp.startswith("Baseball"):
                results += bb_res(body, comp, season, title, url)
                if season != "all":
                    parse_linescores(soup(body), comp, int(season[:4]), url, "all-star, tournament or postseason", bb)
            pages.append(dict(competition=comp, season=season, page=title, found="Y", boxes=len(found)))

    def unique(rows, key):
        out = {}
        for r in rows:
            out.setdefault(tuple(r.get(k) for k in key), r)
        return list(out.values())

    return dict(
        wiki_basketball_games=write_csv(TABLES / "wiki_basketball_games.csv",
                                        unique(bk, ("competition", "game_id"))),
        wiki_hockey_games=write_csv(TABLES / "wiki_ice_hockey_games.csv",
                                    unique(ih, ("competition", "date", "home", "away"))),
        wiki_baseball_games=write_csv(TABLES / "wiki_baseball_games.csv", unique(bb["GAMES"], ("game_id",))),
        wiki_baseball_team_stats=write_csv(TABLES / "wiki_baseball_team_game_stats.csv",
                                           unique(bb["TEAM_GAME_STATS"], ("game_id", "side"))),
        wiki_baseball_results=write_csv(TABLES / "wiki_baseball_tournament_results.csv",
                                        unique(results, ("competition", "game_id"))),
        wiki_football_games=write_csv(TABLES / "wiki_american_football_games.csv",
                                      unique(football, ("competition", "game_id"))),
        wiki_rugby_league_games=write_csv(TABLES / "wiki_rugby_league_games.csv",
                                          unique(league, ("competition", "game_id"))),
        wiki_box_fields=write_csv(TABLES / "wiki_match_box_fields.csv", boxes),
        wiki_table_cells=write_csv(TABLES / "wiki_table_cells.csv", cells),
        wiki_pages=write_csv(TABLES / "wiki_pages.csv", pages,
                             ("competition", "season", "page", "found", "boxes", "why")))


def _season_stats_running() -> bool:
    import subprocess
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | ForEach-Object CommandLine"],
                         capture_output=True, text=True, errors="replace", timeout=120)
    if out.returncode:
        raise RuntimeError("cannot list processes, so the Wikipedia queue cannot be checked")
    return "ml.bulk.season_stats download" in out.stdout


def wiki(offline: bool = False, wait_minutes: int = 0) -> dict:
    """Take the shared Wikipedia queue (one downloader at a time), download, release, then build offline."""
    cache = Cache(offline=offline)
    if not offline:
        deadline = time.monotonic() + wait_minutes * 60
        while True:
            if not _season_stats_running():
                try:
                    with open(WIKI_LOCK, "x", encoding="utf-8") as fh:
                        fh.write(f"missing_comps {_now()}\n")
                    break
                except FileExistsError:
                    pass
            if time.monotonic() >= deadline:
                return dict(waiting="another process holds the Wikipedia queue; run again later")
            time.sleep(60)
        try:
            for _, _, seed in WIKI_SEEDS:
                for title in _titles(cache, seed):
                    cache.get(wurl(title), "wikipedia")
        finally:
            WIKI_LOCK.unlink(missing_ok=True)
        cache.offline = True
    return wiki_build(cache)


# ====================================================================================== report and checks
# (source, decision, wording relied on or reason)
DECISIONS = (
    ("https://raw.githubusercontent.com/openfootball/worldcup.json", "USED", "README: free open public domain football data"),
    ("https://raw.githubusercontent.com/openfootball/euro.json", "USED", "README: 'Free open public domain football data'"),
    ("https://raw.githubusercontent.com/martj42/international_results", "USED", "LICENSE: CC0 1.0 Universal"),
    ("https://raw.githubusercontent.com/statsbomb/open-data/master/LICENSE.pdf", "USED (private research only)",
     "User Agreement 1.1 access 'for analysis, research'; 1.2.1 may not 'distribute, reproduce, sell or in any way provide "
     "the data to any external or third party'. It asks users to register at statsbomb.com/resource-centre (not done)."),
    ("https://www.esake.gr/el/A19800D1", "USED (private)",
     "Reproduction needs written permission, but by exception parts of the content may be saved or copied on one personal "
     "computer strictly for personal non-commercial use. No clause on robots, scraping or databases."),
    ("https://xleague.jp/terms", "USED (private)",
     "Art. 2(2): no copying or reuse without consent, EXCEPT private use and uses permitted by law. Art. 3 bans no robots."),
    ("https://statsnscore.online/impressum", "USED (public pages only)",
     "No terms of use published (Impressum and privacy only). Only the schedule feed the schedule page calls and the game "
     "pages are read; the player-statistic and play requests carry a token and are never made."),
    ("https://gfl.info/impressum/", "NOT USED for data",
     "Texts may be reused with attribution, but the game list loads by admin-ajax with a page nonce (token)."),
    ("https://stats.lfa.mx/", "USED (private)",
     "No terms of use published (footer: all rights reserved; the privacy link returns 404)."),
    ("https://www.warrennolan.com/privacy/privacy", "USED (private)",
     "No terms of use published (privacy policy only). Ratings, RPI, records and predictions are never read."),
    ("https://www.rugbyleagueproject.org/about/", "USED",
     "No terms page; the site aims to be 'easily accessible, fast and free for all' (decision of 6 December)."),
    ("https://en.wikipedia.org/", "USED", "Text under CC BY-SA 4.0."),
    ("https://theahl.com/terms-of-use", "REFUSED",
     "'You may not use any deep-link, page-scrape, robot, spider or other automatic device'"),
    ("https://www.bleague.jp/site/", "REFUSED", "No content may be copied or otherwise used without prior permission."),
    ("https://www.fiba.basketball/en/terms-and-conditions", "REFUSED",
     "'Content may not be reproduced or modified in any way without prior permission'"),
    ("https://masseyratings.com/info.php", "REFUSED",
     "'may not be copied, reproduced ... without prior written consent'; ML training use prohibited."),
    ("https://www.basketball.gr/privacy", "REFUSED", "Reproduction without prior written permission is forbidden."),
    ("https://www.kbl.or.kr/", "REFUSED", "robots.txt unreadable (RULES_UNKNOWN)."),
    ("https://www.koreabaseball.com/", "REFUSED", "robots.txt blocks AI agents."),
    ("https://www.hockeydb.com/", "REFUSED", "robots.txt blocks AI agents."),
    ("https://basketball.realgm.com/", "REFUSED", "robots.txt blocks AI agents."),
    ("https://www.asia-basket.com/", "REFUSED", "robots.txt blocks AI agents."),
    ("https://www.proballers.com/", "REFUSED", "robots.txt blocks AI agents."),
    ("https://theabl.com.au/", "REFUSED", "robots.txt unreadable (RULES_UNKNOWN)."),
    ("https://www.boydsworld.com/", "REFUSED", "robots.txt unreadable (RULES_UNKNOWN)."),
    ("https://media.xleague.digital/", "REFUSED", "robots.txt answers 403: the 2018-2025 game-book PDFs are not read."),
    ("https://www.cpbl.com.tw/", "NOT USED", "Result and standings pages answer 404 to the fetcher; no terms page."),
    ("https://stats.cpbl.com.tw/", "NOT USED", "Tables are loaded by script; no rows in the pages themselves."),
    ("https://lidom.com/estadisticas/resultados/", "NOT USED", "Results are loaded by script; none in the page."),
    ("https://www.wbsc.org/", "NOT USED", "No linked page for the 2024 Premier12; its address was not guessed."),
    ("gleague.nba.com, mlb.com / milb.com, mykbostats.com", "NOT TOUCHED", "Excluded by the task."),
)

MISSING_NOTES = (
    ("Basketball/B.League, KBL, NBA G League", "No permitted game-level source; Wikipedia season articles only."),
    ("Basketball/FIBA World Cup 2023, Olympics 2024", "Game scores from Wikipedia; no permitted team or player box scores."),
    ("Ice Hockey/AHL", "No permitted game results (theahl.com bans robots); Wikipedia standings and play-off tables only."),
    ("Baseball/CPBL, KBO", "No permitted regular-season game source; Wikipedia tables only."),
    ("Baseball/LIDOM, ABL, Triple-A", "No permitted game-level source; Wikipedia tables only where an article exists."),
    ("Soccer/FIFA World Cup 2026", "Line-ups, goals, cards, subs and referees; no permitted team or player match statistics."),
    ("American Football/GFL", "Player match statistics sit behind a page token: not requested."),
    ("American Football/X-League", "2026 only; earlier game books are on a host whose rules are unreadable."),
    ("Rugby League/Elite 1", "Not on rugbyleagueproject.org calendars; no 2024-27 season article: older boxes only."),
    ("Basketball/Greek Basket League 2021-22, 2022-23", "esake.gr links no play-off rounds: only the games on the default "
     "page."),
    ("Baseball/NCAA Division I 2021", "warrennolan.com 2021 team pages list no games; its 2021 stat pages answer HTTP 500."),
)

GAME_TABLES = (
    "soccer_international_results", "soccer_tournament_matches", "soccer_statsbomb_matches", "basketball_greek_games",
    "baseball_ncaa_d1_games", "amfootball_xleague_games", "amfootball_gfl_games", "amfootball_lfa_games",
    "rugby_league_intl_games", "wiki_basketball_games", "wiki_ice_hockey_games", "wiki_baseball_games",
    "wiki_baseball_tournament_results", "wiki_american_football_games", "wiki_rugby_league_games")


def _int(v):
    try:
        return int(str(v))
    except ValueError:
        return None


def _adds_up(row: dict, parts: list, total: str):
    values = [_int(row.get(p)) for p in parts if row.get(p) not in (None, "", "-", "x", "X")]
    whole = _int(row.get(total))
    return None if whole is None or not values or None in values else sum(values) == whole


def checks() -> list:
    out = []

    def add(name, checked, failed, note=""):
        out.append(dict(check=name, checked=checked, failed=failed, note=note))

    for name in GAME_TABLES:
        rows = read_csv(TABLES / f"{name}.csv")
        if rows and "game_id" in rows[0]:
            add(f"duplicate game_id in {name}", len(rows), len(rows) - len({r["game_id"] for r in rows}))

    def sums(name, table, sides):
        results = [x for r in read_csv(TABLES / f"{table}.csv") for x in (_adds_up(r, p, t) for p, t in sides) if x is not None]
        add(name, len(results), results.count(False))

    sums("Wikipedia basketball quarters add to final", "wiki_basketball_games",
         [([f"{s}_{q}" for q in ("p1", "p2", "p3", "p4", "ot1", "ot2", "ot3")], f"{s}_pts") for s in ("home", "away")])
    sums("Wikipedia hockey periods add to final (shoot-out goal apart)", "wiki_ice_hockey_games",
         [([f"{s}_{q}" for q in ("p1", "p2", "p3", "ot")], f"{s}_score") for s in ("home", "away")])
    sums("Greek quarters add to final", "basketball_greek_games",
         [([f"{s}_{q}" for q in ("q1", "q2", "q3", "q4", "ot1", "ot2", "ot3")], f"{s}_score") for s in ("home", "away")])
    sums("GFL quarters add to final", "amfootball_gfl_games",
         [([f"{s}_{q}" for q in ("qtr1", "qtr2", "qtr3", "qtr4", "ot")], f"{s}_score") for s in ("home", "away")])
    ncaa = read_csv(TABLES / "baseball_ncaa_d1_games.csv")
    results = []
    for r in ncaa:
        for side in ("home", "away"):
            values = [v for v in (_int(x) for x in r[f"{side}_innings"].split()) if v is not None]
            if values:
                results.append(sum(values) == _int(r[f"{side}_runs"]))
    add("NCAA innings add to runs", len(results), results.count(False), "mismatches are kept as published")
    keys = [(r["season"], r["date"], r["away"], r["home"], r["away_innings"], r["home_innings"]) for r in ncaa]
    add("NCAA same date, teams and line score under two ids", len(keys), len(keys) - len(set(keys)),
        "double-headers can look alike; kept")
    final = {r["game_id"]: r for r in read_csv(TABLES / "basketball_greek_games.csv")}
    box = read_csv(TABLES / "basketball_greek_team_stats.csv")
    add("Greek box total equals final score", len(box), sum(
        r["pts"] != final[r["game_id"]]["home_score" if r["is_home"] == "Y" else "away_score"] for r in box))
    of = {(r["date"], r["home"], r["away"]): r for r in read_csv(TABLES / "soccer_tournament_matches.csv")
          if r["competition"] == "Soccer/UEFA Euro"}
    pairs = bad = 0
    for r in read_csv(TABLES / "soccer_statsbomb_matches.csv"):
        other = of.get((r["date"], r["home"], r["away"]))
        if other:
            pairs += 1
            total = (other["aet_home"] or other["ft90_home"], other["aet_away"] or other["ft90_away"])
            bad += total != (r["home_score"], r["away_score"])
    add("Euro 2024: openfootball agrees with StatsBomb", pairs, bad)
    intl = {(r["date"], frozenset((r["home_team"], r["away_team"]))): r
            for r in read_csv(TABLES / "soccer_international_results.csv")}
    pairs = bad = 0
    for r in read_csv(TABLES / "soccer_tournament_matches.csv"):
        other = intl.get((r["date"], frozenset((r["home"], r["away"]))))
        if other:
            pairs += 1
            mine = {r["home"]: r["aet_home"] or r["ft90_home"], r["away"]: r["aet_away"] or r["ft90_away"]}
            bad += mine != {other["home_team"]: other["home_score"], other["away_team"]: other["away_score"]}
    add("tournament scores agree with martj42 (same names only)", pairs, bad)
    return out


def coverage() -> list:
    out = []
    for path in sorted(TABLES.glob("*.csv")):
        if path.name == "wiki_pages.csv" or path.name.endswith("_coverage.csv"):
            continue
        groups: dict = {}
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                comp = r.get("competition", "")
                if path.name.startswith("soccer_international"):
                    comp = "Soccer/International (all tournaments)"
                g = groups.setdefault((comp, r.get("season", "")), [0, set()])
                g[0] += 1
                if r.get("game_id"):
                    g[1].add(r["game_id"])
        for (comp, season), (rows, ids) in sorted(groups.items()):
            out.append(dict(competition=comp, season=season, table=path.stem, rows=rows, games_expected="",
                            games_found=len(ids) or "", note=""))
    known = {("Soccer/FIFA World Cup", "2026"): 104, ("Soccer/UEFA Euro", "2024"): 51, ("Soccer/Copa America", "2024"): 32}
    listed: dict = {}
    for name in ("basketball_greek_games", "amfootball_xleague_games"):
        for r in read_csv(TABLES / f"{name}.csv"):
            if r.get("date") and r["date"] < TODAY.isoformat():
                key = (r["competition"], r["season"])
                listed[key] = listed.get(key, 0) + 1
    for row in out:
        key = (row["competition"], row["season"])
        row["games_expected"] = known.get(key) or listed.get(key, "")
        if key in listed:
            row["note"] = "expected = games the source itself lists before the capture date"
    for comp, why in MISSING_NOTES:
        out.append(dict(competition=comp, season="", table="", rows=0, games_expected="", games_found="", note=why))
    return out


def report() -> dict:
    receipts, attempts = [], []
    for index in sorted(RAW.glob("index_*.json")):
        for url, hit in json.loads(index.read_text("utf-8")).items():
            if "sha256" in hit:
                receipts.append(dict(hit, cache_file=hit["cache_file"]))
            else:
                attempts.append(dict(url=url, decision="FETCH FAILED", detail=hit.get("failed", ""),
                                     checked_at=hit.get("retrieved_at", "")))
    receipts.sort(key=lambda r: r["retrieved_at"])
    write_csv(BASE / "RECEIPTS.csv", receipts, ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"))
    attempts = [dict(url=u, decision=d, detail=w, checked_at="2026-12-08") for u, d, w in DECISIONS] + attempts
    write_csv(BASE / "SOURCE_ATTEMPTS.csv", attempts, ("url", "decision", "detail", "checked_at"))
    cov = coverage()
    write_csv(BASE / "COVERAGE.csv", cov, ("competition", "season", "table", "rows", "games_expected", "games_found", "note"))
    results = checks()
    write_csv(BASE / "CHECKS.csv", results, ("check", "checked", "failed", "note"))
    tables = {}
    for path in sorted(TABLES.glob("*.csv")):
        with open(path, newline="", encoding="utf-8") as fh:
            tables[path.name] = sum(1 for _ in csv.DictReader(fh))
    lines = ["# missing_comps: private local copies, captured 8 December 2026", "",
             "Built by `ml/bulk/private_missing_comps.py`. Private, personal use only: nothing here is committed or published.",
             "Every request went through `ml.bulk_history.fetch` (robots checked for all AI agent names).",
             "**Rows captured now are history, never point-in-time evidence for an earlier forecast.** No prices were read.", "",
             "## Resume (cached pages are never re-downloaded)", "",
             "    python -I ml/bulk/private_missing_comps.py "
             "{soccer|greek|ncaa-baseball|xleague|gfl|lfa|rugby-league|wiki --wait-minutes 240|report}", "",
             "A cached list page keeps its capture; delete its entry in raw/index_<host>.json to refresh it later.", "",
             "## Tables (rows)", ""]
    lines += [f"- {name}: {n}" for name, n in tables.items()]
    lines += ["", "## Source decisions and wording relied on", ""]
    lines += [f"- {d}: {u} -- {w}" for u, d, w in DECISIONS]
    lines += ["", "## Gaps", ""] + [f"- {c}: {w}" for c, w in MISSING_NOTES]
    lines += ["", "## Checks", ""] + [f"- {r['check']}: {r['failed']} failed of {r['checked']}" for r in results]
    (BASE / "PROVENANCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return dict(receipts=len(receipts), attempts=len(attempts), coverage_rows=len(cov), checks=results, tables=tables)


def cmd_get(urls: list[str]) -> None:
    cache = Cache()
    for url in urls:
        raw = cache.get(url, "probe")
        if raw is None:
            print("FAILED", url, cache.why(url))
        else:
            print("OK", len(raw), cache._index(cache.host(url))[url]["sha256"], url)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get")
    g.add_argument("urls", nargs="+")
    s = sub.add_parser("soccer", help="openfootball, martj42 and StatsBomb open data (raw.githubusercontent.com)")
    s.add_argument("--offline", action="store_true")
    g = sub.add_parser("greek", help="Greek Basket League 2021-22 to 2026-27 (esake.gr)")
    g.add_argument("--offline", action="store_true")
    g = sub.add_parser("ncaa-baseball", help="NCAA Division I 2021 to 2026 line scores (warrennolan.com)")
    g.add_argument("--offline", action="store_true")
    g = sub.add_parser("xleague", help="X-League 2026 results, scoring and play-by-play (xleague.jp)")
    g.add_argument("--offline", action="store_true")
    for name in ("gfl", "lfa", "rugby-league"):
        g = sub.add_parser(name)
        g.add_argument("--offline", action="store_true")
    w = sub.add_parser("wiki", help="Wikipedia articles for competitions with no other permitted source")
    w.add_argument("--offline", action="store_true")
    w.add_argument("--wait-minutes", type=int, default=0)
    sub.add_parser("report", help="COVERAGE, RECEIPTS, SOURCE_ATTEMPTS, CHECKS and PROVENANCE (offline)")
    args = parser.parse_args(argv)
    if args.cmd == "get":
        cmd_get(args.urls)
    elif args.cmd == "soccer":
        print(soccer(args.offline))
    elif args.cmd == "greek":
        print(greek(args.offline))
    elif args.cmd == "ncaa-baseball":
        print(ncaa_baseball(args.offline))
    elif args.cmd == "xleague":
        print(xleague(args.offline))
    elif args.cmd == "gfl":
        print(gfl(args.offline))
    elif args.cmd == "lfa":
        print(lfa(args.offline))
    elif args.cmd == "rugby-league":
        print(rugby_league(args.offline))
    elif args.cmd == "wiki":
        print(wiki(args.offline, args.wait_minutes))
    elif args.cmd == "report":
        print(json.dumps(report(), indent=1))


if __name__ == "__main__":
    main()
