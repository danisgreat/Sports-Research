#!/usr/bin/env python3
"""Capture shaiba.kz daily game lists (the same POST the site's own matches page makes, with the standard
X-Requested-With header jQuery adds; no key/token). Dates: 2011-12-16..2013-04-30 (Kazakhstan 2011-2012 gaps,
2013 spring as extra) and 2013-09-01..2013-12-31 (overlap with Flashscore rows for a cross-check)."""
import sys, datetime, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import fetch
def days(a, b):
    d = datetime.date.fromisoformat(a)
    while d <= datetime.date.fromisoformat(b):
        yield d.isoformat(); d += datetime.timedelta(1)
ranges = [('2011-12-16', '2013-04-30'), ('2013-09-01', '2013-12-31')] if len(sys.argv) < 3 else [(sys.argv[1], sys.argv[2])]
for a, b in ranges:
    for d in days(a, b):
        r = fetch('shaiba', 'https://shaiba.kz/proligasy/ajax_get_games_by_date', data='date=' + d,
                  headers={'X-Requested-With': 'XMLHttpRequest'})
        print(d, 'OK' if r else 'FAIL', flush=True)
