"""For each extra nrl.com competition id (found in filterCompetitions on /draw/data) and each season 2021-2026: fetch the draw (and its rounds) and count fixtures.
Writes raw/nrl_scan_1212 + prints counts; the match-centre JSON download is a separate script (dl_nrl_extra_1212.py)."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("rugby_league", "nrl_scan_1212", delay=2.5)
COMPS = {113: "NSW Cup", 114: "Hostplus Cup", 162: "NSW Women's Premiership", 179: "BMD Premiership", 195: "Pacific Championships", 196: "Pacific Championships Women",
         131: "RL World Cup", 157: "Women's RL World Cup", 133: "Internationals", 135: "Women's Internationals", 119: "Pre-Season Challenge", 134: "World Club Challenge",
         145: "All Stars", 169: "Women's All Stars", 167: "Women's National Championship", 115: "NRL State Championship", 104: "SOO U21", 105: "Women SOO U21", 148: "Australian Schoolboys"}
try:
    for c, name in COMPS.items():
        for s in (2026, 2025, 2024, 2023, 2022, 2021):
            st, b, _ = F.get(f"https://www.nrl.com/draw/data?competition={c}&season={s}")
            if st != 200: print(name, s, st, flush=True); continue
            d = json.loads(b); rounds = [r["value"] for r in d.get("filterRounds", [])]
            n = 0; ft = 0; mc = 0
            for r in sorted(rounds) or [None]:
                if r is not None:
                    st, b, _ = F.get(f"https://www.nrl.com/draw/data?competition={c}&season={s}&round={r}")
                    if st != 200: continue
                    d2 = json.loads(b)
                else: d2 = d
                for fx in d2.get("fixtures", []):
                    if fx.get("type") == "Match":
                        n += 1; ft += fx.get("matchState") == "FullTime"; mc += bool(fx.get("matchCentreUrl"))
            print(name, c, s, "sel", d.get("selectedCompetitionId"), "rounds", len(rounds), "matches", n, "fulltime", ft, "with_matchcentre", mc, flush=True)
except (gapx.HostStopped, gapx.Refused) as e:
    print("STOP", repr(e), flush=True)
print("finished", flush=True)
