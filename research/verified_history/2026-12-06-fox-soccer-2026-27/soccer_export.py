import sys,csv,json,os,hashlib,collections
S=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,S); from soccer_build import games, COMP
REPO='/home/user/Sports-Research'; OUT=REPO+'/research/verified_history/2026-12-06-fox-soccer-2026-27'
fields=open(REPO+'/research/verified_history/2026-12-01-fox-2026-27/nba/EXPORT/GAME_OBSERVATIONS.csv').readline().strip().split(',')
maps=json.load(open(S+'/soccer_name_map.json'))
rec={r['url']:r for r in csv.DictReader(open(S+'/soccer_RECEIPTS.csv'))}
G=[g for g in games() if g['chip']=='final' and g['status']=='FINAL' and g['league'] in maps and g['date']>'2026-09-20']
os.makedirs(OUT+'/extracts',exist_ok=True); os.makedirs(OUT+'/EXPORT',exist_ok=True)
by=collections.defaultdict(list)
for g in G: by[(g['league'],g['date'])].append(g)
rows=[]
for (lg,d),gs in sorted(by.items()):
    url=f'https://www.foxsports.com/soccer/{lg}/scores?date={d}'; r=rec[url]
    assert r['sha256']==gs[0]['page_sha']
    lines=[f'# Fox Sports {lg} scoreboard {d}: score fields only (prices not read). Source {url}',f"# Original page SHA-256 {r['sha256']} ({r['bytes']} B), retrieved {r['retrieved_at']}",'# Fox top row = home (checked on 205 games shared with openfootball, 2026-27 to 20 Sep). Names mapped to openfootball names.']
    for g in gs:
        (hn,hrec,hab,hs),(an,arec,aab,as_)=g['rows']; home,away=maps[lg][hab],maps[lg][aab]
        nid=f'FOX:SOC:{g["fid"]}'
        lines.append(f'{nid}\t{d}\t{home} ({hab}, {hrec}) {hs} - {as_} {away} ({aab}, {arec})\t{g["status"]}\thttps://www.foxsports.com/soccer/{g["slug"]}-game-boxscore-{g["fid"]}')
        rows.append(dict(competition=COMP[lg],endpoint='REGULATION',native_event_id=nid,season='2026-27',event_at=f'{d}T00:00:00+00:00',home=home,away=away,venue='',status='FINAL',hs=hs,as_=as_,reg_hs=hs,reg_as=as_,decision='Regulation',final_at=r['retrieved_at'],source_kind='WEB_RECOVERED',published_at='',retrieved_at=r['retrieved_at'],known_at=r['retrieved_at'],review_status='RESEARCH_INPUT_REVIEWED',collected_by='FOX_SCOREBOARD_BACKFILL_DATE_ONLY_SCORE_FIELDS',source_url=url,capture_path=f'research/verified_history/2026-12-06-fox-soccer-2026-27/extracts/fox_{lg}_{d}_scores.txt',capture_sha256=''))
    p=f'{OUT}/extracts/fox_{lg}_{d}_scores.txt'; open(p,'w',newline='\n').write('\n'.join(lines)+'\n'); h=hashlib.sha256(open(p,'rb').read()).hexdigest()
    for x in rows:
        if x['capture_path'].endswith(f'fox_{lg}_{d}_scores.txt'): x['capture_sha256']=h
with open(OUT+'/EXPORT/GAME_OBSERVATIONS.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
for t in ('AVAILABILITY','TARGET_EVENT','TEAM_GAME_STATS'):
    open(f'{OUT}/EXPORT/{t}.csv','w').write(open(f'{REPO}/research/verified_history/2026-12-01-fox-2026-27/nba/EXPORT/{t}.csv').read())
json.dump(maps,open(OUT+'/NAME_MAP.json','w'),indent=1,ensure_ascii=False)
print(collections.Counter(r['competition'] for r in rows), min(r['event_at'] for r in rows), max(r['event_at'] for r in rows))
