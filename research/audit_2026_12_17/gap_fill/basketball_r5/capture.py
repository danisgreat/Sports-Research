#!/usr/bin/env python3
"""Cached polite fetcher for basketball_r5. Usage: capture.py <source_id> <url> [<url>...]
Caches each response under raw/<source_id>/<sha1(url)>.html and appends a receipt line to raw/receipts.csv.
Already-cached URLs are never re-fetched. <=1 request/second per host, plain UA."""
import sys, os, hashlib, time, urllib.request, urllib.parse, csv, datetime
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5/raw')
UA = 'sports-research-gapfill/1.0'
_last = {}
def path_for(sid, url):
    return os.path.join(RAW, sid, hashlib.sha1(url.encode()).hexdigest() + '.html')
def fetch(sid, url, timeout=40):
    p = path_for(sid, url)
    if os.path.exists(p):
        return open(p, 'rb').read(), 'CACHED'
    host = urllib.parse.urlsplit(url).netloc
    dt = time.time() - _last.get(host, 0)
    if dt < 1.1: time.sleep(1.1 - dt)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(); code = r.status
    except urllib.error.HTTPError as e:
        data = e.read() or b''; code = e.code
    except Exception as e:
        data = b''; code = 'ERR:' + type(e).__name__
    _last[host] = time.time()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if code == 200:
        open(p, 'wb').write(data)
    with open(os.path.join(RAW, 'receipts.csv'), 'a', newline='') as f:
        csv.writer(f).writerow([datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds') + 'Z', sid, url, code, len(data),
                                hashlib.sha256(data).hexdigest(), os.path.basename(p) if code == 200 else ''])
    return data, code
if __name__ == '__main__' and len(sys.argv) > 2 and sys.argv[1] not in ('cba', 'radioalgerie', 'genius'):
    sid = sys.argv[1]
    for u in sys.argv[2:]:
        d, c = fetch(sid, u)
        print(c, len(d), path_for(sid, u), u)

# ---- CBA datahub (official Chinese Basketball Association site) crawl for NBL, competitionId=58 ----
def crawl_cba():
    import json
    base = 'https://www.cba.net.cn/datahub/cbamatch/games/'
    d, _ = fetch('cba_datahub', base + 'matchmenusschedule?competitionId=58&seasonId=2285&phaseId=30199')
    seasons = json.loads(d)['data']['seasons']
    for s in seasons:
        sid = s['seasonId']
        pd, c = fetch('cba_datahub', base + f'phasemenus?seasonId={sid}')
        for ph in (json.loads(pd).get('data') or []):
            u = base + f"matchschedules?competitionId=58&seasonId={sid}&phaseId={ph['phaseId']}&roundId=&teamId="
            g, c = fetch('cba_datahub', u)
            print(s['seasonYear'], ph['phaseName'], c, len(g))
if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'cba':
    crawl_cba()

# ---- Radio Algerie (news.radioalgerie.dz) Super Division tag listing + articles ----
def crawl_radioalgerie(max_pages=60):
    import re
    nodes = {}
    for p in range(0, max_pages):
        u = 'https://news.radioalgerie.dz/fr/blog/tags/super-division' + (f'?page={p}' if p else '')
        d, c = fetch('radioalgerie', u)
        found = re.findall(r'href="/fr/node/(\d+)"[^>]*>([^<]{5,200})', d.decode('utf-8', 'replace'))
        new = [n for n, _ in found if n not in nodes]
        for n, t in found: nodes.setdefault(n, t)
        print('page', p, c, len(found), len(new))
        if not new: break
    for n in sorted(nodes, key=int):
        fetch('radioalgerie', f'https://news.radioalgerie.dz/fr/node/{n}')
    import json
    open(os.path.join(RAW, 'radioalgerie_nodes.json'), 'w').write(json.dumps(nodes, ensure_ascii=False, indent=0))
    print('nodes', len(nodes))
if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'radioalgerie':
    crawl_radioalgerie()

# ---- Genius Sports hosted pages of the Algerian federation (FABB), men's top division ----
GENIUS_FABB = {41620: 'Championnat Super Division', 49813: 'Super Division'}
def genius_urls():
    for c, ph in GENIUS_FABB.items():
        for pool in (-1, 0, 1, 2, 3, 4):
            for mt in ('REGULAR', 'FINALS'):
                yield c, f'https://hosted.dcd.shared.geniussports.com/FABB/en/competition/{c}/schedule?phaseName={urllib.parse.quote(ph)}&poolNumber={pool}&matchType={mt}&roundNumber=-1&'
def crawl_genius():
    for c, u in genius_urls():
        d, code = fetch('genius_fabb', u)
        print(c, code, len(d), d.count(b'/match/'), u[-80:])
if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'genius':
    crawl_genius()
