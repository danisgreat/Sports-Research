"""Build sources.csv, coverage.csv, crosscheck.csv, conflicts.csv and run the spec checks (python3 -I report.py)."""
import csv, collections, datetime, glob, gzip, hashlib, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import normalize as N, ligamx_lib as L
PRIV = N.PRIV; RAW = N.RAW
rows = list(csv.DictReader(open(os.path.join(PRIV, 'matches.csv'), encoding='utf-8')))
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def mtime(p): return datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
src = []
def add(sid, prov, url, rel, lic, typ, notes):
    p = os.path.join(RAW, rel); src.append([sid, prov, url, '', rel, os.path.getsize(p), sha(p), mtime(p), lic, typ, notes])
for f in sorted(glob.glob(os.path.join(RAW, 'sport5', 'popup_*_0_0.html'))):
    ls = os.path.basename(f).split('_')[1]
    add('sport5', 'sport5.co.il (Israeli sports broadcaster)', f'https://www.sport5.co.il/Ajax/GetCycleTeamGamesPopup.aspx?LSnum={ls}&CycleNum=0&TeamNum=0',
        os.path.relpath(f, RAW), 'TERMS_OF_SITE', 'secondary', 'all rounds/all teams results fragment the league page itself requests; score cell guest:host')
for f in sorted(glob.glob(os.path.join(RAW, 'sport5', 'stats_83_*.html'))):
    sid = os.path.basename(f).split('_')[2].split('.')[0]
    add('sport5', 'sport5.co.il', f'https://www.sport5.co.il/Ajax/GetLeagueStatistics.aspx?FLNum=83&prevLeague={sid}', os.path.relpath(f, RAW), 'TERMS_OF_SITE', 'secondary', f'season {N.S5_SEASONS.get(sid)} stage ids (LSnum)')
add('one', 'one.co.il', 'https://www.one.co.il/api/league/721/all-rounds', 'one_api/league721_allrounds.json', 'TERMS_OF_SITE', 'secondary', 'current season 2026-27 only; cross-check for sport5, not in matches.csv')
# ligamx: one manifest row
ids = [r['id'] for r in csv.DictReader(open(os.path.join(HERE, 'ligamx_lpa_ids.csv')))]
h = hashlib.sha256(); tot = 0
for i in ids:
    p = os.path.join(L.RAW, f'{i}.html.gz'); b = open(p, 'rb').read(); h.update(b); tot += len(b)
ncache = len(glob.glob(os.path.join(L.RAW, '*.html.gz')))
src.append(['ligamx', 'Liga MX / FMF official site (match reports incl. Segunda Division - Liga Premier de Ascenso)', 'https://ligamx.net/cancha/informeArbitral/<id>', '',
            f'ligamx_informe/<id>.html.gz ({len(ids)} LPA reports used; {ncache} reports cached in id survey)', tot, h.hexdigest(), '2026-12-17', 'TERMS_OF_SITE', 'original',
            'official per-match report pages (date, clubs, official score); robots.txt lists named bots only; ws/ JSON service not used (needs page-embedded hash token); sha256 over the used gz files in id order'])
for rel, url, lic, typ, note in [
    ('rsssf/bhutan2011.html', 'https://www.rsssf.org/tablesb/bhutan2011.html', 'RSSSF_COPYRIGHT_NOTICE', 'original', 'evidence: 2011 A-Division single round robin, planned National League cancelled; no dates'),
    ('rsssf/bhutan2012.html', 'https://www.rsssf.org/tablesb/bhutan2012.html', 'RSSSF_COPYRIGHT_NOTICE', 'original', 'evidence: first National League 2012/13, first match 15 Dec 2012'),
    ('rsssf/bhutanchamp.html', 'https://www.rsssf.org/tablesb/bhutanchamp.html', 'RSSSF_COPYRIGHT_NOTICE', 'original', 'evidence: National League champions list starts 2012/13'),
    ('wiki_en/Bhutan_2011_A-Division.html', 'https://en.wikipedia.org/wiki/2011_Bhutan_A-Division', 'CC BY-SA 4.0', 'secondary', 'evidence: last season with A-Division as top flight; table without match data'),
    ('wiki_en/Liga_Premier_de_Mexico.html', 'https://en.wikipedia.org/wiki/Liga_Premier_de_M%C3%A9xico', 'CC BY-SA 4.0', 'secondary', 'evidence: Liga Premier de Ascenso rebranded Serie A in June 2017'),
] + [(f'wiki_en_raw/LPA_{s}.wiki', f'https://en.wikipedia.org/w/index.php?title={s}_Liga_Premier_de_Ascenso_season&action=raw', 'CC BY-SA 4.0', 'secondary', 'cross-check: liguilla boxes cite ligamx.net report ids') for s in ['2011–12','2012–13','2013–14','2014–15','2015–16','2016–17']]:
    add(rel.split('/')[0], rel.split('/')[0].replace('_raw', ''), url, rel, lic, typ, note)
with open(os.path.join(HERE, 'sources.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow('source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes'.split(',')); w.writerows(src)
# coverage
cov = collections.defaultdict(list)
for r in rows: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow('scope,year,source_id,rows,first_date,last_date,endpoint_mix'.split(','))
    for k in sorted(cov):
        rs = cov[k]; em = collections.Counter(r['endpoint'] for r in rs)
        w.writerow([k[0], k[1], k[2], len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs), ';'.join(f'{a}={b}' for a, b in sorted(em.items()))])
# checks
keys = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in rows)
dups = [k for k, v in keys.items() if v > 1]
bad_date = [r for r in rows if not (N.LO <= r['date'] <= N.HI)]
bad_score = [r for r in rows if not (r['home_score'].isdigit() and r['away_score'].isdigit())]
print('rows', len(rows), 'dups', len(dups), 'bad_date', len(bad_date), 'bad_score', len(bad_score))
for k in sorted(cov): print(k, len(cov[k]))
# ---- cross-checks ----
cc = []; conf = []
# 1) Israel: sport5 vs one.co.il (2026-27, explicit home/away scores)
one = json.load(open(os.path.join(RAW, 'one_api', 'league721_allrounds.json')))
om = [m for r in one['rounds'].values() for m in r if m['isStarted']]
isr = [r for r in rows if r['scope'] == 'Soccer/Israel U19 Elite Division']
ONE_EN = {'הפועל ת"א': 'Hapoel Tel Aviv', 'הפועל ראשל"צ': 'Hapoel Rishon LeZion', 'הפועל חיפה': 'Hapoel Haifa', 'מכבי הרצליה': 'Maccabi Herzliya',
  'הפועל כפ"ס': 'Hapoel Kfar Saba', 'בני יהודה': 'Bnei Yehuda', 'הפועל פ"ת': 'Hapoel Petah Tikva', 'עירוני ק"ש': 'Hapoel Kiryat Shmona',
  'מ.ס. אשדוד': 'MS Ashdod', 'הפועל חדרה': 'Hapoel Hadera', 'הפועל רעננה': "Hapoel Ra'anana", 'הפועל רמה"ש': 'Hapoel Ramat HaSharon',
  'מכבי ת"א': 'Maccabi Tel Aviv', 'הפועל ירושלים': 'Hapoel Jerusalem', 'הפועל ב"ש': "Hapoel Be'er Sheva", 'מכבי חיפה': 'Maccabi Haifa',
  'מכבי נתניה': 'Maccabi Netanya', 'מכבי פ"ת': 'Maccabi Petah Tikva', 'בית"ר ירושלים': 'Beitar Jerusalem'}
idx = {(r['date'], r['home'], r['away']): r for r in isr}
ag = n = 0
for m in om:
    k = (m['date'][:10], ONE_EN[m['homeTeam']['name']] + ' U19', ONE_EN[m['awayTeam']['name']] + ' U19'); r = idx.get(k); n += 1
    if r and (int(r['home_score']), int(r['away_score'])) == (m['homeTeam']['score'], m['awayTeam']['score']): ag += 1
    else: conf.append(['Soccer/Israel U19 Elite Division', k[0], k[1], k[2], 'one', f"{m['homeTeam']['score']}-{m['awayTeam']['score']}", 'sport5', f"{r['home_score']}-{r['away_score']}" if r else 'MISSING', 'one.co.il vs sport5'])
cc.append(['Soccer/Israel U19 Elite Division', '2026', 'sport5', 'one', n, ag, n - ag, 'date exact + home + away + score; one.co.il gives explicit home/away scores'])
# 2) Israel: repository logged game P-074 (2026-08-25 Maccabi Herzliya U19 4-3 Hapoel Rishon LeZion U19)
r = idx.get(('2026-08-25', 'Maccabi Herzliya U19', 'Hapoel Rishon LeZion U19'))
cc.append(['Soccer/Israel U19 Elite Division', '2026', 'sport5', 'repo_P-074', 1, int(bool(r and (r['home_score'], r['away_score']) == ('4', '3'))), int(not (r and (r['home_score'], r['away_score']) == ('4', '3'))), 'repository settled record P-074'])
# 3) Mexico: ligamx official reports vs en.wikipedia LPA season pages (boxes cite the report id)
ag = n = 0
for f in sorted(glob.glob(os.path.join(RAW, 'wiki_en_raw', 'LPA_*.wiki'))):
    t = open(f, encoding='utf-8').read()
    for b in re.findall(r'\{\{Football box collapsible(.*?)\n\}\}', t, flags=re.S):
        rid = re.search(r'informeArbitral/(\d+)', b)
        if not rid: continue
        d = re.sub(r'\{\{.*?\}\}', '', re.search(r'\|\s*date\s*=\s*([^\n]*)', b).group(1)).strip()
        s = re.search(r'\|\s*score\s*=\s*([^\n]*)', b).group(1).strip()
        try: dd = datetime.datetime.strptime(d, '%d %B %Y').date()
        except ValueError: dd = None
        p = L.parse(gzip.open(os.path.join(L.RAW, f'{rid.group(1)}.html.gz'), 'rt', encoding='utf-8', errors='replace').read())
        sm = re.search(r'(\d+)\s*[–-]\s*(\d+)', s); lm = re.fullmatch(r'(\d+)\s*-\s*(\d+)', p['score'])
        ok_s = bool(sm and lm and sm.groups() == lm.groups())
        ok_d = bool(dd and abs((dd - datetime.date.fromisoformat(p['date'])).days) <= 1)
        n += 1
        if ok_s and ok_d: ag += 1
        else: conf.append(['Soccer/Mexico Liga Premier Serie A', p['date'], p['home'], p['away'], 'ligamx', p['score'].replace(' ', ''), 'wiki_en',
                           f'{d} {s}', f'informeArbitral/{rid.group(1)}; ' + ('wiki year typo (date off by one year, same day/month)' if dd and ok_s and (dd.month, dd.day) == tuple(map(int, p['date'][5:].split('-'))) else 'unresolved; matches.csv keeps the official ligamx report')])
cc.append(['Soccer/Mexico Liga Premier Serie A', '2011-2017', 'ligamx', 'wiki_en', n, ag, n - ag, 'liguilla boxes on en.wikipedia LPA season pages, matched by the cited report id; date within 1 day + score'])
with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['scope', 'years', 'source_a', 'source_b', 'compared', 'agree', 'disagree', 'method']); w.writerows(cc)
with open(os.path.join(HERE, 'conflicts.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['scope', 'date', 'home', 'away', 'source_a', 'score_a', 'source_b', 'value_b', 'note']); w.writerows(conf)
print(cc)
