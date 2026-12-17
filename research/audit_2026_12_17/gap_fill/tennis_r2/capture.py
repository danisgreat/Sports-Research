#!/usr/bin/env python3
"""Tennis gap fill, second pass (original sources). Re-runnable; cached files are never fetched again.

  python3 -I capture.py espn        ESPN scoreboard JSON, one request per league per Thursday
  python3 -I capture.py wiki        Wikipedia wikitext pages listed in wiki_pages.txt (one title per line)
  python3 -I capture.py receipts    write sources.csv (one row per cached file) from capture_log.csv
  python3 -I capture.py wikilist    add the singles draw pages named in the cached calendar pages to wiki_pages.txt

Hosts: site.api.espn.com, en.wikipedia.org only. Plain User-Agent, <= 2 requests/second per host, sequential.
A 403/429 answer stops the run for that host (a refusal is never worked round).
"""
import sys, os, re, time, json, hashlib, datetime, urllib.request, urllib.parse, urllib.error

UA = 'sports-research-gapfill/1.0'
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/tennis_r2')
RAW = os.path.join(PRIV, 'raw')
LOG = os.path.join(PRIV, 'capture_log.csv')
GAP = 0.55


def log(*a):
    with open(LOG, 'a') as f:
        f.write(','.join(str(x).replace(',', ';') for x in a) + '\n')


def fetch(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return 'cached'
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            body = r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        code, body = e.code, b''
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    if code == 200 and body:
        tmp = dest + '.part'
        with open(tmp, 'wb') as f:
            f.write(body)
        os.replace(tmp, dest)
        log(now, url, code, len(body), hashlib.sha256(body).hexdigest())
    else:
        log(now, url, code, 0, '')
    time.sleep(GAP)
    return code


def thursdays(a, b):
    d = a
    while d.weekday() != 3:
        d += datetime.timedelta(days=1)
    while d <= b:
        yield d
        d += datetime.timedelta(days=7)


def espn():
    os.makedirs(os.path.join(RAW, 'espn'), exist_ok=True)
    start, end = datetime.date(2011, 12, 16), datetime.date(2026, 12, 15)
    jobs = []
    for d in thursdays(start, end):
        jobs.append(('wta', d))
        # men: only the weeks that can hold the open ATP-tour scopes (Winston-Salem / US Open qualifying in
        # August, Shanghai / Stockholm / Almaty in October) plus all of 2026 for the extension check
        if d.year == 2026 or (d.month, d.day) >= (8, 1) and (d.month, d.day) <= (11, 12):
            jobs.append(('atp', d))
    jobs.append(('wta', end)); jobs.append(('atp', end))
    for lg, d in jobs:
        ds = d.strftime('%Y%m%d')
        url = 'https://site.api.espn.com/apis/site/v2/sports/tennis/%s/scoreboard?dates=%s' % (lg, ds)
        r = fetch(url, os.path.join(RAW, 'espn', '%s_%s.json' % (lg, ds)))
        if r in (403, 429):
            print('STOP: espn answered', r, 'at', lg, ds); return
    print('espn done', len(jobs))


def wiki():
    os.makedirs(os.path.join(RAW, 'wikipedia'), exist_ok=True)
    titles = [l.strip() for l in open(os.path.join(HERE, 'wiki_pages.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')]
    miss = 0
    for t in titles:
            # /wiki/<title>?action=raw : the article path (allowed by robots.txt; /w/ and /api/ are not used)
        url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe="()',:!") + '?action=raw'
        r = fetch(url, wiki_file(t))
        if r in (403, 429):
            print('STOP: wikipedia answered', r, 'at', t); return
        if r == 404:
            miss += 1
    print('wiki done', len(titles), 'missing', miss)


MONTHS = 'January February March April May June July August September October November December'.split()
WEEK_RE = re.compile(r"^\|\s*(?:rowspan\s*=\s*\"?\d+\"?\s*\|)?\s*(%s) (\d{1,2})\s*(?:\|\||$)" % '|'.join(MONTHS))
SINGLES_RE = re.compile(r"\[\[([^\]|]*(?:Singles|singles))\|Singles\]\]")


def wiki_file(t):
    return os.path.join(RAW, 'wikipedia', hashlib.sha1(t.encode()).hexdigest()[:12] + '_' + ''.join(c if c.isalnum() else '_' for c in t)[:80] + '.wiki')


def calendar_rows(title, year):
    """(week_start_date, singles_page_title, tournament_cell_text) for each tournament row of a season calendar page."""
    out, week = [], None
    for line in open(wiki_file(title), encoding='utf-8'):
        m = WEEK_RE.match(line)
        if m:
            week = datetime.date(year, MONTHS.index(m.group(1)) + 1, int(m.group(2)))
        s = SINGLES_RE.search(line)
        if s and week:
            out.append((week, s.group(1).strip(), line.strip()))
    return out


def wikilist():
    """Append the singles draw pages named by the cached calendar pages to wiki_pages.txt (no network)."""
    have = set(l.strip() for l in open(os.path.join(HERE, 'wiki_pages.txt'), encoding='utf-8'))
    new = []
    for title, year in [('2026 ATP Challenger Tour', 2026)] + [(t, y) for t, y in WTA125_CAL.items()]:
        if not os.path.exists(wiki_file(title)):
            continue
        for week, page, _ in calendar_rows(title, year):
            if page not in have:
                have.add(page); new.append(page)
    with open(os.path.join(HERE, 'wiki_pages.txt'), 'a', encoding='utf-8') as f:
        for t in new:
            f.write(t + '\n')
    print('added', len(new))


WTA125_CAL = {('%d WTA 125K series' % y): y for y in range(2012, 2021)}
WTA125_CAL.update({('%d WTA 125 tournaments' % y): y for y in (2021, 2022, 2023, 2024, 2026)})
WTA125_CAL['2025 WTA 125 Circuit'] = 2025


def receipts():
    """sources.csv: one row per cached file, from capture_log.csv (url, time, bytes, sha256 of the body as received)."""
    import csv
    out = []
    for line in open(LOG, encoding='utf-8'):
        t, url, code, n, sha = line.rstrip('\n').split(',')[:5]
        if code != '200':
            continue
        espn_ = 'site.api.espn.com' in url
        out.append(['espn_scoreboard' if espn_ else ('wikipedia_itf' if "ITF_Men" in url else 'wikipedia_draws'),
                    'ESPN site API (scoreboard)' if espn_ else 'Wikipedia (English), wikitext of the article',
                    url, 'live feed, no version' if espn_ else 'current revision at retrieval',
                    ('espn/%s_%s.json' % (url.split('/tennis/')[1].split('/')[0], url.split('dates=')[1])) if espn_ else
                    'wikipedia/' + os.path.basename(wiki_file(urllib.parse.unquote(url.split('/wiki/')[1].split('?')[0]).replace('_', ' '))),
                    n, sha, t, 'TERMS_OF_SITE' if espn_ else 'CC BY-SA 4.0', 'original' if espn_ else 'secondary',
                    'tennis %s scoreboard for one date; returns every event in progress that day' % url.split('/tennis/')[1].split('/')[0] if espn_ else 'season calendar, draw or tournament article'])
    for fn in sorted(os.listdir(os.path.join(RAW, 'robots'))):
        p = os.path.join(RAW, 'robots', fn); b = open(p, 'rb').read()
        host = fn[:-4]
        out.append(['robots', host, 'https://%s/robots.txt' % host, '', 'robots/' + fn, len(b), hashlib.sha256(b).hexdigest(),
                    datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), '', 'original',
                    'HTTP 403 Access Denied page: the API host serves no robots.txt (see NOTES.md)' if 'espn' in host else 'HTTP 200; /wiki/ allowed, /w/ and /api/ disallowed (not used)'])
    with open(os.path.join(HERE, 'sources.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes'.split(','))
        w.writerows(out)
    print('sources.csv rows', len(out))


if __name__ == '__main__':
    {'espn': espn, 'wiki': wiki, 'wikilist': wikilist, 'receipts': receipts}[sys.argv[1]]()
