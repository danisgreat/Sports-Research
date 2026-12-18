import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("afl_r2", "gap_probe_1212", delay=2.2)
for u in ["https://sanfl.com.au/league/matches/", "https://sanfl.com.au/league/player-stats/"]:
    try: st, b, fin = F.get(u)
    except Exception as e: print(u, "ERR", repr(e)[:150]); continue
    t = b.decode("utf-8", "replace")
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S); txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt))
    print(u, st, len(b)); print(txt[300:1100])
    print(sorted(set(re.findall(r'(?:href)="([^"#]*(?:/match|/game|centre|stats)[^"]*)"', t, re.I)))[:20])
    for m in re.findall(r"""['"`](https?://[^'"`\s]*(?:api|json|stats|champion|sportix|data)[^'"`\s]*)['"`]""", t)[:12]: print("  js:", m)
