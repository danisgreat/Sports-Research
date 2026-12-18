import sys,re,json; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
for u in ['https://aflapi.afl.com.au/afl/v2/competitions','https://aflapi.afl.com.au/afl/v2/competitions/3/compseasons']:
    st,b=g.get(u); print(u,st,len(b),b[:1500])
