#!/usr/bin/env python3
"""Fourth-pass basketball capture (Flashscore). Re-runnable; everything is cached, nothing is fetched twice.

  python3 -I capture.py plain     # archive pages (season lists) with a plain request, UA sports-research-gapfill/1.0
  python3 -I capture.py jobs      # build raw/flashscore/jobs.tsv from the archive pages
  python3 -I capture.py browser   # node capture_browser.js: load each season results page in headless Chromium,
                                  # click "Show more matches"; saves the page HTML and the feed answers the page fetched
  python3 -I capture.py receipts  # write receipts.csv (file, bytes, sha256) for every raw file

Hosts: www.flashscore.com (pages), global.flashscore.ninja (the page's own "show more" feed, fetched by the page only).
Rate: one plain request every 2 s; the browser does one page at a time with 2.5 s between clicks.
This script never sends the x-fsign header or any key; a 403/429 stops the run.
"""
import csv, hashlib, json, os, re, subprocess, sys, time, urllib.request, urllib.error

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r4')
RAW = PRIV + '/raw/flashscore'
HERE = os.path.dirname(os.path.abspath(__file__))
UA = 'sports-research-gapfill/1.0'
BASE = 'https://www.flashscore.com/basketball/'
ALL = 'ALL'
# league path -> first years of the seasons wanted (ALL = every season starting 2011 or later).
# Leagues with a short list: the seasons that touch an open scope-year plus a few already-held seasons for cross-check.
LEAGUES = {
    'finland/korisliiga': ALL, 'finland/i-divisioona-a': ALL, 'lithuania/lkl': ALL, 'lithuania/nkl': ALL,
    'mexico/lnbp': ALL, 'czech-republic/1-liga-women': ALL, 'europe/admiralbet-aba-league': ALL,
    'europe/champions-league': ALL, 'europe/euroleague-women': ALL, 'world/friendly-international-women': ALL,
    'germany/bbl': (2011, 2012, 2015, 2018),
    'greece/basket-league': (2011, 2012, 2013, 2015, 2016, 2017, 2018, 2019, 2020),
    'italy/lega-a': (2011, 2012, 2013, 2016, 2017, 2019, 2020),
    'spain/acb': (2011, 2014, 2016),
    'israel/super-league': (2011, 2017, 2018),
    'australia/wnbl-women': (2011, 2019, 2020, 2021, 2023),
    'philippines/pba-governors-cup': (2019, 2021, 2022, 2023),
}
# looked for and not present on the site (404 on the archive path / no league listed on the country page)
PROBED_ABSENT = ['china/nbl', 'algeria/super-division', 'el-salvador/liga-mayor']
# fetched for identification only, not mapped to any scope
NOT_MAPPED = ['czech-republic/zbl-women']


def get(url, path):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body, code = r.read(), r.status
    except urllib.error.HTTPError as e:
        body, code = e.read(), e.code
    open(path, 'wb').write(body)
    print(code, len(body), url)
    if code in (403, 429):
        sys.exit('blocked: stop using this host')
    time.sleep(2)


def plain():
    for c in sorted({p.split('/')[0] for p in list(LEAGUES) + PROBED_ABSENT}):
        get(BASE + c + '/', f'{RAW}/country/{c}.html')
    for p in list(LEAGUES) + PROBED_ABSENT + NOT_MAPPED:
        get(BASE + p + '/archive/', f"{RAW}/archive/{p.replace('/', '__')}.html")


def jobs():
    out = []
    for p, want in LEAGUES.items():
        k = p.replace('/', '__'); country = p.split('/')[0]
        h = open(f'{RAW}/archive/{k}.html', encoding='utf8').read()
        seen = set()
        for n, u in re.findall(r'"name":"([^"]+)","url":"(\\/basketball\\/[^"]+)"', h):
            n = json.loads('"' + n + '"'); u = u.replace('\\/', '/')
            m = re.search(r'(\d{4})(?:/\d{4})?$', n)
            if not m or not u.startswith(f'/basketball/{country}/') or (n, u) in seen:
                continue
            seen.add((n, u)); y = int(m.group(1))
            if (want == ALL and y >= 2011) or (want != ALL and y in want):
                slug = u.strip('/').split('/')[-1]
                key = k + '__' + (slug if re.search(r'\d{4}$', slug) else slug + '-CURRENT-' + n[-9:].replace('/', '-').strip())
                out.append((key, 'https://www.flashscore.com' + u + 'results/', n))
    open(f'{RAW}/jobs.tsv', 'w', encoding='utf8').write(''.join(f'{a}\t{b}\n' for a, b, c in out))
    open(f'{RAW}/jobs_names.tsv', 'w', encoding='utf8').write(''.join(f'{a}\t{b}\t{c}\n' for a, b, c in out))
    print(len(out), 'season pages')


def browser():
    os.makedirs(f'{RAW}/seasons', exist_ok=True)
    subprocess.run(['node', f'{HERE}/capture_browser.js', f'{RAW}/jobs.tsv', f'{RAW}/seasons'], check=False)


def receipts():
    rows = []
    for d, _, fs in sorted(os.walk(PRIV + '/raw')):
        for f in sorted(fs):
            p = os.path.join(d, f); b = open(p, 'rb').read()
            rows.append([os.path.relpath(p, PRIV), len(b), hashlib.sha256(b).hexdigest(),
                         time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(os.path.getmtime(p)))])
    with open(PRIV + '/receipts.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['file', 'bytes', 'sha256', 'retrieved_utc']); w.writerows(rows)
    print(len(rows), 'files')


if __name__ == '__main__':
    {'plain': plain, 'jobs': jobs, 'browser': browser, 'receipts': receipts}[sys.argv[1]]()
