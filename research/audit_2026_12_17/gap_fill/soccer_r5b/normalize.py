#!/usr/bin/env python3
"""soccer_r5b normaliser: raw/ -> matches.csv, undated.csv, crosscheck.csv, coverage.csv.

Run:  python3 -I normalize.py
Deterministic; reads only the cached files under
~/sports_private_data/audit_20261217/gap_fill/soccer_r5b/raw/ and manual_extracts.csv
(next to this script). No network access.

Scopes: Soccer/Coupang Play Series (2024-2026), Soccer/Sikkim SFA A Division S-League,
Soccer/Cambodia KCC Pre-Season Cup.
"""
import csv, glob, html, json, os, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r5b')
RAW = os.path.join(PRIV, 'raw')
WIN_LO, WIN_HI = '2011-12-16', '2026-12-15'
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score',
       'neutral', 'stage', 'endpoint', 'source_id', 'source_ref']

MONTHS = {m: i for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July',
                                       'August', 'September', 'October', 'November', 'December'], 1)}


def norm_text(s):
    s = re.sub(r'<(style|script)\b.*?</\1>', ' ', s, flags=re.S)
    s = re.sub(r'<[^>]+>', ' ', s)
    s = html.unescape(s)
    return re.sub(r'\s+', ' ', s).strip()


def strings_of(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings_of(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings_of(v)


def raw_text(rel):
    p = os.path.join(RAW, rel)
    data = open(p, encoding='utf-8', errors='replace').read()
    if rel.endswith('.json'):
        return norm_text(' '.join(strings_of(json.loads(data))))
    return norm_text(data)


# ---------------------------------------------------------------- Coupang Play Series (ko.wikipedia)
KO_TEAMS = {
    '팀 K리그': 'Team K League', '토트넘 홋스퍼': 'Tottenham Hotspur', '바이에른 뮌헨': 'Bayern Munich',
    '뉴캐슬 유나이티드': 'Newcastle United', '맨체스터 시티': 'Manchester City',
    '아틀레티코 마드리드': 'Atletico Madrid',
}


def coupang_rows():
    t = norm_text(open(os.path.join(RAW, 'kowiki/coupang_play_series.html'), encoding='utf-8').read())
    out = []
    # split on year section headings ("2024년 코칭스태프" marks the start of each year's section)
    parts = re.split(r'(20\d\d)년 코칭스태프', t)
    for i in range(1, len(parts), 2):
        year = int(parts[i]); body = parts[i + 1]
        if year < 2024:
            continue  # 2022/2023 were filled by an earlier pass; kowiki 2022 dates are also wrong (see NOTES)
        for n, m in enumerate(re.finditer(
                r'(\d{1,2})월 (\d{1,2})일 (\d\d:\d\d) (.+?) (\d+) – (\d+) (.+?) (?=\S+ \d+′|리포트)', body), 1):
            mo, dy, ko_time, h, hs, as_, a = m.groups()
            h = h.strip(); a = a.strip()
            hn = next((v for k, v in KO_TEAMS.items() if h.startswith(k)), None)
            an = next((v for k, v in KO_TEAMS.items() if a.startswith(k)), None)
            if not hn or not an:
                sys.exit(f'unmapped team in kowiki box: {h!r} / {a!r}')
            date = f'{year}-{int(mo):02d}-{int(dy):02d}'
            neutral = '' if 'Team K League' in (hn, an) else '1'
            out.append(['Soccer/Coupang Play Series', 'Soccer', str(year), date, hn, an, hs, as_, neutral, 'FRIENDLY',
                        'FT_90', 'kowiki',
                        f'kowiki:쿠팡플레이_시리즈 section {year} box#{n} kickoff_KST={ko_time} score_cell={hs}–{as_} | date_basis=KST'])
    return out


# ---------------------------------------------------------------- Sikkim S-League 2026-27 (theawayend)
AWAY_NAMES = {}  # keep source names verbatim (no renaming)


def awayend_rows():
    raw = open(os.path.join(RAW, 'theawayend/sikkim-premier-division-league.html'), encoding='utf-8').read()
    # the fixtures table whose caption is 2026-27 and header 'goalscorer home | away'
    tabs = re.findall(r'<table[^>]*>(.*?)</table>', raw, flags=re.S)
    target = [x for x in tabs if 'ninja_clmn_nm_goalscorerhomeaway' in x and '<caption>2026-27</caption>' in x]
    if len(target) != 1:
        sys.exit(f'expected one 2026-27 S-League fixtures table, found {len(target)}')
    dated, undated = [], []
    for k, tr in enumerate(re.findall(r'<tr data-row_id="(\d+)"[^>]*>(.*?)</tr>', target[0], flags=re.S)):
        rid, body = tr
        cells = [norm_text(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', body, flags=re.S)]
        if len(cells) < 7:
            continue
        d, stage, home, res, away, scorers, venue = cells[:7]
        m = re.fullmatch(r'(\d+)-(\d+)', res)
        if not m:
            continue  # not played / time only
        hs, as_ = m.groups()
        ref = f'theawayend:sikkim-premier-division-league table=2026-27 row_id={rid} venue={venue}'
        if not scorers:
            ref += ' | no_scorers_listed (possible awarded result)'
        dm = re.fullmatch(r'([A-Z][a-z]+) (\d{1,2}), (\d{4})', d)
        row = ['Soccer/Sikkim SFA A Division S-League', 'Soccer', '2026-27', '', home, away, hs, as_, '',
               'REG' if stage == 'league' else stage.upper(), 'FT_90', 'theawayend', ref]
        if dm:
            row[3] = f'{dm.group(3)}-{MONTHS[dm.group(1)]:02d}-{int(dm.group(2)):02d}'
            dated.append(row)
        else:
            row[3] = ''
            row[-1] += f' | date_cell={d!r}'
            undated.append(row)
    return dated, undated


# ---------------------------------------------------------------- manual extracts (quote-verified)
def manual_rows():
    out = []
    with open(os.path.join(HERE, 'manual_extracts.csv'), encoding='utf-8') as f:
        for r in csv.DictReader(f):
            txt = raw_text(r['raw_file'])
            if norm_text(r['quote']) not in txt:
                sys.exit(f"quote not found in {r['raw_file']}: {r['quote'][:80]}")
            ref = f"{r['source_id']}:{r['raw_file']} | quote_verified | date_basis={r['date_basis']}"
            if r['note']:
                ref += f" | note={r['note']}"
            out.append([r['scope'], 'Soccer', r['season'], r['date'], r['home'], r['away'], r['home_score'],
                        r['away_score'], r['neutral'], r['stage'], r['endpoint'], r['source_id'], ref])
    return out


# ---------------------------------------------------------------- cross-checks
def espn_index():
    idx = {}
    for f in sorted(glob.glob(os.path.join(RAW, 'espn/club.friendly_*.json'))):
        for e in json.load(open(f)).get('events', []):
            c = e['competitions'][0]
            comp = {x['homeAway']: (x['team']['displayName'], x.get('score')) for x in c['competitors']}
            idx[e['date'][:10]] = idx.get(e['date'][:10], []) + [(e['id'], comp['home'], comp['away'])]
    return idx


ESPN_ALIAS = {'K-League All-Stars': 'Team K League', 'Atlético Madrid': 'Atletico Madrid'}

SIKKIMEXPRESS_2026 = [  # (file, weekday-date, teamA, teamB, scoreA, scoreB) read from the cached articles
    ('sikkimexpress/a-division-s-league-2026-sikkim-police-defeats-sang-mustang.html', '2026-08-17',
     'Howlers Sporting Singtam', 'Red Panda FC', 0, 0, 'goalless draw between Howlers Sporting Singtam and Red Panda FC'),
    ('sikkimexpress/a-division-s-league-2026-sikkim-police-defeats-sang-mustang.html', '2026-08-17',
     'Sikkim Police FT', 'Sang Mustang FC', 4, 2, 'Sikkim Police overcoming Sang Mustang FC 4-2'),
    ('sikkimexpress/a-division-s-league-2026-wins-for-gangtok-himalayan-sc-and-sikkim-aakraman.html', '2026-08-18',
     'Gangtok Himalayan SC', 'Northerners Football Club', 2, 1, 'Gangtok Himalayan SC secured a hard-fought 2-1 victory over Northerners FC'),
    ('sikkimexpress/a-division-s-league-2026-wins-for-gangtok-himalayan-sc-and-sikkim-aakraman.html', '2026-08-18',
     'Sikkim Aakraman FC', 'Dzongri Football Club', 6, 1, 'Sikkim Aakraman FC routed Dzongri FC 6-1'),
    ('sikkimexpress/a-division-s-league-2026-sikkim-aakraman-overcomes-red-panda.html', '2026-08-20',
     'Sang Mustang FC', 'Gangtok Himalayan SC', 1, 1, 'Sang Mustang FC and Gangtok Himalyan SC played a 1-1 draw'),
    ('sikkimexpress/a-division-s-league-2026-sikkim-aakraman-overcomes-red-panda.html', '2026-08-20',
     'Sikkim Aakraman FC', 'Red Panda FC', 2, 1, 'Sikkim Aakraman FC overcame Red Panda FC 2-1'),
    ('sikkimexpress/a-division-s-league-2026-wins-for-sikkim-brotherhood-fc-and-dzongri-fc.html', '2026-08-21',
     'Sikkim Brotherhood FC', 'Northerners Football Club', 10, 1, 'Sikkim Brotherhood FC trounced Northerners FC 10-1'),
    ('sikkimexpress/a-division-s-league-2026-wins-for-sikkim-brotherhood-fc-and-dzongri-fc.html', '2026-08-21',
     'Dzongri Football Club', "Sikkim Boys’ Football Club", 4, 2, 'Dzongri FC edged past Sikkim Boys 4-2'),
]


def key(s):
    s = s.lower().replace('football club', 'fc').replace('’', "'")
    return re.sub(r'[^a-z]', '', s)


def main():
    cp = coupang_rows()
    ae, ae_undated = awayend_rows()
    man = manual_rows()
    rows = cp + ae + man
    # checks
    seen = set()
    for r in rows:
        k = (r[0], r[3], r[4], r[5], r[11])
        if k in seen:
            sys.exit(f'duplicate {k}')
        seen.add(k)
        if not (WIN_LO <= r[3] <= WIN_HI):
            sys.exit(f'date outside window {r}')
        if not (str(r[6]).isdigit() and str(r[7]).isdigit()):
            sys.exit(f'bad score {r}')
    rows.sort(key=lambda r: (r[0], r[3], r[4]))
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(HDR); w.writerows(rows)
    with open(os.path.join(PRIV, 'undated.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(HDR); w.writerows(ae_undated)

    # cross-checks
    xc = [['scope', 'year', 'date', 'pair', 'primary_source', 'primary_score', 'check_source', 'check_ref', 'check_score', 'result']]
    eidx = espn_index()
    for r in cp:
        hit = None
        for eid, (h, hs), (a, as_) in eidx.get(r[3], []):
            h2, a2 = ESPN_ALIAS.get(h, h), ESPN_ALIAS.get(a, a)
            if {h2, a2} == {r[4], r[5]}:
                sc = {h2: hs, a2: as_}
                hit = (eid, f'{sc[r[4]]}-{sc[r[5]]}')
        if hit:
            xc.append([r[0], r[3][:4], r[3], f'{r[4]} v {r[5]}', 'kowiki', f'{r[6]}-{r[7]}', 'espn_club.friendly',
                       f'event {hit[0]}', hit[1], 'AGREE' if hit[1] == f'{r[6]}-{r[7]}' else 'DISAGREE'])
    news_checks = [
        ('2025-07-30', 'Team K League', 'Newcastle United', 'news/daum_20250730220150937.html', "팀 K리그, '유망주' 박승수 데뷔전서 뉴캐슬에 1-0 승리", '1-0'),
        ('2026-08-05', 'Team K League', 'Manchester City', 'news/newsis_NISX20260805_0003738108.html', '맨시티, 팀 K리그 3-1 제압', '1-3'),
    ]
    for d, h, a, f, quote, sc in news_checks:
        if norm_text(quote) not in raw_text(f):
            sys.exit(f'news quote missing {f}')
        r = next(x for x in cp if x[3] == d and x[4] == h and x[5] == a)
        xc.append([r[0], d[:4], d, f'{h} v {a}', 'kowiki', f'{r[6]}-{r[7]}', 'news_headline', f, sc,
                   'AGREE' if sc == f'{r[6]}-{r[7]}' else 'DISAGREE'])
    for f, d, ta, tb, sa, sb, quote in SIKKIMEXPRESS_2026:
        if norm_text(quote) not in raw_text(f):
            sys.exit(f'sikkimexpress quote missing {f}: {quote}')
        cand = [r for r in ae if r[3] == d and {key(r[4]), key(r[5])} == {key(ta), key(tb)}]
        if len(cand) != 1:
            xc.append(['Soccer/Sikkim SFA A Division S-League', '2026', d, f'{ta} v {tb}', 'theawayend', 'NOT_FOUND',
                       'sikkimexpress', f, f'{sa}-{sb}', 'MISSING_IN_PRIMARY'])
            continue
        r = cand[0]
        sc = {key(ta): sa, key(tb): sb}
        chk = f'{sc[key(r[4])]}-{sc[key(r[5])]}'
        xc.append([r[0], '2026', d, f'{r[4]} v {r[5]}', 'theawayend', f'{r[6]}-{r[7]}', 'sikkimexpress',
                   f + ' (date_basis=GUARDED_WEEKDAY)', chk, 'AGREE' if chk == f'{r[6]}-{r[7]}' else 'DISAGREE'])
    with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(xc)

    # coverage
    cov = defaultdict(list)
    for r in rows:
        cov[(r[0], r[3][:4], r[11])].append(r)
    with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
        for (s, y, sid), rs in sorted(cov.items()):
            eps = defaultdict(int)
            for r in rs:
                eps[r[10]] += 1
            w.writerow([s, y, sid, len(rs), min(r[3] for r in rs), max(r[3] for r in rs),
                        ';'.join(f'{k}:{v}' for k, v in sorted(eps.items()))])
    print(f'matches={len(rows)} (coupang={len(cp)} awayend={len(ae)} manual={len(man)}) undated={len(ae_undated)} crosschecks={len(xc)-1}')


if __name__ == '__main__':
    main()
