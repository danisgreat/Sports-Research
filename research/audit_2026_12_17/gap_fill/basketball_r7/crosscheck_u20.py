#!/usr/bin/env python3
"""U20 2011-12: rebuild the regular-season table from the UrheiluSuomi games (381 of 384; the 3 Sport-SaiPa games are not
listed) and compare it with the hockeyarchives final table (W, OTW, OTL, L, goals) for the 14 teams whose 48 games are all
listed. Also compares UrheiluSuomi with ice_hockey_r6's admitted hockeyarchives playoff rows and HPK club-post rows."""
import csv, os, collections
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/')
HA = {'Jokerit': (32,4,5,7,204,108), 'Blues': (28,7,6,7,224,153), 'Ässät': (27,5,1,15,182,139), 'JYP': (23,5,5,15,176,155),
      'HIFK': (22,6,4,16,168,129), 'KalPa': (23,5,1,19,182,160), 'HPK': (25,1,3,19,176,164), 'Kärpät': (22,3,3,20,165,146),
      'TPS': (21,2,8,17,174,159), 'Pelicans': (18,5,4,21,150,156), 'Ilves': (17,2,6,23,144,184), 'Tappara': (18,1,4,25,164,193),
      'Sport': (15,6,1,26,139,182), 'Lukko': (14,2,4,28,137,169), 'K-Vantaa': (12,0,2,34,167,263), 'SaiPa': (9,4,1,34,136,228)}
# (hockeyarchives Finjun2012.htm 'Classement (48 matches)': V VP DP D BP-BC, cached by ice_hockey_r6)
hg = [r for r in csv.DictReader(open(P + 'basketball_r7/u20_2011_12_all_games.csv'))]
T = collections.defaultdict(lambda: [0]*6)
for r in hg:
    h, a, hs, as_, flag, stage = r['home'], r['away'], int(r['home_score']), int(r['away_score']), r['flag'], r['stage']
    if stage != 'RUNKOSARJA': continue
    T[h][4] += hs; T[h][5] += as_; T[a][4] += as_; T[a][5] += hs
    w, l = (h, a) if hs > as_ else (a, h)
    if flag: T[w][1] += 1; T[l][2] += 1
    else: T[w][0] += 1; T[l][3] += 1
out = []
for t, ref in HA.items():
    got = tuple(T[t]); out.append([t, sum(got[:4]), ' '.join(map(str, got)), ' '.join(map(str, ref)), 'AGREE' if got == ref else 'DIFF'])
with open(P + 'basketball_r7/xcheck_u20_table.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['team', 'games_listed', 'urheilusuomi W OTW OTL L GF GA', 'hockeyarchives W OTW OTL L GF GA', 'result']); w.writerows(out)
for o in out: print(o)
# --- per-game: UrheiluSuomi vs ice_hockey_r6 rows (hockeyarchives admitted playoffs 2012 + HPK club-post rows)
R6 = P + 'ice_hockey_r6/'
ref = [(r, 'hockeyarchives') for r in csv.DictReader(open(R6 + 'matches.csv')) if r['season'] == '2011-2012']
ref += [(r, 'hpk') for r in csv.DictReader(open(R6 + 'crosscheck_only.csv')) if r['season'] == '2011-2012' and r['source_id'] == 'hpk']
idx = {(r['date'], r['home'], r['away']): r for r in hg}
res = []
for r, src in ref:
    u = idx.get((r['date'], r['home'], r['away']))
    st = 'NO_PAIR' if not u else ('AGREE' if (u['home_score'], u['away_score']) == (r['home_score'], r['away_score']) else 'DISAGREE')
    res.append([src, r['date'], r['home'], r['away'], f"{r['home_score']}-{r['away_score']}", f"{u['home_score']}-{u['away_score']}" if u else '', st])
with open(P + 'basketball_r7/xcheck_u20_games.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['ref_source', 'date', 'home', 'away', 'ref_score', 'urheilusuomi_score', 'result']); w.writerows(res)
print(collections.Counter((x[0], x[-1]) for x in res))
