"""Checks for rugby_union_player_year.csv.gz, coverage table.
Run: python3 -I verify_player_year_rugby_union.py <B>
"""
import sys, os, csv, gzip, json, random, collections
import pandas as pd, numpy as np

B = sys.argv[1]
OUT = f'{B}/player_year/rugby_union'; D = OUT + '/data'
LOG = open(OUT + '/verify_log.txt', 'w')
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
CUTOFF = '2026-12-09'
SRC = [('rugby_union', f'{B}/rugby_union/data'), ('rugby_r2', f'{B}/rugby_r2/data')]

final = pd.read_csv(f'{D}/rugby_union_player_year.csv.gz', dtype={'source_player_id': str, 'team_id': str}, low_memory=False)
pg = pd.read_csv(f'{D}/_intermediate/player_game.csv.gz', dtype={'game_id': str, 'team_id': str, 'player_id': str}, low_memory=False)
g = pd.concat([pd.read_csv(f'{d}/games.csv', dtype=str, keep_default_na=False) for _, d in SRC], ignore_index=True)
t = pd.concat([pd.read_csv(f'{d}/team_game_stats.csv', dtype=str) for _, d in SRC], ignore_index=True)
g['date'] = g.kickoff_utc.str[:10]
g = g[(g.date != '') & (g.date <= CUTOFF)].copy(); g['year'] = g.date.str[:4].astype(int)
log('final rows', len(final), 'player-game rows', len(pg), 'games', len(g))

# ============================================================ (1a) conservation: final table sums vs player-game rows
EV = ['tries_ev', 'penalty_tries_ev', 'conversions', 'penalty_goals', 'drop_goals', 'yellow_cards_ev', 'red_cards_ev']
ST = ['points', 'tries', 'try_assists', 'carries', 'carries_metres', 'clean_breaks', 'defenders_beaten', 'offloads', 'passes', 'total_kicks', 'total_tackles',
      'completed_tackles', 'missed_tackles', 'dominant_tackles', 'turnovers_won', 'turnovers_conceded', 'ruck_turnovers', 'lineouts_won', 'penalties_conceded', 'yellow_cards', 'red_cards']
RN = {'tries_ev': 'tries_events', 'penalty_tries_ev': 'penalty_tries_events', 'conversions': 'conversions_events', 'penalty_goals': 'penalty_goals_events', 'drop_goals': 'drop_goals_events',
      'yellow_cards_ev': 'yellow_cards_events', 'red_cards_ev': 'red_cards_events', 'points': 'points_stat', 'tries': 'tries_stat', 'carries_metres': 'carry_metres', 'yellow_cards': 'yellow_cards_stat', 'red_cards': 'red_cards_stat'}
log('CONSERVATION (final table column sum vs sum of source player rows):')
bad = 0
for c in EV + ST:
    f = final[RN.get(c, c)].sum(); s = pg[c].sum()
    ok = int(f) == int(s); bad += (not ok)
    log(f'  {c}: final {int(f)} source {int(s)} {"OK" if ok else "MISMATCH"}')
for a, b_ in (('games_squad', len(pg)), ('games_played', int(pg.played.sum())), ('starts', int(pg.start.sum())), ('bench_appearances', int(pg.bench_app.sum()))):
    ok = int(final[a].sum()) == b_; bad += (not ok); log(f'  {a}: final {int(final[a].sum())} source {b_} {"OK" if ok else "MISMATCH"}')
log('  conservation mismatches:', bad)
log('  games in final table:', final.game_ids.str.split(';').explode().nunique(), 'of', len(g), 'games kept; games with no player rows:', len(set(g.game_id) - set(pg.game_id)))

# ============================================================ (1b) team-level checks: player sums vs team stats and vs score
sub = pg.groupby(['game_id', 'team_id']).agg(p_points=('points', lambda s: s.sum(min_count=1)), p_tries=('tries', lambda s: s.sum(min_count=1)), e_tries=('tries_ev', 'sum'), e_pt=('penalty_tries_ev', 'sum'),
        e_conv=('conversions', 'sum'), e_pg=('penalty_goals', 'sum'), e_dg=('drop_goals', 'sum'), n_played=('played', 'sum'), n_with_stats=('has_player_stats', 'sum'),
        n_with_points=('has_points_stat', 'sum')).reset_index()
t = t.rename(columns={'points': 't_points', 'tries': 't_tries', 'conversions': 't_conv', 'penalty_goals': 't_pg', 'drop_goals': 't_dg'})
for c in ['t_points', 't_tries', 't_conv', 't_pg', 't_dg']: t[c] = pd.to_numeric(t[c])
t = t[t.game_id.isin(set(g.game_id))]
tm = t[['game_id', 'team_id', 'side', 't_points', 't_tries', 't_conv', 't_pg', 't_dg']].merge(sub, on=['game_id', 'team_id'], how='left').merge(
    g[['game_id', 'comp_uri', 'year', 'home_score', 'away_score', 'has_lineups']], on='game_id', how='left')
tm['score'] = np.where(tm.side == 'home', pd.to_numeric(tm.home_score), pd.to_numeric(tm.away_score))
log('team-game rows', len(tm), 'with player rows', int(tm.n_played.notna().sum()), 'team points == game score:', int((tm.t_points == tm.score).sum()), 'of', int(tm.score.notna().sum()))
cmpb = tm[tm.n_played.notna() & (tm.n_played > 0)].copy()
cmpb['complete_stats'] = (cmpb.n_with_stats == cmpb.n_played)
cmpb['complete_points'] = (cmpb.n_with_points == cmpb.n_played)
cmpb['ev_points'] = 5 * cmpb.e_tries + 2 * cmpb.e_conv + 3 * cmpb.e_pg + 3 * cmpb.e_dg + 7 * cmpb.e_pt
res = pd.DataFrame({
    'comp_uri': cmpb.comp_uri, 'calendar_year': cmpb.year,
    'team_points_eq_score': (cmpb.t_points == cmpb.score),
    'player_points_eq_team_points': np.where(cmpb.complete_points, cmpb.p_points == cmpb.t_points, np.nan),
    'player_points_eq_score': np.where(cmpb.complete_points, cmpb.p_points == cmpb.score, np.nan),
    'player_tries_stat_eq_team_tries': np.where(cmpb.complete_stats & cmpb.t_tries.notna(), cmpb.p_tries == cmpb.t_tries, np.nan),
    'event_tries_eq_team_tries': np.where(cmpb.t_tries.notna(), cmpb.e_tries == cmpb.t_tries, np.nan),
    'event_tries_plus_penalty_tries_eq_team_tries': np.where(cmpb.t_tries.notna(), cmpb.e_tries + cmpb.e_pt == cmpb.t_tries, np.nan),
    'event_conversions_eq_team_conversions': np.where(cmpb.t_conv.notna(), cmpb.e_conv == cmpb.t_conv, np.nan),
    'event_penalty_goals_eq_team': np.where(cmpb.t_pg.notna(), cmpb.e_pg == cmpb.t_pg, np.nan),
    'event_drop_goals_eq_team': np.where(cmpb.t_dg.notna(), cmpb.e_dg == cmpb.t_dg, np.nan),
    'event_points_eq_score': (cmpb.ev_points == cmpb.score)})
rc = [c for c in res.columns if c not in ('comp_uri', 'calendar_year')]
out = res.groupby(['comp_uri', 'calendar_year']).agg(team_games_with_player_rows=('team_points_eq_score', 'size'),
        **{c + '__n_compared': (c, 'count') for c in rc}, **{c + '__n_equal': (c, lambda s: int(s.sum())) for c in rc}).reset_index()
for c in rc: out[c + '__pct_equal'] = (100 * out[c + '__n_equal'] / out[c + '__n_compared'].replace(0, np.nan)).round(2)
out.to_csv(f'{D}/checks_team_vs_players_by_competition_year.csv', index=False)
log('TEAM-LEVEL CHECKS (all competition-years; team-games with player rows =', len(cmpb), '):')
for c in rc:
    n = int(res[c].count()); e = int(res[c].sum())
    log(f'  {c}: equal in {e} of {n} compared ({round(100 * e / max(n, 1), 2)}%)')
# per-player agreement of player-stat tries vs event tries
pp = pg[(pg.played == 1) & pg.tries.notna()]
log('  player rows: tries stat == tries from events (tries_ev + penalty tries?)', int((pp.tries == pp.tries_ev).sum()), 'of', len(pp), '; with penalty tries added', int((pp.tries == pp.tries_ev + pp.penalty_tries_ev).sum()))
pq = pg[(pg.played == 1) & pg.points.notna()]
evp = 5 * pq.tries_ev + 2 * pq.conversions + 3 * pq.penalty_goals + 3 * pq.drop_goals
log('  player rows: points stat == 5*tries+2*conv+3*pen+3*drop from events:', int((pq.points == evp).sum()), 'of', len(pq), '; with penalty tries as 7:', int((pq.points == evp + 7 * pq.penalty_tries_ev).sum()))
worst = out.assign(p=out['player_points_eq_team_points__pct_equal']).sort_values('p').head(6)[['comp_uri', 'calendar_year', 'team_games_with_player_rows', 'player_points_eq_team_points__n_compared', 'p']]
log('  lowest player-points==team-points rates:\n' + worst.to_string(index=False))

# ============================================================ (2) hand check: 20 random rows recomputed by independent loops from the source csv files
random.seed(20261212)
idx = sorted(random.sample(range(len(final)), 20))
games = {}; rows = []
subs = collections.defaultdict(list)
for tag, d in SRC:
    for r in csv.DictReader(open(f'{d}/games.csv', newline='', encoding='utf-8')): games[r['game_id']] = r
    for r in csv.DictReader(gzip.open(f'{d}/substitutions.csv.gz', 'rt', newline='', encoding='utf-8')):
        m_ = float(r['minute']) + float(r['second']) / 60
        if r['player_off_id']: subs[(r['game_id'], r['player_off_id'])].append((m_, 'off'))
        if r['player_on_id']: subs[(r['game_id'], r['player_on_id'])].append((m_, 'on'))
want = collections.defaultdict(list)
for i in idx:
    r = final.loc[i]; want[(str(r.source_player_id), r.comp_uri, int(r.calendar_year), str(r.team_id))].append(i)
found = collections.defaultdict(list)
for tag, d in SRC:
    for r in csv.DictReader(open(f'{d}/player_game_stats.csv', newline='', encoding='utf-8')):
        gm = games.get(r['game_id'])
        if not gm: continue
        k = (r['player_id'], r['comp_uri'], int(gm['kickoff_utc'][:4]), r['team_id'])
        if k in want: found[k].append((r, gm))
def num(x): return None if x in ('', None) else float(x)
CMP_EV = {'tries_ev': 'tries_events', 'penalty_tries_ev': 'penalty_tries_events', 'conversions': 'conversions_events', 'penalty_goals': 'penalty_goals_events', 'drop_goals': 'drop_goals_events', 'yellow_cards_ev': 'yellow_cards_events', 'red_cards_ev': 'red_cards_events'}
CMP_ST = {'points': 'points_stat', 'tries': 'tries_stat', 'try_assists': 'try_assists', 'carries': 'carries', 'carries_metres': 'carry_metres', 'clean_breaks': 'clean_breaks', 'defenders_beaten': 'defenders_beaten', 'offloads': 'offloads',
          'passes': 'passes', 'total_kicks': 'total_kicks', 'total_tackles': 'total_tackles', 'completed_tackles': 'completed_tackles', 'missed_tackles': 'missed_tackles', 'dominant_tackles': 'dominant_tackles',
          'turnovers_won': 'turnovers_won', 'turnovers_conceded': 'turnovers_conceded', 'ruck_turnovers': 'ruck_turnovers', 'lineouts_won': 'lineouts_won', 'penalties_conceded': 'penalties_conceded', 'yellow_cards': 'yellow_cards_stat', 'red_cards': 'red_cards_stat'}
hc = []; nbad = 0
for k, ids in want.items():
    lst = found[k]
    exp = {'games_squad': len(lst), 'games_played': sum(int(r['played']) for r, _ in lst), 'starts': sum(1 for r, _ in lst if r['starter'] == '1' and r['played'] == '1'),
           'bench_appearances': sum(1 for r, _ in lst if r['starter'] == '0' and r['played'] == '1')}
    for a, b_ in CMP_EV.items(): exp[b_] = sum(int(r[a]) for r, _ in lst)
    for a, b_ in CMP_ST.items():
        vals = [num(r[a]) for r, _ in lst if num(r[a]) is not None]
        exp[b_] = int(sum(vals)) if vals else None
    # minutes: independent timeline
    tot = 0.0; unknown = 0; anyknown = False
    for r, gm in lst:
        if r['played'] != '1': continue
        ev = sorted(subs.get((r['game_id'], r['player_id']), []))
        if ev:
            inside = r['starter'] == '1'; ts = 0.0; m_ = 0.0
            for tt, kd in ev:
                if kd == 'off' and inside: m_ += tt - ts; inside = False
                elif kd == 'on' and not inside: ts = tt; inside = True
            if inside: m_ += max(80.0, ev[-1][0]) - ts
            tot += m_; anyknown = True
        elif r['starter'] == '1': tot += 80.0; anyknown = True
        elif r['sub_on_minute'] != '':
            tot += max(0.0, (float(r['sub_off_minute']) if r['sub_off_minute'] != '' else 80.0) - float(r['sub_on_minute'])); anyknown = True
        else: unknown += 1
    exp['minutes_est'] = int(np.floor(tot + 0.5)) if anyknown else None
    exp['games_minutes_unknown'] = unknown
    exp['games_with_player_stats'] = sum(1 for r, _ in lst if r['played'] == '1' and r['carries'] != '')
    exp['games_with_points_stat'] = sum(1 for r, _ in lst if r['played'] == '1' and r['points'] != '')
    for i in ids:
        fr = final.loc[i]
        diffs = {}
        for c, v in exp.items():
            fv = fr[c]; fv = None if pd.isna(fv) else int(fv)
            if c == 'minutes_est' and fv is not None and v is not None and abs(fv - v) <= 1: continue   # rounding of float minutes
            if fv != v: diffs[c] = (fv, v)
        gl = sorted(r['game_id'] for r, _ in lst)
        ok_games = (';'.join(r['game_id'] for r, _ in sorted(lst, key=lambda x: (x[1]['kickoff_utc'][:10], x[0]['game_id']))) == fr.game_ids)
        ok = (not diffs) and ok_games; nbad += (not ok)
        hc.append(dict(row_index=i, player=fr.player_name, player_id=fr.source_player_id, competition=fr.competition, year=fr.calendar_year, team=fr.team, games_played=fr.games_played, points_stat=fr.points_stat,
                       columns_compared=len(exp), game_list_ok=ok_games, all_ok=ok, diffs=json.dumps(diffs)))
        log(f'  hand-check row {i} {fr.player_name} {fr.competition} {fr.calendar_year} {fr.team}: {"OK" if ok else "DIFF " + str(diffs)}')
pd.DataFrame(hc).to_csv(f'{D}/hand_check_rows.csv', index=False)
log('HAND CHECK:', len(hc) - nbad, 'of', len(hc), 'rows identical on', len(exp), 'columns each')

# ============================================================ (3) coverage
gg = g.copy()
gg['has_rows'] = gg.game_id.isin(set(pg.game_id))
gg['has_lineups_flag'] = gg.has_lineups == 'True'
ps = pg.groupby('game_id').agg(rows=('player_id', 'size'), with_stats=('has_player_stats', 'max')).reset_index()
gg = gg.merge(ps, on='game_id', how='left'); gg['has_player_stats'] = gg.with_stats.fillna(0).astype(int)
cov = gg.groupby(['comp_uri', 'competition', 'year']).agg(games_in_source=('game_id', 'size'), games_with_lineups_flag=('has_lineups_flag', 'sum'), games_with_player_rows=('has_rows', 'sum'),
        games_with_player_stat_lists=('has_player_stats', 'sum'), seasons=('season', lambda s: ';'.join(sorted(set(s)))), first_game_date=('date', 'min'), last_game_date=('date', 'max')).reset_index()
pr = final.groupby(['comp_uri', 'calendar_year']).agg(player_rows=('player_name', 'size'), distinct_players=('source_player_id', 'nunique'), teams=('team_id', 'nunique'), sum_points_stat=('points_stat', 'sum')).reset_index().rename(columns={'calendar_year': 'year'})
cov = cov.merge(pr, on=['comp_uri', 'year'], how='left').fillna({'player_rows': 0, 'distinct_players': 0})
cov['games_without_player_rows'] = cov.games_in_source - cov.games_with_player_rows
cov['per_player_data'] = np.where(cov.games_with_player_rows == 0, 'NONE', np.where(cov.games_without_player_rows > 0, 'PARTIAL', 'ALL games'))
cov = cov.rename(columns={'year': 'calendar_year'}); cov.insert(0, 'source', 'RugbyPass')
cov.to_csv(f'{D}/coverage_by_competition_year.csv', index=False)
log('COVERAGE rows', len(cov), 'competitions', cov.comp_uri.nunique(), '; NONE:', int((cov.per_player_data == 'NONE').sum()), '; PARTIAL:', int((cov.per_player_data == 'PARTIAL').sum()))
log(cov[cov.per_player_data != 'ALL games'][['comp_uri', 'calendar_year', 'games_in_source', 'games_with_player_rows', 'per_player_data']].to_string(index=False))
# competition-seasons the sources list as targets but have no/partial per-player data (from COVERAGE_TARGETS.csv, union rows)
ct = pd.read_csv(f'{B}/rugby_r2/COVERAGE_TARGETS.csv')
ct = ct[ct.competition.str.startswith('RUGBY UNION - ')].copy(); ct['competition'] = ct.competition.str.replace('RUGBY UNION - ', '', regex=False)
ct = ct[ct.status != 'complete'][['competition', 'season', 'status', 'games_saved', 'gap_reason']]
ct.to_csv(f'{D}/competition_seasons_without_full_player_data.csv', index=False)
log('competition-seasons listed in COVERAGE_TARGETS.csv with status none/partial:', len(ct))
pd.DataFrame([dict(source='RugbyPass', rule='undated game excluded', n=int((pd.concat([pd.read_csv(f"{d}/games.csv", dtype=str, keep_default_na=False) for _, d in SRC]).kickoff_utc.str[:10] == '').sum())),
              dict(source='RugbyPass', rule=f'kickoff date after {CUTOFF} excluded', n=int((pd.concat([pd.read_csv(f"{d}/games.csv", dtype=str, keep_default_na=False) for _, d in SRC]).kickoff_utc.str[:10] > CUTOFF).sum())),
              dict(source='RugbyPass', rule='latest kickoff date included', n=g.date.max()),
              dict(source='RugbyPass', rule='date used', n='kickoff_utc date (UTC); a late local kickoff can fall on the next UTC day')]).to_csv(f'{D}/exclusions.csv', index=False)
log('verify done')
