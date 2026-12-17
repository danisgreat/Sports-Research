#!/usr/bin/env python3
"""Writes sources.csv and still_open.csv from the private receipts, GAPS.csv and both passes' coverage. python3 -I make_reports.py"""
import csv, os, collections, urllib.parse
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r2')
REPO = os.path.dirname(os.path.abspath(__file__))
GAPS = '/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv'
FIRST_COV = os.path.join(REPO, '..', 'basketball', 'coverage.csv')

# ---- sources.csv (one row per cached response; last receipt per file wins)
rec = collections.OrderedDict()
for r in csv.DictReader(open(os.path.join(PRIV, 'receipts.csv'), encoding='utf-8')):
    rec[r['file']] = r
used_wiki = {'2019 FIBA Basketball World Cup qualification (Africa)': 'FIBA World Cup African Qualifiers 2017-2019 (84 game boxes)',
             "Basketball at the 2018 Asian Games \u2013 Men's tournament": 'Asian Games Men 2018 (28 game boxes)',
             '2014\u201315 ABA League': 'ABA League 2015 play-off boxes only (13)',
             '2012\u201313 NBL season': 'cross-check of first-pass NBL rows only',
             '2023 NBA In-Season Tournament': 'cross-check of first-pass NBA Cup rows only'}
with open(os.path.join(REPO, 'sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence',
                'source_type', 'notes'])
    for file, r in rec.items():
        if r['http_status'] != '200':
            continue
        if r['source_id'] == 'euroleague_api':
            w.writerow(['euroleague_api', 'Euroleague Basketball official API (api-live.euroleague.net v2)', r['url'], 'live',
                        file, r['bytes'], r['sha256'], r['retrieved_utc'], 'TERMS_OF_SITE', 'original',
                        'games of one season page; EuroLeague (E) or EuroCup (U); robots.txt = 404 (none)'])
        else:
            title = urllib.parse.unquote(os.path.basename(file)[:-5]).replace('_', ' ')
            if title in used_wiki:
                note = used_wiki[title]
            elif title.endswith('NBA season'):
                note = 'index page, read only to find the team season pages'
            elif title.endswith(' season'):
                note = 'NBA team season page: pre-season game log (a game is kept only if both teams\' pages agree)'
            else:
                note = 'fetched, no rows taken'
            w.writerow(['wikipedia', 'English Wikipedia article page (/wiki/, rendered HTML with template data)', r['url'],
                        'live page at retrieval time', file, r['bytes'], r['sha256'], r['retrieved_utc'], 'CC BY-SA 4.0',
                        'secondary', note])

# ---- still_open.csv
gap = {}
for r in csv.DictReader(open(GAPS, encoding='utf-8')):
    if r['sport'] == 'Basketball':
        gap[r['competition']] = [int(y) for y in r['missing_slices'].split()]
filled = collections.defaultdict(set)
for path in (FIRST_COV, os.path.join(REPO, 'coverage.csv')):
    for r in csv.DictReader(open(path, encoding='utf-8')):
        filled[r['scope']].add(int(r['year']))
BLOCK = ('NO_PERMITTED_SOURCE_REACHED: site.api.espn.com excluded (its robots.txt answers 403) and en.wikipedia.org answered 429 '
         'before this page was fetched, so the site was dropped under the access rule; no other allowed host carries this scope')
NOHOST = ('NO_PERMITTED_SOURCE: no GitHub-hosted file (first pass) and none of the allowed original hosts carries this competition; '
          'Wikipedia could not be checked (429)')
def R(scope, y):
    s = scope.split('/', 1)[1]
    if s == 'Asian Games Men':
        return BLOCK if y in (2014, 2018, 2023, 2026) else 'COMPETITION_NOT_HELD_THAT_YEAR (editions in the window: 2014, 2018, 2023 (the postponed 2022 Games), 2026; evidence: first-pass note and general knowledge, edition pages other than 2018 not fetched)'
    if s == "FIBA Women's World Cup":
        return BLOCK if y in (2014, 2018, 2022) else 'COMPETITION_NOT_HELD_THAT_YEAR (editions in the window: 2014, 2018, 2022, 2026)'
    if s == 'Basketball Champions League Qualification' and y <= 2015:
        return 'COMPETITION_NOT_HELD_THAT_YEAR (Basketball Champions League began in 2016)'
    if s.startswith('FIBA World Cup') and y <= 2016:
        return 'COMPETITION_NOT_HELD_THAT_YEAR (home-and-away qualifier windows began in November 2017)'
    if s == 'FIBA World Cup African Qualifiers' and y in (2020, 2024):
        return 'LIKELY_NOT_HELD_UNVERIFIED (2019 cycle ended 2019-02-24 on the cached page; the 2023 cycle is understood to run Nov 2021-Feb 2023 and the 2027 cycle from Nov 2025; those pages were not fetched because of the 429)'
    if s.startswith('FIBA World Cup'):
        return BLOCK + ' (not played in every year)'
    if s == 'NBA Cup':
        return 'COMPETITION_NOT_HELD_THAT_YEAR (first edition November 2023)'
    if s.startswith('Japan B.LEAGUE'):
        return 'COMPETITION_NOT_HELD_THAT_YEAR under this name before the 2026-27 season (first-pass finding)'
    if s == 'WNBA':
        return 'NO_GAMES_IN_WINDOW (2011 season ended in October 2011, before 2011-12-16)'
    if s == 'NBA Preseason':
        return ('NOT_FETCHED: Wikipedia answered 429 while the 2020-21 team pages were being fetched; 2021-22 to 2024-25 team pages '
                'were never requested. ESPN (seasontype=1) excluded because its robots.txt answers 403')
    if s == 'WNBL' and 2014 <= y <= 2019:
        return 'UNDATED_ONLY in first pass (jacquietran/wnblr has no game dates); ' + BLOCK
    if s == 'Israel Super League':
        return 'FIRST_PASS_SOURCE_STARTS_2016-17; ' + BLOCK
    if s == 'Lithuania LKL':
        return 'FIRST_PASS_SOURCE_COVERS_2026-27_ONLY; ' + BLOCK
    if s in ('Algeria Super Division', "Czech women's 1. liga", 'El Salvador LMB', "Finland Men's I Divisioona A",
             "Women's international friendly", 'China NBL', 'Lithuania NKL'):
        return NOHOST
    return BLOCK
out = collections.OrderedDict()
for scope in sorted(gap):
    for y in gap[scope]:
        if y in filled[scope]:
            continue
        out.setdefault((scope, R(scope, y)), []).append(y)
with open(os.path.join(REPO, 'still_open.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'years', 'reason'])
    for (scope, reason), ys in out.items():
        w.writerow([scope, ' '.join(map(str, ys)), reason])
tot = sum(len(v) for v in gap.values()); op = sum(len(v) for v in out.values())
print('basketball gap scope-years', tot, 'still open', op, 'filled after both passes', tot - op)
r2 = {(r['scope'], r['year']) for r in csv.DictReader(open(os.path.join(REPO, 'coverage.csv'), encoding='utf-8'))}
r1 = {(r['scope'], r['year']) for r in csv.DictReader(open(FIRST_COV, encoding='utf-8'))}
print('r2 scope-years', len(r2), 'new vs first pass', len(r2 - r1), 'also in first pass', len(r2 & r1))
