#!/usr/bin/env python3
"""Compare this pass's official-source rows (xcheck_rows.csv: CBF 2024-26, NKL 2016-17 & 2024-25 seasons) with the earlier
Flashscore rows in combined.csv. A game agrees when date within 1 day, same unordered team pair (fuzzy name match) and same score.
Pairs are formed by date(+-1)+team-name similarity; then the score is compared. Writes crosscheck.csv and conflicts.csv."""
import os, csv, datetime, unicodedata, re, difflib
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5b')
COMB = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/combined.csv')
OUT = '/home/user/Sports-Research/research/audit_2026_12_17/gap_fill/basketball_r5b'
STOP = {'w','bk','zbk','sk','tj','ba','hb','bc','sokol','basket','basketball','praha','prague','krepsinio','klubas','kk','bc','r','m','b','ii','pds','lt'}
def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    toks = [t for t in re.split(r'[^a-z0-9]+', s) if t and t not in STOP]
    return ' '.join(toks)
def sim(a, b):
    a, b = norm(a), norm(b)
    if not a or not b: return 0
    if set(a.split()) & set(b.split()): return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()
D = lambda s: datetime.date.fromisoformat(s)
new = list(csv.DictReader(open(os.path.join(P, 'xcheck_rows.csv'), encoding='utf-8')))
old = [r for r in csv.DictReader(open(COMB, encoding='utf-8')) if r['scope'] in {r2['scope'] for r2 in new}]
used = set(); res = []; conf = []
for n in new:
    best = None
    for i, o in enumerate(old):
        if i in used or o['scope'] != n['scope']: continue
        if abs((D(o['date']) - D(n['date'])).days) > 1: continue
        s_same = min(sim(n['home'], o['home']), sim(n['away'], o['away']))
        s_swap = min(sim(n['home'], o['away']), sim(n['away'], o['home']))
        s = max(s_same, s_swap)
        if s >= 0.6 and (best is None or s > best[0]): best = (s, i, s_swap > s_same)
    if best is None: res.append((n, None, 'NO_COUNTERPART')); continue
    used.add(best[1]); o = old[best[1]]
    ns = (int(n['home_score']), int(n['away_score'])); os_ = (int(o['home_score']), int(o['away_score']))
    if best[2]: os_ = os_[::-1]
    ok = ns == os_
    res.append((n, o, 'AGREE' if ok else 'SCORE_DIFFERS'))
    if not ok or best[2]:
        conf.append([n['scope'], n['date'], n['home'], n['away'], f"{ns[0]}-{ns[1]}", n['source_id'], o['date'], o['home'], o['away'], f"{o['home_score']}-{o['away_score']}", o['source_id'], 'SCORE_DIFFERS' if not ok else 'HOME_AWAY_SWAPPED'])
from collections import Counter, defaultdict
agg = defaultdict(Counter)
for n, o, st in res: agg[(n['scope'], n['season'])][st] += 1
with open(os.path.join(OUT, 'crosscheck.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope','season_official','compared_with','official_rows','paired','agree','score_differs','no_counterpart','agree_pct_of_paired'])
    for k in sorted(agg):
        c = agg[k]; paired = c['AGREE'] + c['SCORE_DIFFERS']
        w.writerow([k[0], k[1], 'flashscore rows in combined.csv (basketball_r4)', sum(c.values()), paired, c['AGREE'], c['SCORE_DIFFERS'], c['NO_COUNTERPART'], f"{100*c['AGREE']/paired:.2f}" if paired else ''])
with open(os.path.join(OUT, 'conflicts.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope','date_a','home_a','away_a','score_a','source_a','date_b','home_b','away_b','score_b','source_b','kind'])
    w.writerows(conf)
for k in sorted(agg): print(k, dict(agg[k]))
print('conflicts', len(conf))
for n,o,st in res:
    if st=='NO_COUNTERPART': print('  nocp', n['date'], n['home'], n['away'], n['home_score'], n['away_score'])
