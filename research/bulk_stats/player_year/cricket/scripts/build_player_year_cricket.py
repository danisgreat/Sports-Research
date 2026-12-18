"""Build cricket player x competition x calendar year x team x match type tallies from Cricsheet ball-by-ball data.

Run:  python3 -I build_player_year_cricket.py <B>      (B = bulk_stats folder)
Reads  <B>/cricket/data/{deliveries.csv.gz, matches.csv, innings.csv, match_players.csv,
                          player_match_batting/bowling/fielding.csv (name->id only), delivery_flags.csv}
Writes <B>/player_year/cricket/data/{cricket_player_year.csv.gz, _intermediate/*.csv.gz, build_log.txt}
Counting events only (sums). No averages / strike rates / economy.
deliveries_ball_label.csv.gz is NOT read.
"""
import sys, os, gzip, json, time, collections
import pandas as pd, numpy as np

B = sys.argv[1]
CUTOFF = '2026-12-09'            # nothing dated after this date
IN = f'{B}/cricket/data'
OUT = f'{B}/player_year/cricket/data'
os.makedirs(OUT + '/_intermediate', exist_ok=True)
LOG = open(OUT + '/build_log.txt', 'w')
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
t0 = time.time()

# ---------------------------------------------------------------- small tables
m = pd.read_csv(f'{IN}/matches.csv', dtype=str, keep_default_na=False)
n_all = len(m)
undated = m[m.start_date == '']
late = m[m.start_date > CUTOFF]
log('matches in source', n_all, 'undated (excluded)', len(undated), 'dated after', CUTOFF, '(excluded)', len(late))
m = m[(m.start_date != '') & (m.start_date <= CUTOFF)].copy()
m['year'] = m.start_date.str[:4].astype(int)
m['bpo'] = m.balls_per_over.astype(int)
m['competition'] = m.competition.where(m.competition != '', '(no event name recorded)')
multi_year = (m.end_date.str[:4] != m.start_date.str[:4]).sum()
log('matches whose end_date year differs from start_date year (assigned to start year):', multi_year)
MT_LABEL = {'Test': 'Test', 'ODI': 'ODI', 'IT20': 'T20I', 'ODM': 'ODM', 'MDM': 'MDM'}
m['match_type_label'] = [('T20I' if (t == 'T20' and tt == 'international') else MT_LABEL.get(t, t)) for t, tt in zip(m.match_type, m.team_type)]
minfo = m[['match_id', 'start_date', 'year', 'competition', 'match_type', 'match_type_label', 'gender', 'team_type', 'bpo']]
valid_matches = set(m.match_id)

inn = pd.read_csv(f'{IN}/innings.csv', dtype=str, keep_default_na=False)
inn = inn[inn.match_id.isin(valid_matches)].copy()
for c in ['innings', 'runs', 'wickets', 'legal_balls', 'extras', 'byes', 'legbyes', 'wides', 'noballs', 'penalty', 'super_over']:
    inn[c] = inn[c].astype(int)
inn_key = inn[['match_id', 'innings', 'batting_team', 'bowling_team', 'super_over']].copy()
inn_key['innings'] = inn_key.innings.astype(np.int32)

mp = pd.read_csv(f'{IN}/match_players.csv', dtype=str, keep_default_na=False)
mp = mp[mp.match_id.isin(valid_matches)]
parts = [mp[['match_id', 'player', 'player_id']]]
for t in ('batting', 'bowling', 'fielding'):
    x = pd.read_csv(f'{IN}/player_match_{t}.csv', dtype=str, keep_default_na=False, usecols=['match_id', 'player', 'player_id'])
    parts.append(x[x.match_id.isin(valid_matches)])
idmap = pd.concat(parts).drop_duplicates()
dupn = idmap.duplicated(['match_id', 'player'], keep=False).sum()
log('name->id map rows', len(idmap), 'rows where (match,name) maps to >1 id:', dupn, '; rows with blank id:', (idmap.player_id == '').sum())
idmap = idmap.drop_duplicates(['match_id', 'player'], keep='first')
idmap['pkey'] = np.where(idmap.player_id != '', idmap.player_id, 'NAME:' + idmap.player)
idmap = idmap.rename(columns={'player': 'name'})[['match_id', 'name', 'player_id', 'pkey']]

fl = pd.read_csv(f'{IN}/delivery_flags.csv', dtype=str, keep_default_na=False)
fl = fl[fl.match_id.isin(valid_matches)]
nb_flag = fl[fl.non_boundary != ''][['match_id', 'innings', 'over', 'ball']].astype({'innings': 'int32', 'over': 'int32', 'ball': 'int32'})
nb_flag['nonb'] = 1
sub_f = {}
for r in fl[fl.substitute_fielders != ''].itertuples():
    sub_f[(r.match_id, int(r.innings), int(r.over), int(r.ball))] = set(r.substitute_fielders.split(';'))
log('non-boundary-4 flags', len(nb_flag), 'deliveries with substitute fielders', len(sub_f))

# ---- no-ball penalty unit per match, needed to split 'noballs;byes' / 'noballs;legbyes' balls (the flattened extra_type column
# does not give the no-ball part): mode of runs_extras on the match's single-type 'noballs' balls; fallback competition+year mode; fallback 1.
_nbd = pd.read_csv(f'{IN}/deliveries.csv.gz', dtype=str, keep_default_na=False, usecols=['match_id', 'extra_type', 'runs_extras'])
_nbd = _nbd[_nbd.extra_type == 'noballs']
_nbd['runs_extras'] = _nbd.runs_extras.astype(int)
nb_unit_match = _nbd.groupby('match_id').runs_extras.agg(lambda s: s.mode().iloc[0]).to_dict()
_cy = m[['match_id', 'competition', 'year']].merge(_nbd, on='match_id')
nb_unit_comp = _cy.groupby(['competition', 'year']).runs_extras.agg(lambda s: s.mode().iloc[0]).to_dict()
_cm = dict(zip(m.match_id, zip(m.competition, m.year)))
NB_UNIT = {mid: nb_unit_match.get(mid, nb_unit_comp.get(_cm[mid], 1)) for mid in m.match_id}
log('no-ball unit per match: from own single-type balls', sum(1 for k in NB_UNIT if k in nb_unit_match), '; from competition-year fallback', sum(1 for k in NB_UNIT if k not in nb_unit_match and _cm[k] in nb_unit_comp), '; default 1', sum(1 for k in NB_UNIT if k not in nb_unit_match and _cm[k] not in nb_unit_comp))
log('no-ball unit distribution over matches', {u: sum(1 for v in NB_UNIT.values() if v == u) for u in sorted(set(NB_UNIT.values()))})
del _nbd, _cy

BOWLER_CREDIT = {'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'}
NOT_WICKET = {'retired hurt', 'retired not out'}      # not counted as a wicket / dismissal
FIELD_KINDS = {'caught': 'c', 'caught and bowled': 'c', 'stumped': 's', 'run out': 'r'}

# ---------------------------------------------------------------- stream deliveries
DT = {'match_id': str, 'innings': np.int32, 'over': np.int32, 'ball': np.int32, 'batting_team': str, 'batter': str,
      'bowler': str, 'non_striker': str, 'runs_batter': np.int32, 'runs_extras': np.int32, 'runs_total': np.int32,
      'extra_type': str, 'wicket_kind': str, 'player_out': str, 'fielders': str}
bpo_map = dict(zip(minfo.match_id, minfo.bpo))
bat_l, bowl_l, fld_l, app_l, wk_l = [], [], [], [], []
SEEN = set()
stat = dict(rows=0, rows_excluded_match=0, unmapped_fielders=0, sub_fielder_credits_skipped=0, ambiguous_fielder_wickets=0,
            multi_wicket_deliveries=0, extras_unsplit=0)


def process(d):
    """d: complete matches only."""
    ids = set(d.match_id.unique())
    assert not (ids & SEEN), 'match_id rows are not contiguous in deliveries file'
    SEEN.update(ids)
    d = d[d.match_id.isin(valid_matches)]
    if d.empty: return
    d = d.merge(nb_flag, on=['match_id', 'innings', 'over', 'ball'], how='left')
    d['nonb'] = d.nonb.fillna(0).astype(np.int8)
    d = d.merge(inn_key[['match_id', 'innings', 'bowling_team', 'super_over']], on=['match_id', 'innings'], how='left')
    et = d.extra_type
    wide = et.str.contains('wides', regex=False)
    nbl = et.str.contains('noballs', regex=False)
    pen = np.where(et.str.contains('penalty', regex=False), 5, 0)
    rest = d.runs_extras.values - pen
    single_wide = wide.values
    # extras split (see README): single type -> all of runs_extras; noballs with byes/legbyes -> the match's no-ball unit; penalty = 5
    wides_r = np.where(single_wide, rest, 0)
    unit = d.match_id.map(NB_UNIT).values
    nb_r = np.where(nbl.values, np.where(et.str.contains('byes', regex=False).values, unit, rest), 0)
    d['wides_r'] = wides_r.astype(np.int32); d['nb_r'] = nb_r.astype(np.int32)
    d['legal'] = (~(wide | nbl)).astype(np.int8)
    d['faced'] = (~wide).astype(np.int8)
    d['conceded'] = d.runs_batter + d.wides_r + d.nb_r
    d['four'] = ((d.runs_batter == 4) & (d.nonb == 0)).astype(np.int8)
    d['six'] = ((d.runs_batter == 6) & (d.nonb == 0)).astype(np.int8)
    d['dot'] = (d.runs_total == 0).astype(np.int8)
    # ---- wickets (explode multi-wicket deliveries)
    w = d[d.wicket_kind != ''][['match_id', 'innings', 'over', 'ball', 'bowler', 'wicket_kind', 'player_out', 'fielders', 'bowling_team', 'super_over']].copy()
    kinds = w.wicket_kind.str.split(';'); outs = w.player_out.str.split(';')
    w['nwk'] = kinds.str.len()
    stat['multi_wicket_deliveries'] += int((w.nwk > 1).sum())
    w['kind_l'] = kinds; w['out_l'] = outs
    w = w.explode(['kind_l', 'out_l']).rename(columns={'kind_l': 'kind', 'out_l': 'pout'}).drop(columns=['wicket_kind', 'player_out', 'out_l'], errors='ignore')
    # kinds per delivery in fielding set, for ambiguity rule
    w['isf'] = w.kind.isin(FIELD_KINDS).astype(int)
    w['nf'] = w.groupby(['match_id', 'innings', 'over', 'ball']).isf.transform('sum')
    w['bowler_credit'] = w.kind.isin(BOWLER_CREDIT).astype(int)
    w['counts_wicket'] = (~w.kind.isin(NOT_WICKET)).astype(int)
    # ---- batting appearances / tallies
    g = d.groupby(['match_id', 'innings', 'batter'], sort=False).agg(runs=('runs_batter', 'sum'), balls=('faced', 'sum'), fours=('four', 'sum'), sixes=('six', 'sum')).reset_index().rename(columns={'batter': 'name'})
    ns = d[['match_id', 'innings', 'non_striker']].drop_duplicates().rename(columns={'non_striker': 'name'})
    po = w[['match_id', 'innings', 'pout']].drop_duplicates().rename(columns={'pout': 'name'})
    ap = pd.concat([g[['match_id', 'innings', 'name']], ns, po]).drop_duplicates()
    ap = ap[ap.name != '']
    g = ap.merge(g, on=['match_id', 'innings', 'name'], how='left').fillna({'runs': 0, 'balls': 0, 'fours': 0, 'sixes': 0})
    wo = w[w.counts_wicket == 1].drop_duplicates(['match_id', 'innings', 'pout'])[['match_id', 'innings', 'pout', 'kind']].rename(columns={'pout': 'name', 'kind': 'out_kind'})
    g = g.merge(wo, on=['match_id', 'innings', 'name'], how='left')
    rh = w[w.kind.isin(NOT_WICKET)].drop_duplicates(['match_id', 'innings', 'pout'])[['match_id', 'innings', 'pout']].rename(columns={'pout': 'name'}); rh['retired_hurt'] = 1
    g = g.merge(rh, on=['match_id', 'innings', 'name'], how='left'); g['retired_hurt'] = g.retired_hurt.fillna(0)
    g['out_kind'] = g.out_kind.fillna('')
    bat_l.append(g)
    # ---- bowling
    b = d.groupby(['match_id', 'innings', 'bowler'], sort=False).agg(legal=('legal', 'sum'), conceded=('conceded', 'sum'), wides=('wides_r', 'sum'), noballs=('nb_r', 'sum'),
            dots=('dot', 'sum'), f4=('four', 'sum'), f6=('six', 'sum')).reset_index().rename(columns={'bowler': 'name'})
    wb = w[w.bowler_credit == 1].groupby(['match_id', 'innings', 'bowler']).size().rename('wk').reset_index().rename(columns={'bowler': 'name'})
    b = b.merge(wb, on=['match_id', 'innings', 'name'], how='left'); b['wk'] = b.wk.fillna(0).astype(int)
    ov = d.groupby(['match_id', 'innings', 'over', 'bowler'], sort=False).agg(legal=('legal', 'sum'), conceded=('conceded', 'sum')).reset_index()
    ov['bpo'] = ov.match_id.map(bpo_map)
    ov = ov[(ov.legal == ov.bpo) & (ov.conceded == 0)].groupby(['match_id', 'innings', 'bowler']).size().rename('maidens').reset_index().rename(columns={'bowler': 'name'})
    b = b.merge(ov, on=['match_id', 'innings', 'name'], how='left'); b['maidens'] = b.maidens.fillna(0).astype(int)
    bowl_l.append(b)
    # ---- fielding credits
    rows = []
    for r in w.itertuples():
        if r.kind not in FIELD_KINDS: continue
        names = [x for x in r.fielders.split(';') if x] if r.fielders else []
        sset = sub_f.get((r.match_id, r.innings, r.over, r.ball), set())
        if r.nwk > 1 and r.nf != 1:
            stat['ambiguous_fielder_wickets'] += 1; continue
        k = FIELD_KINDS[r.kind]
        if not names and r.kind == 'caught and bowled':
            names = [r.bowler]
        for nm in names:
            if nm in sset:
                stat['sub_fielder_credits_skipped'] += 1; continue
            rows.append((r.match_id, r.innings, nm, 1 if k == 'c' else 0, 1 if k == 's' else 0, 1 if k == 'r' else 0))
    if rows:
        f = pd.DataFrame(rows, columns=['match_id', 'innings', 'name', 'catches', 'stumpings', 'run_outs'])
        fld_l.append(f.groupby(['match_id', 'innings', 'name'], as_index=False).sum())
    # ---- innings-level extras derived from ball data (for checks)
    ie = d.groupby(['match_id', 'innings']).agg(sum_runs_batter=('runs_batter', 'sum'), sum_runs_extras=('runs_extras', 'sum'), sum_runs_total=('runs_total', 'sum'),
                legal=('legal', 'sum'), wides=('wides_r', 'sum'), noballs=('nb_r', 'sum'), n_balls=('ball', 'size')).reset_index()
    wk_l.append(ie)
    stat['rows'] += len(d)


rd = pd.read_csv(f'{IN}/deliveries.csv.gz', dtype=DT, keep_default_na=False, chunksize=600_000)
carry = None
for ch in rd:
    if carry is not None: ch = pd.concat([carry, ch], ignore_index=True)
    last = ch.match_id.iloc[-1]
    # match_ids are contiguous in the file; hold back the last (possibly incomplete) match
    cut = (ch.match_id.values != last).nonzero()[0]
    if len(cut) == 0:
        carry = ch; continue
    k = cut[-1] + 1
    carry = ch.iloc[k:].copy(); process(ch.iloc[:k].copy())
    log(f'  streamed rows {stat["rows"]:,}  t={time.time()-t0:.0f}s')
if carry is not None and len(carry): process(carry)
log('deliveries processed', stat['rows'], 'in', round(time.time() - t0), 's;', {k: v for k, v in stat.items() if k != 'rows'})

bat = pd.concat(bat_l, ignore_index=True); bowl = pd.concat(bowl_l, ignore_index=True)
fld = pd.concat(fld_l, ignore_index=True) if fld_l else pd.DataFrame(columns=['match_id', 'innings', 'name', 'catches', 'stumpings', 'run_outs'])
inn_ball = pd.concat(wk_l, ignore_index=True)
n_inn_ball = inn_ball.groupby(['match_id', 'innings']).size().max()
log('innings with ball data', len(inn_ball), 'max partial rows per innings key (must be 1):', n_inn_ball)

# ---------------------------------------------------------------- attach ids / teams
def attach(df, teamcol):
    df = df.merge(idmap, on=['match_id', 'name'], how='left')
    miss = df.pkey.isna()
    df.loc[miss, 'pkey'] = 'NAME:' + df.loc[miss, 'name']; df.loc[miss, 'player_id'] = ''
    df['player_id'] = df.player_id.fillna('')
    df['innings'] = df.innings.astype(np.int32)
    df = df.merge(inn_key[['match_id', 'innings', 'batting_team', 'bowling_team', 'super_over']], on=['match_id', 'innings'], how='left')
    df['team_ball'] = df[teamcol]
    return df, int(miss.sum())

bat, mb = attach(bat, 'batting_team'); bowl, mo = attach(bowl, 'bowling_team'); fld, mf = attach(fld, 'bowling_team')
log('names with no id in map (fallback key = name):', {'bat': mb, 'bowl': mo, 'fld': mf})
for nm, df in (('bat', bat), ('bowl', bowl), ('fld', fld)):
    df.to_csv(f'{OUT}/_intermediate/{nm}_innings.csv.gz', index=False)
inn_ball.to_csv(f'{OUT}/_intermediate/innings_from_balls.csv.gz', index=False)

# ---------------------------------------------------------------- team from match_players (one team per player per match)
mp2 = mp.merge(idmap[['match_id', 'name', 'pkey']].rename(columns={'name': 'player'}), on=['match_id', 'player'], how='left')
mp2['pkey'] = mp2.pkey.fillna('NAME:' + mp2.player)
mp_team = mp2.drop_duplicates(['match_id', 'pkey'])[['match_id', 'pkey', 'team']].rename(columns={'team': 'team_mp'})
multi_team = mp2.groupby(['match_id', 'pkey']).team.nunique().gt(1).sum()
log('players listed for two teams in one match (match_players):', multi_team)

def fixteam(df):
    df = df.merge(mp_team, on=['match_id', 'pkey'], how='left')
    mism = (df.team_mp.notna() & (df.team_mp != df.team_ball)).sum()
    df['team'] = df.team_mp.fillna(df.team_ball)
    return df, int(mism), int(df.team_mp.isna().sum())
bat, a1, b1 = fixteam(bat); bowl, a2, b2 = fixteam(bowl); fld, a3, b3 = fixteam(fld)
log('team in ball data differs from match_players team (player-innings rows):', {'bat': a1, 'bowl': a2, 'fld': a3}, '; not in match_players:', {'bat': b1, 'bowl': b2, 'fld': b3})

# ---------------------------------------------------------------- per player-match tallies (main vs super over)
# batting
bat['out'] = (bat.out_kind != '').astype(int)
bat['duck'] = ((bat.out == 1) & (bat.runs == 0)).astype(int)
bat['fifty'] = ((bat.runs >= 50) & (bat.runs < 100)).astype(int)
bat['hundred'] = (bat.runs >= 100).astype(int)
KMAP = {'bowled': 'out_bowled', 'caught': 'out_caught', 'caught and bowled': 'out_caught_and_bowled', 'lbw': 'out_lbw', 'run out': 'out_run_out', 'stumped': 'out_stumped', 'hit wicket': 'out_hit_wicket'}
bat['okc'] = bat.out_kind.map(KMAP)
bat.loc[bat.okc.isna(), 'okc'] = np.where(bat.loc[bat.okc.isna(), 'out_kind'] != '', 'out_other', '')
for c in list(KMAP.values()) + ['out_other']:
    bat[c] = (bat.okc == c).astype(int)
bat['innings_batted'] = 1
bm = bat[bat.super_over == 0].groupby(['match_id', 'pkey', 'team']).agg(
    innings_batted=('innings_batted', 'sum'), runs=('runs', 'sum'), balls_faced=('balls', 'sum'), fours=('fours', 'sum'), sixes=('sixes', 'sum'),
    dismissals=('out', 'sum'), ducks=('duck', 'sum'), fifties=('fifty', 'sum'), hundreds=('hundred', 'sum'), retired_hurt=('retired_hurt', 'sum'),
    **{c: (c, 'sum') for c in list(KMAP.values()) + ['out_other']}).reset_index()
bm['not_outs'] = bm.innings_batted - bm.dismissals
bso = bat[bat.super_over == 1].groupby(['match_id', 'pkey', 'team']).agg(so_runs=('runs', 'sum'), so_balls_faced=('balls', 'sum')).reset_index()
# bowling
bowl['five'] = (bowl.wk >= 5).astype(int); bowl['innings_bowled'] = 1
wm = bowl[bowl.super_over == 0].groupby(['match_id', 'pkey', 'team']).agg(innings_bowled=('innings_bowled', 'sum'), balls_bowled=('legal', 'sum'), runs_conceded=('conceded', 'sum'),
        wickets=('wk', 'sum'), wides=('wides', 'sum'), no_balls=('noballs', 'sum'), maidens=('maidens', 'sum'), dot_balls_bowled=('dots', 'sum'),
        fours_conceded=('f4', 'sum'), sixes_conceded=('f6', 'sum'), five_wicket_innings=('five', 'sum')).reset_index()
wso = bowl[bowl.super_over == 1].groupby(['match_id', 'pkey', 'team']).agg(so_balls_bowled=('legal', 'sum'), so_runs_conceded=('conceded', 'sum'), so_wickets=('wk', 'sum')).reset_index()
# fielding
fm = fld[fld.super_over == 0].groupby(['match_id', 'pkey', 'team'])[['catches', 'stumpings', 'run_outs']].sum().reset_index()
fso = fld[fld.super_over == 1].groupby(['match_id', 'pkey', 'team'])[['catches', 'stumpings', 'run_outs']].sum().reset_index().rename(columns={'catches': 'so_catches', 'stumpings': 'so_stumpings', 'run_outs': 'so_run_outs'})

# appearances: match_players plus any ball-data participant not listed
app = pd.concat([mp_team.rename(columns={'team_mp': 'team'})[['match_id', 'pkey', 'team']],
                 bat[['match_id', 'pkey', 'team']], bowl[['match_id', 'pkey', 'team']], fld[['match_id', 'pkey', 'team']]]).drop_duplicates(['match_id', 'pkey', 'team'])
log('player-match appearances', len(app), '(of which not in match_players:', len(app) - len(mp_team), ')')
pm = app
for t in (bm, bso, wm, wso, fm, fso):
    pm = pm.merge(t, on=['match_id', 'pkey', 'team'], how='left')
num_cols = [c for c in pm.columns if c not in ('match_id', 'pkey', 'team')]
pm[num_cols] = pm[num_cols].fillna(0).astype(int)
# names (as used in the match) and ids
nm_map = idmap.drop_duplicates(['match_id', 'pkey'])[['match_id', 'pkey', 'name', 'player_id']]
pm = pm.merge(nm_map, on=['match_id', 'pkey'], how='left')
pm['name'] = pm.name.fillna(pm.pkey.str.replace('NAME:', '', regex=False)); pm['player_id'] = pm.player_id.fillna('')
pm = pm.merge(minfo, on='match_id', how='inner')
has_balls = set(inn_ball.match_id)
pm['no_ball_data'] = (~pm.match_id.isin(has_balls)).astype(int)
pm.to_csv(f'{OUT}/_intermediate/player_match.csv.gz', index=False)
log('player-match rows', len(pm), 'matches', pm.match_id.nunique(), 'matches without any deliveries', len(valid_matches - has_balls))

# ---------------------------------------------------------------- group to player x competition x year x team x match type
sumcols = ['innings_batted', 'runs', 'balls_faced', 'fours', 'sixes', 'dismissals', 'not_outs', 'ducks', 'fifties', 'hundreds', 'retired_hurt'] + list(KMAP.values()) + ['out_other'] + \
          ['innings_bowled', 'balls_bowled', 'runs_conceded', 'wickets', 'wides', 'no_balls', 'maidens', 'dot_balls_bowled', 'fours_conceded', 'sixes_conceded', 'five_wicket_innings'] + \
          ['catches', 'stumpings', 'run_outs', 'so_runs', 'so_balls_faced', 'so_balls_bowled', 'so_runs_conceded', 'so_wickets', 'so_catches', 'so_stumpings', 'so_run_outs']
pm['matches'] = 1
key = ['pkey', 'competition', 'year', 'team', 'match_type', 'gender', 'team_type']
pm = pm.sort_values(['start_date', 'match_id'])
agg = {c: 'sum' for c in sumcols}
agg.update(matches=('matches', 'sum'), matches_without_ball_data=('no_ball_data', 'sum'), first_match_date=('start_date', 'min'), last_match_date=('start_date', 'max'),
           match_ids=('match_id', lambda s: ';'.join(s)), player_name=('name', lambda s: s.mode().iloc[0]), source_player_id=('player_id', 'first'),
           match_type_label=('match_type_label', 'first'))
agg = {k: (v if isinstance(v, tuple) else (k, v)) for k, v in agg.items()}
out = pm.groupby(key, sort=True).agg(**agg).reset_index()
out.insert(0, 'source', 'Cricsheet')
sha = pd.read_csv(f'{IN}/matches.csv', dtype=str, usecols=['archive_sha256']).archive_sha256.iloc[0]
out['archive_sha256'] = sha
out['source_tables'] = 'cricket/data/deliveries.csv.gz (+matches.csv, innings.csv, match_players.csv)'
out['calendar_year'] = out.year
front = ['source', 'source_player_id', 'player_name', 'competition', 'calendar_year', 'team', 'match_type', 'match_type_label', 'gender', 'team_type',
         'matches', 'matches_without_ball_data', 'first_match_date', 'last_match_date']
cols = front + sumcols + ['match_ids', 'archive_sha256', 'source_tables']
out = out[cols].sort_values(['competition', 'calendar_year', 'team', 'match_type', 'player_name', 'source_player_id']).reset_index(drop=True)
out.to_csv(f'{OUT}/cricket_player_year.csv.gz', index=False)
log('FINAL rows', len(out), 'players (ids)', out.source_player_id.nunique(), 'rows with no source id', (out.source_player_id == '').sum(), 'years', sorted(out.calendar_year.unique()))
# totals for conservation checks
tot = {c: int(out[c].sum()) for c in sumcols}
json.dump(tot, open(f'{OUT}/_intermediate/final_totals.json', 'w'))
log('done in', round(time.time() - t0), 's')
