import sys,csv,collections,json,os
S=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,S); from soccer_build import games, COMP
G=[g for g in games() if g['chip']=='final' and g['status']=='FINAL']
M=[r for r in csv.DictReader(open('/home/user/Sports-Research/research/bulk_history/soccer/MATCHES.csv')) if r['season']=='2026-27']
maps={}; report={}
for lg,comp in COMP.items():
    mm=[r for r in M if r['competition']==comp]; fg=[g for g in G if g['league']==lg]
    if not mm or not fg: continue
    last=max(r['date'] for r in mm); ov=[g for g in fg if g['date']<=last]
    mp={}
    for _ in range(6):
        for g in ov:
            (a,_,aa,asc),(b,_,bb,bsc)=g['rows']
            hits=[r for r in mm if r['date']==g['date'] and (r['ft_home'],r['ft_away'])==(asc,bsc)
                  and (aa not in mp or mp[aa]==r['home']) and (bb not in mp or mp[bb]==r['away'])
                  and r['home'] not in [v for k,v in mp.items() if k!=aa] and r['away'] not in [v for k,v in mp.items() if k!=bb]]
            if len(hits)==1: mp[aa]=hits[0]['home']; mp[bb]=hits[0]['away']
    # verify
    keys={(r['date'],r['home'],r['away'],r['ft_home'],r['ft_away']) for r in mm}
    ok=sum((g['date'],mp.get(g['rows'][0][2]),mp.get(g['rows'][1][2]),g['rows'][0][3],g['rows'][1][3]) in keys for g in ov)
    teams={g['rows'][i][2] for g in fg for i in (0,1)}
    report[lg]=dict(last=last,overlap=len(ov),matches=len(mm),exact=ok,teams=len(teams),mapped=len(mp),unmapped=sorted(teams-set(mp)))
    maps[lg]=mp
json.dump(maps,open(S+'/soccer_name_map.json','w'),indent=1,ensure_ascii=False)
for k,v in report.items(): print(k,v)
