"""Capture Israel U19 Elite Division (Ligat Ha'Al Noar) results from sport5.co.il public AJAX HTML fragments.
League page https://www.sport5.co.il/liga.aspx?FolderID=2790 -> season selector values; per season
/Ajax/GetLeagueStatistics.aspx?FLNum=83&prevLeague=<seasonId> lists the stage ids (data-ajax-id="cycle-games-<LSnum>");
per stage /Ajax/GetCycleTeamGamesPopup.aspx?LSnum=<LSnum>&CycleNum=0&TeamNum=0 lists all games (all rounds, all teams).
No keys or tokens: these are the plain URLs the page's own jQuery calls with the page's own visible parameters."""
import os, re, time, urllib.request, json
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r5/raw/sport5')
UA = 'sports-research-gapfill/1.0'
SEASONS = {'4894':'26-27','4858':'25-26','4790':'24-25','4740':'23-24','4697':'22-23','4650':'21-22','4592':'20-21','4552':'19-20',
           '3519':'18-19','2479':'17-18','1451':'16-17','422':'15-16','384':'14-15','351':'13-14','299':'12-13','257':'11-12'}
def get(name, url):
    f = os.path.join(RAW, name)
    if os.path.exists(f) and os.path.getsize(f) > 0: return open(f, encoding='utf-8', errors='replace').read()
    time.sleep(1.1)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r: body = r.read().decode('utf-8', errors='replace'); code = r.status
    with open(os.path.join(RAW, '..', 'sport5_fetch_log.csv'), 'a') as lg:
        lg.write(f'{time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},{code},{len(body)},{url}\n')
    if body: open(f, 'w', encoding='utf-8').write(body)
    return body
if __name__ == '__main__':
    os.makedirs(RAW, exist_ok=True)
    stages = {}
    for sid, lab in SEASONS.items():
        t = get(f'stats_83_{sid}.html', f'https://www.sport5.co.il/Ajax/GetLeagueStatistics.aspx?FLNum=83&prevLeague={sid}')
        ls = sorted(set(re.findall(r'data-ajax-id="cycle-games-(\d+)"', t)))
        stages[sid] = ls
        for l in ls:
            get(f'popup_{l}_0_0.html', f'https://www.sport5.co.il/Ajax/GetCycleTeamGamesPopup.aspx?LSnum={l}&CycleNum=0&TeamNum=0&CycleName=&TeamName=')
        print(lab, sid, ls, flush=True)
    json.dump(stages, open(os.path.join(RAW, 'stages.json'), 'w'), indent=1)
