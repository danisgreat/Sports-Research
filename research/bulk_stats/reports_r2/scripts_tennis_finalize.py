import pandas as pd, csv, unicodedata, re, random
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
g=pd.read_csv(B+'data/games_tennis.csv')
cols=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
KEEP=['walkover_no_match_played','live_score_url_post_game_headline','live_commentary_url_post_game_headline','retirement','minor_outlet','result_style_headline','covers_two_matches','covers_three_matches','feature_not_pure_recap','headline_from_url_slug','non_english']
rows=[]
for ln in open(B+'raw/pending_tennis.psv'):
    p=ln.rstrip('\n').split('|')
    gid,rank,outlet,head,url,pub,flag,chk=p[:8]
    fl=';'.join(x for x in (y.strip().replace(' ','_') for y in flag.split(';')) if x in KEEP)
    rows.append(dict(game_id=int(gid),report_rank=int(rank),outlet=outlet,author='',headline=head,published_date=pub,url=url,found_via='websearch',paywall='unknown',quality_flag=fl,checked_at=chk))
# pilot rows
pl=pd.read_csv(B+'data/match_report_links.csv'); pl=pl[pl.sport=='tennis']
for _,r in pl.iterrows():
    rows.append(dict(game_id=int(r.game_id),report_rank=int(r.report_rank),outlet=r.outlet,author='' if pd.isna(r.author) else r.author,headline=r.headline,published_date='' if pd.isna(r.published_date) else r.published_date,url=r.url,found_via='websearch (pilot row reused)',paywall=r.paywall,quality_flag='',checked_at=r.checked_at))
L=pd.DataFrame(rows)
meta=g.set_index('game_id')
L['source_table']='tennis/data/matches.csv'; L['sport']='tennis'
for c in ['competition','game_date','home','away']: L[c]=L.game_id.map(meta[c])
L=L[cols].sort_values(['game_id','report_rank']).drop_duplicates(['game_id','report_rank'])
assert L.url.str.startswith('http').all()
L.to_csv(B+'data/links_tennis.csv',index=False)
# games status
n=L.groupby('game_id').size()
done=set(int(x) for x in open(B+'raw/done_games_tennis.txt').read().split())
pilot=set(pl.game_id.astype(int))
g['status']=g.game_id.map(lambda i:'found' if i in n.index else ('no_report_found' if i in done else 'not_attempted'))
g['links']=g.game_id.map(n).fillna(0).astype(int)
g['via']=g.game_id.map(lambda i:'pilot_reused' if i in pilot else ('websearch' if i in done else ''))
g['searches_used']=g.game_id.map(lambda i:1 if (i in done and i not in pilot) else 0)
g['note']=''
g.loc[g.game_id==3224087,'note']='walkover (Arnaldi withdrew); no match played, reports are about the withdrawal'
g.loc[g.game_id==3320077,'note']='table date 2026-09-11; outlets date the match 2026-09-10'
g.loc[g['round']=='-','note']='Tour Finals round-robin match (round "-" in table)'
g.to_csv(B+'data/games_tennis.csv',index=False)
# coverage
cov=[]
for t,x in g.groupby('tier_level',sort=False):
    att=x[x.status!='not_attempted']
    rounds=', '.join(f"{r} {int((att['round']==r).sum())}" for r in ['F','SF','QF','R16','3R','2R','1R','-'] if (att['round']==r).sum())
    cov.append(dict(competition=t,games_in_scope=len(x),attempted=len(att),with_1plus_link=int((x.links>=1).sum()),with_2_links=int((x.links>=2).sum()),no_report_found=int((x.status=='no_report_found').sum()),searches_used=int(x.searches_used.sum()),pilot_rows_reused=int((x.via=='pilot_reused').sum()),
      attempted_by_round=rounds,
      note=('30% stop rule not triggered (hit rate 100% on attempted games); work stopped only because the per-turn WebSearch budget ran out' if len(att) else 'not attempted: search budget exhausted')))
pd.DataFrame(cov).to_csv(B+'COVERAGE_tennis.csv',index=False)
br=[]
for (t,r),x in g[g.status!='not_attempted'].groupby(['tier_level','round'],sort=False):
    br.append(dict(tier_level=t,round=r,attempted=len(x),with_1plus_link=int((x.links>=1).sum()),with_2_links=int((x.links>=2).sum()),no_report_found=int((x.status=='no_report_found').sum()),hit_rate_1plus=round((x.links>=1).mean()*100,1)))
pd.DataFrame(br).to_csv(B+'COVERAGE_tennis_by_round.csv',index=False)
# verification
def norm(s): return re.sub(r'[^a-z ]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower())
def sur(n): return norm(n).split()[-1]
r1=L[L.report_rank==1].merge(g[['game_id','home','away']],on='game_id',suffixes=('','_g'))
random.seed(7); ids=random.sample(list(r1.game_id),30)
V=[]
for _,r in r1[r1.game_id.isin(ids)].iterrows():
    txt=norm(r.headline+' '+r.url.replace('-',' ').replace('/',' '))
    h,a=sur(r.home),sur(r.away)
    hh=h.split()[-1] in txt; aa=a.split()[-1] in txt
    d=str(r.published_date) or ''
    dm=re.search(r'(20\d\d)[-/](\d\d)[-/](\d\d)',r.url); mo={'jun':'06'}
    dd=d if re.match(r'20\d\d-\d\d-\d\d',d) else (f'{dm.group(1)}-{dm.group(2)}-{dm.group(3)}' if dm else '')
    dok = dd!='' and dd>=r.game_date
    res='PASS' if (hh and aa and dok) else ('PARTIAL' if (hh or aa) else 'FAIL')
    why=[]
    if not (hh and aa): why.append('both players not named in headline/URL' if not (hh or aa) else 'only one player named in headline/URL (the other is implied by the search result)')
    if not dok: why.append('no date in URL or result; date not verified' if dd=='' else 'date earlier than game date')
    V.append(dict(game_id=r.game_id,competition=r.competition,game_date=r.game_date,home=r.home,away=r.away,outlet=r.outlet,headline=r.headline,url=r.url,home_in_headline_or_url=hh,away_in_headline_or_url=aa,date_evidence=dd,date_ok=dok,result=res,note='; '.join(why)))
V=pd.DataFrame(V); V.to_csv(B+'data/verification_tennis.csv',index=False)
print(V.result.value_counts()); print(len(L),L.game_id.nunique()); print(pd.DataFrame(cov).drop(columns=['note']).to_string()); print(pd.DataFrame(br).to_string())
print(L.outlet.value_counts().to_string())
