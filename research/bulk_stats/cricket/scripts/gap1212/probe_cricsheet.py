import sys
sys.path.insert(0,"/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("cricket","gap_1212",delay=2.2)
for u in sys.argv[1:]:
    try:
        st,body,cur = f.get(u)
        print(st,len(body),cur)
    except Exception as e:
        print("ERR",u,repr(e))
