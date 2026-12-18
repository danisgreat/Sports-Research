"""Premier League official match centre data (public JSON the premierleague.com match pages call; no key, audit NO_RULES_FILE for the sdp host).
Order: season ids 2026 (2026-27 to date), 2025 (2025-26), then 2024..2021. Per season: matchweek lists, then per FullTime match: stats, lineups, events.
Resumable (RECEIPTS cache). Stops on 403/429/challenge."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from off_lib import *
S = "https://sdp-prem-prod.premier-league-prod.pulselive.com/api"
seasons = [int(x) for x in (sys.argv[1:] or ["2026", "2025", "2024", "2023", "2022", "2021"])]
def have(name):
    return os.path.exists(os.path.join(ROOT, "raw", name + ".gz"))
def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    for sea in seasons:
        matches = []
        for mw in range(1, 39):
            u = f"{S}/v1/competitions/8/seasons/{sea}/matchweeks/{mw}/matches"
            name = f"official/premierleague/sdp/{sea}/mw{mw:02d}.json"
            # refetch when the canonical file is missing (URL cached under a probe name, 10 Dec fix)
            st, b = get(u, name, refetch=not have(name))
            if st != 200 or not b:
                log("matchweek", sea, mw, "HTTP", st); continue
            d = json.loads(b)
            matches += d.get("data", [])
            page = 2
            while (d.get("pagination") or {}).get("_next"):  # lists come in pages of 10: follow the cursor (10 Dec fix)
                nu = f"{u}?_next={d['pagination']['_next']}"
                pname = f"official/premierleague/sdp/{sea}/next_pages/mw{mw:02d}_p{page}.json"  # subfolder: the extractor globs <season>/*_*.json.gz as match files
                st, b = get(nu, pname, refetch=not have(pname))
                if st != 200 or not b:
                    log("matchweek page", sea, mw, page, "HTTP", st); break
                d = json.loads(b)
                matches += d.get("data", [])
                page += 1
        done = [m for m in matches if m.get("period") == "FullTime"]
        log("season", sea, "listed", len(matches), "fulltime", len(done))
        for m in sorted(done, key=lambda m: m["kickoff"], reverse=True):
            mid = m["matchId"]
            for kind, ver in (("stats", "v3"), ("lineups", "v1"), ("events", "v1")):
                u = f"{S}/{ver}/matches/{mid}/{kind}"
                name = f"official/premierleague/sdp/{sea}/{mid}_{kind}.json"
                st, b = get(u, name, refetch=not have(name))
                if st != 200:
                    log("match", mid, kind, "HTTP", st)
        log("season done", sea)
except HostStopped as e:
    log("HOST STOPPED", e); sys.exit(3)
log("all done")
