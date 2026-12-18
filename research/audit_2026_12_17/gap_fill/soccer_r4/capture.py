#!/usr/bin/env python3
"""Re-runnable capture for soccer_r4 (run: python3 -I capture.py [plain|jobs|browser|receipts|all]).
Hosts: www.flashscore.com (pages) and, only from inside the headless browser as requested by the page itself,
global.flashscore.ninja (the "Show more matches" feed). www.soccerway.com: robots + one country page only (same catalogue).
Plain fetches: User-Agent sports-research-gapfill/1.0, one request per 2 s, every response cached under raw/.
A 403/429 stops the host. Season results pages are loaded by fs_browser.js (pre-installed Playwright Chromium, its own
unmodified identity), which clicks "Show more matches" until the button is gone and saves only what the page itself
receives; this script never builds or signs a feed request. No odds page or odds field is requested or stored."""
import hashlib, os, subprocess, sys, time, urllib.request, urllib.error, datetime, csv, re, json
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r4'); RAW = P + '/raw'
HERE = os.path.dirname(os.path.abspath(__file__))
UA = 'sports-research-gapfill/1.0'; FS = 'https://www.flashscore.com'
last = {}
def get(url, dest, gap=2.0):
    dest = RAW + '/' + dest
    if os.path.exists(dest): return
    host = url.split('/')[2]
    w = gap - (time.time() - last.get(host, 0))
    if w > 0: time.sleep(w)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: body = r.read()
    except urllib.error.HTTPError as e:
        last[host] = time.time()
        if e.code in (403, 429): sys.exit('STOP: %s answered %d for %s' % (host, e.code, url))
        print('HTTP', e.code, url); return
    last[host] = time.time()
    open(dest, 'wb').write(body)
COUNTRIES = ['china', 'france', 'lithuania', 'bosnia-and-herzegovina', 'uzbekistan', 'mexico', 'israel', 'argentina', 'india', 'cambodia',
             'south-korea', 'world', 'north-central-america', 'europe', 'kazakhstan', 'uganda', 'bhutan', 'armenia', 'czech-republic',
             'denmark', 'slovakia']
# league -> (first season start year, last season start year) to load
LEAGUES = {
 'china/league-one': (2011, 2026), 'france/ligue-3': (2011, 2026), 'lithuania/i-lyga': (2011, 2026),
 'bosnia-and-herzegovina/prva-liga-rs': (2011, 2026), 'uzbekistan/pro-liga': (2018, 2026),
 'mexico/liga-premier-serie-a': (2011, 2026), 'china/fa-cup': (2011, 2017), 'china/super-league': (2011, 2011),
 'kazakhstan/premier-league': (2011, 2011), 'uganda/premier-league': (2011, 2012), 'bhutan/premier-league': (2011, 2012),
 'armenia/armenian-cup': (2011, 2011), 'czech-republic/mol-cup': (2011, 2011), 'denmark/betano-pokalen': (2011, 2011),
 'israel/state-cup': (2011, 2011), 'slovakia/slovak-cup': (2011, 2011), 'world/club-friendly': (2011, 2026),
 'north-central-america/leagues-cup': (2019, 2026), 'europe/uefa-champions-league-women': (2024, 2026),
 'europe/uefa-europa-cup-women': (2025, 2026), 'argentina/reserve-league': (2026, 2026),
}
def plain():
    get(FS + '/robots.txt', 'flashscore/robots.txt')
    get('https://www.soccerway.com/robots.txt', 'soccerway/robots.txt'); get('https://www.soccerway.com/israel/', 'soccerway/israel.html')
    for c in COUNTRIES: get('%s/football/%s/' % (FS, c), 'flashscore/country/%s.html' % c)
    for l in LEAGUES: get('%s/football/%s/archive/' % (FS, l), 'flashscore/archive/%s.html' % l.replace('/', '__'))
def jobs():
    out = []
    for l, (a, b) in LEAGUES.items():
        h = open('%s/flashscore/archive/%s.html' % (RAW, l.replace('/', '__')), encoding='utf8').read()
        seen = set()
        for name, url in re.findall(r'\{"name":"([^"]+)","url":"([^"]+)"', h):
            url = url.replace('\\/', '/'); name = name.replace('\\/', '/')
            if not url.startswith('/football/') or url in seen: continue
            seen.add(url)
            m = re.search(r'(20\d\d)(?:[/-](20\d\d))?\s*$', name)
            if not m or not (a <= int(m.group(1)) <= b): continue
            slug = url.strip('/').split('/', 1)[1].replace('/', '__')
            if not re.search(r'20\d\d$', slug): slug += '-CURRENT_' + m.group(0).strip().replace('/', '-')
            out.append('%s=%s%sresults/\t%s' % (slug, FS, url, name))
    open(HERE + '/fs_jobs.txt', 'w').write('\n'.join(out) + '\n'); print(len(out), 'jobs')
def browser():
    j = [x.split('\t')[0] for x in open(HERE + '/fs_jobs.txt').read().splitlines() if x]
    subprocess.run(['node', HERE + '/fs_browser.js', RAW + '/flashscore/seasons'] + j, check=False)
def receipts():
    with open(RAW + '/receipts.csv', 'w', newline='') as fh:
        wr = csv.writer(fh, lineterminator='\n'); wr.writerow(['file', 'bytes', 'sha256', 'file_mtime_utc'])
        for root, _, files in sorted(os.walk(RAW)):
            if '_probe' in root or '_failed' in root: continue
            for f in sorted(files):
                if f == 'receipts.csv': continue
                p = os.path.join(root, f); b = open(p, 'rb').read()
                wr.writerow([os.path.relpath(p, RAW), len(b), hashlib.sha256(b).hexdigest(),
                             datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])
if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if a in ('plain', 'all'): plain()
    if a in ('jobs', 'all'): jobs()
    if a in ('browser', 'all'): browser()
    if a in ('receipts', 'all'): receipts()
