import sys, re, gzip
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "af_hosts_probe_1212", delay=2.2)
for u in ["https://www.gfl.info/", "https://www.3downnation.com/stats/", "https://www.pro-football-history.com/", "https://www.lfa.mx/", "https://xleague.jp/",
          "https://www.usfl.com/", "https://www.afvd.de/", "https://www.arenafootballleague.com/"]:
    try:
        st, b, fin = F.get(u)
    except Exception as e:
        print(u, "ERR", repr(e)[:100]); continue
    t = b.decode("utf-8", "replace") if st == 200 else ""
    links = sorted(set(re.findall(r'href="([^"#]*(?:stat|game|spiel|boxscore|player|result|schedule|score)[^"]*)"', t, re.I)))[:12]
    print(u, st, len(b), fin, "\n   ", links)
