#!/usr/bin/env python3
"""Writes sources.csv and still_open.csv for soccer_r4 (python3 -I finish.py, after normalize.py and crosscheck.py).
A scope-year counts as filled only when matches.csv (admitted rows) holds at least one row for it."""
import csv, glob, json, os, collections, datetime
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r4'); RAW = P + '/raw'
HERE = os.path.dirname(os.path.abspath(__file__))
OPEN = '/tmp/claude-0/s/040641852826/scratchpad/OPEN_AFTER_R3.csv'
def w(fn, hdr, data):
    with open(fn, 'w', newline='', encoding='utf8') as fh:
        x = csv.writer(fh, lineterminator='\n'); x.writerow(hdr); x.writerows(data)
# ---- sources.csv: one row per season page loaded (page + feed blocks), plus robots/catalogue pages
src = []
LIC = 'TERMS_OF_SITE (flashscore.com terms; no licence for redistribution stated)'
for m in sorted(glob.glob(RAW + '/flashscore/seasons/*/meta.json')):
    j = json.load(open(m)); fb = sum(f['bytes'] for f in j.get('feeds', []))
    src.append(['flashscore_results', 'Flashscore (results aggregator)', j['url'], 'retrieved ' + j['retrieved_utc'][:19] + 'Z',
                'raw/flashscore/seasons/%s/page.html (+%d feed blocks, %d bytes)' % (j['slug'], len(j.get('feeds', [])), fb),
                j.get('page_bytes', ''), j.get('page_sha256', ''), j['retrieved_utc'][:19] + 'Z', LIC, 'secondary',
                'season results page loaded in headless Chromium; "Show more matches" clicked %d times%s; same-site feed blocks only; '
                'path allowed by robots.txt (no override needed); no odds read' % (j.get('clicks', 0), ' (STALLED: site stopped returning more rows)' if j.get('stalled') else '')])
rec = {r['file']: r for r in csv.DictReader(open(RAW + '/receipts.csv'))}
for f, r in sorted(rec.items()):
    if '/seasons/' in f: continue
    host = 'www.soccerway.com' if f.startswith('soccerway') else 'www.flashscore.com'
    src.append(['flashscore_catalogue' if host.endswith('flashscore.com') else 'soccerway_catalogue', host, 'https://' + host + '/', '', f,
                r['bytes'], r['sha256'], r['file_mtime_utc'], LIC, 'secondary', 'robots/country/archive page used only to find season URLs; no rows taken'])
w(HERE + '/sources.csv', ['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence', 'source_type', 'notes'], src)
# ---- still_open.csv
adm = collections.Counter()
for r in csv.DictReader(open(P + '/matches.csv', encoding='utf8')): adm[(r['scope'], r['date'][:4])] += 1
REASON = {
 'Soccer/Argentina Primera C Reserves': 'NO_SOURCE: Flashscore/Soccerway Argentina catalogue has no Primera C reserves competition (football/argentina/primera-c-reserves/archive/ answers the site\'s not-found page); its "Reserve League" (2022-2026) is the top-division reserve league, a different competition, so not mapped',
 'Soccer/Cambodia KCC Pre-Season Cup': 'NO_SOURCE: Flashscore Cambodia catalogue lists only CPL, Hun Sen Cup, Super Cup; kcc-pre-season-cup and pre-season-cup archive URLs answer the site\'s not-found page',
 'Soccer/Israel U19 Elite Division': 'NO_SOURCE: Flashscore and Soccerway Israel catalogues hold no youth league (u19-elite-division, noar-premier-league, youth-league archive URLs answer the not-found page)',
 'Soccer/Sikkim SFA A Division S-League': 'NO_SOURCE: Flashscore India catalogue has no Sikkim S-League (s-league and sikkim-s-league archive URLs answer the not-found page)',
 'Soccer/Coupang Play Series': 'NO_SOURCE: no Coupang Play Series competition on Flashscore (coupang-play-series archive URLs under world/ and south-korea/ answer not-found); its Club Friendly feed carries no series label, and the Club Friendly pages only reach back to early August each year (the series games are late July/early August), so no row is explicitly labelled',
 'Soccer/Bhutan Premier League': 'NO_SOURCE: Flashscore Bhutan archive starts with season 2012/2013 (first match 2012-12-15); no 2011 season page to confirm or fill 16-31 Dec 2011',
 'Soccer/Mexico Liga Premier Serie A': 'NO_SOURCE: Flashscore archive for liga-premier-serie-a starts with 2019/2020; no earlier season page under this competition name',
}
SLIVER = {  # scope -> (season page, first date, last date of the season holding Dec 2011)
 'Soccer/Chinese Super League': 'NO_MATCH_IN_WINDOW: Flashscore china/super-league-2011 results page (allEventsCount 240, all read) runs 2011-04-01..2011-11-02; no match 16-31 Dec 2011',
 'Soccer/Kazakhstan Premier League': 'NO_MATCH_IN_WINDOW: Flashscore kazakhstan/premier-league-2011 (192 events, all read) runs 2011-03-06..2011-10-29; no match 16-31 Dec 2011',
 'Soccer/China League One': 'NO_MATCH_IN_WINDOW: Flashscore china/league-one-2011 (182 events, all read) runs 2011-03-26..2011-10-30; no match 16-31 Dec 2011',
 'Soccer/Lithuania I Lyga': 'NO_MATCH_IN_WINDOW: Flashscore lithuania/i-lyga-2011 (108 events, all read) runs 2011-04-09..2011-10-22; no match 16-31 Dec 2011',
 'Soccer/China FA Cup': 'NO_MATCH_IN_WINDOW: the Flashscore archive has no 2011 edition and its 2012 edition starts 2012-06-26; the 2011 cup was finished before 16 Dec 2011 (general knowledge, final in Nov 2011, not from a captured file)',
 'Soccer/Armenian Cup': 'NO_MATCH_IN_WINDOW: Flashscore armenia/armenian-cup-2011-2012 (13 events, all read) has matches 2011-11-19 then next 2012 (none 16-31 Dec 2011); site covers later rounds only, so earlier-round coverage is not proven',
 'Soccer/Czech MOL Cup': 'NO_MATCH_IN_WINDOW: Flashscore czech-republic/mol-cup-2011-2012 (149 events, all read) has no match dated 16-31 Dec 2011 (winter break)',
 'Soccer/Denmark DBU Pokalen': 'NO_MATCH_IN_WINDOW: Flashscore denmark/betano-pokalen-2011-2012 (107 events, all read) has no match dated 16-31 Dec 2011 (winter break)',
 'Soccer/Israel State Cup': 'NO_MATCH_IN_WINDOW (weak): Flashscore israel/state-cup-2011-2012 (47 events, all read) starts 2012-01-03; the site covers only the later rounds, so lower-round ties in late Dec 2011 cannot be excluded',
 'Soccer/Slovakia Slovnaft Cup': 'NO_MATCH_IN_WINDOW: Flashscore slovakia/slovak-cup-2011-2012 (52 events, all read) has no match dated 16-31 Dec 2011 (winter break)',
}
unv = collections.Counter()
for r in csv.DictReader(open(P + '/unverified.csv', encoding='utf8')): unv[(r['scope'], r['date'][:4])] += 1
out = []
for x in csv.DictReader(open(OPEN)):
    sc, y = x['competition'], x['year']
    if not sc.startswith('Soccer/') or x['status'] not in ('OPEN', 'HELD'): continue
    if adm[(sc, y)]: continue
    if unv[(sc, y)]: reason = 'UNVERIFIED: %d Flashscore rows held in private unverified.csv (cross-check below threshold)' % unv[(sc, y)]
    elif y == '2011' and sc in SLIVER: reason = SLIVER[sc]
    elif sc in REASON: reason = REASON[sc]
    elif sc == "Soccer/Men's club friendly": reason = 'NO_SOURCE: Flashscore club-friendly-%s page yielded no in-window admitted row' % y
    elif sc == 'Soccer/Uganda Premier League': reason = 'NO_MATCH_IN_WINDOW?'
    else: reason = 'NO_SOURCE: not found on Flashscore'
    out.append([sc, y, x['status'], reason])
w(HERE + '/still_open.csv', ['scope', 'years', 'status_before', 'reason'], out)
print(len(out), 'still open;', sum(1 for x in csv.DictReader(open(OPEN)) if x['competition'].startswith('Soccer/') and x['status'] in ('OPEN', 'HELD') and adm[(x['competition'], x['year'])]), 'filled')
