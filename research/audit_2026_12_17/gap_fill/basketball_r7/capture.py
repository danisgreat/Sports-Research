#!/usr/bin/env python3
"""basketball_r7 capture: cached, polite fetcher. Run with python3 -I capture.py <step>.
Every response is cached under raw/<source_id>/ and logged in raw/receipts.csv. Cached files are never re-fetched.
Steps:
  bfi_cat11   basket.fi WordPress REST, category 11 'Miesten I divisioona A', all posts 2011-12..2020-06 (with content)
  bfi_search  basket.fi WordPress REST searches (terms in SEARCHES) 2011-12..2020-06
  get <source_id> <url>   fetch one URL into the cache
"""
import csv, hashlib, os, sys, time, urllib.request, datetime, json
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r7')
RAW = os.path.join(PRIV, 'raw'); UA = 'sports-research-gapfill/1.0'
_last = {}
def fname(url):
    return hashlib.sha1(url.encode()).hexdigest()[:16]
def get(source_id, url, ext='.html', pause=1.1):
    d = os.path.join(RAW, source_id); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, fname(url) + ext)
    if os.path.exists(p):
        return open(p, 'rb').read()
    host = url.split('/')[2]
    w = pause - (time.time() - _last.get(host, 0))
    if w > 0: time.sleep(w)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read(); status = r.status; hdr = dict(r.headers)
    except urllib.error.HTTPError as e:
        body = e.read(); status = e.code; hdr = dict(e.headers)
    _last[host] = time.time()
    if status == 200:
        open(p, 'wb').write(body)
        if 'X-WP-TotalPages' in hdr or 'x-wp-totalpages' in hdr:
            open(p + '.hdr', 'w').write(json.dumps({k: v for k, v in hdr.items() if k.lower().startswith('x-wp')}))
    rec = os.path.join(RAW, 'receipts.csv'); new = not os.path.exists(rec)
    with open(rec, 'a', newline='') as f:
        w_ = csv.writer(f)
        if new: w_.writerow(['retrieved_utc', 'source_id', 'url', 'status', 'bytes', 'sha256', 'file'])
        w_.writerow([datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), source_id, url, status, len(body),
                     hashlib.sha256(body).hexdigest(), os.path.relpath(p, PRIV) if status == 200 else ''])
    if status != 200:
        raise RuntimeError(f'{status} {url}')
    return body
WP = 'https://basket.fi/wp-json/wp/v2/posts?per_page=100&after=2011-12-01T00:00:00&before=2020-07-01T00:00:00&orderby=date&order=asc'
def wp_all(source_id, extra):
    page = 1; out = []
    while True:
        b = get(source_id, f'{WP}&{extra}&page={page}', '.json')
        js = json.loads(b); out += js
        hp = os.path.join(RAW, source_id, fname(f'{WP}&{extra}&page={page}') + '.json.hdr')
        tp = int(json.load(open(hp)).get('X-WP-TotalPages', json.load(open(hp)).get('x-wp-totalpages', 1))) if os.path.exists(hp) else None
        if len(js) < 100 or (tp and page >= tp): break
        page += 1
    return out
PENA_COMPS = ['4de55694-6a4d-557d-becd-0a22659d1a63',  # Miesten I divisioona A
              '46e3974a-05a5-58e3-8a1b-06fdf2b45346']  # Miesten I divisioona A, karsinnat (fetched for reference, not admitted)
SEARCHES = ['divari', 'I-divisioona', '1. divisioona', 'Divari A']
if __name__ == '__main__':
    step = sys.argv[1]
    if step == 'bfi_cat11':
        r = wp_all('bfi_wp', 'categories=11'); print(len(r))
    elif step == 'bfi_search':
        for s in SEARCHES:
            r = wp_all('bfi_wp', 'search=' + urllib.parse.quote(s)); print(s, len(r))
    elif step == 'pena':
        # Finnish Basketball Federation statistics service, served by basket.fi's own public REST proxy
        # (the same calls the site's 'Tulokset' widget makes; no key, no token).
        base = 'https://basket.fi/wp-json/basket/v1/pena-api/api/v1'
        get('pena', base + '/competitions', '.json')
        for comp in PENA_COMPS:
            seas = json.loads(get('pena', f'{base}/competitions/{comp}/seasons', '.json'))['seasons']
            for x in seas:
                if x['season_start_year'] and 2011 <= int(x['season_start_year']) <= 2020:
                    b = get('pena', f"{base}/competitions/{comp}/seasons/{x['season_public_id']}/games", '.json')
                    print(comp[:8], x['season_name'], json.loads(b)['count'])
                    get('pena', f"{base}/competitions/{comp}/seasons/{x['season_public_id']}/standings", '.json')
    elif step == 'us':
        # UrheiluSuomi.com local sports news network (robots: articles allowed). Article ids 12700-12930 = 14 Dec 2011 - ~8 Jan 2012
        lo, hi = int(sys.argv[2]), int(sys.argv[3])
        for i in range(lo, hi + 1):
            try: get('urheilusuomi', f'https://www.urheilusuomi.com/artikkeli.asp?id={i}')
            except Exception as e: print(i, e)
    elif step == 'us_teams':
        # team schedule pages, season kausiid=168 (2011-2012), for joukkueid lo..hi
        lo, hi = int(sys.argv[2]), int(sys.argv[3])
        import re
        for i in range(lo, hi + 1):
            try:
                b = get('urheilusuomi', f'https://www.urheilusuomi.com/otteluohjelma.asp?joukkueid={i}&kausiid=168').decode('utf-8', 'replace')
                m = re.search(r'<title>([^<]*)', b); print(i, m.group(1)[:80] if m else '')
            except Exception as e: print(i, e)
    elif step == 'get':
        print(len(get(sys.argv[2], sys.argv[3])))
