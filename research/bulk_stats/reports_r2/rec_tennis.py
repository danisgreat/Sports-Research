# usage: python3 rec_tennis.py < lines ; line = gid|rank|outlet|headline|url|published|flag   or  NF|gid|searches   or  S|gid|searches (for found games: searches used)
import sys,csv,datetime
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
now=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
with open(B+'raw/pending_tennis.psv','a') as f, open(B+'raw/done_games_tennis.txt','a') as d, open(B+'raw/searches_tennis.psv','a') as s:
    for ln in sys.stdin:
        ln=ln.rstrip('\n')
        if not ln.strip(): continue
        p=ln.split('|')
        if p[0]=='NF':
            d.write(p[1]+'\n'); s.write(f'{p[1]}|{p[2]}|none\n')
        elif p[0]=='S':
            d.write(p[1]+'\n'); s.write(f'{p[1]}|{p[2]}|found\n')
        else:
            f.write(ln+'|'+now+'\n')
