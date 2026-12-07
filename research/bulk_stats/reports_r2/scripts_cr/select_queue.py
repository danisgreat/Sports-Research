import pandas as pd, numpy as np, re
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
f=pd.read_csv(R+'data/frame_cricket_rugby.csv',dtype=str)
pil=pd.read_csv(R+'data/match_report_links.csv',dtype=str)
pil_ids=set(pil[pil.sport.isin(['cricket','rugby union','rugby league'])].game_id)
# games handled by free RugbyPass route
free=set('294933 294934 294935 294936 292624 292625 292628 292629 292630 292631'.split())
done=free|pil_ids
f=f[~f.game_id.isin(done)].copy()
def pick(mask,n,tag,prio):
    x=f[mask].sort_values(['game_date','game_id'])
    if len(x)==0: return pd.DataFrame()
    k=min(n,len(x)); idx=np.linspace(0,len(x)-1,k).round().astype(int)
    y=x.iloc[sorted(set(idx))].copy(); y['tier']=tag; y['prio']=prio; return y
c=f.competition
sel=[]
tests=c.str.contains(r'\(Test,')
intl_m=c.str.contains(' tour of |Tri-Series|ODI Tri')&c.str.contains('male\)')&~c.str.contains('Women|female')&~c.str.contains(r'Test,')
big=c.str.contains('England|Australia|India|Pakistan|South Africa|New Zealand|West Indies|Sri Lanka|Bangladesh')
sel+= [pick(tests,30,'cricket_test',1)]
sel+= [pick(intl_m&big,26,'cricket_men_bilateral',2)]
women=c.str.contains('female')&c.str.contains(' tour of ')&c.str.contains('England|Australia|India|Pakistan|South Africa|New Zealand|West Indies|Sri Lanka|Bangladesh|Ireland')
sel+= [pick(women,6,'cricket_women_bilateral',3)]
for nm,n in [('International League T20',8),('Caribbean Premier League',12),("The Hundred Men's",8),("The Hundred Women's",6),("Women's Big Bash",8),('Sheffield Shield',6),('County Championship',8),('One-Day Cup \\(ODM',4),('Lanka Premier',3),('CSA Pro20',3),('Syed Mushtaq',4),('Pakistan ODI Tri',4),('CWC Challenge League',3),('Nepal Premier',3),('Plunket',2),('ECB Women',2),('Major Clubs',2)]:
    sel+=[pick(c.str.contains(nm),n,'cricket_'+nm.split()[0],4)]
sel+= [pick(c.str.contains('Qualifier|Asia Cup|Asian Games|World Cup League|Emerging|Continental'),6,'cricket_assoc',5)]
r=f.competition
for nm,n in [('Nations Championship',14),('World Rugby Nations Cup',6),('Internationals|New Zealand tour|Pacific Nations|Six Nations',14),('United Rugby Championship',10),('Gallagher Premiership',8),('Top 14',8),('Super Rugby Pacific',12),('Champions Cup|^Challenge Cup$',0),('Hilux NPC',5),('Currie Cup',3),('Major League Rugby',4),('Pro D2',5)]:
    m=(f.sport=='rugby union')&r.str.contains(nm)
    sel+=[pick(m,n,'ru_'+nm.split('|')[0],1)]
m=(f.sport=='rugby union')&r.isin(['Challenge Cup','Investec Champions Cup']); sel+=[pick(m,6,'ru_europe',1)]
for nm,n in [('NRL',22),('Super League',14),('NRLW',6),('State of Origin',6),("Men's Internationals",6),('Championship',3),('Challenge Cup',3),('NSW Cup',3),('Queensland Cup',2)]:
    m=(f.sport=='rugby league')&(r==nm if nm not in ('State of Origin',) else r.str.contains('State of Origin'))
    sel+=[pick(m,n,'rl_'+nm.replace(' ','_'),1)]
q=pd.concat([s for s in sel if len(s)]).drop_duplicates(['source_table','game_id'])
def d(s):
    t=pd.Timestamp(s); return f"{t.day} {t.strftime('%B %Y')}"
def query(r):
    comp=re.sub(r' \((Test|ODI|T20|ODM|MDM), (fe)?male\)','',r.competition)
    comp=re.sub(r' tour of .*','',comp) if False else comp
    suf={'cricket':'match report','rugby union':'match report','rugby league':'match report'}[r.sport]
    short={'Gallagher Premiership':'Premiership','United Rugby Championship':'URC','Hilux NPC':'NPC','Super Rugby Pacific':'Super Rugby','Investec Champions Cup':'Champions Cup'}.get(comp,comp)
    if r.sport=='cricket':
        mt=re.search(r'\((\w+), (fe)?male',r.competition).group(1)
        t={'Test':'Test','ODI':'ODI','T20':'T20','ODM':'one-day','MDM':'first-class'}[mt]
        base=re.sub(r' \(.*','',r.competition)
        if ' tour of ' in base or 'Tri-Series' in base: return f"{r.home} v {r.away} {t} {d(r.game_date)} match report"
        return f"{r.home} v {r.away} {base} {d(r.game_date)} match report"
    return f"{r.home} v {r.away} {short} {d(r.game_date)} match report"
q['query']=q.apply(query,axis=1)
q['qid']=range(1,len(q)+1)
q=q.sort_values(['prio','tier','game_date'])
q['qid']=range(1,len(q)+1)
q.to_csv(R+'data/queue_cr.csv',index=False)
print(len(q)); print(q.groupby('tier').size().to_string())
