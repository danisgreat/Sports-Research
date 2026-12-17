#!/usr/bin/env python3
"""other_r6 capture (run with python3 -I). Re-runnable: a URL is fetched only when its cached raw file is missing.
Plain User-Agent, sequential, >= 1.1 s between requests per host, no keys/tokens/logins/cookies.
`python3 -I capture.py --receipts` only (re)writes sources.csv from the cached files (no network).

Tennis/UTR PTT Clemson Men: owner approval typed 17 Dec 2026 ("yes fetch the scores24 pages"). scores24.live pages are
server-rendered; their data comes from same-site JSON at https://scores24.live/rapi/... . The page state shows
`anonToken: null`, and the /rapi calls below answer 200 to a plain request with NO token, cookie or signed header.
Only dates, players, set scores, status are read; odds are never read or stored.
CPBL 2012-2014 regular season: no usable source was found (see NOTES.md / still_open.csv), so JOBS_CPBL is empty.
Probes made by hand on 17 Dec 2026 and NOT part of this script (nothing from them is used as data):
  rebas.tw /api/formal/calendar (answers 200 now, but holds no CPBL games before 2019: 0 games for 2012-2016 weeks);
  scores24 /rapi baseball taiwan-cpbl (0 matches 2013-2016); www.cpbl.com.tw (404 on every path but "/");
  en.cpbl.com.tw (428 challenge); web.archive.org (tunnel closed by session egress); arquivo.pt CDX (only 2019+ copies
  of cpbl.com.tw, no schedule/box pages); playsport.cc (Cloudflare 403 challenge); twbsball.dils.tku.edu.tw (host not
  resolvable from this session); ~40 GitHub repositories (none with dated 2012-2014 game results)."""
import os, sys, time, hashlib, csv, urllib.request, urllib.parse, datetime, json
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r6')
RAW = os.path.join(PRIV, 'raw'); REPO = os.path.dirname(os.path.abspath(__file__))
UA = 'sports-research-gapfill/1.0'
RAPI = 'https://scores24.live/rapi/leagues/tennis/{lg}/matches?'
def day_range(a, b):
    d = datetime.date.fromisoformat(a); e = datetime.date.fromisoformat(b)
    while d <= e: yield d.isoformat(); d += datetime.timedelta(days=1)
WINDOWS = {'utr-ptt-clemson-men-01-': [('2025-10-03', '2025-10-15'), ('2026-04-17', '2026-04-28')],
           'utr-ptt-clemson-men-02-': [('2025-10-25', '2025-11-05'), ('2026-08-20', '2026-09-03')]}
JOBS = [('scores24', 'https://scores24.live/en/tennis/l-utr-ptt-clemson-men-02-/standings?season=2025',
         'scores24/men02_standings_season_2025.html', 'TERMS_OF_SITE', 'secondary',
         'server-rendered group tables, Clemson Men 02 2025 (28 Oct-1 Nov 2025); robots_overridden_by_owner_2026-12-17 (robots disallows /*?); owner approval 17 Dec 2026')]
for lg, wins in WINDOWS.items():
    for a, b in wins:
        for d in day_range(a, b):
            q = urllib.parse.urlencode([('lang', 'en'), ('first', '50'), ('status', 'ended'),
                                        ('date_between[]', f'{d} 00:00:00'), ('date_between[]', f'{d} 23:59:59')])
            JOBS.append(('scores24_rapi', RAPI.format(lg=lg) + q, f'scores24/rapi_{lg}matches_ended_{d}.json', 'TERMS_OF_SITE', 'secondary',
                         'same-site JSON the league page loads (no token/cookie); status=ended incl. retired; one UTC day per request; robots_overridden_by_owner_2026-12-17'))
# existence probe: every ended match of each league 2015-01-01..2026-12-15 (newest first, 50 per page)
for lg in WINDOWS:
    for y in range(2015, 2027):
        q = urllib.parse.urlencode([('lang', 'en'), ('first', '50'), ('status', 'ended'),
                                    ('date_between[]', f'{y}-01-01 00:00:00'), ('date_between[]', f'{y}-12-31 23:59:59')])
        JOBS.append(('scores24_rapi', RAPI.format(lg=lg) + q, f'scores24/rapi_{lg}matches_ended_year_{y}.json', 'TERMS_OF_SITE', 'secondary',
                     'existence probe per calendar year (first 50 ended matches)'))
JOBS_CPBL = []   # no usable CPBL 2012-2014 regular-season source found
JOBS += JOBS_CPBL
SH = 'https://statshub.sportradar.com/10bet/en/match/'
JOBS += [('statshub_xcheck', SH + i, f'statshub/match_{i}.html', 'TERMS_OF_SITE', 'secondary',
          'Sportradar StatsHub match page (plain HTML), cross-check sample only (same upstream data as scores24)')
         for i in '64221563 64414501 64414495 64414483 71019862 71019864 71019874 71019872 64861256 64861268 64861260 65068642 74149762 74149676 74149764 74149786'.split()]

def fetch(jobs):
    last = {}
    for sid, url, f, *_ in jobs:
        p = os.path.join(RAW, f)
        if os.path.exists(p): continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        host = url.split('/')[2]
        time.sleep(max(0, 1.1 - (time.time() - last.get(host, 0))))
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r: data = r.read()
        except urllib.error.HTTPError as e:
            print('HTTP', e.code, url); last[host] = time.time(); continue
        last[host] = time.time(); open(p, 'wb').write(data); print('fetched', url)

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
    if '--receipts' not in sys.argv: fetch(JOBS)
    receipts()
