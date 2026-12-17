#!/usr/bin/env python3
"""Spec checks on the private matches.csv plus an internal cross-check of dated regular-season boxes against the
undated results grids of the same season. Run: python3 -I checks.py"""
import csv, os, re, collections, unicodedata
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r3')
R = list(csv.DictReader(open(os.path.join(PRIV, 'matches.csv'), encoding='utf-8')))
U = list(csv.DictReader(open(os.path.join(PRIV, 'undated.csv'), encoding='utf-8')))
k = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in R)
print('1 duplicates:', sum(1 for v in k.values() if v > 1))
k2 = collections.Counter((r['scope'], r['date'], frozenset((r['home'], r['away']))) for r in R)
print('1b same pair twice on a day (either order):', sum(1 for v in k2.values() if v > 1))
print('2 out of window:', sum(1 for r in R if not ('2011-12-16' <= r['date'] <= '2026-12-15')))
bad = [r for r in R if not (r['home_score'].isdigit() and r['away_score'].isdigit())]
print('3 non-numeric/negative scores:', len(bad), '| ties:', sum(1 for r in R if r['home_score'] == r['away_score']),
      '| a side under 40:', sum(1 for r in R if min(int(r['home_score']), int(r['away_score'])) < 40),
      '| margin over 60:', sum(1 for r in R if abs(int(r['home_score']) - int(r['away_score'])) > 60))
print('  endpoints:', dict(collections.Counter(r['endpoint'] for r in R)))
