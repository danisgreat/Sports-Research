"""Cross-check basketball_r6 Algeria 2012 rows (dated, press) against the undated 2011-12 en.wikipedia results matrix
that basketball_r5 parsed (private undated.csv). Comparison on (home, away, score); the matrix has no dates.
Name map (press -> wikipedia) is written below; each mapping is a plain spelling/abbreviation difference except
TBB Blida -> ASM Blida, which is taken from the pairs themselves (reported in NOTES.md).
Run: python3 -I crosscheck.py"""
import csv, os
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill')
HERE = os.path.dirname(os.path.abspath(__file__))
MAP = {'CRB Témouchent': 'CRB Temouchent', 'NA Hussein-Dey': 'NA Hussein Dey', 'O. Batna': 'Olympique Batna',
       'IRBB Arreridj': 'IRB Bordj Bou Arreridj', 'OM Bel-Abbes': 'OMB Bel Abbès', 'NB Staoueli': 'NB Staoueli',
       'TBB Blida': 'ASM Blida'}
wiki = {}
for r in csv.DictReader(open(os.path.join(PRIV, 'basketball_r5/undated.csv'), encoding='utf-8')):
    if r['season'] == '2011-12':
        h = r['home'].replace('IRB Bordj Bou Arréridj', 'IRB Bordj Bou Arreridj').replace('NB Staouéli', 'NB Staoueli').replace('NA Hussein-Dey', 'NA Hussein Dey')
        wiki.setdefault((h, r['away']), []).append((r['home_score'], r['away_score']))
out = []
for r in csv.DictReader(open(os.path.join(PRIV, 'basketball_r6/matches.csv'), encoding='utf-8')):
    if not r['scope'].endswith('Algeria Super Division'):
        continue
    h, a = MAP.get(r['home'], r['home']), MAP.get(r['away'], r['away'])
    w = wiki.get((h, a))
    if w is None:
        res = 'NOT_IN_MATRIX'
    elif (r['home_score'], r['away_score']) in w:
        res = 'AGREE'
    else:
        res = 'SCORE_DIFFERS:' + ';'.join('-'.join(x) for x in w)
    out.append([r['scope'], r['date'], r['home'], r['away'], f"{r['home_score']}-{r['away_score']}", 'en.wikipedia 2011-12 matrix (basketball_r5 undated.csv)', res])
with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'date', 'home', 'away', 'score_r6', 'other_source', 'result']); w.writerows(out)
from collections import Counter
print(Counter(x[-1].split(':')[0] for x in out))
for x in out:
    if x[-1] != 'AGREE': print(x)
