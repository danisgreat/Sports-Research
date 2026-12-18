#!/usr/bin/env python3
"""Gridiron + baseball gap fill, second pass (original / secondary sources). Re-runnable: every response is
cached under raw/ and never fetched twice (a 404 is cached as <file>.err).

Hosts used:
  statsapi.mlb.com   original  (robots.txt = 404, nothing disallowed)   Triple-A / Mexican League / MLB schedule
  npb.jp             original  (robots.txt = 404, nothing disallowed)   official NPB calendar / schedule pages
  en.wikipedia.org   secondary (robots.txt disallows /w/ and /api/ for generic agents: only /wiki/<title> pages)
Hosts NOT used:
  site.api.espn.com      robots.txt answers 403 "Access Denied" -> treated as a refusal
  www.koreabaseball.com  robots.txt: "User-agent: * / Disallow: /"
  www.cpbl.com.tw        every schedule/box/standings page answers 404 "NOT FOUND" to a plain client

Usage: python3 -I capture.py statsapi | npb | wiki | sources
A 403 or 429 from any host stops the run for that host (exit 2); nothing is retried.
"""
import csv, hashlib, os, sys, time, urllib.parse, urllib.request, urllib.error, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/gridiron_baseball_r2')
RAW = os.path.join(PRIV, 'raw')
UA = 'sports-research-gapfill/1.0'
GAPS = {'statsapi.mlb.com': 0.6, 'npb.jp': 0.7, 'en.wikipedia.org': 3.0}
_last = {}
RECEIPTS = os.path.join(PRIV, 'receipts.csv')


def receipt(source_id, url, path, status, body):
    new = not os.path.exists(RECEIPTS)
    with open(RECEIPTS, 'a', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['source_id', 'url', 'file', 'http_status', 'bytes', 'sha256', 'retrieved_utc'])
        w.writerow([source_id, url, os.path.relpath(path, PRIV), status, len(body),
                    hashlib.sha256(body).hexdigest(),
                    datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])


def fetch(source_id, url, relpath):
    path = os.path.join(RAW, source_id, relpath)
    if os.path.exists(path):
        return open(path, 'rb').read()
    if os.path.exists(path + '.err'):
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    host = urllib.parse.urlsplit(url).netloc
    wait = GAPS.get(host, 1.0) - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            body = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        _last[host] = time.time()
        if e.code in (403, 429):
            print('STOP: host refused', host, e.code, url)
            receipt(source_id, url, path + '.refused', e.code, b'')
            sys.exit(2)
        open(path + '.err', 'w').write(str(e.code))
        receipt(source_id, url, path + '.err', e.code, b'')
        return None
    _last[host] = time.time()
    open(path, 'wb').write(body)
    receipt(source_id, url, path, status, body)
    return body


def statsapi():
    base = 'https://statsapi.mlb.com/api/v1/'
    fetch('statsapi_mlb', base + 'sports', 'sports.json')
    for y in range(2012, 2027):
        # Pacific Coast League = league 112 (named "Triple-A West" in 2021), sport 11
        fetch('statsapi_mlb', base + 'teams?sportId=11&season=%d' % y, 'teams_s11_%d.json' % y)
        fetch('statsapi_mlb', base + 'schedule?sportId=11&leagueId=112&season=%d&startDate=01/01/%d&endDate=12/31/%d'
              % (y, y, y), 'sched_s11_l112_%d.json' % y)
        # Mexican League = league 125; sport 11 to 2020, sport 23 from 2021
        for sp in (11, 23):
            fetch('statsapi_mlb', base + 'schedule?sportId=%d&leagueId=125&season=%d&startDate=01/01/%d&endDate=12/31/%d'
                  % (sp, y, y, y), 'sched_s%d_l125_%d.json' % (sp, y))
        fetch('statsapi_mlb', base + 'teams?sportId=23&season=%d' % y, 'teams_s23_%d.json' % y)
    # evidence that nothing was played by MLB between 16 and 31 Dec 2011
    fetch('statsapi_mlb', base + 'schedule?sportId=1&startDate=12/16/2011&endDate=12/31/2011', 'sched_s1_2011dec.json')
    for sp in (11, 23):
        fetch('statsapi_mlb', base + 'schedule?sportId=%d&startDate=12/16/2011&endDate=12/31/2011' % sp,
              'sched_s%d_2011dec.json' % sp)


def npb():
    for y in range(2012, 2021):
        for m in range(3, 12):
            # old layout (regular season calendar with scores)
            fetch('npb_official', 'https://npb.jp/bis/%d/calendar/index_%02d.html' % (y, m),
                  'bis_%d_calendar_%02d.html' % (y, m))
            # new layout (detail schedule incl. post-season)
            fetch('npb_official', 'https://npb.jp/games/%d/schedule_%02d_detail.html' % (y, m),
                  'games_%d_schedule_%02d.html' % (y, m))


def wiki():
    titles = [l.strip() for l in open(os.path.join(HERE, 'wiki_titles.txt')) if l.strip() and not l.startswith('#')]
    for t in titles:
        fetch('wikipedia_en', 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe="_()',-"),
              t.replace(' ', '_').replace('/', '_') + '.html')


def sources():
    """Write sources.csv from the receipts (one line per fetched file)."""
    meta = {
        'statsapi_mlb': ('MLB Stats API (statsapi.mlb.com)', 'TERMS_OF_SITE (MLBAM copyright notice in every response)',
                         'original', 'official MLB/MiLB schedule endpoint; Triple-A league 112 and Mexican League 125'),
        'npb_official': ('Nippon Professional Baseball (npb.jp)', 'TERMS_OF_SITE', 'original',
                         'official calendar/schedule pages with final scores'),
        'wikipedia_en': ('English Wikipedia', 'CC BY-SA 4.0', 'secondary', 'article HTML via /wiki/<title>'),
        'robots': ('robots.txt of each candidate host', 'n/a', 'original', 'access check only, no match data'),
    }
    rows = []
    for r in csv.DictReader(open(RECEIPTS)):
        if r['http_status'] != '200':
            continue
        m = meta[r['source_id']]
        rows.append([r['source_id'], m[0], r['url'], 'live ' + r['retrieved_utc'][:10], r['file'], r['bytes'], r['sha256'],
                     r['retrieved_utc'], m[1], m[2], m[3]])
    rb = os.path.join(RAW, 'robots')   # robots.txt answers, fetched once with curl before any other request
    for fn in sorted(os.listdir(rb)) if os.path.isdir(rb) else []:
        body = open(os.path.join(rb, fn), 'rb').read()
        ts = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(rb, fn)), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        rows.append(['robots', meta['robots'][0], 'https://%s/robots.txt' % fn[:-4], 'live ' + ts[:10], 'raw/robots/' + fn, len(body),
                     hashlib.sha256(body).hexdigest(), ts, 'n/a', 'original', 'access check only (body kept whatever the HTTP status was)'])
    with open(os.path.join(HERE, 'sources.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow('source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes'.split(','))
        w.writerows(rows)
    print('sources.csv', len(rows))


if __name__ == '__main__':
    {'statsapi': statsapi, 'npb': npb, 'wiki': wiki, 'sources': sources}[sys.argv[1]]()
