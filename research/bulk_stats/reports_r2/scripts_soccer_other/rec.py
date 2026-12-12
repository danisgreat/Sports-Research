import sys,csv,os,datetime
D='data/'
import pandas as pd
g=pd.read_csv(D+'games_soccer_other.csv')
# stdin lines: idx|rank|outlet|author|headline|published|url|found_via|paywall|flag  ; or idx|N (no report)
cols=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
f=D+'links_soccer_other.csv'
new=not os.path.exists(f)
now=datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
done=open(D+'done_games_soccer_other.txt','a')
seen=set()
with open(f,'a',newline='') as fh:
    w=csv.writer(fh)
    if new: w.writerow(cols)
    for line in sys.stdin:
        line=line.rstrip('\n')
        if not line.strip(): continue
        p=line.split('|')
        i=int(p[0]); r=g.iloc[i]
        gd='' if pd.isna(r.game_date) else r.game_date
        base=[r.game_id,r.source_table,'soccer',r.competition,gd,r.home,r.away]
        if i not in seen:
            done.write(r.game_id+'\n'); seen.add(i)
        if p[1]=='N':
            w.writerow(base+['','','','','','','','','no_report_found',now]) if False else None
            continue
        rank,outlet,author,head,pub,url,via,pay,flag=p[1:10]
        w.writerow(base+[rank,outlet,author,head,pub,url,via,pay or 'unknown',flag,now])
done.close()
