"""other_r4 capture: Flashscore season results pages for CPBL and the French Supersevens, then receipts.

Run:  python3 -I capture.py            (fetch anything not cached, then rewrite sources.csv)
      python3 -I capture.py --receipts (only rewrite sources.csv from the cache)

* Season pages are loaded by fs_browser.js in the pre-installed headless Chromium (its own unmodified identity),
  which clicks "Show more matches" and stores ONLY the responses the page itself receives (the page HTML and the
  same-site results-feed blocks). No request is built or signed by our code; no x-fsign header is ever set.
  Fresh context per page; third-party hosts are not requested; 2 s pause between pages; cached pages are skipped.
* Plain one-off fetches (tennis index / exhibition pages, used only to look for a UTR Clemson listing) are sent with
  User-Agent sports-research-gapfill/1.0 and cached; they are never refetched.
* A 403/429/challenge answer stops the host (fs_browser.js stops the run on 403/429).
Hosts used: www.flashscore.com and the same-site global.flashscore.ninja feed the pages load.
"""
import csv, glob, hashlib, json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r4')
RAW = os.path.join(PRIV, 'raw', 'flashscore')
PLAIN = os.path.join(PRIV, 'raw', 'flashscore_plain')
UA = 'sports-research-gapfill/1.0'

# season pages needed for the open scope-years + seasons used only for the cross-check (2020, current = 2026)
JOBS = [l.strip() for l in open(os.path.join(HERE, 'fs_jobs.txt')) if l.strip()]
JOBS = [j for j in JOBS if j.startswith(('taiwan__cpbl', 'france__supersevens'))]
JOBS = [j for j in JOBS if not any(f'cpbl-{y}=' in j for y in (2021, 2022, 2023, 2024, 2025))]

PLAIN_PAGES = {
    'tennis_index.html': 'https://www.flashscore.com/tennis/',
    'exhibition_men.html': 'https://www.flashscore.com/tennis/exhibition-men/',
    'guess_utr-pro-tennis-tour-clemson.html': 'https://www.flashscore.com/tennis/exhibition-men/utr-pro-tennis-tour-clemson/',
    'guess_utr-clemson.html': 'https://www.flashscore.com/tennis/exhibition-men/utr-clemson/',
}


def plain_fetch():
    os.makedirs(PLAIN, exist_ok=True)
    for fn, url in PLAIN_PAGES.items():
        p = os.path.join(PLAIN, fn)
        if os.path.exists(p):
            continue
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            body, code = e.read(), e.code
        open(p, 'wb').write(body)
        print(fn, code)
        if code in (403, 429):
            print('STOP: host refused')
            return
        time.sleep(2)


def receipts():
    out = []
    for meta_f in sorted(glob.glob(os.path.join(RAW, '*', 'meta.json'))):
        m = json.load(open(meta_f))
        slug = m['slug']
        if not slug.startswith(('taiwan__cpbl', 'france__supersevens')):
            continue
        files = [('page.html', m['url'], m['page_bytes'], m['page_sha256'])] + \
                [(f['file'], f['url'], f['bytes'], f['sha256']) for f in m['feeds']]
        for fn, url, b, sha in files:
            out.append(dict(source_id='flashscore', provider='Flashscore (Livesport s.r.o.)', repo_or_url=url,
                            commit_or_tag='', file=f'raw/flashscore/{slug}/{fn}', bytes=b, sha256=sha,
                            retrieved_utc=m['retrieved_utc'], licence='TERMS_OF_SITE',
                            source_type='secondary',
                            notes='results aggregator; robots_overridden_by_owner_2026-12-17 (results/archive paths are '
                                  'allowed by robots anyway); loaded in headless Chromium, only page-made same-site '
                                  'requests kept; odds never read' +
                                  ('; CROSS-CHECK ONLY (season already covered)' if slug in
                                   ('taiwan__cpbl-2020', 'taiwan__cpbl-CURRENT') else '') +
                                  ('; cached by the earlier cut-off run, NOT USED (years not open)' if any(
                                      f'cpbl-{y}' in slug for y in range(2021, 2026)) else '')))
    for fn, url in PLAIN_PAGES.items():
        p = os.path.join(PLAIN, fn)
        if os.path.exists(p):
            d = open(p, 'rb').read()
            out.append(dict(source_id='flashscore_plain', provider='Flashscore (Livesport s.r.o.)', repo_or_url=url,
                            commit_or_tag='', file=f'raw/flashscore_plain/{fn}', bytes=len(d),
                            sha256=hashlib.sha256(d).hexdigest(), retrieved_utc='2026-12-17',
                            licence='TERMS_OF_SITE', source_type='secondary',
                            notes='plain fetch, UA sports-research-gapfill/1.0; searched for a UTR Pro Tennis Tour '
                                  'Clemson listing (none; guessed URLs answer 404); no rows taken'))
    with open(os.path.join(HERE, 'sources.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    print('sources.csv rows', len(out))


if __name__ == '__main__':
    if '--receipts' not in sys.argv:
        todo = [j for j in JOBS if not os.path.exists(os.path.join(RAW, j.split('=')[0], 'meta.json'))]
        if todo:
            subprocess.run(['node', os.path.join(HERE, 'fs_browser.js'), RAW] + todo, check=False)
        plain_fetch()
    receipts()
