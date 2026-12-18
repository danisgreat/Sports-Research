#!/usr/bin/env python3
"""Writes sources.csv and still_open.csv from the receipts, GAPS.csv and the three passes' coverage files.
Run after normalize.py: python3 -I make_reports.py"""
import csv, hashlib, os, collections, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r3')
GAPS = '/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv'
BASE = os.path.dirname(HERE)

# ---- sources.csv: one row per cached page
rows = []
seen = set()
used = collections.Counter()
for f in ('matches.csv', 'undated.csv'):
    for r in csv.DictReader(open(os.path.join(PRIV, f), encoding='utf-8')):
        for part in r['source_ref'].split(' | ')[0].split(' + '):
            used[part.split('#')[0]] += 1
for r in csv.DictReader(open(os.path.join(PRIV, 'receipts.csv'), encoding='utf-8')):
    if r['http_status'] != '200' or r['file'] in seen:
        continue
    seen.add(r['file'])
    p = os.path.join(PRIV, r['file'])
    b = open(p, 'rb').read()
    title = urllib.parse.unquote(os.path.basename(r['file'])[:-5])
    key = title[9:] if title.startswith('Template:') else title
    n = used.get(key, 0)
    rows.append(['wikipedia_raw', 'English Wikipedia (article wikitext, /wiki/<title>?action=raw)', r['url'], 'live', r['file'], len(b),
                 hashlib.sha256(b).hexdigest(), r['retrieved_utc'], 'CC BY-SA 4.0 (attribution, share-alike)', 'secondary',
                 ('rows from this page: %d' % n) if n else ('redirect stub' if b[:9].upper() == b'#REDIRECT' else 'fetched; no row taken (no dated game box in scope, or evidence/discovery page)')])
with open(os.path.join(HERE, 'sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow('source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes'.split(','))
    w.writerows(rows)

# ---- still_open.csv
filled = collections.defaultdict(set)
for d in ('basketball', 'basketball_r2', 'basketball_r3'):
    for r in csv.DictReader(open(os.path.join(BASE, d, 'coverage.csv'), encoding='utf-8')):
        filled[r['scope']].add(r['year'])
ALL = [str(y) for y in range(2011, 2027)]
def yrs(*a): return set(str(y) for y in a)
def rng(a, b): return set(str(y) for y in range(a, b + 1))
NOPAGE = 'NO_DATED_SOURCE: not on any permitted original host; no English Wikipedia season page with dated game boxes was found or attempted for this competition (site.api.espn.com not used: robots.txt answers 403)'
GRID = 'UNDATED_ONLY_ON_WIKIPEDIA: the season page gives the regular season as a results grid and the play-offs as a bracket or series table, without game dates (grid results are in the private undated.csv); no permitted original host carries this league'
WCQ0 = 'COMPETITION_NOT_HELD: the home-and-away World Cup qualifier windows began in November 2017 (evidence: cached page "2019 FIBA Basketball World Cup qualification"; earliest dated game 2017-11)'
WCQGAP = 'COMPETITION_NOT_HELD: no qualifier window in this year (evidence: cached cycle pages; the 2019 cycle ended February 2019, the 2023 cycle ran November 2021 to February 2023, the 2027 cycle began November 2025; pre-qualifiers are a different competition and are held apart)'
R = {  # scope -> list of (years, reason); first match wins; default last
 'Basketball/ABA League': [(ALL, GRID + '. Play-off game boxes exist only for the seasons already written')],
 'Basketball/Algeria Super Division': [(ALL, NOPAGE)],
 'Basketball/Asian Games Men': [(ALL, 'COMPETITION_NOT_HELD: editions inside the window were played in 2014, 2018, 2023 (the postponed 2022 Games, 26 September to 6 October 2023) and 2026 (evidence: the four cached edition pages)')],
 'Basketball/Basketball Champions League Qualification': [
     (rng(2011, 2015), 'COMPETITION_NOT_HELD: the Basketball Champions League began in 2016-17 (evidence: cached page "2016-17 Basketball Champions League": "the inaugural season")'),
     (ALL, 'UNDATED_ONLY_ON_WIKIPEDIA: the qualifying rounds on the season pages are aggregate two-leg tables and group tables without game dates; no game box. No permitted original host carries the competition')],
 'Basketball/China NBL': [(ALL, 'NO_DATED_SOURCE: every "<year> National Basketball League (China) season" title (2012-2026) answered 404 on Wikipedia; the league article has no results; no permitted original host')],
 "Basketball/Czech women's 1. liga": [(ALL, NOPAGE)],
 'Basketball/El Salvador LMB': [(ALL, NOPAGE)],
 'Basketball/EuroLeague Women': [(yrs(2011), 'NO_DATED_GAMES_IN_WINDOW_ON_PAGE: the 2011-12 page has dated boxes only for the Final Eight (28 March to 1 April 2012); the December 2011 group games are a grid without dates')],
 'Basketball/EuroLeague Women Qualifiers': [
     (ALL, 'UNDATED_OR_NO_ROUND: for seasons before 2023-24 the season pages show the qualifying round, where one was played, as aggregate two-leg tables without game dates, and several seasons had no qualifying round at all; not checked season by season against FIBA')],
 'Basketball/FIBA Asia Cup Pre-Qualifiers': [
     (rng(2011, 2016), 'COMPETITION_NOT_HELD under this name: the first Asia Cup pre-qualifiers were those for the 2021 edition, played in 2018 (evidence: cached page "2022 FIBA Asia Cup qualification"; earlier editions used sub-zone championships as qualifiers)'),
     (ALL, 'COMPETITION_NOT_HELD: no pre-qualifier game in this year on the three cached cycle pages (2021 edition: games in 2018; 2025 edition: 2022 and February 2023; 2029 edition: 2026). Not confirmed against FIBA')],
 "Basketball/FIBA Women's World Cup": [(ALL, 'COMPETITION_NOT_HELD: editions inside the window were 2014, 2018, 2022 and 2026 (evidence: cached edition pages)')],
 'Basketball/FIBA World Cup African Qualifiers': [(rng(2011, 2016), WCQ0), (ALL, WCQGAP)],
 'Basketball/FIBA World Cup Asian Qualifiers': [(rng(2011, 2016), WCQ0), (ALL, WCQGAP)],
 'Basketball/FIBA World Cup European Qualifiers': [(rng(2011, 2016), WCQ0), (ALL, WCQGAP)],
 'Basketball/Finland Korisliiga': [(ALL, GRID + '. Season pages 2022-23 onward redirect to the league article')],
 "Basketball/Finland Men's I Divisioona A": [(ALL, NOPAGE)],
 'Basketball/Germany Bundesliga': [(yrs(2011, 2012), GRID + ' (2011-12 page: no game boxes)'), (ALL, GRID)],
 'Basketball/Greek Basket League': [(ALL, GRID)],
 'Basketball/Israel Super League': [(ALL, GRID + '. Only the final (2013-2015) has a dated box')],
 'Basketball/Japan B.LEAGUE ONE': [
     (rng(2011, 2015), 'COMPETITION_NOT_HELD: the B.League was founded on 1 April 2015 and first played in 2016-17 (evidence: cached page "B.League")'),
     (ALL, 'COMPETITION_NOT_HELD under this name: B.League One is the second tier created for 2026-27 (evidence: cached page "B.League"). The earlier B2 division is a predecessor and was not mapped to this scope; owner decision needed if it should be')],
 'Basketball/Japan B.LEAGUE Premier': [
     (rng(2011, 2015), 'COMPETITION_NOT_HELD: the B.League was founded on 1 April 2015 and first played in 2016-17 (evidence: cached page "B.League")'),
     (ALL, 'COMPETITION_NOT_HELD under this name: the top division B1 is renamed B.League Premier from 2026-27 (evidence: cached page "B.League"). B1 results 2016-2026 were not mapped to this scope (strict scope rule) and Wikipedia has no dated B1 game boxes; owner decision needed if B1 should count')],
 'Basketball/LBA Serie A': [(ALL, GRID)],
 'Basketball/Liga ACB': [(yrs(2011), 'NO_DATED_GAMES_IN_WINDOW_ON_PAGE: the 2011-12 regular season is a grid without dates; dated boxes start with the 2012 play-offs')],
 'Basketball/Lithuania LKL': [(ALL, GRID)],
 'Basketball/Lithuania NKL': [(ALL, 'NO_DATED_SOURCE: every "<season> NKL season" title (2011-12 to 2026-27) answered 404 on Wikipedia; no permitted original host')],
 'Basketball/Mexico LNBP': [(ALL, 'UNDATED_ONLY_ON_WIKIPEDIA: the LNBP season pages that exist give standings and play-off series results without game dates; many seasons have no page; no permitted original host')],
 'Basketball/NBA Cup': [(ALL, 'COMPETITION_NOT_HELD: the first edition was the 2023 NBA In-Season Tournament (evidence: cached page "NBA Cup": "inaugural tournament" 2023)')],
 'Basketball/NBA Preseason': [(ALL, 'NOT_CONFIRMED: see NOTES')],
 "Basketball/PBA Governors' Cup": [
     (yrs(2011), "OUT_OF_WINDOW: the 2011 Governors' Cup ran 11 June to 21 August 2011, before 2011-12-16 (evidence: cached page \"2011 PBA Governors' Cup\"); the next edition began 20 May 2012"),
     (yrs(2021), "UNDATED_ONLY_ON_WIKIPEDIA: the 2021 edition's games of 8-26 December 2021 are elimination-round games, shown as a grid without dates; dated boxes start with the 2022 play-offs"),
     (yrs(2025), "COMPETITION_NOT_HELD: no Governors' Cup game in 2025. The 2024 edition ended 8 November 2024; the 2025-26 season's Governors' Cup is its third conference and began 10 July 2026 (evidence: cached pages \"2024 PBA Governors' Cup\", \"2025-26 PBA season\", \"2026 PBA Governors' Cup\"; \"2025 PBA Governors' Cup\" answers 404)")],
 'Basketball/WNBA': [(yrs(2011), 'OUT_OF_WINDOW: the 2011 WNBA season ended in October 2011, before 2011-12-16 (first-pass finding)')],
 'Basketball/WNBL': [(ALL, 'UNDATED_OR_NO_BOXES_ON_WIKIPEDIA: the WNBL season page for these years has no dated game boxes inside the window (ladder and finals bracket only); the first-pass file for 2014-2019 has no dates')],
 "Basketball/Women's international friendly": [(ALL, NOPAGE + '. Friendlies have no single results page')],
}
out = []
for r in csv.DictReader(open(GAPS, encoding='utf-8')):
    if r['sport'] != 'Basketball':
        continue
    sc = r['competition']
    open_y = [y for y in r['missing_slices'].split() if y not in filled[sc]]
    groups = collections.OrderedDict()
    for y in open_y:
        reason = None
        for ys, why in R.get(sc, []):
            if y in ys:
                reason = why; break
        if reason is None:
            reason = 'NO_DATED_SOURCE_FOUND (no rule written for this year; see NOTES)'
        groups.setdefault(reason, []).append(y)
    for reason, ys in groups.items():
        out.append([sc, ' '.join(ys), reason])
with open(os.path.join(HERE, 'still_open.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'years', 'reason']); w.writerows(out)
n_open = sum(len(o[1].split()) for o in out)
n_nh = sum(len(o[1].split()) for o in out if o[2].startswith(('COMPETITION_NOT_HELD', 'OUT_OF_WINDOW')))
print('sources rows', len(rows), '| still open scope-years', n_open, 'of which not-held/out-of-window', n_nh)
