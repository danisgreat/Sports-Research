#!/usr/bin/env python3
"""other_r7 spec checks on the private matches.csv."""
import csv, os, collections
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r7/matches.csv')
r = list(csv.DictReader(open(P, encoding='utf-8')))
k = collections.Counter((x['scope'], x['date'], x['home'], x['away'], x['source_id']) for x in r)
print('1 duplicates:', sum(1 for v in k.values() if v > 1))
print('2 out of window:', sum(1 for x in r if not ('2011-12-16' <= x['date'] <= '2026-12-15')))
print('3 bad scores:', sum(1 for x in r if not (x['home_score'].isdigit() and x['away_score'].isdigit())))
day = collections.Counter()
for x in r:
    day[(x['scope'], x['date'], x['home'])] += 1; day[(x['scope'], x['date'], x['away'])] += 1
print('   team twice on one day:', [k for k, v in day.items() if v > 1][:10])
print('   same team both sides:', sum(1 for x in r if x['home'] == x['away']))
c = collections.Counter((x['scope'], x['season'], x['stage']) for x in r)
for kk, v in sorted(c.items()): print('4 count', kk, v)
