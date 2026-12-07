"""Polite single-connection fetcher for www.foxsports.com (rule 5/6).
One process-wide lock (fcntl) so only one request is in flight across all my scripts; >=1.5 s between requests.
Raw bodies are stored gzipped in raw/; never printed."""
import urllib.request, urllib.error, gzip, hashlib, time, os, csv, fcntl, datetime, zlib
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = BASE + '/raw'; REC = BASE + '/RECEIPTS.csv'; LOCK = BASE + '/state/fox.lock'; LAST = BASE + '/state/last_request'
UA = 'Mozilla/5.0 (research data download)'
GAP = 1.6
RAW_CAP = 4 * 1024**3
FIELDS = ['url','retrieved_at','http_status','bytes','sha256','raw_path','kind']
class Stop(Exception): pass
def raw_size():
    p = BASE + '/state/raw_bytes'
    try: return int(open(p).read())
    except Exception: return 0
def add_raw(n):
    p = BASE + '/state/raw_bytes'; open(p,'w').write(str(raw_size()+n))
def fetch(url, kind, name, keep=None, gap=None):
    """Returns (status, body_bytes). Writes raw gz + receipt."""
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    with open(LOCK, 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try: last = float(open(LAST).read())
        except Exception: last = 0
        wait = last + (gap or GAP) - time.time()
        if wait > 0: time.sleep(wait)
        st = None; body = b''; err = ''
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
                with urllib.request.urlopen(req, timeout=90) as r:
                    st = r.status; body = r.read()
                    if r.headers.get('Content-Encoding') == 'gzip': body = gzip.decompress(body)
                break
            except urllib.error.HTTPError as e:
                st = e.code; body = b''
                if st in (403, 429):
                    open(LAST,'w').write(str(time.time()))
                    _receipt(url, st, body, '', kind)
                    raise Stop(f'HTTP {st} on {url}')
                if st >= 500 and attempt < 2: time.sleep(10); continue
                break
            except Exception as e:
                st = 'ERR:' + type(e).__name__; err = str(e)[:100]
                if attempt < 2: time.sleep(15); continue
            finally:
                open(LAST,'w').write(str(time.time()))
        path = ''
        if body and (keep is None or keep(body)):
            d = f'{RAW}/{kind}'; os.makedirs(d, exist_ok=True)
            gz = gzip.compress(body, 6)
            if raw_size() + len(gz) <= RAW_CAP:
                path = f'{d}/{name}.html.gz'; open(path, 'wb').write(gz); add_raw(len(gz))
            else:
                path = 'HASH_ONLY'
        _receipt(url, st, body, path, kind)
        return st, body
def _receipt(url, st, body, path, kind):
    new = not os.path.exists(REC)
    with open(REC, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new: w.writeheader()
        w.writerow(dict(url=url, retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                        http_status=st, bytes=len(body), sha256=hashlib.sha256(body).hexdigest() if body else '',
                        raw_path=os.path.relpath(path, BASE) if path and path!='HASH_ONLY' else path, kind=kind))
def load_raw(relpath):
    return gzip.decompress(open(BASE + '/' + relpath, 'rb').read()).decode('utf-8', 'replace')
