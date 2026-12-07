import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=2.0)
for url, name in zip(sys.argv[1::2], sys.argv[2::2]):
    try:
        st, body = F.get(url, "probe/" + name)
        print(st, len(body or b""), url)
    except Exception as e:
        print("ERR", type(e).__name__, e, url)
