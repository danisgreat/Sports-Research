#!/usr/bin/env python3
"""Re-runnable capture for ice_hockey_r4. Hosts: www.flashscore.com (+ the same-site feed host its pages call,
global.flashscore.ninja, reached only by the page itself inside the headless browser) and stats.swehockey.se.
Plain fetches: User-Agent sports-research-gapfill/1.0, one request every 2 s per host, every response cached in raw/.
A 403/429 stops the host. Season results pages are loaded by fs_browser.js (pre-installed Playwright Chromium, its own
unmodified identity) which clicks "Show more matches" and saves only what the page itself receives; this script never
builds or signs a feed request. Writes raw/receipts.csv (file, bytes, sha256, mtime)."""
import hashlib, os, subprocess, sys, time, urllib.request, datetime, csv
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r4'); RAW = P + '/raw'
HERE = os.path.dirname(os.path.abspath(__file__))
UA = 'sports-research-gapfill/1.0'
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
FS = 'https://www.flashscore.com'
LEAGUES = ['australia/aihl', 'denmark/metal-ligaen', 'finland/sm-sarja-u20', 'kazakhstan/championship', 'latvia/optibet-hokeja-liga',
           'sweden/hockeyallsvenskan', 'sweden/shl', 'finland/liiga']
SWE = [20962, 20961, 965, 1857, 966, 1837, 3005, 3804, 3805, 3906, 4901, 4915, 5057, 5964, 5984]   # 3805/4915 fetched to read the group menu only
def main():
    get(FS + '/robots.txt', 'flashscore/robots.txt')
    for c in ('finland', 'kazakhstan', 'latvia', 'australia', 'sweden', 'denmark'):
        get('%s/hockey/%s/' % (FS, c), 'flashscore/country/%s.html' % c)            # which leagues the site lists per country
    for l in LEAGUES:
        get('%s/hockey/%s/archive/' % (FS, l), 'flashscore/archive/%s.html' % l.replace('/', '__'))   # season list
    jobs = open(HERE + '/fs_jobs.txt').read().split()
    subprocess.run(['node', HERE + '/fs_browser.js', RAW + '/flashscore'] + jobs, check=False)
    get('https://stats.swehockey.se/', 'swehockey/index.html', 1.2)
    for i in SWE: get('https://stats.swehockey.se/ScheduleAndResults/Schedule/%d' % i, 'swehockey/Schedule_%d.html' % i, 1.2)
    with open(RAW + '/receipts.csv', 'w', newline='') as fh:
        wr = csv.writer(fh, lineterminator='\n'); wr.writerow(['file', 'bytes', 'sha256', 'file_mtime_utc'])
        for root, _, files in sorted(os.walk(RAW)):
            if '_failed_attempts' in root: continue
            for f in sorted(files):
                if f == 'receipts.csv': continue
                p = os.path.join(root, f); b = open(p, 'rb').read()
                wr.writerow([os.path.relpath(p, RAW), len(b), hashlib.sha256(b).hexdigest(),
                             datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])
if __name__ == '__main__':
    main()
