"""NCAA baseball daily scoreboards from data.ncaa.com (original NCAA static JSON; robots NO_RULES_FILE, audited per request by gapx):
/casablanca/scoreboard/baseball/{d1,d2,d3}/YYYY/MM/DD/scoreboard.json, 2021-2025 (2026 files do not exist on this host: NoSuchKey, checked 12 Dec; ncaa.com itself
is BLOCKED for AI agents so no mirror is used). Box scores are not published on this host (404). Resumable; 404 days are remembered.
Season window 20 Jan - 10 Jul each year. Gap fill 12 Dec 2026."""
import sys, os, csv, time, datetime as dt
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BR = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
LOG = os.path.join(BR, "ncaa_dl_1212.log")
def log(m):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
def main():
    f = gapx.Fetcher("baseball_r2", "ncaa_1212", delay=2.2)
    nf = {r["url"] for r in csv.DictReader(open(f.receipts, newline="")) if r["http_status"] == "404"}
    try:
        for div in ("d1", "d2", "d3"):
            for y in (2025, 2024, 2023, 2022, 2021):
                d = dt.date(y, 1, 20); n = ok = 0
                while d <= dt.date(y, 7, 10):
                    u = f"https://data.ncaa.com/casablanca/scoreboard/baseball/{div}/{d:%Y/%m/%d}/scoreboard.json"
                    d += dt.timedelta(days=1)
                    if u in f.done or u in nf: continue
                    st, b, _ = f.get(u); n += 1; ok += st == 200
                    if st not in (200, 404): log(f"{u} status {st}")
                log(f"{div} {y}: requested {n}, 200s {ok}")
    except (gapx.HostStopped, gapx.Refused) as e:
        log(f"STOP {e}"); return 2
    log("finished"); return 0
if __name__ == "__main__": sys.exit(main())
