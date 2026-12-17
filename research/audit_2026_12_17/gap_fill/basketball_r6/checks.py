"""Spec checks + coverage.csv for basketball_r6. Run: python3 -I checks.py"""
import csv, os, collections, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r6')
rows = list(csv.DictReader(open(os.path.join(PRIV, 'matches.csv'), encoding='utf-8')))
keys = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in rows)
dups = [k for k, v in keys.items() if v > 1]
lo, hi = datetime.date(2011, 12, 16), datetime.date(2026, 12, 15)
bad_date = [r for r in rows if not (lo <= datetime.date.fromisoformat(r['date']) <= hi)]
bad_score = [r for r in rows if not (r['home_score'].isdigit() and r['away_score'].isdigit())]
same_team = [r for r in rows if r['home'] == r['away']]
# a team playing twice on one day is suspicious for these leagues
tday = collections.Counter()
for r in rows:
    tday[(r['scope'], r['date'], r['home'])] += 1; tday[(r['scope'], r['date'], r['away'])] += 1
twice = [k for k, v in tday.items() if v > 1]
print('rows', len(rows), 'dups', len(dups), 'bad_date', len(bad_date), 'bad_score', len(bad_score), 'same_team', len(same_team), 'team_twice_same_day', twice)
cov = collections.defaultdict(list)
for r in rows:
    cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
    for (s, y, sid), rs in sorted(cov.items()):
        ds = sorted(r['date'] for r in rs)
        w.writerow([s, y, sid, len(rs), ds[0], ds[-1], ';'.join(f'{k}:{v}' for k, v in collections.Counter(r['endpoint'] for r in rs).items())])
