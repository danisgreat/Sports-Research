import zipfile, json, csv, gzip, sys, collections, hashlib
SINCE="2021-01-01"
ZP=sys.argv[1] if len(sys.argv)>1 else 'raw/all_json.zip'; PEOPLE=sys.argv[2] if len(sys.argv)>2 else 'raw'
z=zipfile.ZipFile(ZP)
zsha=hashlib.sha256(open(ZP,'rb').read()).hexdigest()
def W(name, fields, gz=False):
    f=gzip.open('data/'+name+'.gz','wt',newline='',encoding='utf-8') if gz else open('data/'+name,'w',newline='',encoding='utf-8')
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); return f,w
NOTBOWLER={"run out","retired hurt","retired out","obstructing the field","retired not out"}
PROV=['source_member','archive_sha256']
M=W('matches.csv',['match_id','start_date','end_date','season','match_type','gender','team_type','competition','match_number','stage','city','venue','venue_id','team1','team2','toss_winner','toss_decision','winner','win_by_runs','win_by_wickets','win_by_innings','result','method','eliminator','player_of_match','overs_limit','balls_per_over','source_member','archive_sha256',
 # Extra fields (12 Dec 2026), appended at the end, values as recorded in the Cricsheet info/meta block
 'match_type_number','event_group','toss_uncontested','supersubs_json','missing_data_json','all_dates','data_version','data_created','data_revision'])
I=W('innings.csv',['match_id','innings','batting_team','bowling_team','runs','wickets','legal_balls','overs','extras','byes','legbyes','wides','noballs','penalty','declared','forfeited','super_over','target_runs','target_overs',
 # Extra fields (12 Dec 2026), appended at the end
 'penalty_runs_pre','penalty_runs_post','source_member','archive_sha256'])
B=W('player_match_batting.csv',['match_id','innings','team','player','player_id','position','runs','balls','fours','sixes','dismissed','dismissal_kind','dismissed_by_bowler','fielders'])
O=W('player_match_bowling.csv',['match_id','innings','team','player','player_id','legal_balls','overs','runs_conceded','wickets','wides','noballs','dots','fours_conceded','sixes_conceded','maidens'])
F=W('player_match_fielding.csv',['match_id','innings','team','player','player_id','catches','stumpings','run_outs'])
P=W('match_players.csv',['match_id','team','player','player_id'])
OF=W('officials.csv',['match_id','role','name','person_id'])
D=W('deliveries.csv',['match_id','innings','over','ball','batting_team','batter','bowler','non_striker','runs_batter','runs_extras','runs_total','extra_type','wicket_kind','player_out','fielders'],gz=True)
# ---- Extra tables (12 Dec 2026): fields present in the Cricsheet JSON that earlier builds did not table ----
IPP=W('innings_powerplays.csv',['match_id','innings','batting_team','powerplay_type','from_over_ball','to_over_ball']+PROV,gz=True)
IAH=W('innings_absent_hurt.csv',['match_id','innings','batting_team','player','player_id']+PROV)
IMO=W('innings_miscounted_overs.csv',['match_id','innings','batting_team','over_key','balls','umpire','umpire_id']+PROV)
DRV=W('delivery_reviews.csv',['match_id','innings','over','ball','batter','bowler','review_by','review_umpire','review_umpire_id','review_batter','review_batter_id','review_type','review_decision','review_umpires_call']+PROV)
DRP=W('delivery_replacements.csv',['match_id','innings','over','ball','scope','team','role','reason','player_in','player_in_id','player_out','player_out_id']+PROV)
DFL=W('delivery_flags.csv',['match_id','innings','over','ball','non_boundary','substitute_fielders']+PROV)
DBL=W('deliveries_ball_label.csv',['match_id','innings','over','ball','actual_delivery']+PROV,gz=True)
import os
for _stale in ('data/innings_powerplays.csv',):
    if os.path.exists(_stale): os.remove(_stale)
n=0
for name in sorted(x for x in z.namelist() if x.endswith('.json')):
    d=json.loads(z.read(name)); info=d['info']; dates=info.get('dates',[])
    if not dates or dates[0]<SINCE: continue
    mid=name.rsplit('/',1)[-1][:-5]; reg=info.get('registry',{}).get('people',{}); n+=1
    o=info.get('outcome',{}); by=o.get('by',{}); ev=info.get('event',{}); t=info.get('teams',['',''])
    M[1].writerow(dict(match_id=mid,start_date=dates[0],end_date=dates[-1],season=info.get('season'),match_type=info.get('match_type'),gender=info.get('gender'),team_type=info.get('team_type'),competition=ev.get('name',''),match_number=ev.get('match_number',''),stage=ev.get('stage',''),city=info.get('city',''),venue=info.get('venue',''),venue_id=info.get('registry',{}).get('venues',{}).get(info.get('venue',''),''),team1=t[0],team2=t[1] if len(t)>1 else '',toss_winner=info.get('toss',{}).get('winner',''),toss_decision=info.get('toss',{}).get('decision',''),winner=o.get('winner',''),win_by_runs=by.get('runs',''),win_by_wickets=by.get('wickets',''),win_by_innings=by.get('innings',''),result=o.get('result',''),method=o.get('method',''),eliminator=o.get('eliminator',''),player_of_match=';'.join(info.get('player_of_match',[])),overs_limit=info.get('overs',''),balls_per_over=info.get('balls_per_over',6),source_member=name,archive_sha256=zsha,
        match_type_number=info.get('match_type_number',''),event_group=ev.get('group',''),toss_uncontested=info.get('toss',{}).get('uncontested',''),
        supersubs_json=json.dumps(info['supersubs'],sort_keys=True) if 'supersubs' in info else '',
        missing_data_json=json.dumps(info['missing'],sort_keys=True) if 'missing' in info else '',
        all_dates=';'.join(dates),data_version=d.get('meta',{}).get('data_version',''),data_created=d.get('meta',{}).get('created',''),data_revision=d.get('meta',{}).get('revision','')))
    PV=dict(source_member=name,archive_sha256=zsha)
    for team,pl in info.get('players',{}).items():
        for p in pl: P[1].writerow(dict(match_id=mid,team=team,player=p,player_id=reg.get(p,'')))
    for role,names in info.get('officials',{}).items():
        for p in names: OF[1].writerow(dict(match_id=mid,role=role,name=p,person_id=reg.get(p,'')))
    for k,inn in enumerate(d.get('innings',[]),1):
        bt=inn.get('team',''); bw=[x for x in t if x!=bt]; bw=bw[0] if bw else ''
        for pp in inn.get('powerplays',[]):
            IPP[1].writerow(dict(match_id=mid,innings=k,batting_team=bt,powerplay_type=pp.get('type',''),from_over_ball=pp.get('from',''),to_over_ball=pp.get('to',''),**PV))
        for p in inn.get('absent_hurt',[]):
            IAH[1].writerow(dict(match_id=mid,innings=k,batting_team=bt,player=p,player_id=reg.get(p,''),**PV))
        for okey,mo in inn.get('miscounted_overs',{}).items():
            IMO[1].writerow(dict(match_id=mid,innings=k,batting_team=bt,over_key=okey,balls=mo.get('balls',''),umpire=mo.get('umpire',''),umpire_id=reg.get(mo.get('umpire',''),''),**PV))
        tot=dict(runs=0,wk=0,legal=0,ext=0,byes=0,legbyes=0,wides=0,noballs=0,penalty=0)
        bat=collections.OrderedDict(); bowl=collections.OrderedDict(); fld=collections.defaultdict(lambda: [0,0,0])
        def batter(p):
            if p not in bat: bat[p]=dict(runs=0,balls=0,fours=0,sixes=0,dismissed=0,kind='',by='',fielders='',pos=len(bat)+1)
            return bat[p]
        for ov in inn.get('overs',[]):
            overball=collections.Counter(); maiden_runs=0; maiden_legal=0; ob=None
            for j,dl in enumerate(ov.get('deliveries',[]),1):
                r=dl['runs']; ex=dl.get('extras',{}); b=dl['batter']; bo=dl['bowler']; ob=bo
                batter(b); batter(dl.get('non_striker',b))
                wide='wides' in ex; nb='noballs' in ex
                tot['runs']+=r['total']; tot['ext']+=r['extras']
                for kx in ('byes','legbyes','wides','noballs','penalty'): tot[kx]+=ex.get(kx,0)
                if not wide: bat[b]['balls']+=1
                bat[b]['runs']+=r['batter']
                if r['batter']==4 and not r.get('non_boundary'): bat[b]['fours']+=1
                if r['batter']==6: bat[b]['sixes']+=1
                if bo not in bowl: bowl[bo]=dict(legal=0,runs=0,wk=0,wides=0,noballs=0,dots=0,f4=0,f6=0,maidens=0)
                s=bowl[bo]; conceded=r['batter']+ex.get('wides',0)+ex.get('noballs',0); s['runs']+=conceded; maiden_runs+=conceded
                s['wides']+=ex.get('wides',0); s['noballs']+=ex.get('noballs',0)
                if not wide and not nb: s['legal']+=1; tot['legal']+=1; maiden_legal+=1
                if r['total']==0: s['dots']+=1
                if r['batter']==4 and not r.get('non_boundary'): s['f4']+=1
                if r['batter']==6: s['f6']+=1
                wks=dl.get('wickets',[]); wk_kind=';'.join(w['kind'] for w in wks); pout=';'.join(w['player_out'] for w in wks); fl=[]
                for w in wks:
                    tot['wk']+=1 if w['kind'] not in ('retired hurt','retired not out') else 0
                    po=batter(w['player_out']); po['dismissed']=1; po['kind']=w['kind']
                    fn=[f.get('name','') for f in w.get('fielders',[]) if f.get('name')]; po['fielders']=';'.join(fn); fl+=fn
                    if w['kind'] not in NOTBOWLER: s['wk']+=1; po['by']=bo
                    for f in fn:
                        if w['kind']=='caught' or w['kind']=='caught and bowled': fld[f][0]+=1
                        elif w['kind']=='stumped': fld[f][1]+=1
                        elif w['kind']=='run out': fld[f][2]+=1
                    if w['kind']=='caught and bowled' and not fn: fld[bo][0]+=1
                key=dict(match_id=mid,innings=k,over=ov['over'],ball=j)
                DBL[1].writerow(dict(**key,actual_delivery=dl.get('actual_delivery',''),**PV))
                rv=dl.get('review')
                for rvv in ([] if rv is None else (rv if isinstance(rv,list) else [rv])):
                    DRV[1].writerow(dict(**key,batter=b,bowler=bo,review_by=rvv.get('by',''),review_umpire=rvv.get('umpire',''),review_umpire_id=reg.get(rvv.get('umpire',''),''),review_batter=rvv.get('batter',''),review_batter_id=reg.get(rvv.get('batter',''),''),review_type=rvv.get('type',''),review_decision=rvv.get('decision',''),review_umpires_call=rvv.get('umpires_call',''),**PV))
                for scope,lst in dl.get('replacements',{}).items():
                    for rp in lst:
                        DRP[1].writerow(dict(**key,scope=scope,team=rp.get('team',''),role=rp.get('role',''),reason=rp.get('reason',''),player_in=rp.get('in',''),player_in_id=reg.get(rp.get('in',''),''),player_out=rp.get('out',''),player_out_id=reg.get(rp.get('out',''),''),**PV))
                subf=[f['name'] for w_ in wks for f in w_.get('fielders',[]) if f.get('substitute') and f.get('name')]
                if r.get('non_boundary') or subf:
                    DFL[1].writerow(dict(**key,non_boundary=r.get('non_boundary',''),substitute_fielders=';'.join(subf),**PV))
                D[1].writerow(dict(match_id=mid,innings=k,over=ov['over'],ball=j,batting_team=bt,batter=b,bowler=bo,non_striker=dl.get('non_striker',''),runs_batter=r['batter'],runs_extras=r['extras'],runs_total=r['total'],extra_type=';'.join(ex),wicket_kind=wk_kind,player_out=pout,fielders=';'.join(fl)))
            if ob and maiden_runs==0 and maiden_legal==info.get('balls_per_over',6): bowl[ob]['maidens']+=1
        tg=inn.get('target',{})
        bpo=info.get('balls_per_over',6)
        I[1].writerow(dict(match_id=mid,innings=k,batting_team=bt,bowling_team=bw,runs=tot['runs'],wickets=tot['wk'],legal_balls=tot['legal'],overs=f"{tot['legal']//bpo}.{tot['legal']%bpo}",extras=tot['ext'],byes=tot['byes'],legbyes=tot['legbyes'],wides=tot['wides'],noballs=tot['noballs'],penalty=tot['penalty'],declared=int(bool(inn.get('declared'))),forfeited=int(bool(inn.get('forfeited'))),super_over=int(bool(inn.get('super_over'))),target_runs=tg.get('runs',''),target_overs=tg.get('overs',''),penalty_runs_pre=inn.get('penalty_runs',{}).get('pre',''),penalty_runs_post=inn.get('penalty_runs',{}).get('post',''),**PV))
        for p,s in bat.items():
            B[1].writerow(dict(match_id=mid,innings=k,team=bt,player=p,player_id=reg.get(p,''),position=s['pos'],runs=s['runs'],balls=s['balls'],fours=s['fours'],sixes=s['sixes'],dismissed=s['dismissed'],dismissal_kind=s['kind'],dismissed_by_bowler=s['by'],fielders=s['fielders']))
        for p,s in bowl.items():
            O[1].writerow(dict(match_id=mid,innings=k,team=bw,player=p,player_id=reg.get(p,''),legal_balls=s['legal'],overs=f"{s['legal']//bpo}.{s['legal']%bpo}",runs_conceded=s['runs'],wickets=s['wk'],wides=s['wides'],noballs=s['noballs'],dots=s['dots'],fours_conceded=s['f4'],sixes_conceded=s['f6'],maidens=s['maidens']))
        for p,(c,st,ro) in fld.items():
            F[1].writerow(dict(match_id=mid,innings=k,team=bw,player=p,player_id=reg.get(p,''),catches=c,stumpings=st,run_outs=ro))
for f,w in (M,I,B,O,F,P,OF,D,IPP,IAH,IMO,DRV,DRP,DFL,DBL): f.close()
import shutil; shutil.copy(PEOPLE+'/people.csv','data/people.csv'); shutil.copy(PEOPLE+'/names.csv','data/people_name_variants.csv')
print('matches',n)
