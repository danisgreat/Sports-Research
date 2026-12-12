"""J. League Data Site (data.j-league.or.jp, official; robots.txt 404 -> NO_RULES_FILE; audited per request by gapx).
Season lists  /SFMS01/search?competition_years=<Y>&competition_frame_ids=<F>  -> match_card_id links of PLAYED matches (score is a link),
then /SFMS02/?match_card_id=<id> (line-ups, subs with minute, cards, goals, shots, corners, referees, coaches, attendance, weather).
Seasons: 2021..2025, 2026 (= 2026/27 label), 20261 (2026 special). Kick-off date <= 2026-12-09 only. Resumable via raw/jleague_1212/RECEIPTS.csv.
source_type=original (official league data site). No odds/prices/fantasy content exists in these pages."""
import sys, re, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("soccer_r2", "jleague_1212", delay=2.5)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
YEARS = ["2026", "20261", "2025", "2024", "2023", "2022", "2021"]
FRAMES = [1, 2, 3, 11, 35, 36, 12, 30, 13, 28, 26, 33, 29]   # J1, J2, J3, Levain Cup, 100-year-vision leagues, play-offs
ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
try:
    for fr in FRAMES:
        for y in YEARS:
            u = f"https://data.j-league.or.jp/SFMS01/search?competition_years={y}&competition_frame_ids={fr}&tv_relay_station_name="
            st, body, _ = F.get(u)
            if st != 200: log("list", y, fr, st); continue
            t = body.decode("utf-8", "replace")
            ids = []
            for row in ROW.findall(t):
                m = re.search(r"/SFMS02/\?match_card_id=(\d+)", row)
                d = re.search(r">\s*(\d\d)/(\d\d)/(\d\d)\(", row)
                if not m: continue
                if d and f"20{d.group(1)}-{d.group(2)}-{d.group(3)}" > "2026-12-09": continue
                ids.append(m.group(1))
            log("list", y, fr, "played<=cutoff", len(ids))
            for i, mid in enumerate(ids):
                F.get(f"https://data.j-league.or.jp/SFMS02/?match_card_id={mid}")
                if (i + 1) % 100 == 0: log("progress", y, fr, i + 1, "/", len(ids))
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
