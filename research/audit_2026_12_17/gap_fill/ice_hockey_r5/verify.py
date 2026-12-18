#!/usr/bin/env python3
"""ice_hockey_r5 checks and cross-checks. Run with python3 -I after normalize.py. Writes crosscheck.csv/conflicts.csv
into the repo folder and prints a summary."""
import os, re, csv, html, json, hashlib, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r5')
COMB = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/combined.csv')
LO, HI = '2011-12-16', '2026-12-15'
D = datetime.date.fromisoformat
def rd(n): return list(csv.DictReader(open(os.path.join(PRIV, n), encoding='utf-8')))
M = rd('matches.csv'); X = rd('crosscheck_only.csv'); E = rd('extra_not_in_open.csv'); O = rd('outside_window.csv')
xc, conf = [], []

# ---- basic checks
k = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in M)
print('dup keys', sum(1 for v in k.values() if v > 1))
print('out of window', sum(1 for r in M if not (LO <= r['date'] <= HI)))
print('bad scores', sum(1 for r in M if not (r['home_score'].isdigit() and r['away_score'].isdigit())))
print('level finals', sum(1 for r in M if r['home_score'] == r['away_score']))

def match_sources(A, B, label, scope, tolerance=1):
    """A: new-source rows, B: reference rows (dicts). Team names mapped by votes on date+score."""
    idx = collections.defaultdict(list)
    for r in B: idx[r['date']].append(r)
    votes = collections.defaultdict(collections.Counter)
    for a in A:
        for dd in range(-tolerance, tolerance + 1):
            for b in idx[(D(a['date']) + datetime.timedelta(dd)).isoformat()]:
                if (a['home_score'], a['away_score']) == (b['home_score'], b['away_score']):
                    votes[a['home']][b['home']] += 1; votes[a['away']][b['away']] += 1
    tm = {t: v.most_common(1)[0][0] for t, v in votes.items() if v.most_common(1)[0][1] >= 3}
    agree = dis = miss = 0
    for a in A:
        h, w = tm.get(a['home']), tm.get(a['away'])
        f = None; swapped = False
        for dd in sorted(range(-tolerance, tolerance + 1), key=abs):
            for b in idx[(D(a['date']) + datetime.timedelta(dd)).isoformat()]:
                if (b['home'], b['away']) == (h, w): f = b; break
                if (b['home'], b['away']) == (w, h): f = b; swapped = True; break
            if f: break
        if not f: miss += 1; continue
        sa = (a['home_score'], a['away_score']); sb = (f['home_score'], f['away_score'])
        if swapped: sb = sb[::-1]
        if sa == sb and not swapped: agree += 1
        else:
            dis += 1
            conf.append([scope, a['date'], a['home'], a['away'], '%s-%s' % sa, a['source_id'], f['date'], f['home'], f['away'],
                         '%s-%s' % (f['home_score'], f['away_score']), f['source_id'], 'home/away swapped' if swapped else 'score differs', label])
    xc.append([scope, label, len(A), agree, dis, miss])
    print(label, 'compared', agree + dis, 'agree', agree, 'disagree', dis, 'unmatched', miss)
    return tm

comb = [r for r in csv.DictReader(open(COMB, encoding='utf-8'))]
# A. Finland: leijonat 2017-18 vs Flashscore rows already admitted
fin_fs = [r for r in comb if r['scope'] == 'Ice Hockey/Finland U20 SM-sarja' and r['season'] == '2017-2018']
match_sources([r for r in X if r['scope'] == 'Ice Hockey/Finland U20 SM-sarja'], fin_fs,
              'leijonat 2017-18 vs flashscore_results (combined.csv)', 'Ice Hockey/Finland U20 SM-sarja')
# B. Kazakhstan: shaiba Sep-Dec 2013 vs Flashscore rows already admitted
kz_fs = [r for r in comb if r['scope'] == 'Ice Hockey/Kazakhstan Pro Hokei Ligasy' and '2013-09-01' <= r['date'] <= '2013-12-31']
match_sources([r for r in X if r['scope'] == 'Ice Hockey/Kazakhstan Pro Hokei Ligasy' and r['date'] < '2014-01-01'], kz_fs,
              'shaiba Sep-Dec 2013 vs flashscore_results (combined.csv)', 'Ice Hockey/Kazakhstan Pro Hokei Ligasy')
kz_fs25 = [r for r in comb if r['scope'] == 'Ice Hockey/Kazakhstan Pro Hokei Ligasy' and '2025-09-25' <= r['date'] <= '2025-11-05']
match_sources([r for r in X if r['scope'] == 'Ice Hockey/Kazakhstan Pro Hokei Ligasy' and r['date'] >= '2025-01-01'], kz_fs25,
              'shaiba Oct 2025 vs flashscore_results (combined.csv)', 'Ice Hockey/Kazakhstan Pro Hokei Ligasy')

# C. Kazakhstan playoffs vs hockeyarchives.info (teams + score, date inside the round's listed dates)
HA = {'Kazakhstan2012': 'c8001f74e61ef6ac', 'Kazakhstan2013': 'ebb9583b0cc0d77a'}
KEY = {'Beïbarys': 'Бейбарыс', 'Beibarys': 'Бейбарыс', 'Almaty': 'Алматы', 'Sary': 'Сарыарка', 'Gornyak': 'Горняк',
       'Ertis': 'Иртыш', 'Arlan': 'Арлан', 'Arystan': 'Арыстан', 'Astana': 'Астана', 'Barys': 'Барыс', 'Torpedo': 'Торпедо'}
MON = {'janvier': 1, 'février': 2, 'mars': 3, 'avril': 4}
def ru(name):
    for k2, v in KEY.items():
        if k2 in name: return v
    return None
allk = [r for r in M + E + O + X if r['scope'] == 'Ice Hockey/Kazakhstan Pro Hokei Ligasy']
ha_ag = ha_dis = ha_miss = 0
for pg, fid in HA.items():
    t = open(os.path.join(PRIV, 'raw/hockeyarchives', fid + '.html'), encoding='latin-1').read()
    t = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
    year = int(pg[-4:])
    for blk in re.finditer(r'(Quarts de finale|Demi-finales|Finale|Match pour la troisième place) \(([^)]*)\)(.*?)(?=Quarts de finale \(|Demi-finales \(|Finale \(|Match pour la|Meilleurs|Le |La |Les |$)', t):
        days = [int(x) for x in re.findall(r'\b(\d{1,2})\b', blk.group(2))]
        mons = [MON[m] for m in re.findall(r'(janvier|février|mars|avril)', blk.group(2))]
        if not mons: continue
        for g in re.finditer(r'([A-ZÉ][\w\-ïë\' ]+?) - ([A-ZÉ][\w\-ïë\' ]+?) (\d+)-(\d+)', blk.group(3)):
            h, a = ru(g.group(1)), ru(g.group(2))
            cands = [r for r in allk if r['date'][:4] == str(year) and h and a and h in r['home'] and a in r['away']
                     and '%s-%s' % (r['home_score'], r['away_score']) == '%s-%s' % (g.group(3), g.group(4))
                     and int(r['date'][5:7]) in mons and int(r['date'][8:]) in days]
            if cands: ha_ag += 1
            else:
                same_teams = [r for r in allk if r['date'][:4] == str(year) and h and a and h in r['home'] and a in r['away'] and int(r['date'][5:7]) in mons and int(r['date'][8:]) in days]
                if same_teams and not cands:
                    ha_dis += 1
                    conf.append(['Ice Hockey/Kazakhstan Pro Hokei Ligasy', '', g.group(1), g.group(2), '%s-%s' % (g.group(3), g.group(4)), 'hockeyarchives',
                                 ';'.join(r['date'] for r in same_teams), '', '', ';'.join(r['home_score'] + '-' + r['away_score'] for r in same_teams), 'shaiba', 'score differs', pg])
                else: ha_miss += 1
xc.append(['Ice Hockey/Kazakhstan Pro Hokei Ligasy', 'hockeyarchives.info playoff lists 2011-12 and 2012-13 vs shaiba (teams+score, date in round list)', '', ha_ag, ha_dis, ha_miss])
print('hockeyarchives KZ playoffs agree', ha_ag, 'disagree', ha_dis, 'not in shaiba', ha_miss)

# D. Latvia 2011-12: LHF games aggregated into standings vs hockeyarchives.info standings
lv = [r for r in M + E + O if r['scope'] == 'Ice Hockey/Latvia Premjerliga' and r['season'] == '2011-2012']
lvsk = [r for r in rd('skipped.csv') if r['source_id'] == 'lhf']
st = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
for r in lv:
    x, y = int(r['home_score']), int(r['away_score']); extra = r['endpoint'] != 'FINAL_REG'
    for t, gf, ga in ((r['home'], x, y), (r['away'], y, x)):
        s = st[t]; s[4] += gf; s[5] += ga
        s[(1 if extra else 0) if gf > ga else (2 if extra else 3)] += 1
HAL = {'HK Ozolnieki/MONARCH': (29, 1, 2, 4, 190, 95), 'SMScredit.lv': (23, 5, 0, 8, 210, 120), 'Liepājas Metalurgs 2': (22, 3, 3, 8, 178, 89),
       'Dinamo Juniors': (20, 1, 3, 12, 170, 111), 'Zemgale Jelgava': (20, 2, 0, 14, 173, 158), 'Elektrēnu Energija': (12, 2, 6, 16, 138, 143),
       'SK Rīga 96': (13, 2, 2, 19, 113, 147), 'Prizma/IHS': (12, 2, 3, 19, 115, 143), 'DHK Latgale': (9, 1, 0, 26, 110, 176), 'HS Rīga/LSPA': (0, 1, 1, 34, 91, 306)}
same = [t for t in HAL if tuple(st[t]) == HAL[t]]
print('Latvia 2011-12 standings identical for', len(same), 'of 10 clubs:', same)
xc.append(['Ice Hockey/Latvia Premjerliga', 'lhf 2011-12 regular-season games aggregated vs hockeyarchives.info standings (W, OTW/SOW, OTL/SOL, L, GF, GA per club)', 10, len(same), 10 - len(same), 0])
for t in HAL:
    if tuple(st[t]) != HAL[t]:
        conf.append(['Ice Hockey/Latvia Premjerliga', '2011-12 season', t, '', 'lhf aggregate %s' % (st[t],), 'lhf', '', '', '', 'hockeyarchives %s' % (HAL[t],), 'hockeyarchives', 'season aggregate differs (one or more games)', 'standings'])

# E. Jastar: jas.ligasy.kz vs shaiba youth games (Oct 2025 sample) and the repository's settled event P-702
jy = [r for r in X if r['scope'] == 'Ice Hockey/Jastar Hokei Ligasy']
if jy:
    match_sources(jy, [r for r in M if r['scope'] == 'Ice Hockey/Jastar Hokei Ligasy' and r['date'][:7] in ('2025-09', '2025-10', '2025-11')],
                  'shaiba youth-league games Oct 2025 vs jas_ligasy', 'Ice Hockey/Jastar Hokei Ligasy')
p702 = [r for r in M if r['scope'] == 'Ice Hockey/Jastar Hokei Ligasy' and r['date'] == '2026-11-22' and r['home'] == 'Aqtóbe' and r['away'] == 'Torpedo']
print('P-702 (repository: Aktobe U20 6-3 Torpedo U20, 22 Nov 2026, regulation):', [(r['home_score'], r['away_score'], r['endpoint']) for r in p702])
xc.append(['Ice Hockey/Jastar Hokei Ligasy', 'repository settled event P-702 vs jas_ligasy', 1, int(bool(p702) and p702[0]['home_score'] == '6' and p702[0]['away_score'] == '3'), 0, 0])

with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'comparison', 'rows_new_source', 'agree', 'disagree', 'unmatched']); w.writerows(xc)
with open(os.path.join(HERE, 'conflicts.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'date', 'home', 'away', 'score', 'source_id', 'other_date', 'other_home', 'other_away', 'other_score', 'other_source_id', 'kind', 'comparison'])
    w.writerows(conf)
print('conflicts', len(conf))

# ---- coverage.csv (admitted rows only) and season-size summary
cov = collections.defaultdict(list)
for r in M: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
    for (sc, y, src), rr in sorted(cov.items()):
        em = collections.Counter(r['endpoint'] for r in rr)
        w.writerow([sc, y, src, len(rr), min(r['date'] for r in rr), max(r['date'] for r in rr), ' '.join('%s=%d' % kv for kv in sorted(em.items()))])
print('--- season sizes (all rows of each source season, any file)')
allrows = M + E + O + X
ss = collections.Counter((r['scope'], r['season'], r['source_id'], r['stage'].split(':')[0] or '?') for r in allrows)
for k in sorted(ss): print(k, ss[k])
# per-club games per season (regular stage) for balance check
bal = collections.defaultdict(collections.Counter)
for r in allrows:
    if r['stage'] in ('REG', ''):
        bal[(r['scope'], r['season'], r['source_id'])][r['home']] += 1; bal[(r['scope'], r['season'], r['source_id'])][r['away']] += 1
for k in sorted(bal): print('balance', k, sorted(set(bal[k].values())), len(bal[k]))
