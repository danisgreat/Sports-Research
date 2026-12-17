#!/usr/bin/env python3
"""Spec checks + coverage.csv + sources.csv for basketball_r5b. Run with python3 -I after normalize.py."""
import os, csv, hashlib, glob, datetime
from collections import Counter, defaultdict
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5b')
OUT = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(P, 'matches.csv'), encoding='utf-8')))
k = Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in rows)
dups = [x for x, c in k.items() if c > 1]
print('1 duplicates:', len(dups), dups[:3])
print('2 out of window:', sum(not ('2011-12-16' <= r['date'] <= '2026-12-15') for r in rows))
print('3 bad scores:', sum(not (r['home_score'].isdigit() and r['away_score'].isdigit()) for r in rows))
cov = defaultdict(list)
for r in rows: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(OUT, 'coverage.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope','year','source_id','rows','first_date','last_date','endpoint_mix'])
    for (s, y, src), rs in sorted(cov.items()):
        ds = sorted(r['date'] for r in rs)
        w.writerow([s, y, src, len(rs), ds[0], ds[-1], ';'.join(f'{e}:{c}' for e, c in Counter(r['endpoint'] for r in rs).items())])
        print(s, y, len(rs), Counter(r['season'] for r in rs))
# sources.csv: one line per raw file actually used
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
rec = {}
for src in ('cbf', 'nkl'):
    rp = os.path.join(P, 'raw', src, 'receipts.csv')
    if os.path.exists(rp):
        for r in csv.DictReader(open(rp)): rec[(src, r['file'])] = r
with open(os.path.join(OUT, 'sources.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['source_id','provider','repo_or_url','commit_or_tag','file','bytes','sha256','retrieved_utc','licence','source_type','notes'])
    for (src, fn), r in sorted(rec.items()):
        if src == 'cbf':
            w.writerow(['cbf', 'Czech Basketball Federation (cz.basketball, formerly cbf.cz)', r['url'], '', f'raw/cbf/{fn}', r['bytes'], r['sha256'], r['retrieved_utc'], 'TERMS_OF_SITE', 'original',
                        "official competition pages, women's second tier '1. liga' / '1. liga žen'; robots.txt sets Crawl-delay 10 (advisory per owner order; fetched at one page per 3 s) | robots_overridden_by_owner_2026-12-17 (crawl-delay only)"])
        else:
            w.writerow(['nkl', 'Nacionalinė krepšinio lyga (nkl.lt)', r['url'], '', f'raw/nkl/{fn}', r['bytes'], r['sha256'], r['retrieved_utc'], 'TERMS_OF_SITE', 'original',
                        'official league site; schedule page embeds the season game list as JSON; team names are the names the site shows today for each team id | robots.txt Crawl-delay 10 (advisory per owner order; fetched at one page per 5 s) | robots_overridden_by_owner_2026-12-17 (crawl-delay only)'])
    for fn in sorted(glob.glob(os.path.join(P, 'raw', 'wiki', '*.html'))):
        b = os.path.basename(fn)
        if b.startswith('ELW_'):
            url = 'https://en.wikipedia.org/wiki/' + b[4:-5] + '_EuroLeague_Women'; use = 'evidence only: EuroLeague Women qualification round held or not (no rows)'
        elif b.startswith('lt_NKL_'):
            url = 'https://lt.wikipedia.org/wiki/NKL_' + b[7:-5] + '_m._sezonas'; use = 'evidence only: identifies nkl.lt team_id 882 (blank name) as Palangos Palanga by exact W-L and points; spot checks'
        elif b == 'lt_NKL.html':
            url = 'https://lt.wikipedia.org/wiki/Nacionalinė_krepšinio_lyga'; use = 'evidence only: medal lists used for spot checks'
        elif b.startswith('fi_'):
            url = 'https://fi.wikipedia.org/wiki/' + b[3:-5]; use = 'evidence only: I divisioona A existed in these seasons; standings only, no dated results (no rows)'
        else: continue
        st = os.stat(fn)
        w.writerow(['wikipedia', 'Wikipedia', url, '', f'raw/wiki/{b}', st.st_size, sha(fn), datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'CC BY-SA 4.0', 'secondary', use])
print('sources written')
