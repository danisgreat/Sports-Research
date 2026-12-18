import pandas as pd,re
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
L=pd.read_csv(R+'data/links_hockey.csv',dtype=str).fillna('')
L=L[L.competition=='Liiga']
S=L.groupby('game_id').sample(1,random_state=11).sample(20,random_state=11)
alias={'K-Espoo':['espoo','k-espoo'],'Kärpät':['kärpät','karpat','kärppä','kärpi'],'Ässät':['ässä','assat','ässi','assa'],'Pelicans':['pelicans','pelikaani'],'KooKoo':['kookoo'],'Sport':['sport'],'Jokerit':['jokere','jokerit'],'Jukurit':['jukure','jukurit'],'HIFK':['hifk'],'HPK':['hpk'],'Ilves':['ilves','ilvek'],'JYP':['jyp'],'KalPa':['kalpa'],'Lukko':['lukko','lukon','lukolle'],'SaiPa':['saipa'],'Tappara':['tappara','tapparan','tapparalle'],'TPS':['tps']}
out=[]
for r in S.itertuples():
    txt=(r.headline+' '+r.url+' '+r.outlet).lower()
    hn=any(a in txt for a in alias.get(r.home,[r.home.lower()]))
    an=any(a in txt for a in alias.get(r.away,[r.away.lower()]))
    teams='both' if hn and an else ('one' if hn or an else 'none')
    m=re.search(r'/(2026)/(\d\d)/',r.url)
    dd=m.group(1)+'-'+m.group(2) if m else ''
    club='club site' in r.outlet.lower()
    # club official sites cover their own games; the other team's name need not appear
    ok_teams = teams=='both' or (club and teams=='one')
    res='PASS' if ok_teams and dd else ('PARTIAL' if teams!='none' else 'FAIL')
    out.append(dict(game_id=r.game_id,game_date=r.game_date,home=r.home,away=r.away,outlet=r.outlet,headline=r.headline,url=r.url,teams_named=teams,date_evidence=dd or 'none',result=res))
V=pd.DataFrame(out)
V0=pd.read_csv(R+'data/verification_hockey.csv',dtype=str)
V0=V0[V0.game_id.isin(L.game_id)==False]
pd.concat([V0,V]).to_csv(R+'data/verification_hockey.csv',index=False)
print(V.result.value_counts()); print(V[['game_id','outlet','teams_named','date_evidence','result']].to_string())
