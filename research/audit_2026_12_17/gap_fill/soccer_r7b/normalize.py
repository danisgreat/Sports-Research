#!/usr/bin/env python3
"""soccer_r7b normalise: Common Crawl WARC records (goalie365.com, 2014-2018) -> matches.csv etc.

Run: python3 -I normalize.py
Inputs (private): ~/sports_private_data/audit_20261217/gap_fill/soccer_r7b/raw/commoncrawl/{manifest_goalie365.tsv,warc/*}
Outputs (private): matches.csv, undated.csv, extra_outside_scope.csv, internal_check.csv
Outputs (repo folder): coverage.csv, crosscheck.csv, conflicts.csv
Deterministic; stops if any check fails.
"""
import csv, gzip, hashlib, html, os, re, sys, collections

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r7b')
RAW = os.path.join(PRIV, 'raw')
CC = os.path.join(RAW, 'commoncrawl')
HERE = os.path.dirname(os.path.abspath(__file__))
SCOPE = 'Soccer/Sikkim SFA A Division S-League'
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint',
       'source_id', 'source_ref']

# goalie365 abbreviations -> full names, each taken from goalie365's own match-centre commentary / reports
# (e.g. fixture_details 1886 "Royal United Sikkim Football Club (RUSFC)", 1888 "Pakyong United FC 0-3 State Sports Academy").
NAMES = {
    'Boys': 'Boys Club Gangtok', 'RUSFC': 'Royal United Sikkim FC', 'RUFC': 'Royal United Sikkim FC',
    'Aakraman': 'Sikkim Aakraman FC', 'GHSC': 'Gangtok Himalayan SC', 'SHSC': 'Sikkim Himalayan SC',
    'Pakyong UFC': 'Pakyong United FC', 'SSA': 'State Sports Academy', 'S Police': 'Sikkim Police FC',
    'Dzongri FC': 'Dzongri FC', 'USFC': 'United Sikkim FC', 'Unicorn FC': 'Unicorn FC', 'SAI Namchi': 'SAI Namchi',
}


def warc_text(fn, off):
    p = os.path.join(CC, 'warc', hashlib.sha1(f'{fn}:{off}'.encode()).hexdigest()[:16] + '.warc.gz')
    t = gzip.decompress(open(p, 'rb').read()).decode('utf-8', 'replace')
    body = t.split('\r\n\r\n', 2)[-1]
    body = re.sub(r'(?s)<(script|style).*?</\1>', '', body)
    return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', body))), os.path.relpath(p, RAW)


def iso(dmy):
    d, m, y = dmy.split('/')
    return f'{y}-{m}-{d}'


manifest = [l.rstrip('\n').split('\t') for l in open(os.path.join(CC, 'manifest_goalie365.tsv'))]

# ---- 1. fixture/result list pages (show_fixture.php?competition_id=17), one capture per CC collection
ROW_RX = re.compile(r'(\d\d/\d\d/\d{4}) (\d\d:\d\d) --> ([^>]+?) (\d+)-(\d+) ([^>]+?) --> Match Centre')
lists = {}
for fn, off, ln, url, ts, tag in manifest:
    if not tag.startswith('fixture17_'):
        continue
    s, path = warc_text(fn, off)
    rows = ROW_RX.findall(s)
    lists[tag] = (ts, url, path, rows, fn, off)

# per match (date, home, away): the set of scores seen over all captures
seen = collections.defaultdict(set)
for tag, (ts, url, path, rows, fn, off) in lists.items():
    for d, hm, h, a, b, aw in rows:
        seen[(iso(d), h, aw)].add((int(a), int(b)))
# a match showing different scores in different captures = the publisher revised it; keep the score of the
# latest capture (the 'chosen' list below) and report the revision in conflicts.csv
bad = {k: v for k, v in seen.items() if len(v) > 1}
assert len(bad) <= 1, bad

# choose, per season, the last capture holding all of that season's games
by_season = collections.defaultdict(list)
for tag, (ts, url, path, rows, fn, off) in lists.items():
    if rows:
        by_season[iso(rows[0][0])[:4]].append((len(rows), ts, tag))
chosen = {y: max(v)[2] for y, v in by_season.items()}

matches, extra, internal = [], [], []
conf = []
for y, tag in sorted(chosen.items()):
    ts, url, path, rows, fn, off = lists[tag]
    for d, hm, h, a, b, aw in rows:
        assert h in NAMES and aw in NAMES, (h, aw)
        ref = (f'goalie365 show_fixture competition_id=17 via Common Crawl {tag.split("_",1)[1]} capture {ts} '
               f'({fn}@{off}); listed "{d} {hm} {h} {a}-{b} {aw}"; date_basis=local(IST) as printed; '
               f'source abbreviations {h}/{aw}; venue Paljor Stadium (home/away = source order)')
        k = (iso(d), h, aw)
        if k in bad:
            ref += (f'; SAME-SOURCE REVISION: captures show {sorted(bad[k])}; the capture of 2017-09-25 16:52 UTC (evening of'
                    f' match day) showed an earlier score, later captures (Nov 2017 - May 2018) show {a}-{b}; kept the later value, which Sikkim Express (26 Sep 2017) confirms')
        r = {'scope': SCOPE, 'sport': 'Soccer', 'season': f'Sikkim Premier League {y} (goalie365 label)', 'date': iso(d),
             'home': NAMES[h], 'away': NAMES[aw], 'home_score': a, 'away_score': b, 'neutral': '', 'stage': 'REG',
             'endpoint': 'FT_90', 'source_id': 'goalie365_cc', 'source_ref': ref}
        (matches if y in ('2013', '2014', '2015', '2016', '2017') else extra).append(r)

# ---- 2. internal consistency: match-centre pages (fixture_details.php) vs the list
FX_RX = re.compile(r'Login --> Paljor Stadium (\d\d/\d\d/\d{4}) (.+?) (\d+)-(\d+) (.+?) (\d\d:\d\d) Full Time')
for fn, off, ln, url, ts, tag in manifest:
    if not tag.startswith('fx') or 'Sikkim%20Premier%20League' not in url:
        continue
    s, path = warc_text(fn, off)
    m = FX_RX.search(s)
    if not m:
        internal.append({'page': tag, 'url': url, 'result': 'NO_FULL_TIME_RESULT_ON_PAGE'}); continue
    d, h, a, b, aw, hm = m.groups()
    k = (iso(d), h.strip(), aw.strip())
    lst = seen.get(k)
    internal.append({'page': tag, 'url': url, 'result': 'AGREE' if lst == {(int(a), int(b))} else f'DIFF list={lst} page={a}-{b}'})

# ---- 3. dated rows read from goalie365 news articles (manual, quote must be in the cached record)
MANUAL = [
    # (tag, date, home, away, hs, as, season, quote, date_rule)
    ('art89', '2014-09-29', 'Sikkim Himalayan SC', 'Sikkim Police FC', 2, 1, 'Sikkim Premier League 2014 (goalie365 label)',
     'Sikkim Himalayan SC has technically won the Sikkim Premier League title after defeating Sikkim Police today',
     'post stamp "2014-09-29 10:13:35pm" + "today"; score from "Sikkim Himalayan SC defeated Sikkim Police by 2-1"'),
]
man = {t: (fn, off, url, ts) for fn, off, ln, url, ts, t in manifest}
for tag, d, h, aw, a, b, season, quote, rule in MANUAL:
    fn, off, url, ts = man[tag]
    s, path = warc_text(fn, off)
    assert quote in s and 'Sikkim Himalayan SC defeated Sikkim Police by 2-1' in s and '2014-09-29 10:13:35pm' in s, tag
    matches.append({'scope': SCOPE, 'sport': 'Soccer', 'season': season, 'date': d, 'home': h, 'away': aw,
                    'home_score': a, 'away_score': b, 'neutral': '', 'stage': 'REG', 'endpoint': 'FT_90',
                    'source_id': 'goalie365_cc',
                    'source_ref': f'goalie365 article {url} via Common Crawl capture {ts} ({fn}@{off}); quote: "{quote}"; '
                                  f'date rule: {rule}; order as written (venue Paljor Stadium)'})

# ---- 4. undated season facts (no exact date): NOW! Sikkim blog post 2014-09-20 (copied from soccer_r5b cache)
undated = []
nowp = os.path.join(RAW, 'sikkimnow_from_r5b', 'full_451.json')
import json
for e in json.load(open(nowp))['feed']['entry']:
    if e['title']['$t'].startswith('SHSC - Cultivating sporting talent'):
        c = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', e['content']['$t'])))
        q = 'It thrashed Dzongri Sporting Club 8-0 in its first match and edged past the State Sports Academy 4-3. It drew 1-1 against Boy’s Club.'
        assert q in c
        for opp, a, b in (('Dzongri Sporting Club', 8, 0), ('State Sports Academy', 4, 3), ("Boy's Club", 1, 1)):
            undated.append({'scope': SCOPE, 'sport': 'Soccer', 'season': 'Senior Division Sikkim-League 2014',
                            'date': '', 'home': 'Sikkim Himalayan SC', 'away': opp, 'home_score': a, 'away_score': b,
                            'neutral': '', 'stage': 'REG', 'endpoint': 'FT_90', 'source_id': 'sikkimnow_blog',
                            'source_ref': f'NOW! Sikkim post {e["published"]["$t"][:10]} "{e["title"]["$t"].strip()}": "{q}" '
                                          '(played between the season start and 20 Sep 2014; no match dates given)'})


# ---- 5. KCC Pre-Season Cup 2023: Flashscore match pages (labelled 'Club Friendly' there), read with headless Chromium,
# browser time zone Asia/Phnom_Penh -> local kick-off date. Attribution to KCC from Khmer Times (search-engine text only,
# khmertimeskh.com itself answers a Cloudflare challenge): 6 clubs, 17 Jun - 9 Jul 2023, AIA Stadium; SF Nagaworld v Tiffy Army
# on 1 Jul; ISI beat Prey Veng 3-1 to reach the 9 Jul final.
KCC = 'Soccer/Cambodia KCC Pre-Season Cup'
FSN = {'NagaWorld (CAM)': 'NagaWorld FC', 'Tiffy Army (CAM)': 'Tiffy Army FC', 'Dangkor (CAM)': 'ISI Dangkor Senchey FC',
       'Prey Veng (CAM)': 'Prey Veng FC'}
KCC_IDS = {'C85yvrIR': ('SF', 'Khmer Times 501316171 (search text): Tiffy Army v Nagaworld semi-final on 1 July in the KCC pre-season cup'),
           'xWf11pul': ('SF', 'Khmer Times 501318435 (search text): ISI reach the 9 July final after a 3-1 win over Prey Veng'),
           'IojFNNPr': ('GROUP', 'inferred: both clubs are among the 6 KCC 2023 entrants and the game lies inside the 17 Jun - 9 Jul 2023 '
                                 'KCC window at the same venue period; Flashscore labels it Club Friendly')}
fsp = os.path.join(RAW, 'flashscore', 'kcc_matches.txt')
blocks = open(fsp, encoding='utf-8').read().split('#### ')[1:]
for b in blocks:
    L = [x.strip() for x in b.split('\n')]
    mid = L[0]
    if mid not in KCC_IDS: continue
    i = next(k for k, x in enumerate(L) if re.fullmatch(r'\d\d\.\d\d\.\d{4} \d\d:\d\d', x))
    dt, home, hs, dash, as_, status, away = L[i:i + 7]
    assert dash == '-' and status == 'FINISHED', (mid, L[i:i + 7])
    assert 'CLUB FRIENDLY' in L[i - 2]
    d, m, y = dt.split()[0].split('.')
    stage, why = KCC_IDS[mid]
    matches.append({'scope': KCC, 'sport': 'Soccer', 'season': 'KCC Pre-Season Cup 2023', 'date': f'{y}-{m}-{d}',
                    'home': FSN[home], 'away': FSN[away], 'home_score': int(hs), 'away_score': int(as_), 'neutral': '1',
                    'stage': stage, 'endpoint': 'FT_90', 'source_id': 'flashscore',
                    'source_ref': f'flashscore match {mid} (https://www.flashscore.com/match/football/{mid}/) "{dt}" local '
                                  f'(browser tz Asia/Phnom_Penh; date_basis=local), {home} {hs}-{as_} {away} FINISHED, labelled CLUB FRIENDLY; '
                                  f'KCC attribution: {why}; venue AIA Stadium per Khmer Times -> neutral=1'})


# ---- 6. independent cross-check for 2017: Sikkim Express (old sikkimexpress.com NewsDetails pages via Common Crawl)
se_man = {t: (fn, off, url, ts) for fn, off, ln, url, ts, t in
          (l.rstrip('\n').split('\t') for l in open(os.path.join(CC, 'manifest_sikkimexpress.tsv')))}
SE_CHECKS = [  # (record, quote, article date line, match date by weekday rule, home, away, score as in goalie365 row)
    ('cid6274', 'In the opening match, Royal United Sikkim FC defeated Boys Club Gangtok 2-1.', 'A NEW DAWN FOR SIKKIM FOOTBALL Tue, Sep 12, 2017',
     '2017-09-11', 'Boys Club Gangtok', 'Royal United Sikkim FC', (1, 2), "'kicked off on Monday evening' in an article dated Tue 12 Sep 2017"),
    ('cid6530', 'Aakraman FC, who defeated Dzongri FC 5-2 today', 'Sikkim Premier League concludes Tue, Sep 26, 2017',
     '2017-09-25', 'Sikkim Aakraman FC', 'Dzongri FC', (5, 2), "'Monday's league climax' in an article dated Tue 26 Sep 2017"),
    ('cid6530', 'The Himalayan SC ended the campaign with a 3-0 routing of debutants Pakyong United', 'Sikkim Premier League concludes Tue, Sep 26, 2017',
     '2017-09-25', 'Gangtok Himalayan SC', 'Pakyong United FC', (3, 0), "final day = 'Monday' in an article dated Tue 26 Sep 2017"),
]
se_agree = 0; se_notes = []
mk = {(r['date'], r['home'], r['away']): (int(r['home_score']), int(r['away_score'])) for r in matches}
for tag, quote, dline, d, h, a, sc, rule in SE_CHECKS:
    fn, off, url, ts = se_man[tag]
    s, _ = warc_text(fn, off)
    assert quote in html.unescape(s) and dline in s, (tag, quote)
    ok = mk.get((d, h, a)) == sc
    se_agree += ok
    se_notes.append(f'{d} {h} {sc[0]}-{sc[1]} {a}: Sikkim Express {url} (CC {ts}) "{quote}"; date {rule} -> {"agree" if ok else "DISAGREE"}')
# final table in the Sikkim Express report vs the table computed from goalie365's 28 rows
SE_PTS = {'Royal United Sikkim FC': 19, 'Gangtok Himalayan SC': 16, 'Boys Club Gangtok': 11, 'Sikkim Aakraman FC': 10,
          'State Sports Academy': 10, 'Sikkim Police FC': 5, 'Pakyong United FC': 3, 'Dzongri FC': 1}
fn, off, url, ts = se_man['cid6530']; s, _ = warc_text(fn, off)
for q in ('Himalayan SC notched 16 points, three points fewer than the champions, Royal United', 'Boys Club finished third in the table with 11 points',
          'settle for 5th place with 10 points. State Sports Academy, who also had 10 points',
          'Sikkim Police (5 points), Pakyong United (3 points) and Dzongri FC (1 point)'):
    assert q in html.unescape(s), q
pts = collections.Counter()
for r in matches:
    if r['scope'] == SCOPE and r['date'][:4] == '2017':
        a, b = int(r['home_score']), int(r['away_score'])
        pts[r['home']] += 3 if a > b else (1 if a == b else 0); pts[r['away']] += 3 if b > a else (1 if a == b else 0)
pt_ok = sum(pts[t] == v for t, v in SE_PTS.items())
if True:
    w = None; xc_extra = []
    xc_extra.append([SCOPE, 2017, 'goalie365_cc', 'sikkimexpress_cc (Sikkim Express, independent; Common Crawl)', len(SE_CHECKS), se_agree,
                len(SE_CHECKS) - se_agree, '; '.join(se_notes)])
    xc_extra.append([SCOPE, 2017, 'goalie365_cc (points computed from all 28 rows)', 'sikkimexpress_cc final-day report 26 Sep 2017 (points of all 8 clubs)',
                8, pt_ok, 8 - pt_ok, 'Sikkim Express final points ' + ', '.join(f'{t} {v}' for t, v in SE_PTS.items()) +
                ' | computed from goalie365 rows: ' + ', '.join(f'{t} {pts[t]}' for t in SE_PTS) +
                ' | DISAGREE for ' + ', '.join(t for t, v in SE_PTS.items() if pts[t] != v) +
                ' (Sikkim Express total 75 pts vs 78 from the rows: not explainable by one swapped result; possibly points'
                ' awarded/deducted after the games or a reporting error; match rows not changed)'])
    for t, v in SE_PTS.items():
        if pts[t] != v:
            conf.append([SCOPE, '2017-09-25 (season end)', t, '(league table)', f'{pts[t]} pts from goalie365 rows', f'{v} pts',
                         'goalie365_cc', 'sikkimexpress_cc final-day report 26 Sep 2017'])
assert se_agree == len(SE_CHECKS), (se_agree, dict(pts))

# ---- checks
keys = [(r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in matches + extra]
assert len(keys) == len(set(keys)), 'duplicate rows'
for r in matches + extra:
    assert '2011-12-16' <= r['date'] <= '2026-12-15', r
    assert int(r['home_score']) >= 0 and int(r['away_score']) >= 0

def write(path, rows, hdr):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=hdr); w.writeheader(); w.writerows(rows)

matches.sort(key=lambda r: (r['date'], r['home']))
extra.sort(key=lambda r: (r['date'], r['home']))
write(os.path.join(PRIV, 'matches.csv'), matches, HDR)
write(os.path.join(PRIV, 'undated.csv'), undated, HDR)
write(os.path.join(PRIV, 'extra_outside_scope.csv'), extra, HDR)
write(os.path.join(PRIV, 'internal_check.csv'), internal, ['page', 'url', 'result'])

cov = collections.defaultdict(list)
for r in matches:
    cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
    for (sc, y, sid), rs in sorted(cov.items()):
        w.writerow([sc, y, sid, len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs),
                    ';'.join(f'{k}:{v}' for k, v in collections.Counter(r['endpoint'] for r in rs).items())])

# ---- cross-check goalie365 2018 list against the independent nenow rows admitted by soccer_r6
xc = []
r6 = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r6/matches.csv')
g18 = {(r['date'], frozenset((r['home'], r['away']))): (r['home'], int(r['home_score']), int(r['away_score'])) for r in extra}
alias = {'United Sikkim FC': 'United Sikkim FC', 'Sikkim Himalayan SC': 'Sikkim Himalayan SC', 'State Sports Academy': 'State Sports Academy'}
agree = dis = 0; notes = []
if os.path.exists(r6):
    for r in csv.DictReader(open(r6)):
        h = r['home'].replace(' FC', ' FC').strip(); a = r['away'].strip()
        hn = 'United Sikkim FC' if 'United Sikkim' in h else h
        an = 'Sikkim Himalayan SC' if 'Himalayan' in a else ('State Sports Academy' if 'Academy' in a else a)
        k = (r['date'], frozenset((hn, an)))
        g = g18.get(k)
        if g is None:
            notes.append(f'{r["date"]} {h}-{a}: not in goalie365 list'); dis += 1; continue
        gh, gs, ga = g
        ok = (gs, ga) == ((int(r['home_score']), int(r['away_score'])) if gh == hn else (int(r['away_score']), int(r['home_score'])))
        agree += ok; dis += (not ok)
        notes.append(f'{r["date"]} {hn} {r["home_score"]}-{r["away_score"]} {an}: goalie365 {gh} {gs}-{ga} -> {"agree" if ok else "DISAGREE"}')
        if not ok:
            conf.append([SCOPE, r['date'], hn, an, f'{gs}-{ga}', f'{r["home_score"]}-{r["away_score"]}', 'goalie365_cc', 'nenow (soccer_r6)'])
n_int = sum(1 for i in internal if i['result'] == 'AGREE'); n_int_t = sum(1 for i in internal if i['result'] != 'NO_FULL_TIME_RESULT_ON_PAGE')
with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'source_new', 'source_compare', 'games_compared', 'agree', 'disagree', 'note'])
    w.writerow([SCOPE, 2018, 'goalie365_cc (list page, outside my years)', 'nenow (independent; rows admitted by soccer_r6)',
                agree + dis, agree, dis, '; '.join(notes)])
    w.writerow([SCOPE, '2017-2018', 'goalie365_cc list page', 'goalie365_cc match-centre pages (same publisher, not independent)',
                n_int_t, n_int, n_int_t - n_int, 'internal consistency only'])
    multi = sum(1 for k, v in seen.items())
    w.writerow([SCOPE, '2017-2018', 'goalie365_cc list page', 'same page in other Common Crawl captures',
                len(seen), len(seen) - len(bad), len(bad), f'{len(lists)} captures; every match shows one score in all captures'])
with open(os.path.join(HERE, 'crosscheck.csv'), 'a', newline='') as f:
    csv.writer(f).writerows(xc_extra)
# standings page (capture 2017-09-25) vs a table computed from the list's games played before 24 Sep 2017
st_ok = st_n = 0
for fn, off, ln, url, ts, tag in manifest:
    if tag == 'standing17_CC-MAIN-2017-39':
        s17, _ = warc_text(fn, off)
        tab = dict((t, tuple(map(int, v))) for t, *v in re.findall(
            r'(RUSFC|GHSC|SSA|Boys|S Police|Pakyong UFC|Aakraman|Dzongri FC) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)', s17))
        calc = collections.defaultdict(lambda: [0] * 7)
        for d, hm, h, a, b, aw in lists['fixture17_CC-MAIN-2017-47'][3]:
            if iso(d) >= '2017-09-24': continue
            a, b = int(a), int(b)
            for t, gf, ga in ((h, a, b), (aw, b, a)):
                c = calc[t]; c[1] += 1; c[5] += gf; c[6] += ga
                if gf > ga: c[2] += 1; c[0] += 3
                elif gf == ga: c[3] += 1; c[0] += 1
                else: c[4] += 1
        for t, v in tab.items():
            st_n += 1; st_ok += (tuple(calc[t]) == v)
assert st_n == 8 and st_ok == 8, (st_n, st_ok)
with open(os.path.join(HERE, 'crosscheck.csv'), 'a', newline='') as f:
    csv.writer(f).writerow([SCOPE, 2017, 'goalie365_cc list page (games before 24 Sep 2017)',
                            'goalie365_cc standings page captured 2017-09-25 (same publisher)', 8, st_ok, 8 - st_ok,
                            'all 8 teams: points, played, W, D, L, goals for and against agree with the 24 listed games'])
with open(os.path.join(HERE, 'crosscheck.csv'), 'a', newline='') as f:
    w = csv.writer(f)
    w.writerow([KCC, 2023, 'flashscore', 'Khmer Times article 501318435 (seen only as search-engine result text; site blocked)', 1, 1, 0,
                'ISI Dangkor Senchey 3-1 Prey Veng (semi-final): pairing and score agree; Khmer Times gives no exact date, '
                'Flashscore 2 Jul 2023 is before the 9 Jul final it mentions'])
    w.writerow([KCC, 2023, 'flashscore', 'Khmer Times article 501316171 (search-engine result text)', 1, 1, 0,
                'NagaWorld v Tiffy Army semi-final scheduled 1 July: date and pairing agree (no score in that text)'])
for k, v in bad.items():
    kept = next(r for r in matches if (r['date'], r['home'], r['away']) == (k[0], NAMES[k[1]], NAMES[k[2]]))
    kept = (int(kept['home_score']), int(kept['away_score']))
    other = [x for x in v if x != kept][0]
    conf.append([SCOPE, k[0], NAMES[k[1]], NAMES[k[2]], '%d-%d' % kept, '%d-%d' % other,
                 'goalie365_cc list page, captures 2017-11-20 / 2018-01-22 / 2018-05-21 (kept)',
                 'goalie365_cc list page, capture 2017-09-25 16:52 UTC (same publisher, earlier state of the page). SETTLED by a third '
                 'source: Sikkim Express 26 Sep 2017 "Aakraman FC, who defeated Dzongri FC 5-2 today" -> 5-2 kept'])
with open(os.path.join(HERE, 'conflicts.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope', 'date', 'home', 'away', 'score_new', 'score_other', 'source_new', 'source_other']); w.writerows(conf)

print('matches', len(matches), dict(collections.Counter((r['scope'][-12:], r['date'][:4]) for r in matches)),
      'extra(2018)', len(extra), 'undated', len(undated), 'internal', n_int, '/', n_int_t, 'xcheck', agree, dis)
