"""Scan nrl.com /draw/data?competition=<id>&season=2026 for ids 100..175 to find other competitions (Pacific Championships, RL World Cup, NSW/QLD Cup, etc.).
Polite (2.5 s), audited, resumable. Prints competition name from the page JSON if any fixtures."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("rugby_league", "nrl_scan_1212", delay=2.5)
try:
    for c in range(100, 176):
        st, b, _ = F.get(f"https://www.nrl.com/draw/data?competition={c}&season=2026")
        info = ""
        if st == 200:
            try:
                d = json.loads(b); fx = d.get("fixtures", [])
                info = f"fixtures={len(fx)} rounds={len(d.get('filterRounds', []))} comp={d.get('selectedCompetitionId')} " + (str(fx[0].get('roundTitle')) + " " + str(fx[0].get('homeTeam', {}).get('nickName')) + " v " + str(fx[0].get('awayTeam', {}).get('nickName')) if fx else "")
            except Exception as e: info = "nonjson"
        print(c, st, len(b), info, flush=True)
except (gapx.HostStopped, gapx.Refused) as e:
    print("STOP", repr(e))
