import sys, re, gzip, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "gap1212", delay=2.2)
for i in sys.argv[1:]:
    st, body, cur = F.get(f"https://www.legabasket.it/game/{i}/x")
    t = body.decode("utf8", "replace") if body else ""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
    info = ""
    if m:
        try:
            mm = json.loads(m.group(1))["props"]["pageProps"]["game"]["match"]
            info = (mm["match_datetime"][:10], mm["competition_name"], mm["day_name"], mm["home_final_score"], mm["visitor_final_score"], mm["game_status"])
        except Exception as e: info = ("parse", str(e)[:40])
    print(i, st, info, flush=True)
