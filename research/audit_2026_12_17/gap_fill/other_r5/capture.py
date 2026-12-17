#!/usr/bin/env python3
"""other_r5 capture (run with python3 -I). Re-runnable: every URL below is fetched only when its cached
raw file is missing. Plain User-Agent, sequential, >= 1.2 s between requests, no keys/tokens/logins.
`python3 -I capture.py --receipts` only (re)writes sources.csv from the cached files (no network).
Notes: www.cpbl.com.tw answered NOT FOUND to every path except "/", en.cpbl.com.tw served an anti-DDoS
challenge (428), xscores.com a Cloudflare challenge (403), baseball-reference.com 403, rebas.tw 526,
web.archive.org / archive.ph tunnels were closed by the session egress; api.utrsports.net results/draws
need a login token; scores24 /rapi and Sportradar fishnet feeds were NOT called (token / unauthorized).
None of these were worked around. The scores24 season=2025 page is listed for provenance; a later attempt
to fetch more scores24 query-string pages was refused by this session's permission classifier and is
deliberately not part of this script."""
import os, sys, time, hashlib, csv, subprocess, urllib.request, datetime
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r5')
RAW = os.path.join(PRIV, 'raw'); REPO = os.path.dirname(os.path.abspath(__file__))
UA = 'sports-research-gapfill/1.0'
ZH_API = ('https://zh.wikipedia.org/w/api.php?action=query&titles=2012%E5%B9%B4%E5%8F%B0%E7%81%A3%E5%A4%A7%E8%B3%BD%7C'
          '2013%E5%B9%B4%E5%8F%B0%E7%81%A3%E5%A4%A7%E8%B3%BD%7C2014%E5%B9%B4%E5%8F%B0%E7%81%A3%E5%A4%A7%E8%B3%BD%7C'
          '%E4%B8%AD%E8%8F%AF%E8%81%B7%E6%A3%9223%E5%B9%B4%7C%E4%B8%AD%E8%8F%AF%E8%81%B7%E6%A3%9224%E5%B9%B4%7C'
          '%E4%B8%AD%E8%8F%AF%E8%81%B7%E6%A3%9225%E5%B9%B4&prop=revisions&rvprop=content%7Cids%7Ctimestamp&rvslots=main&format=json')
S24 = 'https://scores24.live/en/tennis/'
SH = 'https://statshub.sportradar.com/10bet/en/match/'
JOBS = [  # source_id, url, raw file, licence, source_type, note
 ('zhwiki_taiwan_series', ZH_API, 'zhwiki/zh_pages.json', 'CC BY-SA 4.0 (Wikipedia contributors)', 'secondary',
  'zh.wikipedia wikitext of 2012/2013/2014年台灣大賽 (games) and 中華職棒23/24/25年 (season pages, used as internal cross-check)'),
 ('scores24', S24 + 'l-utr-ptt-clemson-men-01-/standings?season=2025', 'scores24/men01_standings_season_2025.html', 'TERMS_OF_SITE', 'secondary',
  'server-rendered page; group tables incl. every group match (date, players, set scores); robots_overridden_by_owner_2026-12-17 (robots disallows /*?); odds never read'),
 ('scores24', S24 + 'l-utr-ptt-clemson-men-01-/standings', 'scores24/l-utr-ptt-clemson-men-01-_standings.html', 'TERMS_OF_SITE', 'secondary', 'server-rendered group tables, Clemson Men 01 2026'),
 ('scores24', S24 + 'l-utr-ptt-clemson-men-02-/standings', 'scores24/clemson02_standings.html', 'TERMS_OF_SITE', 'secondary', 'server-rendered group tables, Clemson Men 02 2026 (= UTR Pro Fall Slam Clemson Men, 24-30 Aug 2026)'),
 ('scores24', S24 + 'l-utr-ptt-clemson-men-01-', 'scores24/l-utr-ptt-clemson-men-01-.html', 'TERMS_OF_SITE', 'secondary', 'league overview: last 5 finished matches (playoffs)'),
 ('scores24', S24 + 'l-utr-ptt-clemson-men-02-', 'scores24/clemson02_overview.html', 'TERMS_OF_SITE', 'secondary', 'league overview: last 5 finished matches (playoffs)'),
 ('scores24', S24 + 'm-25-08-2026-weaver-vincent-singh-aryan-jit', 'scores24/m-25-08-2026-weaver-vincent-singh-aryan-jit.html', 'TERMS_OF_SITE', 'secondary', 'match page of repository request P-077'),
 ('utr_api', 'https://api.utrsports.net/v2/search/events?query=clemson', 'utr/search_clemson.json', 'TERMS_OF_SITE', 'original', 'public event search (no login): existence/dates of UTR PTT Clemson events; results need login and were not obtained'),
] + [('utr_api', f'https://api.utrsports.net/v2/search/events?query=clemson&top=10&skip={k}', f'utr/search_clemson_skip{k}.json', 'TERMS_OF_SITE', 'original', 'event search page') for k in (10, 20, 30, 40)] \
  + [('utr_api', f'https://api.utrsports.net/v2/tms/events/{e}', f'utr/event_{e}.json', 'TERMS_OF_SITE', 'original', 'public event record (dates, venue, format)') for e in (315527, 315529, 343411, 368426)] \
  + [('statshub_xcheck', SH + i, f'statshub/match_{i}.html', 'TERMS_OF_SITE', 'secondary', 'Sportradar StatsHub match page, cross-check only (same upstream data as scores24)')
     for i in ('70891030', '70898326', '73932994', '71039216', '71040610', '71040608', '71040450', '74172362', '74174364', '74174536')]

def fetch():
    last = 0
    for sid, url, f, *_ in JOBS:
        p = os.path.join(RAW, f)
        if os.path.exists(p): continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        time.sleep(max(0, 1.2 - (time.time() - last)))
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
        with urllib.request.urlopen(req, timeout=60) as r: data = r.read()
        last = time.time(); open(p, 'wb').write(data); print('fetched', url)

def receipts():
    out = []
    for sid, url, f, lic, st, note in JOBS:
        p = os.path.join(RAW, f)
        if not os.path.exists(p): continue
        b = open(p, 'rb').read()
        ts = datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        out.append([sid, url.split('/')[2], url, '', 'raw/' + f, len(b), hashlib.sha256(b).hexdigest(), ts, lic, st, note])
    with open(os.path.join(REPO, 'sources.csv'), 'w', newline='', encoding='utf8') as fh:
        w = csv.writer(fh); w.writerow('source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes'.split(',')); w.writerows(out)

if __name__ == '__main__':
    if '--receipts' not in sys.argv: fetch()
    receipts()
