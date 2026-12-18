import csv, re, hashlib, os, sys, datetime, collections
sys.path.insert(0, os.path.dirname(__file__)); from parse import chips
REPO='/home/user/Sports-Research'; S=os.path.dirname(os.path.abspath(__file__))
OUT=REPO+'/research/verified_history/2026-12-06-fox-2026-27'
COMP={'nba':('Basketball/NBA','FULL_GAME_INCL_OT','2026-10-20'),'nhl':('Ice Hockey/NHL','FULL_GAME_INCL_OT_SO','2026-09-29')}
ev=list(csv.DictReader(open(REPO+'/research/learning_store/EVENTS.csv')))
res={r['event_uid']:r for r in csv.DictReader(open(REPO+'/research/learning_store/RESULTS.csv'))}
fields=open(REPO+'/research/verified_history/2026-12-01-fox-2026-27/nba/EXPORT/GAME_OBSERVATIONS.csv').readline().strip().split(',')
slug=lambda n: re.sub(r'[^a-z0-9]+','-',n.lower()).strip('-')
log=[]
for sp,(comp,endpoint,opening) in COMP.items():
    season_ev=[e for e in ev if e['competition']==comp and e['event_at']>=opening and e['event_uid'] in res and res[e['event_uid']]['status']=='FINAL']
    names=sorted({e['home'] for e in season_ev}|{e['away'] for e in season_ev})
    played=collections.Counter(); 
    for e in season_ev: played[e['home']]+=1; played[e['away']]+=1
    have={e['native_event_id'] for e in ev if e['competition']==comp}
    rows=[]; os.makedirs(f'{OUT}/{sp}/extracts',exist_ok=True); os.makedirs(f'{OUT}/{sp}/EXPORT',exist_ok=True)
    for d in ['2026-11-30','2026-12-01','2026-12-02','2026-12-03','2026-12-04','2026-12-05']:
        raw=open(f'{S}/raw/{sp}_{d}.html','rb').read(); sha=hashlib.sha256(raw).hexdigest()
        ret=datetime.datetime.fromtimestamp(os.path.getmtime(f'{S}/raw/{sp}_{d}.html'),datetime.timezone.utc).isoformat(timespec='seconds')
        url=f'https://www.foxsports.com/{sp}/scores?date={d}'
        ext=[f'# Fox Sports {sp.upper()} scoreboard {d}: score fields only (prices not read). Source {url}',f'# Original page SHA-256 {sha} ({len(raw)} B), retrieved {ret}']
        for c in chips(raw.decode('utf-8')):
            nid=f'FOX:{sp.upper()}:{c["fid"]}'
            if c['chip'].strip()!='final' or not c['status'].startswith('FINAL'): log.append((sp,d,nid,'SKIPPED_NOT_FINAL',c['chip'])); continue
            if len(c['rows'])!=2: log.append((sp,d,nid,'SKIPPED_UNPARSED','')); continue
            m=re.search(r'(?:^|-)((?:[a-z0-9]+-)+?)vs-((?:[a-z0-9]+-)+?)[a-z]{3}-\d{2}-\d{4}$',c['slug'])
            sl=c['slug'].replace('la-clippers','los-angeles-clippers')
            if sp=='nhl':
                away=[c['rows'][0][2]] if len(c['rows'])==2 and c['rows'][0][2] in names else []; home=[c['rows'][1][2]] if len(c['rows'])==2 and c['rows'][1][2] in names else []
            else:
                away=[n for n in names if sl.find(slug(n)+'-vs-')>=0]; home=[n for n in names if sl.find('-vs-'+slug(n)+'-')>=0]
            if len(away)!=1 or len(home)!=1: log.append((sp,d,nid,'SKIPPED_NAME',c['slug'])); continue
            away,home=away[0],home[0]
            (an,arec,aab,asc),(hn,hrec,hab,hsc)=c['rows']
            if not ((sp=='nhl' and away==aab and home==hab) or (sp=='nba' and away.endswith(an) and home.endswith(hn))): log.append((sp,d,nid,'SKIPPED_ORDER',c['slug'])); continue
            ag=sum(map(int,arec.split('-'))); hg=sum(map(int,hrec.split('-')))
            if nid in have: log.append((sp,d,nid,'ALREADY_IN_STORE','')); continue
            if ag!=played[away]+1 or hg!=played[home]+1:
                log.append((sp,d,nid,'SKIPPED_RECORD_CHECK',f'{away} {arec} had {played[away]}; {home} {hrec} had {played[home]}')); continue
            played[away]+=1; played[home]+=1
            st=c['status'].replace(' ',''); dec={'FINAL':'Regulation','FINAL/OT':'Overtime','FINAL/SO':'Shootout'}.get(st, 'Overtime' if 'OT' in st else None)
            if dec is None: log.append((sp,d,nid,'SKIPPED_STATUS',c['status'])); continue
            hs,as_=int(hsc),int(asc); rh,ra=(hs,as_) if dec=='Regulation' else ((min(hs,as_),)*2 if sp=='nhl' else ('',''))
            ext.append(f'{nid}\t{d}\t{away} {as_} @ {home} {hs}\t{c["status"]}\thttps://www.foxsports.com{c["href"]}')
            rows.append(dict(competition=comp,endpoint=endpoint,native_event_id=nid,season=('20262027' if sp=='nhl' else '2026'),event_at=f'{d}T00:00:00+00:00',home=home,away=away,venue='',status='FINAL',hs=hs,as_=as_,reg_hs=rh,reg_as=ra,decision=dec,final_at=ret,source_kind='WEB_RECOVERED',published_at='',retrieved_at=ret,known_at=ret,review_status='RESEARCH_INPUT_REVIEWED',collected_by='FOX_SCOREBOARD_BACKFILL_DATE_ONLY_SCORE_FIELDS',source_url=url,capture_path=f'research/verified_history/2026-12-06-fox-2026-27/{sp}/extracts/fox_{sp}_{d}_scores.txt',capture_sha256=''))
        p=f'{OUT}/{sp}/extracts/fox_{sp}_{d}_scores.txt'; open(p,'w',newline='\n').write('\n'.join(ext)+'\n')
        h=hashlib.sha256(open(p,'rb').read()).hexdigest()
        for r in rows:
            if r['capture_path'].endswith(f'_{d}_scores.txt'): r['capture_sha256']=h
    with open(f'{OUT}/{sp}/EXPORT/GAME_OBSERVATIONS.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    for t in ('AVAILABILITY','TARGET_EVENT','TEAM_GAME_STATS'):
        src=f'{REPO}/research/verified_history/2026-12-01-fox-2026-27/{sp}/EXPORT/{t}.csv'; open(f'{OUT}/{sp}/EXPORT/{t}.csv','w').write(open(src).read())
    print(sp,len(rows),'games')
with open(OUT+'/CHECK_LOG.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['sport','date','native_event_id','outcome','detail']); w.writerows(log)
for l in log: print(l)
