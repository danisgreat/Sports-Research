"""other_r4 normaliser: Flashscore cached season pages -> matches.csv / unverified.csv + crosscheck/coverage files.

Run:  python3 -I normalize.py
Reads only the private raw cache written by capture.py (page.html embedded results feed + the same-site
"Show more matches" feed blocks the page itself loaded). Reads ONLY: event id, unix start time (AD),
home/away names (AE/AF), final scores (AG/AH), status (AB/AC), round (ER) and the stage header (ZA).
Odds fields are never read or written.
"""
import csv, datetime, glob, json, os, collections

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r4')
RAW = os.path.join(PRIV, 'raw', 'flashscore')
REPO = os.path.dirname(os.path.abspath(__file__))
COMBINED = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/combined.csv')
WIN_LO, WIN_HI = datetime.date(2011, 12, 16), datetime.date(2026, 12, 15)
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage',
       'endpoint', 'source_id', 'source_ref']

# scope-years still open for this agent (OPEN_AFTER_R3.csv); only these are admitted
OPEN = {('Baseball/CPBL', y) for y in range(2012, 2020)} | \
       {('Rugby Union/In Extenso SuperSevens', y) for y in range(2020, 2027)}


def blocks(d):
    h = open(os.path.join(d, 'page.html'), encoding='utf-8').read()
    i = h.find("initialFeeds['results']")
    if i >= 0:
        j = h.find('data: `', i)
        k = h.find('`', j + 7)
        yield 'page.html', h[j + 7:k]
    for f in sorted(glob.glob(os.path.join(d, 'feed_*.txt'))):
        yield os.path.basename(f), open(f, encoding='utf-8').read()


def events(slug):
    d = os.path.join(RAW, slug)
    ev = collections.OrderedDict()
    for name, t in blocks(d):
        za = ''
        for rec in t.split('¬~'):
            kv = {}
            for p in rec.split('¬'):
                if '÷' in p:
                    a, b = p.split('÷', 1)
                    kv.setdefault(a, b)
            if 'ZA' in kv:
                za = kv['ZA']
            if 'AA' in kv and kv['AA'] not in ev:
                ev[kv['AA']] = dict(za=za, file=name, **{k: kv.get(k, '') for k in
                                    ('AA', 'AD', 'AB', 'AC', 'AE', 'AF', 'AG', 'AH', 'ER')})
    return ev


def season_of(slug):
    s = slug.split('_')[-1] if '__supersevens' in slug else slug.split('cpbl-')[-1]
    return s


rows, unver, fs_all = [], [], collections.defaultdict(list)
for meta_f in sorted(glob.glob(os.path.join(RAW, '*', 'meta.json'))):
    slug = os.path.basename(os.path.dirname(meta_f))
    meta = json.load(open(meta_f))
    if slug.startswith('taiwan__cpbl'):
        scope, sport = 'Baseball/CPBL', 'Baseball'
    elif slug.startswith('france__supersevens'):
        scope, sport = 'Rugby Union/In Extenso SuperSevens', 'Rugby Union'
    else:
        continue
    for e in events(slug).values():
        if e['AB'] != '3':          # finished only
            continue
        if not (e['AG'].isdigit() and e['AH'].isdigit() and e['AE'] and e['AF'] and e['AD'].isdigit()):
            continue
        dt = datetime.datetime.fromtimestamp(int(e['AD']), datetime.timezone.utc)
        za = e['za']
        if sport == 'Baseball':
            stage = 'PLAYOFF' if 'Play Offs' in za else 'REG'
            endpoint = 'FINAL_INCL_EXTRA'
        else:
            stage = za.replace('FRANCE: ', '') + (f" / {e['ER']}" if e['ER'] else '')
            endpoint = {'3': 'FT', '10': 'AET'}.get(e['AC'], 'UNKNOWN_ET')
        r = dict(scope=scope, sport=sport, season=season_of(slug), date=dt.date().isoformat(),
                 home=e['AE'], away=e['AF'], home_score=e['AG'], away_score=e['AH'], neutral='',
                 stage=stage, endpoint=endpoint, source_id='flashscore',
                 source_ref=f"fs_event={e['AA']} | page={meta['url']} | file={slug}/{e['file']} | "
                            f"stage_hdr={za} | round={e['ER']} | status_AC={e['AC']} | "
                            f"start_utc={dt.strftime('%Y-%m-%dT%H:%MZ')} | date_basis=UTC")
        fs_all[scope].append(r)
        if not (WIN_LO <= dt.date() <= WIN_HI) or (scope, dt.year) not in OPEN:
            continue
        (rows if sport == 'Baseball' else unver).append(r)


def dedupe(rs):
    seen, out = set(), []
    for r in rs:
        k = (r['scope'], r['date'], r['home'], r['away'], r['source_id'], r['source_ref'].split(' | ')[0])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return sorted(out, key=lambda r: (r['scope'], r['date'], r['home']))


rows, unver = dedupe(rows), dedupe(unver)


# Flashscore internal duplicates: two different event ids with identical teams, score and start minute
# (e.g. one result filed both as a semi-final and as the 5th-8th place final). Neither copy is admitted.
def split_internal_dups(rs):
    g = collections.defaultdict(list)
    for r in rs:
        st = [x for x in r['source_ref'].split(' | ') if x.startswith('start_utc=')][0]
        g[(r['scope'], r['home'], r['away'], r['home_score'], r['away_score'], st)].append(r)
    keep, bad = [], []
    for r in rs:
        st = [x for x in r['source_ref'].split(' | ') if x.startswith('start_utc=')][0]
        (bad if len(g[(r['scope'], r['home'], r['away'], r['home_score'], r['away_score'], st)]) > 1 else keep).append(r)
    return keep, bad


rows, bad1 = split_internal_dups(rows)
unver, bad2 = split_internal_dups(unver)
internal_dups = bad1 + bad2


def write(path, rs, hdr=HDR):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=hdr, lineterminator='\n')
        w.writeheader()
        w.writerows(rs)


write(os.path.join(PRIV, 'matches.csv'), rows)
write(os.path.join(PRIV, 'unverified.csv'), unver)

# ---- cross-check Flashscore CPBL vs rows already admitted by earlier passes (combined.csv) ----
ZH = {'中信兄弟': 'CTBC Brothers', '台鋼雄鷹': 'TSG Hawks', '味全龍': 'Wei Chuan Dragons', '富邦悍將': 'Fubon Guardians',
      '樂天桃猿': 'Rakuten Monkeys', '統一7-ELEVEn獅': 'Uni Lions', 'Uni-President Lions': 'Uni Lions',
      'CTBC Brothers': 'CTBC Brothers'}
prior = [r for r in csv.DictReader(open(COMBINED, encoding='utf-8')) if r['scope'] == 'Baseball/CPBL']
fs_idx = collections.defaultdict(list)
for r in fs_all['Baseball/CPBL']:
    fs_idx[frozenset((r['home'], r['away']))].append(r)
cc, conflicts, used = [], [], set()
for p in prior:
    h, a = ZH.get(p['home'], p['home']), ZH.get(p['away'], p['away'])
    pd = datetime.date.fromisoformat(p['date'])
    cands = [f for f in fs_idx[frozenset((h, a))]
             if abs((datetime.date.fromisoformat(f['date']) - pd).days) <= 1 and id(f) not in used]
    # prefer same-date, then same score (doubleheaders)
    def score_match(f):
        fh, fa = (f['home_score'], f['away_score']) if f['home'] == h else (f['away_score'], f['home_score'])
        return fh == p['home_score'] and fa == p['away_score']
    cands.sort(key=lambda f: (not score_match(f), f['date'] != p['date']))
    if not cands:
        res, f = 'NOT_FOUND_IN_FLASHSCORE', None
    else:
        f = cands[0]
        used.add(id(f))
        orient = 'same' if f['home'] == h else 'reversed'
        res = ('AGREE' if score_match(f) else 'SCORE_DIFFERS') + ('' if orient == 'same' else '_HOME_AWAY_REVERSED')
    cc.append(dict(scope='Baseball/CPBL', prior_source=p['source_id'], prior_date=p['date'], prior_home=p['home'],
                   prior_away=p['away'], prior_score=f"{p['home_score']}-{p['away_score']}",
                   new_source='flashscore', new_date=f['date'] if f else '', new_home=f['home'] if f else '',
                   new_away=f['away'] if f else '', new_score=f"{f['home_score']}-{f['away_score']}" if f else '',
                   result=res))
    if not res.startswith('AGREE'):
        conflicts.append(cc[-1])
for r in internal_dups:
    conflicts.append(dict(scope=r['scope'], prior_source='flashscore', prior_date=r['date'], prior_home=r['home'],
                          prior_away=r['away'], prior_score=f"{r['home_score']}-{r['away_score']}",
                          new_source='flashscore', new_date=r['date'], new_home=r['home'], new_away=r['away'],
                          new_score=r['stage'] + ' | ' + r['source_ref'].split(' | ')[0],
                          result='FLASHSCORE_INTERNAL_DUPLICATE_EXCLUDED'))
CCH = ['scope', 'prior_source', 'prior_date', 'prior_home', 'prior_away', 'prior_score', 'new_source', 'new_date',
       'new_home', 'new_away', 'new_score', 'result']
write(os.path.join(REPO, 'crosscheck.csv'), cc, CCH)
write(os.path.join(REPO, 'conflicts.csv'), conflicts, CCH)

# ---- coverage ----
cov = collections.defaultdict(list)
for r in rows + unver:
    cov[(r['scope'], r['date'][:4])].append(r)
with open(os.path.join(REPO, 'coverage.csv'), 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix', 'file'])
    for (s, y), rs in sorted(cov.items()):
        mix = collections.Counter(r['endpoint'] for r in rs)
        w.writerow([s, y, 'flashscore', len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs),
                    ';'.join(f'{k}:{v}' for k, v in sorted(mix.items())),
                    'matches.csv' if rs[0]['sport'] == 'Baseball' else 'unverified.csv'])

# ---- checks ----
allr = rows + unver
keys = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in allr)
dups = [k for k, v in keys.items() if v > 1]
print('matches', len(rows), 'unverified', len(unver), 'internal dups excluded', len(internal_dups), 'dup keys', len(dups), dups[:5])
print('out of window', sum(not (WIN_LO <= datetime.date.fromisoformat(r['date']) <= WIN_HI) for r in allr))
print('bad scores', sum(not (r['home_score'].isdigit() and r['away_score'].isdigit()) for r in allr))
print('crosscheck', collections.Counter(c['result'] for c in cc))
for (s, y), rs in sorted(cov.items()):
    print(s, y, len(rs), collections.Counter(r['stage'].split(' / ')[0] for r in rs).most_common())
