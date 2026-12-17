#!/usr/bin/env python3
"""other_r6 normaliser (run with python3 -I). Reads only cached raw files (its own raw/ plus, read-only, other_r5's
scores24 standings cache and other_r5/matches.csv for de-duplication). Writes matches.csv (private), coverage.csv,
crosscheck.csv, conflicts.csv. Deterministic; no network.
Tennis/UTR PTT Clemson Men: scores24 /rapi league-matches JSON (status=ended, which includes retirements), one UTC day per
file. Group stage label from the scores24 group-standings tables; matches not in any group table = PLAYOFF.
Only rows NOT already in other_r5/matches.csv are written (key: UTC date + unordered player pair)."""
import csv, json, os, re, glob, collections
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r6')
R5 = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r5')
REPO = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(PRIV, 'raw')
HDR = 'scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(',')
SCOPE = 'Tennis/UTR PTT Clemson Men'

def s24_state(path):
    t = open(path, encoding='utf8', errors='replace').read()
    k = 'window.__REACT_QUERY_STATE__=JSON.parse("'
    i = t.find(k)
    if i < 0: return []
    j = i + len(k); e = t.find('");\n', j)
    return json.loads(json.loads('"' + t[j:e] + '"'))['queries']

def norm(n):
    n = n.strip()
    if ',' in n: last, first = [x.strip() for x in n.split(',', 1)]; n = f'{first} {last}'
    return re.sub(r'[^a-z]', '', n.lower())

# group membership: slug -> stage, from group-standings pages (own fetch + other_r5 cache, read-only)
STANDINGS = [os.path.join(RAW, 'scores24', 'men02_standings_season_2025.html'),
             os.path.join(R5, 'raw', 'scores24', 'men01_standings_season_2025.html'),
             os.path.join(R5, 'raw', 'scores24', 'l-utr-ptt-clemson-men-01-_standings.html'),
             os.path.join(R5, 'raw', 'scores24', 'clemson02_standings.html')]
group_of = {}; group_last = {}   # season label -> last UTC date of any group-table match
for p in STANDINGS:
    for x in s24_state(p):
        if x['queryKey'][0].get('_id') != 'leaguesStandings': continue
        for t in x['state']['data']['data']['tables']:
            g = re.search(r'Group ([A-Z])', t['leagueTableName'])
            for it in t['items']:
                for m in it.get('matches') or []:
                    group_of[m['slug']] = 'RR_GROUP_' + g.group(1) if g else 'RR'
                    lab = re.match(r'(\d{4}) Clemson Men (\d\d)', t['leagueTableName']).groups()
                    k2 = f'UTR PTT Clemson Men {lab[1]} {lab[0]}'
                    group_last[k2] = max(group_last.get(k2, ''), m['matchDate'][:10])

# existing other_r5 rows (do not duplicate)
r5_rows = list(csv.DictReader(open(os.path.join(R5, 'matches.csv'), encoding='utf8')))
r5_key = {(r['date'], frozenset((norm(r['home']), norm(r['away'])))): r for r in r5_rows if r['scope'] == SCOPE}

rows, xc, conflicts = [], [], []
excluded = collections.Counter(); seen = {}
for f in sorted(glob.glob(os.path.join(RAW, 'scores24', 'rapi_*matches_ended_2*.json'))):
    if '_year_' in f: continue
    lg = re.search(r'rapi_(utr-ptt-clemson-men-0\d-)', f).group(1)
    for e in json.load(open(f, encoding='utf8'))['data']['edges']:
        m = e['node']
        if m['id'] in seen: continue
        seen[m['id']] = f
        st = m['status']['name']
        if st not in ('ended', 'retired'): excluded[st] += 1; continue
        w = m.get('winner')
        rs = (m.get('result_score') or '').split(':')
        if w not in (1, 2) or len(rs) != 2 or not all(x.isdigit() for x in rs): excluded['no_result'] += 1; continue
        a, b = int(rs[0]), int(rs[1])
        t1, t2 = m['teams'][0]['name'], m['teams'][1]['name']
        win, lose, ws, ls = (t1, t2, a, b) if w == 1 else (t2, t1, b, a)
        sets = [s for s in m.get('result_scores') or [] if s['type'] != 'Sets']
        def flip(v):
            x, y = v.split(':'); return f'{x}-{y}' if w == 1 else f'{y}-{x}'
        score = ' '.join(flip(s['value']) for s in sets) + (' ret.' if st == 'retired' else '')
        start = m['match_date']; date = start[:10]
        year = date[:4]; season = f"UTR PTT Clemson Men {lg[-3:-1]} {year}"
        # group table -> RR_GROUP_x; after the last group-table date -> PLAYOFF; otherwise unknown (blank)
        stage = group_of.get(m['slug']) or ('PLAYOFF' if date > group_last[season] else '')
        r = dict(scope=SCOPE, sport='Tennis', season=season, date=date, home=win, away=lose, home_score=ws, away_score=ls,
                 neutral='', stage=stage, endpoint='MATCH_DATE_UTC' if st == 'ended' else 'MATCH_DATE_UTC_RET', source_id='scores24_rapi',
                 source_ref=f"s24:{m['slug']} | {score} | sr_match_id={m['id']} | start_utc={start[:16]}Z | status={st} | "
                            f"url=https://scores24.live/rapi/leagues/tennis/{lg}/matches?status=ended&date={date} | file=raw/scores24/{os.path.basename(f)} | date_basis=UTC")
        k = (date, frozenset((norm(win), norm(lose))))
        o = r5_key.get(k)
        if o is not None:   # already admitted by other_r5: cross-check only
            o_score = o['source_ref'].split(' | ')[1]
            agree = (norm(o['home']), int(o['home_score']), int(o['away_score'])) == (norm(win), ws, ls) and o_score == score
            xc.append([SCOPE, f'scores24_rapi {m["id"]}', date, win, lose, f'{ws}-{ls} ({score})', 'other_r5 scores24 page', o['date'], o['home'], o['away'],
                       f"{o['home_score']}-{o['away_score']} ({o_score})", 'AGREE' if agree else 'DISAGREE'])
            if not agree: conflicts.append([SCOPE, m['slug'], json.dumps(r, ensure_ascii=False), json.dumps(o, ensure_ascii=False)])
            continue
        rows.append(r)

# statshub (Sportradar) match pages: cross-check sample of the new rows (parser as in other_r5/normalize.py)
def sh_parse(path):
    import html as H
    t = open(path, encoding='utf8', errors='replace').read()
    title = re.search(r'<title>(.*?)</title>', t, flags=re.S).group(1)
    s2 = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    s2 = H.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s2)))
    p1, p2 = [x.strip() for x in H.unescape(title).split('|')[0].split(' - ', 1)]
    dt = re.search(r'\| (\d{1,2}) (\w+) , \w+ , (\d{4})', s2)
    sc = re.search(r'(?:Ended|Retired)\s+(\d) \1 : (\d) \2', s2)
    return p1, p2, dt.groups() if dt else None, sc.groups() if sc else None
MON = {m: i for i, m in enumerate('January February March April May June July August September October November December'.split(), 1)}
by_srid = {re.search(r'sr_match_id=(\d+)', r['source_ref']).group(1): r for r in rows}
SHD = os.path.join(RAW, 'statshub')
for f in sorted(os.listdir(SHD)) if os.path.isdir(SHD) else []:
    srid = re.match(r'match_(\d+)\.html$', f).group(1)
    p1, p2, dt, sc = sh_parse(os.path.join(SHD, f))
    date = f'{dt[2]}-{MON[dt[1]]:02d}-{int(dt[0]):02d}' if dt else ''
    r = by_srid.get(srid)
    if r is None:
        xc.append([SCOPE, f'statshub {srid}', date, p1, p2, '-'.join(sc or ('', '')), 'scores24_rapi', '', '', '', '', 'NOT_FOUND']); continue
    if sc is None:   # page shows no final score (e.g. 'Limited coverage' retirement page): not comparable
        xc.append([SCOPE, f'statshub {srid}', date, p1, p2, '', 'scores24_rapi', r['date'], r['home'], r['away'],
                   f"{r['home_score']}-{r['away_score']}", 'NO_SCORE_ON_PAGE']); continue
    sh = (int(sc[0]), int(sc[1])) if sc else None
    sh_w = (sh if norm(p1) == norm(r['home']) else (sh[1], sh[0])) if sh else None
    agree = date == r['date'] and sh_w == (r['home_score'], r['away_score']) and {norm(p1), norm(p2)} == {norm(r['home']), norm(r['away'])}
    xc.append([SCOPE, f'statshub {srid}', date, p1, p2, f'{sc[0]}-{sc[1]}' if sc else '', 'scores24_rapi', r['date'], r['home'], r['away'],
               f"{r['home_score']}-{r['away_score']}", 'AGREE' if agree else 'DISAGREE'])
    if not agree: conflicts.append([SCOPE, f'statshub {srid}', json.dumps([date, p1, p2, sc], ensure_ascii=False), json.dumps(r, ensure_ascii=False)])

# r5 rows that the rapi did not return (should be none)
rapi_keys = {(r['date'], frozenset((norm(r['home']), norm(r['away'])))) for r in rows} | {(x[2], frozenset((norm(x[3]), norm(x[4])))) for x in xc}
missing_from_rapi = [k for k in r5_key if k not in rapi_keys]

rows.sort(key=lambda r: (r['date'], r['source_ref']))
os.makedirs(PRIV, exist_ok=True)
with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.DictWriter(fh, HDR); w.writeheader(); [w.writerow(r) for r in rows]
with open(os.path.join(REPO, 'crosscheck.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh); w.writerow('scope,checked_source,date,side1,side2,score,against_source_id,against_date,against_side1,against_side2,against_score,result'.split(','))
    w.writerows(xc)
with open(os.path.join(REPO, 'conflicts.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh); w.writerow(['scope', 'key', 'new', 'existing']); w.writerows(conflicts)
cov = collections.defaultdict(list)
for r in rows: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(REPO, 'coverage.csv'), 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh); w.writerow('scope,year,source_id,rows,first_date,last_date,endpoint_mix'.split(','))
    for (s, y, sid), rs in sorted(cov.items()):
        em = collections.Counter(r['endpoint'] for r in rs)
        w.writerow([s, y, sid, len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs), ';'.join(f'{k}:{v}' for k, v in sorted(em.items()))])
print('new rows', len(rows), collections.Counter((r['season'], r['stage'] == 'PLAYOFF') for r in rows))
print('excluded', dict(excluded), 'crosscheck', collections.Counter(x[-1] for x in xc), 'r5 rows not in rapi', missing_from_rapi)
