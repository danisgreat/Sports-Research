import csv, random, re, unicodedata, datetime as dt, os, collections
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = list(csv.DictReader(open(os.path.join(R,'data','_links_with_sampleno.csv'))))
random.seed(11)
bysport = collections.defaultdict(list)
for r in rows: bysport[r['sport']].append(r)
quota = {'american football':4,'basketball':3,'ice hockey':5,'soccer':9,'rugby union':4,'cricket':3,'tennis':2}
pick=[]
for sp,q in quota.items():
    pool = bysport[sp][:]; random.shuffle(pool)
    seen=set()
    for r in pool:
        if r['game_id'] in seen: continue
        seen.add(r['game_id']); pick.append(r)
        if len(seen)==q: break
def norm(s): return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
STOP={'fc','afc','cf','the','de','club','united','city','real','sc','ac','as','vfb','fsv','sv','1.','st','of','and','ud','rc','team'}
def keys(name):
    toks=[t for t in re.split(r'[^a-z0-9]+',norm(name)) if t and t not in STOP]
    return toks
ALIAS={'manchester city':['man city','city'],'manchester united':['man utd','man united'],'tottenham':['spurs'],'internazionale':['inter'],'inter milan':['inter'],'brighton':['brighton'],'new york':['ny'],'bayern':['bayern'],'atletico':['atletico'],'sporting':['sporting']}
def names(team, text):
    t=norm(team); x=norm(text)
    if any(k in x for k in keys(team)): return True
    for a,al in ALIAS.items():
        if a in t and any(b in x for b in al): return True
    return False
def date_evidence(r):
    gd=dt.date.fromisoformat(r['game_date'])
    pub=r['published_date'][:10]
    try:
        if pub:
            d=dt.date.fromisoformat(pub)
            return ('ok: published %s'%pub) if d>=gd-dt.timedelta(days=1) else 'FAIL: published %s before game'%pub, d>=gd-dt.timedelta(days=1)
    except ValueError: pass
    m=re.search(r'(20\d\d)[/-]?(\d\d|[a-z]+)[/-](\d\d)',r['url'].lower())
    mm=re.search(r'\((\w{3}) (\d{1,2}), (20\d\d)\)',r['headline'])
    if mm:
        try:
            d=dt.datetime.strptime(' '.join(mm.groups()),'%b %d %Y').date()
            return 'ok: headline date %s'%d, abs((d-gd).days)<=1
        except ValueError: pass
    if m:
        y,mo,dd=m.groups()
        try:
            mo_i=int(mo) if mo.isdigit() else dt.datetime.strptime(mo[:3],'%b').month
            d=dt.date(int(y),mo_i,int(dd)); return 'ok: url date %s'%d, d>=gd-dt.timedelta(days=1)
        except ValueError: pass
    m2=re.search(r'(?:recap|report)-?(?:[a-z-]*?)(november|december)-(\d{1,2})-2026',r['url'])
    return 'no date in result (headline carries final score/teams only)', None
out=[]
for r in pick:
    both = names(r['home'],r['headline']+' '+r['url']) and names(r['away'],r['headline']+' '+r['url'])
    note,dok=date_evidence(r)
    if both and dok: res='PASS'
    elif both and dok is None: res='PARTIAL (teams named, date not shown)'
    elif both: res='FAIL date'
    elif dok: res='PARTIAL (date ok, only one team/score in headline)'
    else: res='FAIL'
    out.append(dict(game_id=r['game_id'],sport=r['sport'],competition=r['competition'],game_date=r['game_date'],home=r['home'],away=r['away'],outlet=r['outlet'],headline=r['headline'],url=r['url'],teams_named=both,date_check=note,result=res))
with open(os.path.join(R,'data','verification_30.csv'),'w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for o in out: print(o['result'][:8],'|',o['home'],'v',o['away'],'|',o['outlet'],'|',o['headline'][:70],'|',o['date_check'])
print(collections.Counter(o['result'] for o in out))
