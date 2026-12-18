"""Offline: Swiss National League (www.nationalleague.ch; source_type=original) game JSON captured by the browser crawl
(raw/nl/api/games/<gameId>.json.gz = the /api/games/<id> body the game page loads; raw/nl/api/games_season_<year>.json.gz = season game lists)
-> data/ tables:
  nl_schedule      season game lists as published (all games incl. exhibitions / unplayed; overview fields)
  nl_games         one row per captured game: overview + result (period / OT / shoot-out scores)
  nl_team_stats    teamStatsHome / teamStatsAway (one row per team per game)
  nl_player_stats  playerStatsHome / playerStatsAway (one row per player per game; skaters and goalies, columns as published)
  nl_events        actions (goals, fouls, goalie in/out, timeouts, reviews, revoked goals) with the period group key
  nl_shootout      'penalties' list (shoot-out attempts)
  nl_lineups       lineupHome / lineupAway (line group, position, captain / first-goalkeeper flags)
  nl_shots         shotsHome / shotsAway (shot type, situation, coordinates, xg fields as published)
Keys are converted camelCase -> snake_case; values as published; video / highlight / TV fields are left out. The rendered /game/<id> HTML pages
carry the same data and are not parsed. Games dated after 2026-12-09 are dropped. Run: python3 -I scripts/extract_nl.py"""
import gzip, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, banned, s, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "nl"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
SKIP = re.compile(r"video|vimeo|highlight|tv_partner|has_my_sports|is_current|show_game_time", re.I)


def snake(k):
    return re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", k).lower()


def prov(path):
    rp = os.path.relpath(path, ROOT)
    url, ts = REC.get(rp, ("", ""))
    return ["original", url, ts]


PROV = ["source_type", "source_url", "retrieved_at"]


def val(v):
    if isinstance(v, list):
        return "; ".join(str(x) for x in v)
    return s(v)


class Flat:
    """Collect dict rows, then write with union-of-keys columns."""

    def __init__(self, name, lead):
        self.name, self.lead, self.rows, self.keys = name, lead, [], []

    def add(self, lead_vals, d, pv):
        for k in d:
            if k not in self.keys:
                self.keys.append(k)
        self.rows.append((lead_vals, d, pv))

    def write(self):
        keys = [k for k in self.keys if not SKIP.search(snake(k)) and not banned(snake(k))]
        cols = self.lead + [snake(k) for k in keys]
        seen = set()
        for i, c in enumerate(cols):
            if c in seen:
                cols[i] = c + "_2"
            seen.add(cols[i])
        w = TableWriter(DATA, self.name, cols + PROV)
        for lv, d, pv in self.rows:
            w.write(list(lv) + [val(d.get(k)) for k in keys] + pv)
        w.close()
        return w


sched = Flat("nl_schedule", ["season_file"])
for p in sorted(glob.glob(os.path.join(RAW, "api", "games_season_*.json.gz"))):
    yr = re.search(r"_(\d{4})\.json", p).group(1)
    pv = prov(p)
    for g in json.load(gzip.open(p)):
        if (g.get("date") or "")[:10] > CUTOFF:
            continue
        sched.add([yr], g, pv)
sched.write()
season_of = {}
fin = collections.Counter()
for lv, g, _ in sched.rows:
    season_of[str(g.get("gameId"))] = lv[0]
    if g.get("status") == "finished" and not g.get("isExhibition"):
        fin[lv[0]] += 1

games, teams, players, events, so, lineups, shots = (Flat("nl_games", ["season_file"]), Flat("nl_team_stats", ["game_id", "side", "team_id"]),
                                                    Flat("nl_player_stats", ["game_id", "side", "team_id"]), Flat("nl_events", ["game_id", "period_group"]),
                                                    Flat("nl_shootout", ["game_id"]), Flat("nl_lineups", ["game_id", "side", "team_id", "line_group"]),
                                                    Flat("nl_shots", ["game_id", "side", "team_id"]))
have = collections.Counter()
mis_score, mis_period, mis_goals = [], [], []
for p in sorted(glob.glob(os.path.join(RAW, "api", "games", "*.json.gz"))):
    g = json.load(gzip.open(p))
    ov = g.get("overview") or {}
    if (ov.get("date") or "")[:10] > CUTOFF:
        continue
    gid = str(ov.get("gameId") or os.path.basename(p).split(".")[0])
    pv = prov(p)
    res = g.get("result") or {}
    row = dict(ov)
    for k, v in res.items():
        row["result_" + k] = v
    row["arena_informations"] = (g.get("informations") or {}).get("arena")
    games.add([season_of.get(gid, "")], row, pv)
    have[season_of.get(gid, "")] += 1
    ht, at = ov.get("homeTeamId"), ov.get("awayTeamId")
    for side, tid, key in (("home", ht, "Home"), ("away", at, "Away")):
        teams.add([gid, side, tid], g.get("teamStats" + key) or {}, pv)
        for pl in g.get("playerStats" + key) or []:
            players.add([gid, side, tid], pl, pv)
        for ln in g.get("lineup" + key) or []:
            for pl in ln.get("players") or []:
                lineups.add([gid, side, tid, ln.get("line")], pl, pv)
        for sh in g.get("shots" + key) or []:
            shots.add([gid, side, tid], sh, pv)
    goals = collections.Counter()
    for grp in g.get("actions") or []:
        for a in grp.get("actions") or []:
            events.add([gid, grp.get("third")], a, pv)
            if a.get("action") == "goal":
                goals["home" if a.get("homeTeam") else "away"] += 1
    for x in g.get("penalties") or []:
        so.add([gid], x, pv)
    # checks
    if ov.get("status") == "finished":
        if (res.get("homeTeamResult"), res.get("awayTeamResult")) != (ov.get("homeTeamResult"), ov.get("awayTeamResult")):
            mis_score.append(gid)
        per = lambda sd: sum((res.get(f"{sd}Team{x}Result") or 0) for x in ("First", "Second", "Third", "Overtime", "Shootout"))
        if (per("home"), per("away")) != (res.get("homeTeamResult"), res.get("awayTeamResult")):
            mis_period.append((gid, per("home"), per("away"), res.get("homeTeamResult"), res.get("awayTeamResult")))
        ts_g = ((g.get("teamStatsHome") or {}).get("g"), (g.get("teamStatsAway") or {}).get("g"))
        if (goals["home"], goals["away"]) != (res.get("homeTeamResult") - (res.get("homeTeamShootoutResult") or 0),
                                              res.get("awayTeamResult") - (res.get("awayTeamShootoutResult") or 0)):
            mis_goals.append((gid, dict(goals), res.get("homeTeamResult"), res.get("awayTeamResult"), ts_g))
for f in (games, teams, players, events, so, lineups, shots):
    f.write()
print("CHECK finished non-exhibition games per season list vs captured game JSON:")
for k in sorted(set(fin) | set(have)):
    print("   ", k, "listed", fin.get(k, 0), "captured", have.get(k, 0))
print("CHECK overview score != result score:", len(mis_score))
print("CHECK period+OT+shoot-out sum != final:", len(mis_period), mis_period[:5])
print("CHECK goal actions != final minus shoot-out:", len(mis_goals), mis_goals[:5])
