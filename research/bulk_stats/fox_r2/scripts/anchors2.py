import sys,json,re,gzip,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import foxget,nuxt
ST=foxget.BASE+'/state'
def getd(url,name):
    st,b=foxget.fetch(url,'probe',name,gap=3.5)
    return nuxt.decode(nuxt.payload(b.decode())) if st==200 and b else None
def starters(fid):
    d=nuxt.decode(nuxt.payload(gzip.decompress(open(f'{foxget.BASE}/raw/probe/soccer_box_{fid}.html.gz','rb').read()).decode()))
    ev=d['data']['options:asyncdata:event-page']['event']; out=[]
    for sec in ev['boxscore']['boxscoreSections']:
        for lu in sec.get('boxscoreSoccerLineup') or []:
            if lu.get('title')!='STARTERS': continue
            out.append([x['player']['webUrl'] for x in lu['lineupItems']])
    return out
def gl(slug,q):
    d=getd(f'https://www.foxsports.com/soccer/{slug}-player-game-log?{q}',f'soccer_gl_{slug}_{re.sub(r"[^0-9a-z]+","_",q)}')
    g=(d['data']['options:asyncdata:player-page'] or {}).get('gameLogData') if d else None
    if not g: return None,[]
    if not g.get('table'): g['table']={'rows':[]}
    groups={i['name']:i['parameters']['groupId'] for s in g['selections'] if s['id']=='group' for i in s['items']}
    ids=sorted({(int(m.group(2)),m.group(1)) for r in g['table']['rows'] for m in [re.match(r'/soccer/([a-z0-9-]+)-game-boxscore-(\d+)',(r.get('entityLink') or {}).get('webUrl',''))] if m})
    return groups,ids
if __name__=='__main__':
    out=json.load(open(ST+'/soccer_anchors2.json')) if os.path.exists(ST+'/soccer_anchors2.json') else {}
    for pre,fid,gname,pidx in [('bundesliga',912636,'Bundesliga',0),('la-liga',909097,'Spanish LaLiga',0),('serie-a',869522,'Italian Serie A',0)]:
        if pre in out: continue
        sl=starters(fid); done_=False
        for team in sl[:2]:
            for pl in team[:3]:
                slug=pl.split('/')[-1].replace('-player','')
                groups,_=gl(slug,'groupId=-1')
                if not groups: continue
                gid=next((v for k,v in groups.items() if k.lower()==gname.lower()),None) or next((v for k,v in groups.items() if gname.split()[-1].lower() in k.lower()),None)
                if not gid: continue
                _,lid=gl(slug,f'groupId={gid}&season=2025'); print(pre,slug,gid,len(lid),lid[:1],lid[-1:],flush=True)
                if len(lid)<25: continue
                res={'league':lid}
                for gn,g2 in (('ucl','7'),('uel','8')):
                    _,ids=gl(slug,f'groupId={g2}&season=2025'); res[gn]=ids; print('  ',gn,len(ids),ids[:1],ids[-1:],flush=True)
                out[pre]={'player':slug,'gid':gid,**res}; done_=True; break
            if done_: break
        json.dump(out,open(ST+'/soccer_anchors2.json','w'))
