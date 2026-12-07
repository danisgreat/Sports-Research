#!/usr/bin/env python3
"""Join sample_frame + search hits + fetched metadata -> data/match_report_links.csv and COVERAGE.csv.
Only links that came from a search result or a fetched page are in the inputs (nothing is constructed)."""
import csv, datetime as dt, os, collections, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = lambda n: os.path.join(R, 'raw', n)
now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

frame = {}
with open(os.path.join(R, 'data', 'sample_frame.csv')) as f:
    for r in csv.DictReader(f):
        r['home'] = r['home'].replace('La Clippers', 'LA Clippers')
        r['away'] = r['away'].replace('La Clippers', 'LA Clippers')
        frame[int(r['sample_no'])] = r

enrich = {}
with open(raw('enrich.csv')) as f:
    for r in csv.DictReader(f):
        enrich[r['url']] = r

def outlet_key(o):
    return re.sub(r'[^a-z]', '', o.lower())

cands = collections.defaultdict(list)   # sample_no -> list of dicts
# 1. fetched NHL recaps
with open(raw('nhl_fetch.csv')) as f:
    for r in csv.DictReader(f):
        if r['status'] != '200':
            continue
        cands[int(r['sample_no'])].append(dict(outlet='NHL.com', author=r['author'], headline=r['headline'],
            pub=r['pub'], url=r['url'], via='fetch', paywall='no', pref=0))
# 2. rugbypass listing hits
for line in open(raw('hits_fetch.psv')):
    p = line.rstrip('\n').split('|')
    if len(p) < 8: continue
    cands[int(p[0])].append(dict(outlet=p[2], author=p[3], headline=p[4], pub=p[6], url=p[5], via='fetch',
        paywall=p[7] or 'unknown', pref=0))
# 3. search hits
for line in open(raw('hits.psv')):
    p = line.rstrip('\n').split('|')
    if len(p) < 7: continue
    sn = int(p[0]); url = p[4]
    e = enrich.get(url, {})
    cands[sn].append(dict(outlet=p[2], author=e.get('author', ''), headline=p[3],
        pub=p[5] or e.get('pub', ''), url=url, via='websearch', paywall=p[6] or 'unknown', pref=int(p[1])))

rows = []
for sn in sorted(cands):
    if sn not in frame: continue
    fr = frame[sn]
    seen_url, seen_out, chosen = set(), set(), []
    ordered = sorted(cands[sn], key=lambda c: (c['pref'] if c['via'] == 'websearch' else -1))
    for c in ordered:   # first pass: distinct outlets
        if c['url'] in seen_url or outlet_key(c['outlet']) in seen_out: continue
        chosen.append(c); seen_url.add(c['url']); seen_out.add(outlet_key(c['outlet']))
        if len(chosen) == 2: break
    for rank, c in enumerate(chosen, 1):
        rows.append(dict(game_id=fr['game_id'], source_table=fr['source_table'], sport=fr['sport'],
            competition=fr['competition'], game_date=fr['game_date'], home=fr['home'], away=fr['away'],
            report_rank=rank, outlet=c['outlet'], author=c['author'], headline=c['headline'],
            published_date=c['pub'], url=c['url'], found_via=c['via'], paywall=c['paywall'], checked_at=now,
            sample_no=sn))
cols = ['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author',
        'headline','published_date','url','found_via','paywall','checked_at']
with open(os.path.join(R, 'data', 'match_report_links.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
with open(os.path.join(R, 'data', '_links_with_sampleno.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['sample_no'] + cols); w.writeheader(); w.writerows(rows)

# ---- coverage
checked = set()
for line in open(raw('searches.psv')):
    checked.add(int(line.split('|')[0]))
for sn in cands: checked.add(sn)
for fn in ('skip_notes.psv', 'date_notes.psv'):
    for line in open(raw(fn)):
        try: checked.add(int(line.split('|')[0]))
        except ValueError: pass
with open(raw('nhl_fetch.csv')) as f:
    for r in csv.DictReader(f): checked.add(int(r['sample_no']))
nrep = collections.Counter(r['sample_no'] for r in rows)
cov = collections.OrderedDict()
for sn, fr in sorted(frame.items()):
    k = (fr['sport'], fr['competition'])
    d = cov.setdefault(k, dict(s=0, c=0, h1=0, h2=0))
    d['s'] += 1
    if sn in checked: d['c'] += 1
    if nrep[sn] >= 1: d['h1'] += 1
    if nrep[sn] >= 2: d['h2'] += 1
with open(os.path.join(R, 'COVERAGE.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['sport','competition','games_sampled','games_checked','games_with_1plus_report','games_with_2_reports','hit_rate_of_checked_1plus','hit_rate_of_checked_2'])
    tot = dict(s=0, c=0, h1=0, h2=0)
    for (sp, comp), d in cov.items():
        w.writerow([sp, comp, d['s'], d['c'], d['h1'], d['h2'],
                    round(d['h1']/d['c'], 3) if d['c'] else '', round(d['h2']/d['c'], 3) if d['c'] else ''])
        for k in tot: tot[k] += d[k]
    w.writerow(['ALL', 'ALL', tot['s'], tot['c'], tot['h1'], tot['h2'], round(tot['h1']/tot['c'], 3), round(tot['h2']/tot['c'], 3)])
print('rows', len(rows), 'games with link', len(nrep), 'checked', len(checked & set(frame)))
