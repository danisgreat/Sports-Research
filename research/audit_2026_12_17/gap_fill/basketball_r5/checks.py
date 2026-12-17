#!/usr/bin/env python3
"""basketball_r5 checks + reports: crosscheck.csv, conflicts.csv, coverage.csv. Run: python3 -I checks.py"""
import csv, os, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5/')
m = list(csv.DictReader(open(P + 'matches.csv', encoding='utf-8')))
d = lambda s: datetime.date.fromisoformat(s)
# ---- 1-3 basic checks
keys = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in m)
dups = [k for k, v in keys.items() if v > 1]
outw = [r for r in m if not ('2011-12-16' <= r['date'] <= '2026-12-15')]
bad = [r for r in m if not (r['home_score'].isdigit() and r['away_score'].isdigit())]
print('rows', len(m), 'dups', len(dups), 'out_of_window', len(outw), 'bad_scores', len(bad))
# ---- Algeria: genius (official FABB) vs en.wikipedia, team names mapped by the matched pairs
MAP = {'Chabab Mordjan Oran': 'CM Oran', 'Chabab Riadhi Baladiat Dar el Beida': 'CRB Dar Beida', 'Chabab Riadhi Beni Saf': 'CR Beni Saf',
       'Chabab Sportif Tlemcen': 'CS Tlemcen', 'Club Sportif Communal Djasr Kasantina': 'CSC Djasr Kasentina', 'Mouloudia Club of Algiers': 'MC Alger',
       'Moustakbal Ouled Chebel': 'M Ouled Chebel', 'Nadi Basket Staoueli': 'NB Staouéli', 'Nasr Athletic Hussein Dey': 'NA Hussein Dey', 'Rouiba Club Basket': 'Rouiba CB',
       'Taradji Amel Draria': 'TRA Draria', 'Union Sportive Médina Alger': 'USM Alger', 'Union Sportive Sétifienne': 'US Sétif', 'Usret Sarie Madina Blida': 'USM Blida',
       'Widad Olympique Boufarik': 'WO Boufarik', 'Widad Riadhi Baladiat El Eulma': 'WRB El Eulma'}
cx, conf = [], []
w = [r for r in m if r['source_id'] == 'wikipedia_en' and r['season'] in ('2025-26', '2026-27')]
g = [r for r in m if r['source_id'] == 'genius_fabb']
und = [r for r in csv.DictReader(open(P + 'undated.csv', encoding='utf-8')) if r['season'] in ('2025-26', '2026-27')]
agree = disagree = nomatch = 0
for r in g:
    h, a = MAP.get(r['home'], r['home']), MAP.get(r['away'], r['away'])
    c = [x for x in w if x['home'] == h and x['away'] == a and abs((d(x['date']) - d(r['date'])).days) <= 10]
    if not c:
        u = [x for x in und if x['home'] == h and x['away'] == a]
        if u and (u[0]['home_score'], u[0]['away_score']) == (r['home_score'], r['away_score']):
            cx.append(['Basketball/Algeria Super Division', r['date'], r['home'], r['away'], r['home_score'], r['away_score'], 'genius_fabb', 'wikipedia_en(undated)', 'SCORE_AGREES_WIKI_HAS_NO_DAY']); continue
        nomatch += 1; cx.append(['Basketball/Algeria Super Division', r['date'], r['home'], r['away'], r['home_score'], r['away_score'], 'genius_fabb', 'wikipedia_en', 'NOT_IN_WIKI']); continue
    x = min(c, key=lambda x: abs((d(x['date']) - d(r['date'])).days))
    same_score = (x['home_score'], x['away_score']) == (r['home_score'], r['away_score'])
    dd = abs((d(x['date']) - d(r['date'])).days)
    if same_score and dd <= 1:
        agree += 1; res = 'AGREE' + ('' if dd == 0 else '_DATE_1DAY')
    else:
        disagree += 1; res = 'DISAGREE'
        conf.append(['Basketball/Algeria Super Division', 'genius_fabb', r['date'], r['home'], r['away'], r['home_score'], r['away_score'], 'wikipedia_en', x['date'], x['home'], x['away'], x['home_score'], x['away_score'],
                     'score differs' if not same_score else f'date differs by {dd} days', 'not settled'])
    cx.append(['Basketball/Algeria Super Division', r['date'], r['home'], r['away'], r['home_score'], r['away_score'], 'genius_fabb', 'wikipedia_en', res])
print('Algeria genius v wiki: agree', agree, 'disagree', disagree, 'no counterpart', nomatch)
# ---- algerie360 v wikipedia 2017-18 (one shared game) and radioalgerie internal/cross conflicts recorded by hand
extra_conf = [
 ['Basketball/Algeria Super Division', 'radioalgerie', '2022-04-07', 'TRA Draria et al. (5 games, 5e journee play-off)', '', '', '', 'radioalgerie', '', '', '', '', '',
  "node 7425 (pub Fri 08/04 16:20) says 'jeudi soir'; node 7515 (Sun 10/04) says 'disputee vendredi soir'. Kept Thursday: the Friday-afternoon article already had the scores", 'settled by publication time'],
 ['Basketball/Algeria Super Division', 'radioalgerie', '', 'CRB Dar Beida', 'Rouiba CB', '74', '66', 'radioalgerie', '', '', '', '77', '64', 'node 8411: results list 74-66, text 77-64; row left out', 'not settled'],
 ['Basketball/Algeria Super Division', 'radioalgerie', '', 'CSMBB Ouargla', 'MC Alger', '46', '106', 'radioalgerie', '', '', '', '64', '106', 'node 19545: list 46-106, text 106-64; row left out', 'not settled'],
 ['Basketball/Algeria Super Division', 'radioalgerie', '2023-01-06', 'RC Constantine', 'CSC Gué de Constantine', '105', '57', 'radioalgerie', '', '', '', '00', '20', 'node 19821: list 105-57, text says forfeit 00-20; row left out', 'not settled'],
 ['Basketball/Algeria Super Division', 'radioalgerie', '2023-03-18', 'WO Boufarik', 'RC Constantine', '33', '04', 'radioalgerie', '', '', '', '', '', 'node 23396: 33-04 is not a played score; row left out', 'not settled'],
 ['Basketball/Algeria Super Division', 'algerie360', '2019-02-15', 'Rouiba CB', 'GS Pétroliers', '55', '82', 'algerie360', '', '', '', '55', '85', 'post 752527: list 55-82, text 85-55; row left out', 'not settled'],
 ['Basketball/Algeria Super Division', 'wikipedia_en', '', '2017-18 third play-off tournament (8 games)', '', '', '', 'wikipedia_en', '', '', '', '', '',
  "page prints 'Fri, 24 May 2018' and 'Sat, 25 May 2018' but 24/25 May 2018 were Thursday/Friday: rows kept undated", 'not settled'],
]
# algerie360 2018-02-06 GSP v WOB 56-60 (cached post, not admitted because wiki already holds it) vs wiki
ww = [r for r in m if r['source_id'] == 'wikipedia_en' and r['date'] == '2018-02-06' and r['home'] == 'GS Pétroliers' and r['away'] == 'WA Boufarik']
cx.append(['Basketball/Algeria Super Division', '2018-02-06', 'GS Pétroliers', 'WO Boufarik', '56', '60', 'algerie360 (post 2018-02-06)', 'wikipedia_en',
           'AGREE' if ww and (ww[0]['home_score'], ww[0]['away_score']) == ('56', '60') else 'CHECK'])
# Radio Algerie reports for 2023-24 / 2026 (cached, not admitted because the season is already covered) v en.wikipedia
RA_X = [('2024-03-08', 'USM Alger', 'MC Alger', '45', '61', 'node 41896'), ('2024-03-09', 'TRA Draria', 'CB Rouiba', '78', '73', 'node 41937'),
        ('2024-01-20', 'WO Boufarik', 'CB Rouiba', '65', '60', 'node 39234'), ('2024-06-28', 'WO Boufarik', 'TRA Draria', '83', '59', 'node 47893'),
        ('2026-06-06', 'NB Staouéli', 'WO Boufarik', '66', '70', 'node 87711')]
for dt, h, a, hs, as_, ref in RA_X:
    ok = any(r['source_id'] == 'wikipedia_en' and r['date'] == dt and r['home'] == h and r['away'] == a and (r['home_score'], r['away_score']) == (hs, as_) for r in m)
    cx.append(['Basketball/Algeria Super Division', dt, h, a, hs, as_, f'radioalgerie ({ref})', 'wikipedia_en', 'AGREE' if ok else 'CHECK'])
with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
    wr = csv.writer(f); wr.writerow(['scope', 'date', 'home', 'away', 'home_score', 'away_score', 'source_a', 'source_b', 'result']); wr.writerows(cx)
with open(os.path.join(HERE, 'conflicts.csv'), 'w', newline='', encoding='utf-8') as f:
    wr = csv.writer(f); wr.writerow(['scope', 'source_a', 'date_a', 'home_a', 'away_a', 'hs_a', 'as_a', 'source_b', 'date_b', 'home_b', 'away_b', 'hs_b', 'as_b', 'issue', 'resolution'])
    wr.writerows(conf + extra_conf)
# ---- coverage.csv
cov = collections.defaultdict(list)
for r in m: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
    wr = csv.writer(f); wr.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
    for k in sorted(cov):
        rs = cov[k]; ds = sorted(x['date'] for x in rs)
        wr.writerow([k[0], k[1], k[2], len(rs), ds[0], ds[-1], ';'.join(f'{e}:{n}' for e, n in collections.Counter(x['endpoint'] for x in rs).items())])
yrs = collections.defaultdict(set)
for r in m: yrs[r['scope']].add(r['date'][:4])
for s in sorted(yrs): print(s, sorted(yrs[s]))
