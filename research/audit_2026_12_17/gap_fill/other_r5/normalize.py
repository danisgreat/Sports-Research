#!/usr/bin/env python3
"""other_r5 normaliser (run with python3 -I). Reads only cached raw files, writes matches.csv,
coverage.csv, crosscheck.csv, conflicts.csv. Deterministic; no network.
Scopes: Baseball/CPBL (2012-2014 Taiwan Series from zh.wikipedia) and Tennis/UTR PTT Clemson Men
(scores24.live server-rendered pages; statshub.sportradar.com match pages as a cross-check)."""
import csv, json, os, re, sys, collections, hashlib
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r5')
REPO = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(PRIV, 'raw')
HDR = 'scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(',')

def s24_state(path):
    """Return the dehydrated react-query state embedded in a scores24 page (server-rendered HTML)."""
    t = open(path, encoding='utf8', errors='replace').read()
    k = 'window.__REACT_QUERY_STATE__=JSON.parse("'
    i = t.find(k)
    if i < 0: return []
    j = i + len(k); e = t.find('");\n', j)
    return json.loads(json.loads('"' + t[j:e] + '"'))['queries']

def q(state, qid):
    return [x for x in state if x['queryKey'][0].get('_id') == qid]

rows = []
# ---------------- Tennis / UTR PTT Clemson Men (scores24) ----------------
S24 = os.path.join(RAW, 'scores24')
STANDINGS = [  # file, event label (scores24 season), page URL
    ('men01_standings_season_2025.html', 'UTR PTT Clemson Men 01 2025', 'https://scores24.live/en/tennis/l-utr-ptt-clemson-men-01-/standings?season=2025'),
    ('l-utr-ptt-clemson-men-01-_standings.html', 'UTR PTT Clemson Men 01 2026', 'https://scores24.live/en/tennis/l-utr-ptt-clemson-men-01-/standings'),
    ('clemson02_standings.html', 'UTR PTT Clemson Men 02 2026', 'https://scores24.live/en/tennis/l-utr-ptt-clemson-men-02-/standings'),
]
OVERVIEW = [
    ('l-utr-ptt-clemson-men-01-.html', 'UTR PTT Clemson Men 01 2026', 'https://scores24.live/en/tennis/l-utr-ptt-clemson-men-01-'),
    ('clemson02_overview.html', 'UTR PTT Clemson Men 02 2026', 'https://scores24.live/en/tennis/l-utr-ptt-clemson-men-02-'),
]
MATCHPAGES = [('m-25-08-2026-weaver-vincent-singh-aryan-jit.html', 'UTR PTT Clemson Men 02 2026',
               'https://scores24.live/en/tennis/m-25-08-2026-weaver-vincent-singh-aryan-jit')]
tennis = {}   # slug -> row dict (first source wins; later duplicates compared)
tennis_dupe_conflicts = []
excluded = collections.Counter()

def tennis_row(m, season, stage, page, file):
    st = (m.get('status') or {}).get('name')
    if st not in ('ended', 'retired'):
        excluded[st] += 1; return None
    w = m.get('winner')
    if w not in (1, 2): excluded['no_winner'] += 1; return None
    sets = [s for s in m.get('resultScores') or [] if s['type'] not in ('Sets',)]
    rs = (m.get('resultScore') or '').split(':')
    if len(rs) != 2 or not all(x.isdigit() for x in rs): excluded['no_set_score'] += 1; return None
    a, b = int(rs[0]), int(rs[1])
    t1, t2 = m['teams'][0]['name'], m['teams'][1]['name']
    win, lose, ws, ls = (t1, t2, a, b) if w == 1 else (t2, t1, b, a)
    def flip(v):
        x, y = v.split(':'); return f'{x}-{y}' if w == 1 else f'{y}-{x}'
    score = ' '.join(flip(s['value']) for s in sets)
    if st == 'retired': score += ' ret.'
    start = m['matchDate']
    return dict(scope='Tennis/UTR PTT Clemson Men', sport='Tennis', season=season, date=start[:10],
                home=win, away=lose, home_score=ws, away_score=ls, neutral='', stage=stage,
                endpoint='MATCH_DATE_UTC' if st == 'ended' else 'MATCH_DATE_UTC_RET', source_id='scores24',
                source_ref=f"s24:{m['slug']} | {score} | sr_match_id={m.get('id') or ''} | start_utc={start[:16]}Z | status={st} | page={page} | file=raw/scores24/{file} | date_basis=UTC")

def add(r, key):
    if r is None: return
    if key in tennis:
        o = tennis[key]
        if (o['date'], o['home'], o['away'], o['home_score'], o['away_score']) != (r['date'], r['home'], r['away'], r['home_score'], r['away_score']):
            tennis_dupe_conflicts.append((key, o, r))
        elif o['source_ref'].split(' | ')[2] == 'sr_match_id=' and 'sr_match_id=' in r['source_ref']:
            # keep the copy that carries the Sportradar id, but leave its stage from the group table
            r['stage'] = o['stage'] if o['stage'] != 'PLAYOFF' else r['stage']; tennis[key] = r
        return
    tennis[key] = r

for f, season, page in STANDINGS:
    for x in q(s24_state(os.path.join(S24, f)), 'leaguesStandings'):
        for t in x['state']['data']['data']['tables']:
            g = re.search(r'Group ([A-Z])', t['leagueTableName']); stage = 'RR_GROUP_' + g.group(1) if g else 'RR'
            for it in t['items']:
                for m in it.get('matches') or []:
                    add(tennis_row(m, season, stage, page, f), m['slug'])
for f, season, page in OVERVIEW:
    for x in q(s24_state(os.path.join(S24, f)), 'leaguesMatches'):
        for e in x['state']['data']['data']['edges']:
            m = e['node']; key = m['slug']
            add(tennis_row(m, season, 'PLAYOFF', page, f), key)
for f, season, page in MATCHPAGES:
    for x in q(s24_state(os.path.join(S24, f)), 'matchesShow'):
        m = x['state']['data']['data']; add(tennis_row(m, season, 'RR_GROUP_D', page, f), m['slug'])
# group matches that are in a standings table keep their group stage; overview-only ones are playoffs
rows += sorted(tennis.values(), key=lambda r: (r['date'], r['source_ref']))

# ---------------- Baseball / CPBL Taiwan Series 2012-2014 (zh.wikipedia) ----------------
ZH = json.load(open(os.path.join(RAW, 'zhwiki', 'zh_pages.json')))['query']['pages']
pages = {p['title']: p for p in ZH.values()}
def strip(c):
    c = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r'\1', c)
    return c.replace("'''", '').strip()
ts_rows = {}
for year in (2012, 2013, 2014):
    title = f'{year}年台灣大賽'; p = pages[title]; rev = p['revisions'][0]['revid']
    t = p['revisions'][0]['slots']['main']['*']
    for gno, m in enumerate(re.finditer(r'日期：(\d{4})/(\d{1,2})/(\d{1,2})\s*\n(.*?)\n\|\}', t, flags=re.S), 1):
        y, mo, d, body = m.groups()
        lines = [l for l in body.split('\n') if l.startswith('|[[') or (l.startswith('|') and '||' in l and not l.startswith('|-') and not l.startswith('|}'))]
        teams = []
        for l in lines:
            cells = [strip(c) for c in l[1:].split('||')]
            cells = [c for c in cells if c != '' and c != '|']
            cells = [c.lstrip('|') for c in cells]
            if not cells or not re.match(r'^\d+$', cells[-3]): continue
            teams.append((cells[0], int(cells[-3]), len(cells) - 4))
        if len(teams) != 2: raise SystemExit(f'parse error {title} game {gno}')
        (away, ar, inn), (home, hr, _) = teams
        date = f'{int(y):04d}-{int(mo):02d}-{int(d):02d}'
        ts_rows[(date, home, away)] = dict(scope='Baseball/CPBL', sport='Baseball', season=str(year), date=date, home=home, away=away,
            home_score=hr, away_score=ar, neutral='', stage='PLAYOFF', endpoint='FINAL_INCL_EXTRA', source_id='zhwiki_taiwan_series',
            source_ref=f'zh.wikipedia {title} rev {rev} | game {gno} | innings_cols={inn} | linescore R column; first row = visiting team (top half)')
rows += sorted(ts_rows.values(), key=lambda r: r['date'])

# second rendering on the season pages (same wiki, different article) -> internal cross-check
xc = []
for year, title in ((2012, '中華職棒23年'), (2013, '中華職棒24年'), (2014, '中華職棒25年')):
    t = pages[title]['revisions'][0]['slots']['main']['*']
    sec = t[t.find('總冠軍賽 =='):]
    sec = sec[:sec.find('|}')]
    for l in sec.split('\n'):
        if not re.match(r'^\|\d\|\|', l): continue
        cells = [strip(re.sub(r'bgcolor=#[0-9A-Fa-f]+\|', '', c)) for c in l[1:].split('||')]
        cells = [c.lstrip('|').strip() for c in cells]
        gno, md, away, sc, home = cells[0], cells[1], cells[2], cells[3], cells[4]
        mo, d = re.match(r'(\d+)月(\d+)日', md).groups(); date = f'{year}-{int(mo):02d}-{int(d):02d}'
        a, h = re.match(r"(\d+)\s*[：:]\s*(\d+)", sc.replace("'", '')).groups()
        cand = [r for r in ts_rows.values() if r['date'] == date]
        if not cand: xc.append(['Baseball/CPBL', f'zhwiki {title}', date, away, home, f'{a}-{h}', 'zhwiki_taiwan_series', '', '', '', '', 'NOT_FOUND']); continue
        r = cand[0]
        ok = (int(a), int(h)) == (r['away_score'], r['home_score']) and away in r['away'] + '|Lamigo|兄弟|統一|義大' and home in r['home'] + '|Lamigo|兄弟|統一|義大'
        same_side = (r['away'].startswith(away[:2]) or away[:2] in r['away']) and (r['home'].startswith(home[:2]) or home[:2] in r['home'])
        xc.append(['Baseball/CPBL', f'zhwiki {title}', date, away, home, f'{a}-{h}', 'zhwiki_taiwan_series', r['date'], r['away'], r['home'],
                   f"{r['away_score']}-{r['home_score']}", 'AGREE' if ((int(a), int(h)) == (r['away_score'], r['home_score']) and same_side) else 'DISAGREE'])

# statshub (Sportradar) match pages as a cross-check of scores24 tennis rows
SH = os.path.join(RAW, 'statshub')
by_srid = {re.search(r'sr_match_id=(\d*)', r['source_ref']).group(1): r for r in rows if r['sport'] == 'Tennis'}
def sh_parse(path):
    import html as H
    t = open(path, encoding='utf8', errors='replace').read()
    title = re.search(r'<title>(.*?)</title>', t, flags=re.S).group(1)
    s = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    s = H.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s)))
    p1, p2 = [x.strip() for x in H.unescape(title).split('|')[0].split(' - ', 1)]
    dt = re.search(r'\| (\d{1,2}) (\w+) , \w+ , (\d{4})', s)
    sc = re.search(r'(?:Ended|Retired)\s+(\d) \1 : (\d) \2', s)
    tour = re.search(r'Tennis Tennis (UTR [^ ]+(?: [^ ]+)*? \d\d) ', s)
    return p1, p2, dt.groups() if dt else None, sc.groups() if sc else None, tour.group(1) if tour else ''
MON = {m: i for i, m in enumerate('January February March April May June July August September October November December'.split(), 1)}
def norm(n):
    n = n.strip(); 
    if ',' in n: last, first = [x.strip() for x in n.split(',', 1)]; n = f'{first} {last}'
    return re.sub(r'[^a-z]', '', n.lower())
if os.path.isdir(SH):
    for f in sorted(os.listdir(SH)):
        m = re.match(r'match_(\d+)\.html$', f)
        if not m: continue
        srid = m.group(1); p1, p2, dt, sc, tour = sh_parse(os.path.join(SH, f))
        date = f'{dt[2]}-{MON[dt[1]]:02d}-{int(dt[0]):02d}' if dt else ''
        if 'Clemson' not in tour: continue
        r = by_srid.get(srid)
        if r is None:   # standings rows carry no id: match on date + player pair
            cands = [x for x in rows if x['sport'] == 'Tennis' and x['date'] == date and {norm(x['home']), norm(x['away'])} == {norm(p1), norm(p2)}]
            r = cands[0] if cands else None
        if r is None:
            xc.append(['Tennis/UTR PTT Clemson Men', f'statshub {srid}', date, p1, p2, '-'.join(sc or ('', '')), 'scores24', '', '', '', '', 'NOT_FOUND']); continue
        sh_sets = (int(sc[0]), int(sc[1])) if sc else None
        win_first = norm(p1) == norm(r['home'])
        sh_w = sh_sets if win_first else (sh_sets[1], sh_sets[0]) if sh_sets else None
        agree = date == r['date'] and sh_w == (r['home_score'], r['away_score']) and {norm(p1), norm(p2)} == {norm(r['home']), norm(r['away'])}
        xc.append(['Tennis/UTR PTT Clemson Men', f'statshub {srid}', date, p1, p2, f'{sc[0]}-{sc[1]}' if sc else '', 'scores24', r['date'], r['home'], r['away'],
                   f"{r['home_score']}-{r['away_score']}", 'AGREE' if agree else 'DISAGREE'])

# ---------------- write ----------------
os.makedirs(PRIV, exist_ok=True)
with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.DictWriter(fh, HDR); w.writeheader(); [w.writerow(r) for r in rows]
with open(os.path.join(REPO, 'crosscheck.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh); w.writerow('scope,checked_source,date,side1,side2,score,against_source_id,against_date,against_side1,against_side2,against_score,result'.split(','))
    w.writerows(xc)
with open(os.path.join(REPO, 'conflicts.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh); w.writerow(['scope', 'key', 'first', 'second'])
    for k, o, r in tennis_dupe_conflicts: w.writerow([o['scope'], k, json.dumps(o, ensure_ascii=False), json.dumps(r, ensure_ascii=False)])
    for row in xc:
        if row[-1] == 'DISAGREE': w.writerow([row[0], row[1], json.dumps(row[2:6], ensure_ascii=False), json.dumps(row[7:11], ensure_ascii=False)])
cov = collections.defaultdict(list)
for r in rows: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(REPO, 'coverage.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh); w.writerow('scope,year,source_id,rows,first_date,last_date,endpoint_mix'.split(','))
    for (s, y, sid), rs in sorted(cov.items()):
        em = collections.Counter(r['endpoint'] for r in rs)
        w.writerow([s, y, sid, len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs), ';'.join(f'{k}:{v}' for k, v in sorted(em.items()))])
print('rows', len(rows), 'excluded', dict(excluded), 'dupe_conflicts', len(tennis_dupe_conflicts), 'crosscheck', collections.Counter(x[-1] for x in xc))
