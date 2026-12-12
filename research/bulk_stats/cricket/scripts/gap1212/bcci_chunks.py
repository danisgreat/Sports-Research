import sys,re,gzip
sys.path.insert(0,"/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f=gapx.Fetcher("cricket","gap_1212",delay=2.2)
t=gzip.open('raw/gap_1212/www.bcci.tv_matches_class_domestic.gz').read().decode()
chunks=sorted(set(re.findall(r'"(/_next/static/[^"]+\.js)"',t)))
print(len(chunks))
hits={}
for c in chunks:
    st,b,_=f.get("https://www.bcci.tv"+c)
    s=b.decode('utf8','replace')
    for m in re.findall(r'https?://[A-Za-z0-9.\-]+(?:/[A-Za-z0-9._/\-?=&%{}$]*)?',s):
        if not any(x in m for x in ['w3.org','reactjs','nextjs','github.com','schema.org','facebook','twitter','youtube','instagram','google','mozilla','apache']):
            hits.setdefault(m,set()).add(c)
for k in sorted(hits): print(k)
