#!/usr/bin/env python3
"""ice_hockey_r6 checks on the private matches.csv. Run: python3 -I verify.py"""
import csv, os, collections
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r6/matches.csv')
rows = list(csv.DictReader(open(P, encoding='utf-8')))
assert list(rows[0].keys()) == ['scope','sport','season','date','home','away','home_score','away_score','neutral','stage','endpoint','source_id','source_ref']
k = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in rows)
print('rows', len(rows), 'duplicates', sum(v - 1 for v in k.values() if v > 1))
print('out of window', sum(not ('2011-12-16' <= r['date'] <= '2026-12-15') for r in rows))
print('bad scores', sum(not (r['home_score'].isdigit() and r['away_score'].isdigit()) for r in rows))
print('level scores', sum(r['home_score'] == r['away_score'] for r in rows))
print('OT/SO margin != 1', sum(r['endpoint'] != 'FINAL_REG' and abs(int(r['home_score']) - int(r['away_score'])) != 1 for r in rows))
print('per season/stage', sorted(collections.Counter((r['season'], r['stage']) for r in rows).items()))
print('date basis', collections.Counter(r['source_ref'].split('date_basis=')[1].split(' ')[0][:15] for r in rows))
# series winners (best-of): champion = winner of final series
for s in ('2011-2012', '2012-2013'):
    w = collections.Counter()
    for r in rows:
        if r['season'] == s and r['stage'] == 'PLAYOFF:FINAL':
            w[r['home'] if int(r['home_score']) > int(r['away_score']) else r['away']] += 1
    print(s, 'final wins', dict(w))
