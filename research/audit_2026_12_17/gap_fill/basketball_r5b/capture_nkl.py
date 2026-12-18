#!/usr/bin/env python3
"""Capture nkl.lt schedule pages (the page embeds the season's games as JSON). Season label N = season N/N+1.
Seasons 2011-2015 fill the gap; 2016 and 2024 are fetched only to cross-check against the earlier Flashscore pass."""
import os, sys, time, hashlib, urllib.request, datetime, csv
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5b/raw/nkl')
UA = 'sports-research-gapfill/1.0'
os.makedirs(RAW, exist_ok=True)
REC = os.path.join(RAW, 'receipts.csv')
def get(url, fn):
    path = os.path.join(RAW, fn)
    if os.path.exists(path) and os.path.getsize(path) > 0: return
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        b = r.read(); st = r.status
    open(path, 'wb').write(b)
    new = not os.path.exists(REC)
    with open(REC, 'a', newline='') as f:
        w = csv.writer(f)
        if new: w.writerow(['url','file','bytes','sha256','retrieved_utc','status'])
        w.writerow([url, fn, len(b), hashlib.sha256(b).hexdigest(), datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), st])
    time.sleep(5)
for s in [int(a) for a in sys.argv[1:]] or [2011, 2012, 2013, 2014, 2015, 2016, 2024]:
    get(f'https://nkl.lt/nkl-tvarkarastis/?season={s}', f'tvarkarastis_season{s}.html'); print(s)
