#!/usr/bin/env python3
"""soccer_r7a capture script (re-runnable; skips files already cached in raw/).

Run:  python3 -I capture.py
Writes into ~/sports_private_data/audit_20261217/gap_fill/soccer_r7a/raw/ and refreshes raw/receipts.csv.
Plain User-Agent sports-research-gapfill/1.0, sequential, >= 1.2 s between requests per host.

Sources
- sporty.com (SportyTV; Sportradar-fed 'Campeonato De Reserva De Primera Division C', sr:simple_tournament:75195):
  league overview/results/fixtures pages (server-rendered __NUXT_DATA__), the P070 match page, and the older
  results the page itself loads when its "Show More" button is clicked. Those older blocks come from a same-site
  request (/api/media/v1/events/tournament/.../backward) that needs the site's own 'Platform' client header, so the
  script does NOT call it directly: it drives the page in headless Chromium (Playwright for Node, pre-installed under
  /opt/node-tools, unmodified browser identity) and saves the JSON responses the page receives
  (sporty_pw.js, kept beside this file). Stops when the button disappears (hasNextPage=false).
- kqbd.mobi (Vietnamese livescore; 'Argentina Reserve League' mixes all Argentine reserve leagues): P070 match page and
  league page, used only to cross-check. Odds shown on those pages are never parsed or stored in any derived file.
- AFA regulation PDFs (afa.com.ar / assets1.afa.com.ar): evidence of which years a Primera C Tercera tournament existed.
- arquivo.pt CDX for ascenso sites (mundoascenso, solofutbol, ascensoya, interligas).
"""
import os, sys, time, hashlib, csv, datetime, subprocess, urllib.request

UA = 'sports-research-gapfill/1.0'
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r7a/raw')
HERE = os.path.dirname(os.path.abspath(__file__))
SP = 'https://sporty.com/football/league/campeonato-de-reserva-de-primera-division-c/sr:simple_tournament:75195'
GETS = [
    ('sporty/league_overview.html', SP + '/overview'),
    ('sporty/league_results.html', SP + '/results'),
    ('sporty/league_fixtures.html', SP + '/fixtures'),
    ('sporty/match_P070.html', 'https://sporty.com/football/campeonato-de-reserva-de-primera-division-c/match/'
                               'central-ballester-reserves-vs-club-el-porvenir-reserves/sr%3Amatch%3A111111114356776'),
    ('sporty/sitemap/index.xml', 'https://sporty.com/sitemaps/sitemap-index.xml'),
    ('sporty/sitemap/matches-past.xml', 'https://sporty.com/sitemaps/sitemap-matches-past.xml'),
    ('kqbd/match_P070.html', 'https://kqbd.mobi/argentina-reserve-league/'
                             'ket-qua-tran-dau-central-ballester-reserve-vs-el-porvenir-reserves-252327032'),
    ('kqbd/league.html', 'https://kqbd.mobi/argentina-reserve-league'),
    ('afa/boletin_6825.pdf', 'https://assets1.afa.com.ar/2026/Lau/Boletin-Especial-6825---Reglamento-del-Campeonato-de-Primera-Division-C-2026.pdf'),
    ('afa/b6047_2022.pdf', 'https://www.afa.com.ar/upload/torneo/Placas%20categor%C3%ADas/2022/Enero/6047%20x%20Reglamento%20Primera%20C%202022.pdf'),
    ('afa/b5131_2016.pdf', 'https://www.afa.com.ar/upload/reglamento/5131%20REGLAMENTO%201ra.Div.C2016.pdf'),
    ('afa/b6229_2023.pdf', 'https://www.afa.com.ar/upload/mcith/NewFolder/6229%20_%20Reglamento%20Primera%20C%202023.pdf'),
    ('afa/reg_2015.pdf', 'https://www.afa.com.ar/upload/reglamento/Reglamento_PrimeraC_2015.pdf'),
    ('afa/reg_2025.pdf', 'https://www.afa.com.ar/upload/Reglamento-Primera-Division-C-2025.pdf'),
    ('afa/b6657_2025.pdf', 'https://assets1.afa.com.ar/torneo/Lea/2025/Marzo/Boletin-Especial-6657---Reglamento-de-Tercera-Division-de-Primera-C-2025.pdf'),
    ('afa/b6470_2024.pdf', 'https://www.afa.com.ar/upload/torneo/Placas%20categor%C3%ADas/2024/aBRIL/Bolet%C3%ADn%20Especial%206470%20-%20Reglamento%20del%20Campeonato%20de%20Tercera%20Divisi%C3%B3n%20de%20Primera%20%E2%80%9CC%E2%80%9D%20-%20Temporada%202024.pdf'),
]
for d in ('mundoascenso.com.ar', 'solofutbol.com.ar', 'ascensoya.com.ar', 'interligas.com.ar'):
    GETS.append(('arquivo/cdx_%s.jsonl' % d,
                 'https://arquivo.pt/wayback/cdx?url=%s&matchType=domain&output=json&limit=20000&filter=status:200' % d))

def get(rel, url):
    p = os.path.join(RAW, rel)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return 'cached'
    os.makedirs(os.path.dirname(p), exist_ok=True)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read(); code = r.status
    except Exception as e:
        return 'ERR %s' % e
    open(p, 'wb').write(b)
    time.sleep(1.2)
    return code

def receipts():
    rows = []
    for d, _, fs in os.walk(RAW):
        for f in sorted(fs):
            if f == 'receipts.csv': continue
            p = os.path.join(d, f); b = open(p, 'rb').read()
            rows.append([os.path.relpath(p, RAW), len(b), hashlib.sha256(b).hexdigest(),
                         datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')])
    with open(os.path.join(RAW, 'receipts.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['file', 'bytes', 'sha256', 'saved_utc']); w.writerows(sorted(rows))

def main():
    for rel, url in GETS:
        print(rel, get(rel, url))
    out = os.path.join(RAW, 'sporty', 'pw_results')
    if not os.path.isdir(out) or not os.listdir(out):
        os.makedirs(out, exist_ok=True)
        env = dict(os.environ, NODE_PATH='/opt/node-tools/node_modules', PLAYWRIGHT_BROWSERS_PATH='/opt/pw-browsers')
        subprocess.run(['node', os.path.join(HERE, 'sporty_pw.js'), out, SP + '/results', '900'], env=env, check=False,
                       timeout=3000)
    for rel in ('afa/' + f for f in os.listdir(os.path.join(RAW, 'afa')) if f.endswith('.pdf')):
        t = os.path.join(RAW, rel[:-4] + '.txt')
        if not os.path.exists(t):
            subprocess.run(['pdftotext', '-layout', os.path.join(RAW, rel), t], check=False)
    receipts()

if __name__ == '__main__':
    main()
