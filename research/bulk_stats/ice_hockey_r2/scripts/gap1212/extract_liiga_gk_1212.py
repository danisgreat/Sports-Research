"""Offline: Liiga goalie per-game logs and season goalie tables (liiga.fi/api/v2, the site's own player pages; source_type=original), fetched by
scripts/gap1212/dl_liiga_goalies_1212.py into raw/liiga_gk_1212 -> data/liiga_goalie_game_logs (one row per goalie per game and tournament key) and
data/liiga_goalie_season (/players/stats/summed ... dataType=basicStatsGk, one row per goalie-team per tournament). Keys camelCase -> snake_case, values as given
(None = blank). The game-log rows are the player's own list for that season: 'regular', 'playoffs', 'playout', 'qualifications', 'chl' (Champions Hockey League games),
'practice' (exhibitions) and 'pitsiturnaus' (pre-season tournament) are kept in column `tournament_key` so nothing is silently dropped; cut-off 2026-12-09.
Run: python3 -I scripts/gap1212/extract_liiga_gk_1212.py"""
import gzip, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract_common
from extract_common import TableWriter, load_receipts, CUTOFF
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAWD = os.path.join(ROOT, "raw", "liiga_gk_1212"); DATA = os.path.join(ROOT, "data")
REC = load_receipts(RAWD)
snake = lambda k: re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", k).lower()
SEASON_LABEL = {str(y): f"{y-1}-{str(y)[2:]}" for y in range(2021, 2028)}
names = {}
srows, grows = [], []
for fn in sorted(glob.glob(os.path.join(RAWD, "*.gz"))):
    base = os.path.basename(fn); key = "raw/liiga_gk_1212/" + base
    if key not in REC: continue
    url, ts = REC[key]
    d = json.loads(gzip.open(fn).read())
    m = re.search(r"/players/stats/summed/(\d+)/\d+/([a-z]+)/true", url)
    if m and isinstance(d, list):
        for r in d:
            row = {snake(k): v for k, v in r.items() if k not in ("pictureUrl",)}
            row.update(season_param=m.group(1), season=SEASON_LABEL.get(m.group(1), ""), tournament_param=m.group(2), source_type="original", source_url=url, retrieved_at=ts)
            srows.append(row); names[(m.group(1), r["playerId"])] = (r.get("firstName", ""), r.get("lastName", ""))
        continue
    m = re.search(r"/players/info/(\d+)/games/(\d+)$", url)
    if m and isinstance(d, dict):
        pid, sp = m.group(1), m.group(2)
        for tk, games in d.items():
            for g in games:
                if str(g.get("date", ""))[:10] > CUTOFF: continue
                row = {snake(k): v for k, v in g.items()}
                row.update(player_id=pid, season_param=sp, season=SEASON_LABEL.get(sp, ""), tournament_key=tk, source_type="original", source_url=url, retrieved_at=ts)
                grows.append(row)
for rows, name, front in ((srows, "liiga_goalie_season", ["season", "season_param", "tournament_param", "player_id", "first_name", "last_name", "team_id", "team_name", "team_short_name"]),
                          (grows, "liiga_goalie_game_logs", ["season", "season_param", "player_id", "first_name", "last_name", "tournament_key", "game_id", "date", "game_str", "home_team_name", "away_team_name"])):
    for r in rows:
        if name == "liiga_goalie_game_logs":
            r["first_name"], r["last_name"] = names.get((r["season_param"], int(r["player_id"])), ("", ""))
    cols = []
    for r in rows:
        for k in r:
            if k not in cols: cols.append(k)
    cols = front + [c for c in cols if c not in front and c not in ("source_type", "source_url", "retrieved_at")] + ["source_type", "source_url", "retrieved_at"]
    cols = [c for c in cols if c in rows[0] or any(c in r for r in rows)]
    w = TableWriter(DATA, name, cols)
    for r in rows: w.write([r.get(c, "") for c in cols])
    w.close()
    print(name, len(rows), "rows,", len(cols), "cols")
print(collections.Counter((r["season"], r["tournament_key"]) for r in grows).most_common(40))
