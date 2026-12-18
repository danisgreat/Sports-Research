#!/usr/bin/env python3
"""Cross-check pena (official) 2020-21 season rows against the admitted Flashscore rows (combined.csv) for the same scope.
Pair on date +-1 day and identical score pair (home/away order kept), then check both names share a token."""
import csv, os, unicodedata, re
from datetime import date
B = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/')
P = B + 'basketball_r7/'
SC = "Basketball/Finland Men's I Divisioona A"
def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return set(t for t in re.split(r'[^a-z0-9]+', s) if len(t) > 2)
ALIAS = {'kristika': 'kristika', 'oulu': 'oulu', 'honka': 'honka', 'tapiolan': 'honka', 'hnmky': 'nmky'}
pen = [r for r in csv.DictReader(open(P + 'xcheck_2020_21.csv')) if r['season'] == '2020-2021']
fs = [r for r in csv.DictReader(open(B + 'combined.csv')) if r['scope'] == SC and r['season'] == '2020-2021']
used = set(); out = []
def d(s): return date.fromisoformat(s)
for p in pen:
    best = None
    for i, f in enumerate(fs):
        if i in used or abs((d(p['date']) - d(f['date'])).days) > 1: continue
        if (p['home_score'], p['away_score']) == (f['home_score'], f['away_score']):
            nm = bool(norm(p['home']) & norm(f['home'])) or bool(norm(p['away']) & norm(f['away']))
            best = (i, f, nm); break
    if best:
        used.add(best[0]); f = best[1]
        out.append([p['date'], p['home'], p['away'], f"{p['home_score']}-{p['away_score']}", f['date'], f['home'], f['away'],
                    f"{f['home_score']}-{f['away_score']}", 'AGREE' if best[2] else 'AGREE_SCORE_NAME_UNCHECKED'])
    else:
        # same teams (token overlap) within 1 day but different score -> conflict candidate
        cand = [f for f in fs if abs((d(p['date']) - d(f['date'])).days) <= 1 and norm(p['home']) & norm(f['home']) and norm(p['away']) & norm(f['away'])]
        out.append([p['date'], p['home'], p['away'], f"{p['home_score']}-{p['away_score']}",
                    cand[0]['date'] if cand else '', cand[0]['home'] if cand else '', cand[0]['away'] if cand else '',
                    f"{cand[0]['home_score']}-{cand[0]['away_score']}" if cand else '', 'DISAGREE' if cand else 'NO_PAIR'])
with open(P + 'xcheck_detail.csv', 'w', newline='') as fo:
    w = csv.writer(fo); w.writerow(['pena_date', 'pena_home', 'pena_away', 'pena_score', 'fs_date', 'fs_home', 'fs_away', 'fs_score', 'result']); w.writerows(out)
from collections import Counter
c = Counter(r[-1] for r in out); print(len(pen), len(fs), dict(c))
for r in out:
    if r[-1] != 'AGREE': print(r)
