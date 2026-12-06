import glob, os, sys, re, csv, datetime, collections, hashlib
S=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,S); from parse import chips
REPO='/home/user/Sports-Research'
COMP={'bundesliga':'Soccer/Bundesliga','premier-league':'Soccer/Premier League','la-liga':'Soccer/La Liga','serie-a':'Soccer/Serie A','ligue-1':'Soccer/Ligue 1'}
MON=dict(jan=1,feb=2,mar=3,apr=4,may=5,jun=6,jul=7,aug=8,sep=9,oct=10,nov=11,dec=12)
def games():
    out={}
    for f in sorted(glob.glob(S+'/soccer_raw/*.html')):
        lg,d=os.path.basename(f)[:-5].rsplit('_',1)
        raw=open(f,'rb').read()
        for c in chips(raw.decode('utf-8','replace')):
            m=re.fullmatch(re.escape(lg)+r'-(.+)-vs-(.+)-([a-z]{3})-(\d{2})-(\d{4})',c['slug'])
            if not m: continue
            sd=datetime.date(int(m.group(5)),MON[m.group(3)],int(m.group(4))).isoformat()
            if sd!=d: continue
            out.setdefault((lg,c['fid']),dict(league=lg,date=d,fid=c['fid'],slug=c['slug'],chip=c['chip'].strip(),status=c['status'],rows=c['rows'],page=f,page_sha=hashlib.sha256(raw).hexdigest()))
    return sorted(out.values(),key=lambda g:(g['league'],g['date'],g['fid']))
if __name__=='__main__':
    G=games(); print(collections.Counter((g['league'],g['chip'],g['status']) for g in G))
    # record check per league
    for lg in COMP:
        played=collections.Counter(); bad=0; n=0
        for g in [g for g in G if g['league']==lg and g['chip']=='final' and g['status'].startswith('FINAL')]:
            if len(g['rows'])!=2: bad+=1; continue
            n+=1
            for name,rec,ab,sc in g['rows']:
                tot=sum(map(int,rec.split('-')))
                if tot!=played[ab]+1: bad+=1; print('RECORD',lg,g['date'],ab,rec,'had',played[ab])
                played[ab]=tot
        print(lg,'finals',n,'record problems',bad,'teams',len(played))
