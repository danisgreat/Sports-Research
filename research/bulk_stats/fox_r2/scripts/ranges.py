import json,re,datetime,sys,glob,os
M={m:i+1 for i,m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
def dt(s):
    m=re.search(r'([a-z]{3})-(\d{2})-(\d{4})$',s); return datetime.date(int(m.group(3)),M[m.group(1)],int(m.group(2))) if m else None
sport,player=sys.argv[1],sys.argv[2]; y0=int(sys.argv[3]) if len(sys.argv)>3 else 9  # season start month
for f in sorted(glob.glob(os.path.dirname(os.path.abspath(__file__))+f'/../state/gl_{sport}_{player}_*.json')):
    s=int(f.split('_')[-1].split('.')[0]); g=json.load(open(f))
    lo=datetime.date(s,y0,1) if y0>1 else datetime.date(s,1,1); hi=datetime.date(s+1,y0,1) if y0>1 else datetime.date(s+1,1,1)
    g=sorted((i,sl,dt(sl)) for i,sl in g if dt(sl) and lo<=dt(sl)<hi)
    if not g: print(s,'none'); continue
    print(s,len(g),'ids',g[0][0],g[-1][0],'dates',min(x[2] for x in g),max(x[2] for x in g))
    for a,b in zip(g,g[1:]):
        if b[0]-a[0]>80: print('   jump',a[0],a[2],a[1][:50],'->',b[0],b[2],b[1][:50])
    print('   first',g[:2]); print('   last',g[-3:])
