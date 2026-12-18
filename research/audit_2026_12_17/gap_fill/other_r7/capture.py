#!/usr/bin/env python3
"""other_r7 capture: cached, sequential, >=1.1 s per host, plain UA. Writes raw/<source_id>/... and raw/receipts.csv.
Usage: python3 -I capture.py <job> [...]
Jobs:
  press   Algerian press (afrique-basket.blogspot.com Blogger feed; old radioalgerie.dz basketball category + articles) and FESABAL pages
  genius  FESABAL Genius Sports hosted stats: LMB Apertura/Clausura 2019 all-round schedule pages (regular + playoffs)
  zxc22   CPBL 2012-2014 full-season game lists from zxc22.idv.tw (fan statistics site, per-year archives cpbl23/24/25):
          POST allgame.asp PgSz=300 PageNO=1 (all 240 regular-season games on one page) + <year>_TS.asp + game_by_game3.asp
  url <source_id> <name> <url>   one cached GET
Blocked/unusable routes are listed in NOTES.md (web.archive.org refused to both curl and WebFetch, www.cpbl.com.tw 404 etc.)."""
import sys, os, time, hashlib, csv, datetime, urllib.request, urllib.parse
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r7/raw')
UA = 'sports-research-gapfill/1.0'
_last = {}
def fetch(source_id, name, url, data=None):
    d = os.path.join(RAW, source_id); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return p
    host = urllib.parse.urlsplit(url).netloc
    w = 1.1 - (time.time() - _last.get(host, 0))
    if w > 0: time.sleep(w)
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        b = r.read(); code = r.status
    _last[host] = time.time()
    open(p, 'wb').write(b)
    rec = os.path.join(RAW, 'receipts.csv'); new = not os.path.exists(rec)
    with open(rec, 'a', newline='') as f:
        w2 = csv.writer(f)
        if new: w2.writerow(['source_id','file','url','post_data','http','bytes','sha256','retrieved_utc'])
        w2.writerow([source_id, name, url, urllib.parse.urlencode(data) if data else '', code, len(b),
                     hashlib.sha256(b).hexdigest(), datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])
    return p
def zxc22():
    for yr, n in ((2012, 23), (2013, 24), (2014, 25)):
        base = f'https://zxc22.idv.tw/cpbl{n}/'
        fetch('zxc22', f'cpbl{n}_allgame_pgsz300.html', base + 'allgame.asp', {'flag': '', 'PgSz': '300', 'PageNO': '1'})
        fetch('zxc22', f'cpbl{n}_{yr}_TS.html', base + f'{yr}_TS.asp')
        fetch('zxc22', f'cpbl{n}_game_by_game3.html', base + 'game_by_game3.asp')
def receipt_only(source_id, name, url, data=None):
    """Write a receipt for a file already cached in raw/ by an earlier curl call of this run (same UA, same URL)."""
    p = os.path.join(RAW, source_id, name)
    if not os.path.exists(p): return fetch(source_id, name, url, data)
    rec = os.path.join(RAW, 'receipts.csv')
    if os.path.exists(rec) and any(l.startswith(f'{source_id},{name},') for l in open(rec)): return p
    b = open(p, 'rb').read()
    with open(rec, 'a', newline='') as f:
        csv.writer(f).writerow([source_id, name, url, urllib.parse.urlencode(data) if data else '', 200, len(b), hashlib.sha256(b).hexdigest(),
            datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])
    return p
RA = [('20191222/187627', 'a_20191222_187627.html'), ('20200122/188511', ''), ('20200126/188788', ''), ('20200131/189096', ''), ('20200205/189301', ''),
      ('20200209/189408', ''), ('20200210/189522', ''), ('20200212/189606', ''), ('20200215/189721', ''), ('20200221/189979', ''), ('20200222/190005', ''),
      ('20200228/190252', ''), ('20200301/190332', ''), ('20200304/190460', ''), ('20200306/190568', ''), ('20200314/190910', ''), ('20200315/191005', '')]
def press():
    receipt_only('afriquebasket', 'feed_2011-12.json', 'https://afrique-basket.blogspot.com/feeds/posts/default?alt=json&max-results=150&published-min=2011-12-10T00:00:00&published-max=2012-01-20T00:00:00')
    receipt_only('afriquebasket', 'feed_latest.json', 'https://afrique-basket.blogspot.com/feeds/posts/summary?alt=json&max-results=5')
    receipt_only('radioalgerie_old', 'tag_sd_p0.html', 'https://radioalgerie.dz/news/fr/tags/super-division')
    for p in list(range(0, 11)) + [12, 15, 20]:
        receipt_only('radioalgerie_old', f'cat_basketball_p{p}.html', f'https://radioalgerie.dz/news/fr/categories/basketball?page={p}')
    for u, n in RA:
        receipt_only('radioalgerie_old', n or 'a_' + u.replace('/', '_') + '.html', f'https://radioalgerie.dz/news/fr/article/{u}.html')
    receipt_only('fesabal_gs', 'post_lmb_finales.html', 'https://fesabal.web.geniussports.com/lmb-finales-san-salvador-campeon/')
    receipt_only('fesabal_gs', 'competitions.html', 'https://fesabal.web.geniussports.com/competitions/')
    receipt_only('fesabal_gs', 'hosted_root.html', 'https://hosted.dcd.shared.geniussports.com/ESBF/es/')
def genius():
    B = 'https://hosted.dcd.shared.geniussports.com/ESBF/es/competition/'
    for c, p, t, n in (('24306', 'LMB%20AP%202019', 'REGULAR', 'ap_reg'), ('24306', 'LMB%20AP%202019%20PLAYOFFS', 'FINALS', 'ap_po_fin'),
                       ('24306', 'LMB%20AP%202019%20PLAYOFFS', 'REGULAR', 'ap_po_reg'), ('25789', 'LMB%20CLAUSURA%202019', 'REGULAR', 'cl_reg'),
                       ('25789', 'LMB%20CLAUSURA%202019%20PLAYOFFS', 'FINALS', 'cl_po_fin'), ('25789', 'LMB%20CLAUSURA%202019%20PLAYOFFS', 'REGULAR', 'cl_po_reg')):
        fetch('genius_esbf', f'{n}_all.html', f'{B}{c}/schedule?phaseName={p}&poolNumber=0&matchType={t}&roundNumber=-1')
if __name__ == '__main__':
    job = sys.argv[1]
    if job == 'zxc22': zxc22()
    elif job == 'press': press()
    elif job == 'genius': genius()
    elif job == 'url': print(fetch(sys.argv[2], sys.argv[3], sys.argv[4]))
