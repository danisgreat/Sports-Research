#!/usr/bin/env python3
"""ice_hockey_r6 capture: Finland U20 SM-sarja (Nuorten SM-liiga) seasons 2011-12 and 2012-13.

Run with: python3 -I capture.py
Writes raw files under ~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r6/raw/<source_id>/ and appends one
receipt line per request to raw/receipts.csv. Cached files are never fetched again.
Plain User-Agent, sequential, >= 1.1 s between requests.

Sources
  hockeyarchives  www.hockeyarchives.info/FinjunYYYY.htm  (junior championships page per season; playoff results with
                  round date lists). 2012 and 2013 = the target seasons; 2014 and 2015 = only for measuring accuracy
                  against the federation rows already admitted by ice_hockey_r5.
  hpk             hpk.fi WordPress REST API (club site of HPK; A-Nuoret game previews/reports Dec 2011 - Apr 2013).
                  Cross-check only.
  ihw             internationalhockeywiki.com season pages (playoff scores without dates). Cross-check only.
Probes (evidence for still_open.csv, results in NOTES.md): scores24.live, oddsportal, betexplorer, tulospalvelu.leijonat.fi,
leijonat.fi, arquivo.pt CDX, index.commoncrawl.org, web.archive.org.
"""
import csv, hashlib, os, time, urllib.request, urllib.error, datetime

ROOT = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r6/raw')
UA = 'sports-research-gapfill/1.0'
_last = {}


def fetch(source_id, url, fname, headers=None):
    path = os.path.join(ROOT, source_id, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    host = url.split('/')[2]
    wait = 1.1 - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    h = {'User-Agent': UA}
    h.update(headers or {})
    status, data = None, b''
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60)
        status, data = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, data = e.code, e.read()
    except Exception as e:  # network error: record and continue
        status = 'ERR:' + type(e).__name__
    _last[host] = time.time()
    if status == 200:
        with open(path, 'wb') as f:
            f.write(data)
    rec = os.path.join(ROOT, 'receipts.csv')
    new = not os.path.exists(rec)
    with open(rec, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['retrieved_utc', 'source_id', 'url', 'status', 'bytes', 'sha256', 'file'])
        w.writerow([datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'), source_id, url, status, len(data),
                    hashlib.sha256(data).hexdigest(), os.path.relpath(path, ROOT) if status == 200 else ''])
    return path if status == 200 else None


if __name__ == '__main__':
    for y in (2012, 2013, 2014, 2015):
        fetch('hockeyarchives', 'https://www.hockeyarchives.info/Finjun%d.htm' % y, 'Finjun%d.htm' % y)
    for s in ('2011%E2%80%9312', '2012%E2%80%9313'):
        fetch('ihw', 'https://www.internationalhockeywiki.com/ihw/index.php/%s_Jr._A_SM-Liiga_season' % s,
              'jra_%s.html' % s)
    for p in range(1, 6):
        fetch('hpk', 'https://hpk.fi/wp-json/wp/v2/posts?before=2013-05-01T00:00:00&after=2011-12-01T00:00:00'
              '&per_page=100&page=%d&_fields=id,date,link,title,content' % p, 'posts_p%d.json' % p)
