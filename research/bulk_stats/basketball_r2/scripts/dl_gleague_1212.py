"""NBA G League from the league's own stats host stats.gleague.nba.com (robots ALLOWED, full URL audited per request by gaplib).
Phase 1: leaguegamelog (team + player lines per game) for each season/season type. Phase 2: boxscoretraditionalv2 and
boxscoresummaryv2 per game, newest season first. Resumable (RECEIPTS cache). Stops host for good on 403/429/challenge."""
import sys, json, gzip, os, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gaplib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = gaplib.Fetcher(ROOT, delay=2.2, tag="basketball_r2")
H = "https://stats.gleague.nba.com/stats/"
SEASONS = ["2020-21"]
TYPES = ["Regular Season", "Playoffs", "Showcase", "PlayIn"]
def log(*a): print(*a, flush=True)
games = {}  # season -> {gid: date}
try:
    for s in SEASONS:
        for t in TYPES:
            for pt in ("T", "P"):
                q = urllib.parse.urlencode(dict(Counter=0, DateFrom="", DateTo="", Direction="DESC", LeagueID=20, PlayerOrTeam=pt, Season=s, SeasonType=t, Sorter="DATE"))
                st, body, _ = F.get(H + "leaguegamelog?" + q)
                n = 0
                if st == 200:
                    try:
                        rs = json.loads(body)["resultSets"][0]
                        n = len(rs["rowSet"])
                        if pt == "T":
                            i, d = rs["headers"].index("GAME_ID"), rs["headers"].index("GAME_DATE")
                            for r in rs["rowSet"]:
                                games.setdefault(s, {})[r[i]] = r[d]
                    except Exception as e:
                        log("parse", s, t, pt, e)
                log("log", s, t, pt, st, n)
    for s in SEASONS:
        ids = sorted(games.get(s, {}), key=lambda g: games[s][g], reverse=True)
        log("season", s, "games", len(ids))
        for gid in ids:
            F.get(H + f"boxscoretraditionalv2?GameID={gid}&StartPeriod=0&EndPeriod=0&StartRange=0&EndRange=0&RangeType=0")
            F.get(H + f"boxscoresummaryv2?GameID={gid}")
        log("season done", s)
except gaplib.HostStopped as e:
    log("HOST STOPPED", e)
except gaplib.Refused as e:
    log("REFUSED", e)
try:
    for gid in ("2052600175", "2052600176"):
        F.get(H + f"boxscoretraditionalv2?GameID={gid}&StartPeriod=1&EndPeriod=14&StartRange=0&EndRange=0&RangeType=0")
        log("recheck", gid)
except Exception as e:
    log("recheck failed", e)
log("finished")
