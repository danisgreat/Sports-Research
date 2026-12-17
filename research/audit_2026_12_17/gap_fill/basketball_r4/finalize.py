#!/usr/bin/env python3
"""Checks + sources.csv, coverage.csv, still_open.csv. Run after normalize.py and crosscheck.py: python3 -I finalize.py"""
import csv, os, re, collections
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r4')
HERE = os.path.dirname(os.path.abspath(__file__))
OPEN_CSV = '/tmp/claude-0/s/040641852826/scratchpad/OPEN_AFTER_R3.csv'
M = list(csv.DictReader(open(PRIV + '/matches.csv', encoding='utf8')))
U = list(csv.DictReader(open(PRIV + '/unverified.csv', encoding='utf8')))
# checks
keys = [(r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in M + U]
assert len(keys) == len(set(keys)), 'duplicates'
assert all('2011-12-16' <= r['date'] <= '2026-12-15' for r in M + U), 'window'
assert all(re.fullmatch(r'\d+', r['home_score']) and re.fullmatch(r'\d+', r['away_score']) for r in M + U), 'scores'
rev = {(r['scope'], r['date'], r['away'], r['home']) for r in M + U} & {k[:4] for k in keys}
print('checks ok; same-day reversed pairs:', len(rev))
# coverage
cov = collections.defaultdict(list)
for r in M: cov[(r['scope'], r['date'][:4])].append(r)
with open(HERE + '/coverage.csv', 'w', newline='', encoding='utf8') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
    for (s, y), rr in sorted(cov.items()):
        em = collections.Counter(r['endpoint'] for r in rr)
        w.writerow([s, y, 'flashscore', len(rr), min(r['date'] for r in rr), max(r['date'] for r in rr),
                    ';'.join(f'{k}:{v}' for k, v in sorted(em.items()))])
# sources
rec = list(csv.DictReader(open(PRIV + '/receipts.csv')))
names = {l.split('\t')[0]: l.rstrip('\n').split('\t')[1:] for l in open(PRIV + '/raw/flashscore/jobs_names.tsv', encoding='utf8')}
with open(HERE + '/sources.csv', 'w', newline='', encoding='utf8') as f:
    w = csv.writer(f)
    w.writerow(['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence',
                'source_type', 'notes'])
    for r in rec:
        fn = r['file']; base = os.path.basename(fn)
        if '/test/' in fn or base.endswith('.done.json') or base in ('jobs.tsv', 'jobs_names.tsv', 'archive_index.json', 'capture.log'):
            continue
        if fn.startswith('raw/espn/'):
            w.writerow(['espn_dropdown', 'ESPN', 'https://site.api.espn.com/apis/site/v2/leagues/dropdown?sport=basketball', '', fn,
                        r['bytes'], r['sha256'], r['retrieved_utc'], 'TERMS_OF_SITE', 'original',
                        'robots_overridden_by_owner_2026-12-17 (robots.txt answers 403); league list only, read once; it carries none of the open scopes, so NO row comes from ESPN'])
            continue
        key = base.split('.')[0]
        if '/seasons/' in fn:
            url = names.get(key, ['', ''])[0]
            note = ('season results page, plain HTML with the embedded results feed' if base.endswith('.html') else
                    "answer to the page's own 'Show more matches' request (global.flashscore.ninja), saved as received by the headless browser")
            note += ' | ' + names.get(key, ['', ''])[1]
        elif '/archive/' in fn:
            url = 'https://www.flashscore.com/basketball/' + key.replace('__', '/') + '/archive/'; note = 'season list (a 6 kB file is the site\'s 404 page: league not carried)'
        else:
            url = 'https://www.flashscore.com/basketball/' + key + '/'; note = 'country page, used only to find league paths'
        w.writerow(['flashscore', 'Flashscore (Livesport)', url, '', fn, r['bytes'], r['sha256'], r['retrieved_utc'], 'TERMS_OF_SITE',
                    'secondary', note + ' | robots.txt allows /archive/ and /results/ paths: no robots override used'])
# still open
filled = set(cov)
unv = collections.Counter((r['scope'], r['date'][:4]) for r in U)
def reason(s, y):
    y = int(y)
    if (s, str(y)) in unv:
        return ("NO_SOURCE: HELD_UNVERIFIED - Flashscore rows for this year exist (3,521 in all, 14 to 287 a year) but sit in the private unverified.csv, not admitted: "
                "the only comparator (Wikipedia results grids 2014-15 and 2021-22, no dates) agrees on 405 of 412 games = 98.30%, under the 98.5% gate")
    if 'Algeria' in s: return 'NO_SOURCE: Flashscore lists no basketball league for Algeria (country page empty, /algeria/super-division/archive/ answers 404); not in the ESPN basketball league list'
    if 'El Salvador' in s: return 'NO_SOURCE: Flashscore lists no basketball league for El Salvador (country page empty, /el-salvador/liga-mayor/archive/ answers 404); not in the ESPN basketball league list'
    if 'China NBL' in s: return 'NO_SOURCE: Flashscore China lists only CBA, CBA Club Cup and WCBA (/china/nbl/archive/ answers 404); the ESPN "nbl" league is the Australian NBL'
    if 'Czech' in s: return "NO_SOURCE: Flashscore's 1. Liga Women archive starts with season 2024/2025 (first game 2024-09); nothing earlier"
    if 'I Divisioona' in s: return "NO_SOURCE: Flashscore's I Divisioona A archive starts with season 2020/2021; nothing earlier"
    if 'NKL' in s: return "NO_SOURCE: Flashscore's NKL archive starts with season 2016/2017; nothing earlier"
    if s.endswith('EuroLeague Women'): return 'NO_MATCH_IN_WINDOW: the Flashscore 2011/2012 season (184 of 184 games read) has group games on 14-15 Dec 2011 and then none until 11 Jan 2012, so no game falls in 16-31 Dec 2011'
    if 'Qualifiers' in s: return 'NO_SOURCE: the Flashscore Euroleague Women season pages 2011/2012 to 2016/2017 carry no qualification stage (first one is in 2017/2018); whether a qualifying round was played is not established here'
    if 'friendly' in s: return "NO_SOURCE: Flashscore's Friendly International Women archive starts with 2012"
    return 'NO_SOURCE: Flashscore season page has no finished game of this competition in this year inside the window'
op = collections.defaultdict(list)
for r in csv.DictReader(open(OPEN_CSV, encoding='utf8')):
    if r['competition'].startswith('Basketball/') and r['status'] == 'OPEN' and (r['competition'], r['year']) not in filled:
        op[(r['competition'], reason(r['competition'], r['year']))].append(r['year'])
n = 0
with open(HERE + '/still_open.csv', 'w', newline='', encoding='utf8') as f:
    w = csv.writer(f); w.writerow(['scope', 'years', 'reason'])
    for (s, why), ys in sorted(op.items()):
        w.writerow([s, ' '.join(ys), why]); n += len(ys)
print('filled scope-years', len(filled), 'still open', n, 'matches', len(M), 'unverified', len(U))
c = collections.Counter(k[0] for k in filled)
for s, v in sorted(c.items()): print(' ', s, v, sum(len(cov[k]) for k in cov if k[0] == s))
