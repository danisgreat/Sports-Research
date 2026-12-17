#!/usr/bin/env python3
"""Cached polite fetcher for ice_hockey_r5. Usage: fetch.py <source_id> <url> [<url>...]
Caches each response under raw/<source_id>/<sha1(url)>.<ext>, appends receipts.csv. >=1.1 s between requests per host."""
import sys, os, hashlib, time, csv, urllib.request, urllib.error, datetime
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r5/raw')
UA = 'sports-research-gapfill/1.0'
_last = {}
def path_for(src, url):
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    return os.path.join(RAW, src, h + '.html')
def fetch(src, url, data=None, force=False, headers=None):
    p = path_for(src, url + ('' if data is None else '#POST#' + data))
    if os.path.exists(p) and not force:
        return open(p, 'rb').read()
    host = url.split('/')[2]
    w = 1.1 - (time.time() - _last.get(host, 0))
    if w > 0: time.sleep(w)
    req = urllib.request.Request(url, headers={'User-Agent': UA}, data=data.encode() if data else None)
    if data: req.add_header('Content-Type', 'application/x-www-form-urlencoded')
    for k, v in (headers or {}).items(): req.add_header(k, v)
    status = 0; body = b''
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                status = r.status; body = r.read(); break
        except urllib.error.HTTPError as e:
            status = e.code; body = e.read(); break
        except Exception as e:
            status = -1; body = str(e).encode(); time.sleep(3)
    _last[host] = time.time()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    rec = os.path.join(RAW, 'receipts.csv'); new = not os.path.exists(rec)
    with open(rec, 'a', newline='') as f:
        w_ = csv.writer(f)
        if new: w_.writerow(['source_id', 'url', 'post', 'status', 'bytes', 'sha256', 'file', 'retrieved_utc'])
        w_.writerow([src, url, data or '', status, len(body), hashlib.sha256(body).hexdigest(), os.path.relpath(p, RAW),
                     datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])
    if status == 200:
        open(p, 'wb').write(body)
    return body if status == 200 else None
if __name__ == '__main__':
    src = sys.argv[1]
    for u in sys.argv[2:]:
        b = fetch(src, u)
        print(u, 'OK' if b else 'FAIL', len(b or b''), path_for(src, u))
