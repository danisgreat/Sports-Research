"""12 Dec 2026: Finnish Ice Hockey Association results service tulospalvelu.leijonat.fi (robots.txt 404 = NO_RULES_FILE; no terms against automated use found;
only the JSON endpoints the site's own pages call, no key, no login). Levels: Mestis, Auroraliiga (Naisten Liiga), Naisten Mestis, all National Team levels (men, U20, U18, U17, U16,
women, women U18: internationals and friendlies played by the Finnish teams).
Per season (SeasonNumber 2021 = 2020-21 ... 2027 = 2026-27): helpers/getlevels, serie/helpers/getsubseries, serie/helpers/getsubserie (teams), helpers/getgames (all games of
the sub-series), helpers/getplayers + helpers/getgoalkeepers (season player tables), then per finished game gamereport/getgamereportdata (goals, penalties, goalkeeper changes,
saves per period, referees) and gamerosters/helper/data (line-up per game with jersey, line, role).
Resumable from raw/leijonat_1212/RECEIPTS.csv. 2.4 s between requests, one connection. Games after 2026-12-09 are not fetched."""
import sys, os, re, json, gzip
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
H = "https://tulospalvelu.leijonat.fi"
F = gapx.Fetcher("ice_hockey_r2", "leijonat_1212", delay=2.4)
HDR = {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
SEASONS = [2021, 2022, 2023, 2024, 2025, 2026, 2027]
KEEP_IDS = {65, 73, 74, 127, 128, 130, 131, 132, 133, 134}
PRIO = {127: 0, 133: 1, 128: 2, 130: 3, 131: 4, 132: 5, 134: 6, 73: 7, 65: 8, 74: 9}
CUT = "2026-12-09"
FILT = ("&filters%5BGames%5D=&filters%5BStrength%5D=&filters%5BRookies%5D=0&filters%5BTotal%5D=0&filters%5BPeriod%5D="
        "&filters%5BSortOrder%5D=DESC&filters%5BSortedBy%5D={sort}&filters%5BPlayerName%5D=&filters%5BRoleID%5D=")
def log(*a): print(*a, flush=True)
def jget(url, fresh=False):
    st, b, _ = F.get_one(url, headers=HDR) if not fresh else F.get_one(url, headers=HDR)
    if st != 200: return None
    try: return json.loads(b)
    except Exception: return None
def main():
    try:
        games = []; seasonstats = []
        for sn in SEASONS:
            levels = jget(f"{H}/helpers/getlevels?season={sn}")
            if levels is None: log("no levels", sn); continue
            log("season", sn, "levels:", len(levels), [(l["LevelID"], l["LevelName"]) for l in levels if l["LevelID"] in KEEP_IDS or "Naisten" in l["LevelName"] or "Liiga" in l["LevelName"]])
            for lv in levels:
                lid = lv["LevelID"]
                if lid not in KEEP_IDS and "Naisten Liiga" not in lv["LevelName"]: continue
                subs = jget(f"{H}/serie/helpers/getsubseries?season={sn}&levelid={lid}&districtid=0") or []
                for ss in subs:
                    sid = ss["subSerieId"]
                    jget(f"{H}/serie/helpers/getsubserie?season={sn}&subSerieId={sid}&teamid=0")
                    g = jget(f"{H}/helpers/getgames?dwl=0&season={sn}&subSerieId={sid}&teamid=0&districtid=0&gamedays=3&dog=&levelid=-1")
                    n = 0
                    for blk in g or []:
                        for gm in blk.get("Games", []):
                            dd = gm.get("GameDateDB") or ""
                            # the service lists a sub-series under several season numbers: keep the game only under the season its date belongs to (Aug..Jul)
                            if dd and int(dd[:4]) + (1 if int(dd[5:7]) >= 8 else 0) != sn: continue
                            games.append((PRIO.get(lid, 20), sn, lid, sid, gm["GameID"], dd, gm.get("GameStatus")))
                            n += 1
                    seasonstats.append((sn, lid, sid))
                    log("  ", sn, lid, lv["LevelName"], sid, ss["subSerieName"], "games", n)
        games = sorted(set(games))
        with open(os.path.join(ROOT, "data", "leijonat_games_index.jsonl"), "w") as f:
            for p, sn, lid, sid, gid, d, stt in games:
                f.write(json.dumps(dict(season_number=sn, level_id=lid, subserie_id=sid, game_id=gid, date=d, status=stt)) + "\n")
        todo = [g for g in games if g[5] and g[5] <= CUT and g[6] == 2]
        log("games listed", len(games), "finished and dated <= cutoff", len(todo))
        for n, (p, sn, lid, sid, gid, d, stt) in enumerate(todo, 1):
            jget(f"{H}/gamereport/getgamereportdata?gameid={gid}&season={sn}")
            jget(f"{H}/gamerosters/helper/data?game={gid}&season={sn}")
            if n % 100 == 0: log("games", n, "/", len(todo), sn, lid)
        log("season player tables", len(seasonstats))
        for sn, lid, sid in seasonstats:   # last: cheap, two requests per sub-series
            jget(f"{H}/helpers/getplayers?season={sn}&type=0&teamid=0&nop=1000&subSerieId={sid}" + FILT.format(sort="PlayerPoints"))
            jget(f"{H}/helpers/getgoalkeepers?season={sn}&type=0&teamid=0&nop=1000&gamesratio=0&subSerieId={sid}&levelid={lid}" + FILT.format(sort="GoalieSavesPerc"))
    except (gapx.HostStopped, gapx.Refused) as e:
        log("STOP", e); return 3
    log("ALL DONE"); return 0
if __name__ == "__main__":
    sys.exit(main())
