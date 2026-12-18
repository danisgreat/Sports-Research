"""Tokyo Big6 University Baseball League (東京六大学野球連盟), www.big6.gr.jp (robots ALLOWED, audited per request by gapx): league-season schedule pages
/game/league/YYYY{s,a}/YYYY{s,a}_schedule.html -> per-game pages /system/prog/game.php?... (box score: line score, batter AB/H/RBI/SO/BB, pitchers).
2021 spring to 2026 autumn. Gap fill 12 Dec 2026 (Japanese university leagues)."""
import sys, os, re, time, urllib.parse
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BR = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
def log(m):
    with open(os.path.join(BR, "big6_dl_1212.log"), "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
def main():
    f = gapx.Fetcher("baseball_r2", "big6_1212", delay=2.2)
    try:
        for y in range(2026, 2020, -1):
            for s in ("a", "s"):
                u = f"https://www.big6.gr.jp/game/league/{y}{s}/{y}{s}_schedule.html"
                st, b, _ = f.get(u)
                if st != 200: log(f"schedule {y}{s} status {st}"); continue
                links = list(dict.fromkeys(re.findall(r'href="([^"]*game\.php\?[^"]*)"', b.decode("utf8", "replace"))))
                log(f"{y}{s}: {len(links)} game links")
                for l in links:
                    gu = urllib.parse.urljoin(u, l.replace("&amp;", "&"))
                    gd = re.search(r"gd=(\d{4}-\d{2}-\d{2})", gu)
                    if gd and gd.group(1) > "2026-12-09": continue
                    st, b2, _ = f.get(gu)
                    if st != 200: log(f"game {gu} status {st}")
    except (gapx.HostStopped, gapx.Refused) as e:
        log(f"STOP {e}"); return 2
    log("finished"); return 0
if __name__ == "__main__": sys.exit(main())
