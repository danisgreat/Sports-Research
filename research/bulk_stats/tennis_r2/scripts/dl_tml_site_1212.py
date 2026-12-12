"""stats.tennismylife.org /data/*.csv (TML's own site; robots: Allow /, Disallow /api/ only; audit ALLOWED for /data/*.csv; source_type=original).
ATP tour (2021-2026), Challenger, WTA, ATP qualifying, ongoing-tournament files, ATP_Database (player table). Usage terms printed on
/tennis-match-database: personal, educational, non-commercial research only; raw CSV redistribution not authorized (raw stays uncommitted)."""
import sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "tml_site_1212", delay=2.2, source_type="original")
H = "https://stats.tennismylife.org/data/"
files = []
for y in range(2026, 2020, -1):
    files += [f"{y}.csv", f"{y}_challenger.csv", f"{y}_wta.csv", f"atp_quali/{y}_atp_quali.csv"]
files += ["ongoing_tourneys.csv", "challenger_ongoing_tourneys.csv", "wta_ongoing_tourneys.csv", "ATP_Database.csv"]
try:
    for f in files:
        st, b, _ = F.get(H + f)
        print(time.strftime("%H:%M:%S"), f, st, len(b), flush=True)
except (gapx.HostStopped, gapx.Refused) as e:
    print("STOP", repr(e))
print("finished")
