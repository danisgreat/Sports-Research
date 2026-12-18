"""Baseball Savant statcast_search CSV, pitch level, game types NOT yet held: Spring Training (hfGT=S) and All-Star (hfGT=A), 2021-2026. One request per day.
Model win-probability columns are dropped BY NAME before saving (home_win_exp, bat_win_exp, delta_home_win_exp).  Resumable."""
import csv, io, sys, os, time, datetime as dt
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
LOG = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2/savant_extra_dl_1212.log"
def log(m):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
DROP = {"home_win_exp", "bat_win_exp", "delta_home_win_exp"}
def scrub(body):
    t = body.decode("utf-8-sig")
    if not t.strip(): return body
    r = list(csv.reader(io.StringIO(t)))
    keep = [i for i, h in enumerate(r[0]) if h not in DROP]
    o = io.StringIO(); w = csv.writer(o)
    for row in r: w.writerow([row[i] for i in keep if i < len(row)])
    return o.getvalue().encode("utf-8")
def url(gt, d):
    return (f"https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfGT={gt}%7C&hfSea={d.year}%7C&player_type=pitcher&game_date_gt={d}&game_date_lt={d}"
            "&min_pitches=0&min_results=0&group_by=name&sort_col=pitches&sort_order=desc&type=details")
def free():
    s = os.statvfs("/tmp"); return s.f_bavail * s.f_frsize / 1e9
def main():
    f = gapx.Fetcher("baseball_r2", "savant_extra_1212", delay=2.2, transform=scrub)
    try:
        for y in (2026, 2025, 2024, 2023, 2022, 2021):
            for gt, a, b in (("S", dt.date(y, 2, 10), dt.date(y, 3, 31)), ("A", dt.date(y, 7, 5), dt.date(y, 7, 20))):
                d = a
                while d <= b:
                    if free() < 3.5: log("disk low"); return 2
                    st, body, _ = f.get(url(gt, d))
                    if st != 200: log(f"{gt} {d} status {st}")
                    d += dt.timedelta(days=1)
            log(f"year {y} done")
    except (gapx.HostStopped, gapx.Refused) as e:
        log(f"STOP {e}"); return 2
    log("finished"); return 0
if __name__ == "__main__": sys.exit(main())
