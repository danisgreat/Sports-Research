import sys, csv, gzip, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("afl_r2", "gap_probe_1212", delay=2.5)
rows = list(csv.DictReader(gzip.open("data/aflapi_matches.csv.gz", "rt")))
def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
w = [r for r in rows if r["competition_name"] == "WAFL Premiership" and r["comp_season_name"].startswith("2025")]
w.sort(key=lambda r: r["utc_start_time"]); r = w[0]
print(r["round_name"], r["home_team_name"], r["away_team_name"], r["match_id"], r["provider_id"])
urls = [f"https://www.wafl.com.au/match/league-{slug(r['home_team_name'])}-v-{slug(r['away_team_name'])}-{slug(r['round_name'])}-2025",
        f"https://aflapi.afl.com.au/afl/v2/matches/{r['match_id']}",
        f"https://aflapi.afl.com.au/afl/v2/matches/{r['provider_id']}",
        f"https://aflapi.afl.com.au/afl/v2/matches/{r['match_id']}/statistics",
        f"https://aflapi.afl.com.au/afl/v2/matches/{r['match_id']}/playerStats"]
a = [x for x in rows if x["competition_name"] == "NAB AFLW"][-1]
urls += [f"https://aflapi.afl.com.au/afl/v2/matches/{a['match_id']}", f"https://www.afl.com.au/aflw/match-centre/{a['provider_id']}", f"https://www.afl.com.au/afl/matches/{a['match_id']}"]
for u in urls:
    try:
        st, b, cur = F.get(u); print(st, len(b), u, b[:300].decode("utf8", "ignore").replace("\n", " ")[:300])
    except Exception as e: print("ERR", repr(e), u)
