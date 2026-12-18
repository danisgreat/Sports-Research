#!/usr/bin/env python3
"""Basketball gap-fill, second pass (original/secondary sources). Re-runnable; every response cached in raw/.
Hosts used: api-live.euroleague.net (original, robots.txt = 404, nothing disallowed) and en.wikipedia.org
(/wiki/<title> article pages only; robots.txt disallows /w/ and /api/ for generic agents).
site.api.espn.com is NOT used: its robots.txt answers 403 Access Denied.
Usage: python3 capture.py euroleague | crawl | wiki <titles-file> | wikione <title>
"""
import csv, hashlib, json, os, sys, time, urllib.parse, urllib.request, urllib.error, datetime
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r2')
RAW = os.path.join(PRIV, 'raw')
UA = 'sports-research-gapfill/1.0'
GAP = 0.6
_last = {}
RECEIPTS = os.path.join(PRIV, 'receipts.csv')

def receipt(source_id, url, path, status, body):
    new = not os.path.exists(RECEIPTS)
    with open(RECEIPTS, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['source_id', 'url', 'file', 'http_status', 'bytes', 'sha256', 'retrieved_utc'])
        w.writerow([source_id, url, os.path.relpath(path, PRIV), status, len(body),
                    hashlib.sha256(body).hexdigest(),
                    datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])

def fetch(source_id, url, relpath):
    """Return bytes or None (cached 404 etc. as .err). Never refetches."""
    path = os.path.join(RAW, source_id, relpath)
    if os.path.exists(path):
        return open(path, 'rb').read()
    if os.path.exists(path + '.err'):
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    host = urllib.parse.urlsplit(url).netloc
    wait = GAP - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read(); status = r.status
    except urllib.error.HTTPError as e:
        _last[host] = time.time()
        if e.code in (403, 429):
            print('STOP: host refused', host, e.code, url); sys.exit(2)
        open(path + '.err', 'w').write(str(e.code))
        receipt(source_id, url, path + '.err', e.code, b'')
        return None
    _last[host] = time.time()
    open(path, 'wb').write(body)
    receipt(source_id, url, path, status, body)
    return body

def euroleague():
    for comp, last in (('E', 2026), ('U', 2026)):
        for y in range(2011, last + 1):
            off = 0
            while True:
                url = ('https://api-live.euroleague.net/v2/competitions/%s/seasons/%s%d/games?limit=200&offset=%d'
                       % (comp, comp, y, off))
                b = fetch('euroleague_api', url, '%s%d_off%04d.json' % (comp, y, off))
                if b is None:
                    break
                d = json.loads(b)
                n = len(d.get('data', []))
                tot = d.get('total', 0)
                print(comp, y, off, n, tot, flush=True)
                off += 200
                if n == 0 or off >= tot:
                    break

def wiki_file(title):
    return urllib.parse.quote(title.replace(' ', '_'), safe='') + '.html'

def wiki(title):
    t = title.replace(' ', '_')
    url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t, safe="()',:!*")
    return fetch('wikipedia', url, wiki_file(title))

# ---------------------------------------------------------------- Wikipedia page plan
import re, html as _html
def seasons(a, b):
    return ['%d\u2013%02d' % (y, (y + 1) % 100) for y in range(a, b + 1)]

def main_pages():
    P = []  # (group, title)
    for s in seasons(2011, 2024): P.append(('nba_season', s + ' NBA season'))
    for t in ('2023 NBA In-Season Tournament', '2024 NBA Cup', '2025 NBA Cup', '2026 NBA Cup'): P.append(('nba_cup', t))
    for y in range(2012, 2021): P.append(('wnba_po', '%d WNBA playoffs' % y))
    for s in seasons(2011, 2019):
        for team in ("Duke Blue Devils", "Kansas Jayhawks", "Kentucky Wildcats", "North Carolina Tar Heels"):
            P.append(('ncaa_team', "%s %s men's basketball team" % (s, team)))
    for s in seasons(2011, 2019): P.append(('nbl', s + ' NBL season'))
    for s in seasons(2011, 2019) + ['2020'] + seasons(2021, 2026): P.append(('wnbl', s + ' WNBL season'))
    for s in seasons(2011, 2026): P.append(('elw', s + ' EuroLeague Women'))
    for y in (2019, 2023, 2027):
        for z in ('Africa', 'Asia', 'Europe'):
            P.append(('fiba_wcq', '%d FIBA Basketball World Cup qualification (%s)' % (y, z)))
    for t in ('2021 FIBA Asia Cup qualification', '2025 FIBA Asia Cup qualification', '2029 FIBA Asia Cup qualification',
              '2021 FIBA Asia Cup Pre-Qualifiers', '2025 FIBA Asia Cup Pre-Qualifiers', '2029 FIBA Asia Cup Pre-Qualifiers'):
        P.append(('asia_preq', t))
    for y in (2014, 2018, 2022, 2026): P.append(('asian_games', "Basketball at the %d Asian Games \u2013 Men's tournament" % y))
    P.append(('wwc', '2014 FIBA World Championship for Women'))
    for y in (2018, 2022, 2026): P.append(('wwc', "%d FIBA Women's Basketball World Cup" % y))
    for s in seasons(2016, 2026): P.append(('bcl', s + ' Basketball Champions League'))
    for s in seasons(2011, 2016): P.append(('aba', s + ' ABA League'))
    for s in seasons(2017, 2026): P.append(('aba', s + ' ABA League First Division'))
    for s in seasons(2011, 2026):
        P.append(('bbl', s + ' Basketball Bundesliga'))
        P.append(('lkl', s + ' LKL season'))
        P.append(('nkl', s + ' NKL season'))
        P.append(('korisliiga', s + ' Korisliiga season'))
        P.append(('lnbp', s + ' LNBP season'))
        P.append(('israel', s + ' Israeli Basketball Premier League'))
        P.append(('israel', s + ' Israeli Basketball Super League'))
    for s in seasons(2011, 2020):
        P.append(('greece', s + ' Greek Basket League'))
        P.append(('lba', s + ' LBA season'))
        P.append(('lba', s + ' Lega Basket Serie A'))
    for s in seasons(2011, 2019): P.append(('acb', s + ' ACB season'))
    for y in range(2012, 2027): P.append(('pba', "%d PBA Governors' Cup" % y))
    for s in ('2019', '2021', '2022\u201323', '2023\u201324', '2024', '2024\u201325', '2025\u201326'):
        P.append(('pba', s + " PBA Governors' Cup"))
    for y in range(2012, 2027): P.append(('china_nbl', '%d National Basketball League (China) season' % y))
    return P

LINK = re.compile(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"')
def sub_titles(group, title, body):
    out = []
    seen = set()
    for m in LINK.finditer(body.decode('utf-8', 'replace')):
        t = urllib.parse.unquote(_html.unescape(m.group(1))).replace('_', ' ')
        if t in seen or t == title or ':' in t.split(' ')[0]:
            continue
        seen.add(t)
        if group == 'nba_season':
            s = title.split(' ')[0]
            if t.startswith(s + ' ') and t.endswith(' season') and 'NBA' not in t and 'League' not in t \
               and 'Euro' not in t and 'WNBA' not in t and 'basketball' not in t.lower():
                out.append(t)
        elif group == 'fiba_wcq':
            if 'FIBA Basketball World Cup' in t and 'ualif' in t and t[:4] == title[:4]:
                out.append(t)
        elif group == 'asia_preq':
            if 'FIBA Asia Cup' in t and ('re-' in t or 'ualif' in t) and t[:4] == title[:4]:
                out.append(t)
        elif group == 'pba':
            if t.startswith(title):
                out.append(t)
        elif group in ('ncaa_team', 'wnba_po', 'nba_cup'):
            pass
        else:
            if t.startswith(title + ' ') or t.startswith(title + ':'):
                out.append(t)
    return out

def crawl():
    idx = os.path.join(PRIV, 'wiki_index.csv')
    rows = []
    for group, title in main_pages():
        b = wiki(title)
        rows.append([group, title, title, 'main', 'OK' if b else '404'])
        print(group, title, 'OK' if b else '404', flush=True)
        if not b:
            continue
        for t in sub_titles(group, title, b):
            sb = wiki(t)
            rows.append([group, title, t, 'sub', 'OK' if sb else '404'])
            print('   sub', t, 'OK' if sb else '404', flush=True)
            if sb and group in ('fiba_wcq', 'asia_preq'):
                for t2 in sub_titles(group, t, sb):
                    if not any(r[2] == t2 for r in rows):
                        s2 = wiki(t2)
                        rows.append([group, title, t2, 'sub2', 'OK' if s2 else '404'])
    with open(idx, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['group', 'main', 'title', 'kind', 'status']); w.writerows(rows)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'euroleague':
        euroleague()
    elif cmd == 'wiki':
        for line in open(sys.argv[2], encoding='utf-8'):
            t = line.strip()
            if t and not t.startswith('#'):
                b = wiki(t)
                print('OK ' if b else '404', t, flush=True)
    elif cmd == 'crawl':
        crawl()
    elif cmd == 'wikione':
        b = wiki(sys.argv[2]); print(len(b) if b else None)
