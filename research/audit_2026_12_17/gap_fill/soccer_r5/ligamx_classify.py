"""Classify every cached ligamx.net match report as Liga Premier de Ascenso (LPA) or not -> ligamx_lpa_ids.csv.
Rules: (1) liguilla pages whose title contains 'Liguilla Liga Premier' (not 'Filiales') are LPA play-off games;
(2) a regular-season page 'Torneo de Apertura|Clausura / Temporada X' is LPA if one of its two club ids is a known LPA
club of the same season (seeded from that season's LPA liguilla clubs), propagated to a fixpoint (league games are only
played inside one division, so the LPA group graph never touches Liga de Nuevos Talentos / Liga MX / Ascenso / Sub-xx).
Seasons 2011-2012 .. 2016-2017 only."""
import csv, glob, gzip, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ligamx_lib as L
pages = {}
for f in glob.glob(os.path.join(L.RAW, '*.html.gz')):
    pid = int(os.path.basename(f).split('.')[0])
    pages[pid] = L.parse(gzip.open(f, 'rt', encoding='utf-8', errors='replace').read())
SEAS = ['2011-2012', '2012-2013', '2013-2014', '2014-2015', '2015-2016', '2016-2017']
def season(t):
    m = re.search(r'Temporada (\d{4}-\d{4})', t or ''); return m.group(1) if m else None
lpa = collections.defaultdict(set); out = {}
for pid, p in pages.items():
    t = p.get('title', '')
    if 'Liguilla Liga Premier' in t and 'Filiales' not in t and season(t) in SEAS:
        lpa[season(t)] |= {p['home_id'], p['away_id']}; out[pid] = 'LIGUILLA'
changed = True
while changed:
    changed = False
    for pid, p in pages.items():
        t = p.get('title', ''); s = season(t)
        if s in SEAS and re.match(r'Torneo de (Apertura|Clausura) / Temporada', t) and pid not in out:
            if p['home_id'] in lpa[s] or p['away_id'] in lpa[s]:
                out[pid] = 'REG'; lpa[s] |= {p['home_id'], p['away_id']}; changed = True
with open(os.path.join(HERE, 'ligamx_lpa_ids.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['id', 'kind', 'season', 'torneo', 'jornada', 'date', 'home_id', 'away_id'])
    for pid in sorted(out):
        p = pages[pid]; m = re.search(r'(Apertura|Clausura)', p['title'])
        w.writerow([pid, out[pid], season(p['title']), m.group(1) if m else '', p['ind'], p['date'], p['home_id'], p['away_id']])
cnt = collections.Counter((season(pages[i]['title']), re.search(r'(Apertura|Clausura)', pages[i]['title']).group(1), out[i]) for i in out)
for k in sorted(cnt): print(k, cnt[k])
for s in SEAS: print(s, 'LPA clubs', len(lpa[s]))
