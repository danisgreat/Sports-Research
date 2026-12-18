"""NPB farm league (ファーム) box scores and NPB season player-stat pages (first team + farm), 2021-2026, from npb.jp
(robots NO_RULES_FILE, audited per request by gapx). Gap fill 12 Dec 2026. Resumable (raw/npb_farm_1212/RECEIPTS.csv).
Pages: /farm/YYYY/schedule_MM_detail.html -> /scores_farm/YYYY/MMDD/<id>/box.html ; /bis/YYYY/stats/{idb,idp,idf}{1,2}_<team>.html.
Stops on 403/429 (host stopped for good). >= 2.2 s between requests."""
import sys, os, re, time, shutil
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BR = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
LOG = os.path.join(BR, "npb_farm_dl_1212.log")
def log(m):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
def main():
    f = gapx.Fetcher("baseball_r2", "npb_farm_1212", delay=2.2)
    try:
        # stage 1: season stats pages (small)
        for y in (2026, 2025, 2024, 2023, 2022, 2021):
            pages = set()
            for idx in (f"https://npb.jp/bis/{y}/stats/", f"https://npb.jp/bis/{y}/stats/index_farm.html", f"https://npb.jp/farm/{y}/"):
                st, b, _ = f.get(idx)
                if st == 200:
                    for p in re.findall(r'href="(/bis/%d/stats/(?:id[bpf][12]|std|tm[bfp]|leaders)[^"#]*\.html)"' % y, b.decode("utf8", "replace")):
                        pages.add(p)
                    for p in re.findall(r'href="((?:id[bpf][12]|std|tm[bfp]|leaders)[^"#/]*\.html)"', b.decode("utf8", "replace")):  # 2021-24 index pages use relative links
                        pages.add(f"/bis/{y}/stats/{p}")
            for p in sorted(pages):
                st, b, _ = f.get("https://npb.jp" + p)
                if st != 200: log(f"stats page {p} status {st}")
            log(f"stats pages {y}: {len(pages)}")
        # stage 2: farm schedule + box pages, newest first
        for y in (2026, 2025, 2024, 2023, 2022, 2021):
            links = []
            for m in range(2, 12):
                st, b, _ = f.get(f"https://npb.jp/farm/{y}/schedule_{m:02d}_detail.html")
                if st == 200:
                    links += list(dict.fromkeys(re.findall(r'href="(/scores_farm/\d{4}/\d{4}/[^"/]+/)"', b.decode("utf8", "replace"))))
            links = list(dict.fromkeys(links))
            log(f"farm {y}: {len(links)} game links")
            n = 0
            for l in links:
                if shutil.disk_usage("/tmp").free < 3.5 * 1024 ** 3: log("STOP low disk"); return 2
                st, b, _ = f.get("https://npb.jp" + l + "box.html")
                if st != 200: log(f"box {l} status {st}")
                n += 1
            log(f"farm {y} box pages done {n}")
    except (gapx.HostStopped, gapx.Refused) as e:
        log(f"STOP {e}"); return 2
    log("finished"); return 0
if __name__ == "__main__": sys.exit(main())
