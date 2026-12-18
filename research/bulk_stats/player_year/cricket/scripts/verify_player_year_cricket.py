"""Checks for cricket_player_year.csv.gz and the coverage table.
Run: python3 -I verify_player_year_cricket.py <B>
Writes data/coverage_by_competition_year.csv, data/checks_innings_by_competition_year.csv,
       data/checks_vs_player_match_tables.csv, data/hand_check_20_rows.csv, verify_log.txt (in player_year/cricket/)
"""
import sys, os, csv, gzip, json, random, collections, time
import pandas as pd, numpy as np

B = sys.argv[1]
IN = f'{B}/cricket/data'
OUT = f'{B}/player_year/cricket'
D = OUT + '/data'
LOG = open(OUT + '/verify_log.txt', 'w')
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
CUTOFF = '2026-12-09'

m = pd.read_csv(f'{IN}/matches.csv', dtype=str, keep_default_na=False)
inn = pd.read_csv(f'{IN}/innings.csv', dtype=str, keep_default_na=False)
for c in ['innings', 'runs', 'wickets', 'legal_balls', 'extras', 'byes', 'legbyes', 'wides', 'noballs', 'penalty', 'super_over']:
    inn[c] = inn[c].astype(int)
m = m[(m.start_date != '') & (m.start_date <= CUTOFF)].copy()
m['year'] = m.start_date.str[:4].astype(int)
m['competition'] = m.competition.where(m.competition != '', '(no event name recorded)')
inn = inn[inn.match_id.isin(set(m.match_id))]
final = pd.read_csv(f'{D}/cricket_player_year.csv.gz', dtype={'source_player_id': str}, keep_default_na=False, low_memory=False)
bat = pd.read_csv(f'{D}/_intermediate/bat_innings.csv.gz', dtype={'match_id': str}, keep_default_na=False)
bowl = pd.read_csv(f'{D}/_intermediate/bowl_innings.csv.gz', dtype={'match_id': str}, keep_default_na=False)
fld = pd.read_csv(f'{D}/_intermediate/fld_innings.csv.gz', dtype={'match_id': str}, keep_default_na=False)
ib = pd.read_csv(f'{D}/_intermediate/innings_from_balls.csv.gz', dtype={'match_id': str})
log('final rows', len(final), 'matches', len(m), 'innings', len(inn))

fl0 = pd.read_csv(f'{IN}/delivery_flags.csv', dtype=str, keep_default_na=False)
# ============================================================ (1) innings-level checks
K = ['match_id', 'innings']
bat['innings'] = bat.innings.astype(int); bowl['innings'] = bowl.innings.astype(int); fld['innings'] = fld.innings.astype(int); inn['innings'] = inn.innings.astype(int); ib['innings'] = ib.innings.astype(int)
sb = bat.groupby(K).agg(bat_runs=('runs', 'sum'), bat_out=('out', 'sum') if 'out' in bat else ('out_kind', lambda s: (s != '').sum()),
                        bat_caught=('out_kind', lambda s: s.isin(['caught', 'caught and bowled']).sum())).reset_index()
KINDS_BC = {'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'}
bat['non_bowler_out'] = (bat.out_kind != '') & (~bat.out_kind.isin(KINDS_BC))
sb2 = bat.groupby(K).non_bowler_out.sum().rename('non_bowler_dismissals').reset_index()
sw = bowl.groupby(K).agg(bowl_conceded=('conceded', 'sum'), bowl_legal=('legal', 'sum'), bowl_wides=('wides', 'sum'), bowl_nb=('noballs', 'sum'), bowl_wk=('wk', 'sum')).reset_index()
sf = fld.groupby(K).agg(catches=('catches', 'sum'), stumpings=('stumpings', 'sum'), run_outs=('run_outs', 'sum')).reset_index()
c = inn.merge(sb, on=K, how='left').merge(sb2, on=K, how='left').merge(sw, on=K, how='left').merge(sf, on=K, how='left').merge(ib, on=K, how='left', suffixes=('', '_ball'))
c['has_balls'] = c.sum_runs_total.notna()
for col in ['bat_runs', 'bat_out', 'bat_caught', 'non_bowler_dismissals', 'bowl_conceded', 'bowl_legal', 'bowl_wides', 'bowl_nb', 'bowl_wk', 'catches', 'stumpings', 'run_outs']:
    c[col] = c[col].fillna(0)
log('innings in innings.csv', len(c), 'with ball data', int(c.has_balls.sum()), 'without', int((~c.has_balls).sum()))
# innings with no ball data: should be 0-run, 0-wicket
nb_ = c[~c.has_balls]
log('innings with no deliveries: runs sum', int(nb_.runs.sum()), 'wickets sum', int(nb_.wickets.sum()), '(rows:', len(nb_), ')')
c = c[c.has_balls].copy()
c['ok_bat_plus_extras'] = (c.bat_runs + c.extras == c.runs)
c['ok_balls_total'] = (c.sum_runs_total == c.runs) & (c.sum_runs_batter == c.bat_runs)
c['ok_bowler_runs'] = (c.bowl_conceded + c.byes + c.legbyes + c.penalty == c.runs)
c['ok_legal_balls'] = (c.bowl_legal == c.legal_balls)
c['ok_wides'] = (c.bowl_wides == c.wides)
c['ok_noballs'] = (c.bowl_nb == c.noballs)
c['ok_wickets_bowler_plus_other'] = (c.bowl_wk + c.non_bowler_dismissals == c.wickets)
c['ok_wickets_batters_out'] = (c.bat_out == c.wickets)
c['ok_catches_vs_caught'] = (c.catches == c.bat_caught)   # differs where a substitute fielder took the catch
c = c.merge(m[['match_id', 'competition', 'year', 'match_type', 'gender']], on='match_id', how='left')
chk_cols = [x for x in c.columns if x.startswith('ok_')]
g = c.groupby(['competition', 'year']).agg(innings=('match_id', 'size'), **{x: (x, 'sum') for x in chk_cols}).reset_index()
for x in chk_cols: g[x.replace('ok_', 'pct_')] = (100 * g[x] / g.innings).round(2)
g = g.rename(columns={x: x.replace('ok_', 'n_ok_') for x in chk_cols})
g.rename(columns={'year': 'calendar_year'}).to_csv(f'{D}/checks_innings_by_competition_year.csv', index=False)
tot = {x: (int(c[x].sum()), round(100 * c[x].mean(), 3)) for x in chk_cols}
log('INNINGS CHECKS (n innings =', len(c), ') [count ok, % ok]:'); [log('  ', k, v) for k, v in tot.items()]
for x in chk_cols:
    bad = c[~c[x]]
    if 0 < len(bad) <= 600 and x != 'ok_catches_vs_caught':
        log(f'  failures {x}: {len(bad)} innings; competitions: ', dict(collections.Counter(bad.competition).most_common(6)))
bad = c[~c.ok_wickets_bowler_plus_other]
if len(bad): log('  sample wickets mismatches', bad[['match_id', 'innings', 'wickets', 'bowl_wk', 'non_bowler_dismissals', 'bat_out']].head(8).to_dict('records'))
bad = c[~c.ok_bat_plus_extras]
if len(bad): log('  sample runs mismatches', bad[['match_id', 'innings', 'runs', 'bat_runs', 'extras']].head(8).to_dict('records'))
bad = c[~c.ok_noballs | ~c.ok_wides]
if len(bad): log('  sample wides/noballs mismatches', bad[['match_id', 'innings', 'wides', 'bowl_wides', 'noballs', 'bowl_nb']].head(8).to_dict('records'))
_subinn = set((r.match_id, int(r.innings)) for r in fl0[fl0.substitute_fielders != ''].itertuples())
_fail = c[~c.ok_catches_vs_caught]
log('  catches-vs-caught mismatching innings:', len(_fail), '; of which innings containing a substitute-fielder delivery:', sum((a, b) in _subinn for a, b in zip(_fail.match_id, _fail.innings)), '; mismatches where mine > caught dismissals:', int((_fail.catches > _fail.bat_caught).sum()))
sub_catch_diff = int((c.bat_caught - c.catches).sum())
log('  total caught dismissals - catches credited =', sub_catch_diff, '(substitute-fielder credits skipped per build log: 1,847 incl. run-outs/stumpings)')

# ============================================================ (2) conservation final table vs intermediate (main innings only)
b0 = bat[bat.super_over == 0]; w0 = bowl[bowl.super_over == 0]; f0 = fld[fld.super_over == 0]
exp = {'runs': b0.runs.sum(), 'balls_faced': b0.balls.sum(), 'fours': b0.fours.sum(), 'sixes': b0.sixes.sum(), 'dismissals': (b0.out_kind != '').sum(),
       'innings_batted': len(b0), 'balls_bowled': w0.legal.sum(), 'runs_conceded': w0.conceded.sum(), 'wickets': w0.wk.sum(), 'wides': w0.wides.sum(),
       'no_balls': w0.noballs.sum(), 'maidens': w0.maidens.sum(), 'catches': f0.catches.sum(), 'stumpings': f0.stumpings.sum(), 'run_outs': f0.run_outs.sum(),
       'so_runs': bat[bat.super_over == 1].runs.sum(), 'so_balls_bowled': bowl[bowl.super_over == 1].legal.sum()}
log('CONSERVATION final table sum vs player-innings tables:')
for k, v in exp.items():
    fv = int(final[k].sum()); log(f'  {k}: final {fv} expected {int(v)} {"OK" if fv == int(v) else "MISMATCH"}')
# ball-level grand totals directly from deliveries (non super over)
log('  matches in final table', final.match_ids.str.split(';').explode().nunique(), 'of', len(m))
so_inn = inn[inn.super_over == 1]
log('  super-over innings excluded from main columns (kept in so_* columns):', len(so_inn))

# ============================================================ (3) cross-check vs existing player_match_* tables
def cmp(name, mine, ref, keys, cols):
    ref = ref.copy()
    mm = mine.merge(ref, on=keys, how='outer', suffixes=('', '_ref'), indicator=True)
    rows = []
    both = mm[mm._merge == 'both']
    rows.append((name, 'rows only in mine', int((mm._merge == 'left_only').sum()), len(mm)))
    rows.append((name, 'rows only in existing table', int((mm._merge == 'right_only').sum()), len(mm)))
    for a, b in cols:
        ne = (both[a].astype(float) != both[b].astype(float))
        rows.append((name, f'{a} differs', int(ne.sum()), len(both)))
    return rows, mm
allrows = []
ref = pd.read_csv(f'{IN}/player_match_batting.csv', dtype=str, keep_default_na=False); ref = ref[ref.match_id.isin(set(m.match_id))]
for k in ['innings', 'runs', 'balls', 'fours', 'sixes', 'dismissed']: ref[k] = ref[k].astype(int)
mine = bat[bat.super_over.notna()].copy(); mine['out'] = (mine.out_kind != '').astype(int)
mine = mine.rename(columns={'name': 'player'})[['match_id', 'innings', 'player', 'runs', 'balls', 'fours', 'sixes', 'out']]
r_, mm = cmp('batting', mine, ref.rename(columns={'dismissed': 'dismissed_ref_'})[['match_id', 'innings', 'player', 'runs', 'balls', 'fours', 'sixes', 'dismissed_ref_']].rename(columns=lambda x: x if x in ('match_id', 'innings', 'player') else x + '_ref'), ['match_id', 'innings', 'player'],
             [('runs', 'runs_ref'), ('balls', 'balls_ref'), ('fours', 'fours_ref'), ('sixes', 'sixes_ref')])
allrows += r_
# dismissed: existing table counts retired hurt as dismissed=1 (see build.py); compare with and without
bo = mm[mm._merge == 'both']
nd = (bo.out != bo.dismissed_ref__ref)
allrows.append(('batting', 'dismissed differs (existing table marks retired hurt / retired not out as dismissed)', int(nd.sum()), len(bo)))
ref = pd.read_csv(f'{IN}/player_match_bowling.csv', dtype=str, keep_default_na=False); ref = ref[ref.match_id.isin(set(m.match_id))]
for k in ['innings', 'legal_balls', 'runs_conceded', 'wickets', 'wides', 'noballs', 'dots', 'fours_conceded', 'sixes_conceded', 'maidens']: ref[k] = ref[k].astype(int)
mine = bowl.rename(columns={'name': 'player', 'legal': 'legal_balls', 'conceded': 'runs_conceded', 'wk': 'wickets', 'noballs': 'noballs', 'dots': 'dots', 'f4': 'fours_conceded', 'f6': 'sixes_conceded'})[
    ['match_id', 'innings', 'player', 'legal_balls', 'runs_conceded', 'wickets', 'wides', 'noballs', 'dots', 'fours_conceded', 'sixes_conceded', 'maidens']]
refc = ref[['match_id', 'innings', 'player', 'legal_balls', 'runs_conceded', 'wickets', 'wides', 'noballs', 'dots', 'fours_conceded', 'sixes_conceded', 'maidens']].rename(columns=lambda x: x if x in ('match_id', 'innings', 'player') else x + '_ref')
r_, mmb = cmp('bowling', mine, refc, ['match_id', 'innings', 'player'], [(x, x + '_ref') for x in ['legal_balls', 'runs_conceded', 'wickets', 'wides', 'noballs', 'dots', 'fours_conceded', 'sixes_conceded', 'maidens']])
allrows += r_
ref = pd.read_csv(f'{IN}/player_match_fielding.csv', dtype=str, keep_default_na=False); ref = ref[ref.match_id.isin(set(m.match_id))]
for k in ['innings', 'catches', 'stumpings', 'run_outs']: ref[k] = ref[k].astype(int)
mine = fld.rename(columns={'name': 'player'})[['match_id', 'innings', 'player', 'catches', 'stumpings', 'run_outs']]
refc = ref[['match_id', 'innings', 'player', 'catches', 'stumpings', 'run_outs']].rename(columns=lambda x: x if x in ('match_id', 'innings', 'player') else x + '_ref')
r_, mmf = cmp('fielding', mine, refc, ['match_id', 'innings', 'player'], [(x, x + '_ref') for x in ['catches', 'stumpings', 'run_outs']])
allrows += r_
res = pd.DataFrame(allrows, columns=['table', 'comparison', 'n_differ', 'n_compared'])
res['pct_differ'] = (100 * res.n_differ / res.n_compared).round(4)
res.to_csv(f'{D}/checks_vs_player_match_tables.csv', index=False)
log('CROSS-CHECK vs existing cricket/data player_match_* tables (they were built from the raw JSON, not from deliveries.csv.gz):')
for r in res.itertuples(): log(f'  {r.table}: {r.comparison}: {r.n_differ} of {r.n_compared} ({r.pct_differ}%)')
# explain bowling wickets differences by kind
d_w = mmb[(mmb._merge == 'both') & (mmb.wickets != mmb.wickets_ref)]
_ro = mmf[mmf._merge == 'right_only']
_subnames = set()
for r in fl0[fl0.substitute_fielders != ''].itertuples():
    for nm in r.substitute_fielders.split(';'): _subnames.add((r.match_id, nm))
log('  fielding rows only in existing table:', len(_ro), '; of which the player is a flagged substitute fielder in that match:', sum((a, b) in _subnames for a, b in zip(_ro.match_id, _ro.player)))
log('  bowling wickets differ rows:', len(d_w), '; sum(mine - existing) =', int((d_w.wickets - d_w.wickets_ref).sum()), '(existing credits timed out / handled / hit-twice to bowler; mine credits 6 standard kinds only)')
d_m = mmb[(mmb._merge == 'both') & (mmb.maidens != mmb.maidens_ref)]
log('  bowling maidens differ rows:', len(d_m), '; sum(mine - existing) =', int((d_m.maidens - d_m.maidens_ref).sum()), '(mine: one bowler bowls the full over; existing: credits the over to its last bowler)')

# ============================================================ (4) hand check: 20 random rows recomputed from ball-level rows, independent row loop
random.seed(20261212)
idx = sorted(random.sample(range(len(final)), 20))
extra = final[(final.so_runs + final.so_balls_bowled + final.so_balls_faced + final.so_wickets) > 0].sample(5, random_state=7).index.tolist()
pick = [(i, 'random') for i in idx] + [(i, 'edge: has super-over tallies') for i in extra if i not in idx]
mt = m.set_index('match_id')
mp = pd.read_csv(f'{IN}/match_players.csv', dtype=str, keep_default_na=False)
mp = mp[mp.match_id.isin(set(m.match_id))]
mp_by_match = {k: v for k, v in mp.groupby('match_id')}
fl = pd.read_csv(f'{IN}/delivery_flags.csv', dtype=str, keep_default_na=False)
nonb = set(zip(fl[fl.non_boundary != ''].match_id, fl[fl.non_boundary != ''].innings, fl[fl.non_boundary != ''].over, fl[fl.non_boundary != ''].ball))
subf = {(r.match_id, r.innings, r.over, r.ball): set(r.substitute_fielders.split(';')) for r in fl[fl.substitute_fielders != ''].itertuples()}
inn_idx = {(r.match_id, r.innings): r for r in inn.assign(innings=inn.innings.astype(str)).itertuples()}

targets = []
for i, why in pick:
    r = final.loc[i]
    ids = r.match_ids.split(';')
    targets.append((i, why, r, ids))
need = set(x for t in targets for x in t[3])
# collect deliveries for needed matches by streaming the gz file (csv module)
deliv = collections.defaultdict(list)
nbc = collections.defaultdict(collections.Counter)
caught_no_fielder = 0
with gzip.open(f'{IN}/deliveries.csv.gz', 'rt', newline='') as fh:
    rd = csv.DictReader(fh)
    for row in rd:
        if row['match_id'] in need: deliv[row['match_id']].append(row)
        if row['wicket_kind'] == 'caught' and not row['fielders']: caught_no_fielder += 1
        if row['extra_type'] == 'noballs': nbc[row['match_id']][int(row['runs_extras'])] += 1
log('hand check: streamed deliveries; matches needed', len(need))
log('  (all matches) deliveries with wicket_kind == caught and no fielder named by the source:', caught_no_fielder, '- no catch can be credited; with substitute-fielder credits (1,847) this explains the catches-vs-caught gap')

def _mode(cn): return min(k for k, v in cn.items() if v == max(cn.values()))
_cmap = dict(zip(m.match_id, zip(m.competition, m.year)))
_cyc = collections.defaultdict(collections.Counter)
for _mid, _cn in nbc.items():
    if _mid in _cmap:
        for k_, v_ in _cn.items(): _cyc[_cmap[_mid]][k_] += v_
def nb_unit(mid):
    if mid in nbc and nbc[mid]: return _mode(nbc[mid])
    cy = _cmap[mid]
    return _mode(_cyc[cy]) if _cyc.get(cy) else 1

NUMC = ['matches', 'innings_batted', 'runs', 'balls_faced', 'fours', 'sixes', 'dismissals', 'not_outs', 'ducks', 'fifties', 'hundreds', 'retired_hurt', 'out_bowled', 'out_caught',
        'out_caught_and_bowled', 'out_lbw', 'out_run_out', 'out_stumped', 'out_hit_wicket', 'out_other', 'innings_bowled', 'balls_bowled', 'runs_conceded', 'wickets', 'wides', 'no_balls',
        'maidens', 'dot_balls_bowled', 'fours_conceded', 'sixes_conceded', 'five_wicket_innings', 'catches', 'stumpings', 'run_outs', 'so_runs', 'so_balls_faced', 'so_balls_bowled',
        'so_runs_conceded', 'so_wickets', 'so_catches', 'so_stumpings', 'so_run_outs']
OTHER_OUT = {'bowled': 'out_bowled', 'caught': 'out_caught', 'caught and bowled': 'out_caught_and_bowled', 'lbw': 'out_lbw', 'run out': 'out_run_out', 'stumped': 'out_stumped', 'hit wicket': 'out_hit_wicket'}

def recompute(pid, ids, team, bpo_of):
    t = collections.Counter()
    for mid in ids:
        names = set(mp_by_match[mid][mp_by_match[mid].player_id == pid].player)
        mplayers = mp_by_match[mid]
        mteam = set(mplayers[mplayers.player_id == pid].team)
        assert mteam == {team}, (mid, mteam, team)
        t['matches'] += 1
        by_inn = collections.defaultdict(list)
        for d in deliv[mid]: by_inn[d['innings']].append(d)
        for ik, balls in by_inn.items():
            meta = inn_idx[(mid, ik)]; so = meta.super_over == 1
            pre = 'so_' if so else ''
            batted = False; runs = bf = f4 = s6 = 0; outkind = None; retired = False
            bowled_any = False; bl = bc = bw = bwd = bnb = bdot = b4 = b6 = 0
            overs = collections.defaultdict(lambda: [0, 0, None])
            for d in balls:
                et = d['extra_type'].split(';') if d['extra_type'] else []
                wide = 'wides' in et; nbl = 'noballs' in et
                pen = 5 if 'penalty' in et else 0
                re_ = int(d['runs_extras']); rb = int(d['runs_batter']); rt = int(d['runs_total'])
                wamt = (re_ - pen) if wide else 0
                namt = (((nb_unit(mid) if ('byes' in et or 'legbyes' in et) else re_ - pen)) if nbl else 0)
                kinds = d['wicket_kind'].split(';') if d['wicket_kind'] else []
                outs = d['player_out'].split(';') if d['player_out'] else []
                key = (mid, ik, d['over'], d['ball'])
                if d['batter'] in names or d['non_striker'] in names or any(o in names for o in outs): batted = True
                if d['batter'] in names:
                    runs += rb
                    if not wide: bf += 1
                    if rb == 4 and key not in nonb: f4 += 1
                    if rb == 6 and key not in nonb: s6 += 1
                for k_, o_ in zip(kinds, outs):
                    if o_ in names:
                        if k_ in ('retired hurt', 'retired not out'): retired = True
                        elif outkind is None: outkind = k_
                if d['bowler'] in names:
                    bowled_any = True
                    legal = not (wide or nbl)
                    cc = rb + wamt + namt
                    bl += 1 if legal else 0; bc += cc; bwd += wamt; bnb += namt
                    bdot += 1 if rt == 0 else 0
                    b4 += 1 if (rb == 4 and key not in nonb) else 0; b6 += 1 if (rb == 6 and key not in nonb) else 0
                    for k_ in kinds:
                        if k_ in ('bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'): bw += 1
                    o = overs[d['over']]; o[0] += 1 if legal else 0; o[1] += cc
                # fielding
                if d['bowler'] and meta.bowling_team == team:
                    fn = [x for x in d['fielders'].split(';') if x] if d['fielders'] else []
                    fk = [k_ for k_ in kinds if k_ in ('caught', 'caught and bowled', 'stumped', 'run out')]
                    if len(kinds) > 1 and len(fk) != 1: continue
                    if len(fk) >= 1:
                        k_ = fk[0]
                        if not fn and k_ == 'caught and bowled': fn = [d['bowler']]
                        for x in fn:
                            if x in names and x not in subf.get(key, set()):
                                t[pre + {'caught': 'catches', 'caught and bowled': 'catches', 'stumped': 'stumpings', 'run out': 'run_outs'}[k_]] += 1
            # (batting team must equal the player's team)
            if batted and meta.batting_team == team:
                if not so:
                    t['innings_batted'] += 1; t['runs'] += runs; t['balls_faced'] += bf; t['fours'] += f4; t['sixes'] += s6
                    if outkind: t['dismissals'] += 1; t[OTHER_OUT.get(outkind, 'out_other')] += 1
                    if retired: t['retired_hurt'] += 1
                    if outkind and runs == 0: t['ducks'] += 1
                    if 50 <= runs < 100: t['fifties'] += 1
                    if runs >= 100: t['hundreds'] += 1
                else:
                    t['so_runs'] += runs; t['so_balls_faced'] += bf
            if bowled_any and meta.bowling_team == team:
                if not so:
                    t['innings_bowled'] += 1; t['balls_bowled'] += bl; t['runs_conceded'] += bc; t['wickets'] += bw; t['wides'] += bwd; t['no_balls'] += bnb
                    t['dot_balls_bowled'] += bdot; t['fours_conceded'] += b4; t['sixes_conceded'] += b6
                    if bw >= 5: t['five_wicket_innings'] += 1
                    # maidens: this bowler delivered the full over, nothing conceded
                    ov = collections.defaultdict(lambda: [0, 0])
                    for d in balls:
                        if d['bowler'] in names:
                            et = d['extra_type'].split(';') if d['extra_type'] else []
                            wide = 'wides' in et; nbl = 'noballs' in et; pen = 5 if 'penalty' in et else 0
                            re_ = int(d['runs_extras']); rb = int(d['runs_batter'])
                            cc = rb + ((re_ - pen) if wide else 0) + ((nb_unit(mid) if ('byes' in et or 'legbyes' in et) else re_ - pen) if nbl else 0)
                            ov[d['over']][0] += 0 if (wide or nbl) else 1; ov[d['over']][1] += cc
                    t['maidens'] += sum(1 for v in ov.values() if v[0] == bpo_of[mid] and v[1] == 0)
                else:
                    t['so_balls_bowled'] += bl; t['so_runs_conceded'] += bc; t['so_wickets'] += bw
    t['not_outs'] = t['innings_batted'] - t['dismissals']
    return t

bpo_of = {r.match_id: int(r.balls_per_over) for r in m.itertuples()}
hc = []; nbad = 0
for i, why, r, ids in targets:
    # sanity: the ids really are the matches with this competition/year/type/team
    pid = r.source_player_id
    t = recompute(pid, ids, r.team, bpo_of)
    diffs = {k: (int(r[k]), int(t.get(k, 0))) for k in NUMC if int(r[k]) != int(t.get(k, 0))}
    # also: matches list is exactly the player's matches for these attributes
    sel = m[(m.competition == r.competition) & (m.year == r.calendar_year) & (m.match_type == r.match_type) & (m.gender == r.gender) & (m.team_type == r.team_type)]
    exp_ids = sorted(x for x in sel.match_id if ((mp_by_match[x].player_id == pid) & (mp_by_match[x].team == r.team)).any())
    ids_ok = exp_ids == sorted(ids)
    ok = (not diffs) and ids_ok
    nbad += (not ok)
    hc.append(dict(row_index=i, kind=why, player=r.player_name, player_id=pid, competition=r.competition, year=r.calendar_year, team=r.team, match_type=r.match_type,
                   matches=r.matches, runs=r.runs, wickets=r.wickets, balls_bowled=r.balls_bowled, catches=r.catches, columns_compared=len(NUMC), match_list_ok=ids_ok, all_ok=ok, diffs=json.dumps(diffs)))
    log(f'  hand-check row {i} [{why}] {r.player_name} {r.competition} {r.calendar_year} {r.team} {r.match_type}: {"OK" if ok else "DIFF " + str(diffs) + " ids_ok=" + str(ids_ok)}')
pd.DataFrame(hc).to_csv(f'{D}/hand_check_rows.csv', index=False)
log('HAND CHECK:', len(hc) - nbad, 'of', len(hc), 'rows identical on', len(NUMC), 'columns each (20 random + super-over edge rows)')

# ============================================================ (5) coverage table
mm_ = m.copy()
has_balls_ids = set(ib.match_id)
mm_['has_balls'] = mm_.match_id.isin(has_balls_ids)
inn2 = inn.merge(m[['match_id', 'competition', 'year', 'match_type', 'gender', 'team_type']], on='match_id')
_ibset = set(zip(ib.match_id, ib.innings))
inn2['has_balls'] = [(a, b) in _ibset for a, b in zip(inn2.match_id, inn2.innings)]
cov = mm_.groupby(['competition', 'year', 'match_type', 'gender', 'team_type']).agg(matches_in_source=('match_id', 'size'), matches_with_ball_data=('has_balls', 'sum'),
        first_match_date=('start_date', 'min'), last_match_date=('start_date', 'max')).reset_index()
ic = inn2.groupby(['competition', 'year', 'match_type', 'gender', 'team_type']).agg(innings_in_source=('match_id', 'size'), innings_with_ball_data=('has_balls', 'sum')).reset_index()
pr = final.groupby(['competition', 'calendar_year', 'match_type', 'gender', 'team_type']).agg(player_rows=('player_name', 'size'), distinct_players=('source_player_id', 'nunique'),
        rows_without_source_id=('source_player_id', lambda s: (s == '').sum()), teams=('team', 'nunique'), sum_runs=('runs', 'sum'), sum_wickets=('wickets', 'sum')).reset_index().rename(columns={'calendar_year': 'year'})
cov = cov.merge(ic, on=['competition', 'year', 'match_type', 'gender', 'team_type'], how='left').merge(pr, on=['competition', 'year', 'match_type', 'gender', 'team_type'], how='left')
cov['matches_without_ball_data'] = cov.matches_in_source - cov.matches_with_ball_data
cov['per_player_data'] = np.where(cov.matches_with_ball_data == 0, 'NONE', np.where(cov.matches_without_ball_data > 0, 'PARTIAL', 'ALL matches'))
cov = cov.rename(columns={'year': 'calendar_year'}).sort_values(['competition', 'calendar_year', 'match_type', 'gender'])
cov.insert(0, 'source', 'Cricsheet')
cov.to_csv(f'{D}/coverage_by_competition_year.csv', index=False)
log('COVERAGE: rows', len(cov), '; competition-year-type groups with NO per-player data:', int((cov.per_player_data == 'NONE').sum()), '; PARTIAL:', int((cov.per_player_data == 'PARTIAL').sum()),
    '; competitions:', cov.competition.nunique())
excl = pd.DataFrame([dict(source='Cricsheet', rule='undated match excluded', n=int((pd.read_csv(f"{IN}/matches.csv", dtype=str, keep_default_na=False).start_date == '').sum())),
                     dict(source='Cricsheet', rule=f'start_date after {CUTOFF} excluded', n=int((pd.read_csv(f"{IN}/matches.csv", dtype=str, keep_default_na=False).start_date > CUTOFF).sum())),
                     dict(source='Cricsheet', rule='latest match start_date included', n=m.start_date.max()),
                     dict(source='Cricsheet', rule='matches whose end_date is in a later calendar year than start_date (assigned to start year)', n=int((m.end_date.str[:4] != m.start_date.str[:4]).sum()))])
excl.to_csv(f'{D}/exclusions.csv', index=False)
log(excl.to_string(index=False))
log('verify done')
