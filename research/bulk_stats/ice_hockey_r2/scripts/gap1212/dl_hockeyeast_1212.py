"""12 Dec 2026: Hockey East Association site hockeyeastonline.com (robots.txt 404 = NO_RULES_FILE; no terms of use found on the pages). Box scores (per-player G A Pt +/- Sh PIM FOW-L, goalies SV GA minutes,
scoring and penalty lists, referees) of every game of a Hockey East team (men 11 teams, women 10) incl. non-conference and exhibition opponents, 2020-21..2026-27 (games dated
2021-01-01..2026-12-09). Discovery: the team schedule pages /men|women/<team>/<season>-schedule.php, which link /box/final/<yyyymmdd>/<away>/<home>/<m|w>. 2.4 s delay, resumable from RECEIPTS."""
import sys, os, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
H = "https://hockeyeastonline.com"
F = gapx.Fetcher("ice_hockey_r2", "hockeyeast_1212", delay=2.4)
MEN = ["boston-college", "boston-university", "maine", "massachusetts", "merrimack", "new-hampshire", "northeastern", "providence", "uconn", "umass-lowell", "vermont"]
WOMEN = ["boston-college", "boston-university", "holy-cross", "maine", "merrimack", "new-hampshire", "northeastern", "providence", "uconn", "vermont"]
SEASONS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
def log(*a): print(*a, flush=True)
def main():
    boxes = {}
    try:
        for sex, teams in (("men", MEN), ("women", WOMEN)):
            for s in SEASONS:
                for t in teams:
                    url = f"{H}/{sex}/{t}/{s}-schedule.php"
                    fresh = s == "2026-27"
                    if fresh and url in F.done: F.done.pop(url)    # current season: re-read every run
                    st, b, _ = F.get_one(url)
                    if st != 200: log("no schedule", url, st); continue
                    for m in re.findall(r'href="(/box/final/(\d{8})/[^"]+)"', b.decode("utf8", "replace")):
                        if "20210101" <= m[1] <= "20261209": boxes[m[0]] = m[1]
            log(sex, "box links so far", len(boxes))
        log("unique box pages", len(boxes))
        for n, u in enumerate(sorted(boxes, key=lambda x: boxes[x]), 1):
            F.get_one(H + u)
            if n % 100 == 0: log("boxes", n, "/", len(boxes))
    except (gapx.HostStopped, gapx.Refused) as e:
        log("STOP", e); return 3
    log("ALL DONE"); return 0
if __name__ == "__main__":
    sys.exit(main())
