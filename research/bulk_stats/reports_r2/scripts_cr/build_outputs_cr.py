import pandas as pd, re, datetime as dt
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
now=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
fr=pd.read_csv(R+'data/frame_cricket_rugby.csv',dtype=str).fillna('')
pil=pd.read_csv(R+'data/match_report_links.csv',dtype=str).fillna('')
pil=pil[pil.sport.isin(['cricket','rugby union','rugby league'])].copy()
pil['quality_flag']='pilot_copy'; pil['author']=pil['author']
cols=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
h=pd.read_csv(R+'raw/cr_hits.psv',sep='|',dtype=str).fillna('')
key=fr.set_index('game_id')
rows=[]
for _,r in h.iterrows():
    g=key.loc[r.game_id]
    via='fetch_rugbypass_listing' if 'fetched_listing' in r.flag else 'websearch'
    rows.append(dict(game_id=r.game_id,source_table=g.source_table,sport=g.sport,competition=g.competition,game_date=g.game_date,home=g.home,away=g.away,
      report_rank=r['rank'],outlet=r.outlet,author=r.author,headline=r.headline,published_date=r.published,url=r.url,found_via=via,paywall='unknown',quality_flag=r.flag,checked_at=now))
new=pd.DataFrame(rows)
L=pd.concat([pil[cols],new[cols]],ignore_index=True)
L['report_rank']=L.report_rank.astype(int)
L=L.drop_duplicates(['game_id','url']).sort_values(['sport','competition','game_date','game_id','report_rank'])
L.to_csv(R+'data/links_cricket_rugby.csv',index=False)
# statuses
done=dict(l.strip().split('|') for l in open(R+'raw/cr_done.txt'))
listing_checked_nf=set(fr[(fr.sport=='rugby union')&(fr.game_date>='2026-12-01')&(fr.game_date<='2026-12-05')].game_id)
searched_nf={'293536'}|set(open(R+'raw/cr_nf_extra.txt').read().split())
has=set(L.game_id)
def st(g):
    if g in has: return 'found'
    if g in searched_nf or g in listing_checked_nf: return 'no_report_found'
    return 'not_attempted'
fr['status']=fr.game_id.map(st)
fr['searches_used']=fr.game_id.map(lambda g:done.get(g,''))
def note(r):
    if r.status=='no_report_found' and r.game_id in listing_checked_nf: return 'checked against RugbyPass English news listing only (1-6 Dec); no article naming this game'
    if r.status=='not_attempted': return 'WebSearch budget (200 per turn) exhausted; not searched'
    return ''
fr['note']=fr.apply(note,axis=1)
fr['links']=fr.game_id.map(L.groupby('game_id').size()).fillna(0).astype(int)
fr.to_csv(R+'data/games_cricket_rugby.csv',index=False)
open(R+'done_games_cricket_rugby.txt','w').write('\n'.join(sorted(set(fr[fr.status!='not_attempted'].game_id)))+'\n')
cov=fr.groupby(['sport','competition']).agg(games=('game_id','size'),attempted=('status',lambda s:(s!='not_attempted').sum()),with_1plus_link=('links',lambda s:(s>=1).sum()),with_2_links=('links',lambda s:(s>=2).sum())).reset_index()
ss=fr.assign(s=pd.to_numeric(fr.searches_used,errors='coerce').fillna(0)).groupby('competition').s.sum()
cov['searches_used_this_run']=cov.competition.map(ss).astype(int)
cov['hit_rate_of_attempted']=(cov.with_1plus_link/cov.attempted.replace(0,float('nan'))).round(2)
srch=fr[fr.searches_used.astype(str).isin(['1','2'])]
cov['searched_games']=cov.competition.map(srch.groupby('competition').size()).fillna(0).astype(int)
cov['searched_with_link']=cov.competition.map(srch[srch.links>=1].groupby('competition').size()).fillna(0).astype(int)
cov['hit_rate_of_searched']=(cov.searched_with_link/cov.searched_games.replace(0,float('nan'))).round(2)
cov['stop_reason']=''
cov.loc[(cov.competition=='Top 14')&(cov.sport=='rugby union'),'stop_reason']='hit rate of searched games 2/7 (29%) below 30%, but fewer than 50 games searched so the stop rule is not yet triggered; keep last in queue'

cov.to_csv(R+'COVERAGE_cricket_rugby.csv',index=False)
print(L.groupby('sport').game_id.nunique(), len(L)); print(fr.status.value_counts())
print(cov[cov.attempted>0].to_string())
