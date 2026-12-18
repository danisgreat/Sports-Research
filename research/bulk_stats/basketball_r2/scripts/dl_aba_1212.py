"""ABA League (www.aba-liga.com, robots ALLOWED): calendar pages list every match; the match Overview page of a finished game
carries the full boxscore tables (player minutes, points, shooting, rebounds, assists, ... +/-), quarter scores, referees, commissioner.
Resumable via RECEIPTS. 2.2 s between requests."""
import sys, os, re, gzip
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "aba_1212", delay=2.2)
def log(*a): print(*a, flush=True)
matches = {}
try:
    for s in (26, 25, 24, 23, 22, 21):
        for path in (f"calendar/{s}/1/", f"calendar-supercup/{s}/3/", f"calendar-qualifiers/{s}/8/", f"calendar/{s}/2/"):
            st, body, _ = F.get("https://www.aba-liga.com/" + path)
            n = 0
            if st == 200:
                t = body.decode("utf-8", "replace")
                for row in t.split("<tr")[1:]:
                    m = re.search(r"/match/(\d+)/(\d+)/(\d+)/Overview", row)
                    if not m: continue
                    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", row))
                    d = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", txt)
                    if not d: continue
                    if ((d.group(3) + "-" + d.group(2) + "-" + d.group(1)) > "2026-12-09"): continue
                    key = m.groups()
                    if key not in matches: matches[key] = path; n += 1
            log("cal", path, st, n)
    log("finished matches listed", len(matches))
    k = 0
    for (mid, ss, cc) in sorted(matches, key=lambda x: (-int(x[1]), int(x[2]), -int(x[0]))):
        st, body, _ = F.get(f"https://www.aba-liga.com/match/{mid}/{ss}/{cc}/Overview"); k += 1
        if k % 100 == 0: log("done", k)
except gapx.HostStopped as e:
    log("HOST STOPPED", e)
except gapx.Refused as e:
    log("REFUSED", e)
log("finished")
