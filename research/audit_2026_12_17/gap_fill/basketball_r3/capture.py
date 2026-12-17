#!/usr/bin/env python3
"""Basketball gap-fill, third pass. Re-runnable; every response is cached in raw/ and never refetched.
Host used: en.wikipedia.org, article wikitext only, as /wiki/<title>?action=raw (robots.txt disallows /w/ and /api/
for generic agents; neither is requested). site.api.espn.com is NOT used (robots.txt answers 403; RULES_UNKNOWN).
Manners: one request at a time, at most one every 3 s, User-Agent sports-research-gapfill/1.0.
On a 429: wait 10 minutes once, then continue at one request per 6 s; a second 429 stops Wikipedia for good.
Order used on 17 December 2026: crawl, follow, titles extra_titles.txt, follow. 728 requests, no 429.
Usage: python3 capture.py crawl            (page plan + discovered sub-pages)
       python3 capture.py follow           (transcluded / main-article playoff and qualifying pages of cached pages)
       python3 capture.py titles <file>    (one title per line)
"""
import csv, hashlib, os, re, sys, time, urllib.parse, urllib.request, urllib.error, datetime
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r3')
RAW = os.path.join(PRIV, 'raw', 'wikipedia_raw')
UA = 'sports-research-gapfill/1.0'
RECEIPTS = os.path.join(PRIV, 'receipts.csv')
STATE = os.path.join(PRIV, 'wiki_429_state.txt')   # '', 'ONE', 'STOP'
gap = 3.0
_last = 0.0

def state():
    return open(STATE).read().strip() if os.path.exists(STATE) else ''

def receipt(url, path, status, body):
    new = not os.path.exists(RECEIPTS)
    with open(RECEIPTS, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['source_id', 'url', 'file', 'http_status', 'bytes', 'sha256', 'retrieved_utc'])
        w.writerow(['wikipedia_raw', url, os.path.relpath(path, PRIV), status, len(body),
                    hashlib.sha256(body).hexdigest(),
                    datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])

def fname(title):
    return urllib.parse.quote(title.replace(' ', '_'), safe='') + '.wiki'

def fetch(title):
    """Return wikitext (str) or None. Cached; 404 cached as .err."""
    global gap, _last
    title = title.strip().replace('_', ' ')
    title = title[:1].upper() + title[1:]
    path = os.path.join(RAW, fname(title))
    if os.path.exists(path):
        return open(path, 'rb').read().decode('utf-8', 'replace')
    if os.path.exists(path + '.err'):
        return None
    if state() == 'STOP':
        return None
    if state() == 'ONE':
        gap = 6.0
    os.makedirs(RAW, exist_ok=True)
    url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_'), safe="()',:!*") + '?action=raw'
    for attempt in (1, 2):
        wait = gap - (time.time() - _last)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read(); status = r.status
            _last = time.time()
            open(path, 'wb').write(body)
            receipt(url, path, status, body)
            return body.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            _last = time.time()
            if e.code == 429:
                receipt(url, path + '.429', 429, b'')
                if state() == '':
                    open(STATE, 'w').write('ONE')
                    print('429: waiting 10 minutes once, then 6 s spacing', flush=True)
                    time.sleep(600); gap = 6.0
                    continue
                open(STATE, 'w').write('STOP')
                print('STOP: second 429, Wikipedia dropped', flush=True)
                return None
            if e.code == 403:
                open(STATE, 'w').write('STOP')
                print('STOP: 403', url, flush=True)
                return None
            open(path + '.err', 'w').write(str(e.code))
            receipt(url, path + '.err', e.code, b'')
            return None
        except Exception as e:
            _last = time.time()
            print('ERR', title, repr(e)[:100], flush=True)
            return None
    return None

REDIR = re.compile(r'^\s*#REDIRECT\s*\[\[([^\]|#]+)', re.I)
def get(title):
    """fetch, following up to 2 redirects. Returns (final_title, text) or (title, None)."""
    for _ in range(3):
        t = fetch(title)
        if t is None:
            return title, None
        m = REDIR.match(t)
        if not m:
            return title, t
        title = m.group(1).strip()
    return title, None

def seasons(a, b):
    return ['%d\u2013%02d' % (y, (y + 1) % 100) for y in range(a, b + 1)]

def plan():
    P = []  # (group, title)
    S = seasons
    for s in S(2011, 2026): P.append(('bbl', s + ' Basketball Bundesliga'))
    for s in S(2011, 2019): P.append(('acb', s + ' ACB season'))
    for y in range(2012, 2021): P.append(('acb', '%d ACB Playoffs' % y))
    for s in S(2011, 2020):
        P.append(('lba', s + ' Lega Basket Serie A')); P.append(('lba', s + ' LBA season'))
    for s in S(2011, 2020): P.append(('greece', s + ' Greek Basket League'))
    for s in S(2011, 2016): P.append(('aba', s + ' ABA League'))
    for s in S(2017, 2026): P.append(('aba', s + ' ABA League First Division'))
    for s in S(2011, 2026): P.append(('elw', s + ' EuroLeague Women'))
    for y in (2019, 2023, 2027):
        for z in ('Africa', 'Asia', 'Europe'):
            P.append(('fiba_wcq', '%d FIBA Basketball World Cup qualification (%s)' % (y, z)))
        P.append(('fiba_wcq', '%d FIBA Basketball World Cup qualification' % y))
    P.append(('wwc', '2014 FIBA World Championship for Women'))
    for y in (2018, 2022): P.append(('wwc', "%d FIBA Women's Basketball World Cup" % y))
    for y in (2021, 2025, 2029):
        P.append(('asia_preq', '%d FIBA Asia Cup qualification' % y))
        P.append(('asia_preq', '%d FIBA Asia Cup Pre-Qualifiers' % y))
    for s in S(2016, 2026):
        P.append(('bcl', s + ' Basketball Champions League'))
        P.append(('bcl', s + ' Basketball Champions League qualifying rounds'))
    for s in S(2011, 2026):
        P.append(('korisliiga', s + ' Korisliiga season'))
        P.append(('lkl', s + ' LKL season'))
        P.append(('nkl', s + ' NKL season'))
    for s in S(2011, 2015):
        P.append(('israel', s + ' Israeli Basketball Super League'))
        P.append(('israel', s + ' Israeli Basketball Premier League'))
    P.append(('bleague', 'B.League'))
    for s in S(2011, 2026): P.append(('lnbp', s + ' LNBP season'))
    for y in range(2020, 2027): P.append(('lnbp', '%d LNBP season' % y))
    for y in range(2012, 2027): P.append(('china_nbl', '%d National Basketball League (China) season' % y))
    P.append(('china_nbl', 'National Basketball League (China)'))
    for y in range(2012, 2027): P.append(('pba', "%d PBA Governors' Cup" % y))
    for s in ('2011\u201312', '2022\u201323', '2023\u201324', '2024\u201325', '2025\u201326'):
        P.append(('pba', s + " PBA Governors' Cup"))
    for s in S(2011, 2019) + ['2020'] + S(2021, 2026): P.append(('wnbl', s + ' WNBL season'))
    for y in (2014, 2022, 2026): P.append(('asian_games', "Basketball at the %d Asian Games \u2013 Men's tournament" % y))
    P.append(('nba_cup', 'NBA Cup'))
    for s in S(2020, 2024): P.append(('nba_season', s + ' NBA season'))
    return P

KEY = {'bbl': ['Bundesliga'], 'acb': ['ACB'], 'lba': ['Lega Basket', 'LBA', 'Serie A'], 'greece': ['Greek Basket'],
       'aba': ['ABA'], 'elw': ['EuroLeague Women'], 'fiba_wcq': ['World Cup'], 'wwc': ['World Cup', 'World Championship'],
       'asia_preq': ['Asia Cup'], 'bcl': ['Champions League'], 'korisliiga': ['Korisliiga'], 'lkl': ['LKL'],
       'nkl': ['NKL'], 'israel': ['Israeli'], 'lnbp': ['LNBP'], 'china_nbl': ['National Basketball League'],
       'pba': ['Governors'], 'wnbl': ['WNBL'], 'asian_games': ['Asian Games'], 'nba_season': [' season']}
LINK = re.compile(r'\[\[([^\]|#]+)|\{\{\s*:([^}|]+)|\{\{\s*(?:main|see also|further|details)\s*\|([^}]+)\}\}', re.I)
YEAR = re.compile(r'(?:19|20)\d\d(?:[\u2013-]\d\d)?')

def subs(group, title, text):
    out, seen = [], set()
    ty = set(YEAR.findall(title))
    for m in LINK.finditer(text):
        cands = [m.group(1) or m.group(2)] if (m.group(1) or m.group(2)) else m.group(3).split('|')
        for t in cands:
            t = t.strip().replace('_', ' ')
            if not t or t in seen or t == title or '=' in t or ':' in t[:12]:
                continue
            seen.add(t)
            if not (set(YEAR.findall(t)) & ty) or not any(k in t for k in KEY.get(group, [])):
                continue
            if group == 'nba_season':
                if not t.endswith(' season') or any(x in t for x in ('NBA', 'League', 'WNBA', 'basketball', 'NHL', 'NFL')):
                    continue
            if group == 'wwc' and ('squads' in t or 'qualif' in t.lower()):
                continue
            if group == 'asian_games' and "Men" not in t:
                continue
            if any(x in t.lower() for x in ('squads', 'rosters', 'all-star', 'draft', 'cup final four', 'supercup',
                                             'statistics', 'transactions', 'awards', 'women' if group not in ('elw', 'wwc') else '\x00')):
                continue
            out.append(t)
    return out

def crawl():
    idx = os.path.join(PRIV, 'wiki_index.csv')
    rows, done = [], set()
    def visit(group, main, title, depth):
        if title in done or state() == 'STOP':
            return
        done.add(title)
        ft, txt = get(title)
        done.add(ft)
        rows.append([group, main, title, ft, depth, 'OK' if txt else 'MISSING'])
        print(group, depth, title, '->', ft if ft != title else '', 'OK' if txt else 'MISSING', flush=True)
        if txt and depth < 2:
            for t in subs(group, ft, txt):
                visit(group, main, t, depth + 1)
    for group, title in plan():
        visit(group, title, title, 0)
    with open(idx, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['group', 'main', 'title', 'final_title', 'depth', 'status']); w.writerows(rows)

FOLLOW = re.compile(r'\{\{\s*:([^}|]+)|\{\{\s*(?:main|main article|see also|further|details)\s*\|([^}]+)\}\}', re.I)
FOLLOW_KEY = re.compile(r'[Pp]layoffs|[Pp]lay-offs|Finals?\b|qualif|Qualif|regular season|Regular Season|Play-ins|[Gg]roup [A-P]\b|[Ss]econd round|[Ff]irst round|[Kk]nockout|final round')
FOLLOW_NOT = re.compile(r'Basketball Champions League|Basketball World Cup Group|NBA|WNBA|EuroLeague(?! Women)|EuroCup|Cup Final|Supercup|All-Star|squads|rosters|Draft|NCAA|Olympic|women|Women(?!.*(EuroLeague Women|World Cup))|Second Division|Junior|WABA|Greek Basketball Cup|D-League|Commissioner|Philippine Cup|AfroBasket \\d|EuroBasket|Americas|Oceania', re.I)
def follow():
    """Fetch pages that cached pages transclude or name as their main article (playoff, final and qualifying pages)."""
    import glob
    for rnd in range(3):
        todo = []
        for f in sorted(glob.glob(os.path.join(RAW, '*.wiki'))):
            src = urllib.parse.unquote(os.path.basename(f)[:-5]).replace('_', ' ')
            if FOLLOW_NOT.search(src) and 'EuroLeague Women' not in src and 'World Cup' not in src:
                continue
            txt = open(f, encoding='utf-8', errors='replace').read()
            for m in re.finditer(r'\{\{\s*((?:19|20)\d\d[^|{}]*? matches)\s*\|', txt):
                t = 'Template:' + m.group(1).strip()
                p = os.path.join(RAW, fname(t))
                if not os.path.exists(p) and not os.path.exists(p + '.err') and t not in todo:
                    todo.append(t)
            for m in FOLLOW.finditer(txt):
                for t in ([m.group(1)] if m.group(1) else m.group(2).split('|')):
                    t = t.strip().replace('_', ' ').split('#')[0]
                    if not t or '=' in t or ':' in t[:10] or not YEAR.search(t) or not FOLLOW_KEY.search(t):
                        continue
                    if FOLLOW_NOT.search(t) and 'EuroLeague Women' not in t and "Women's Basketball World Cup" not in t:
                        continue
                    t = t[:1].upper() + t[1:]
                    p = os.path.join(RAW, fname(t))
                    if not os.path.exists(p) and not os.path.exists(p + '.err') and t not in todo:
                        todo.append(t)
        print('follow round', rnd, len(todo), flush=True)
        if not todo or state() == 'STOP':
            break
        for t in todo:
            ft, txt = get(t)
            print('follow', t, '->', ft if ft != t else '', 'OK' if txt else 'MISSING', flush=True)

if __name__ == '__main__':
    if sys.argv[1] == 'follow':
        follow()
    elif sys.argv[1] == 'crawl':
        crawl()
    elif sys.argv[1] == 'titles':
        for line in open(sys.argv[2], encoding='utf-8'):
            t = line.strip()
            if t and not t.startswith('#'):
                ft, txt = get(t)
                print('OK ' if txt else 'MISSING', t, '->', ft, flush=True)
