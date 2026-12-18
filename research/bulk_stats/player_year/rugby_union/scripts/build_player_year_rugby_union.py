"""Build rugby union player x competition x calendar year x team tallies from RugbyPass per-game player rows.

Run: python3 -I build_player_year_rugby_union.py <B>      (B = bulk_stats folder)
Reads <B>/rugby_union/data/{games,player_game_stats,substitutions}.csv(.gz) and <B>/rugby_r2/data/{same}
 (both are RugbyPass match-centre extracts; different competitions, no shared game ids).
Writes <B>/player_year/rugby_union/data/rugby_union_player_year.csv.gz (+ _intermediate/player_game.csv.gz)
Sums of per-game counting stats only; no ratios. Calendar year = year of kickoff_utc date.
"""
import sys, os, json, time
import pandas as pd, numpy as np

B = sys.argv[1]
CUTOFF = '2026-12-09'
OUT = f'{B}/player_year/rugby_union/data'
os.makedirs(OUT + '/_intermediate', exist_ok=True)
LOG = open(OUT + '/build_log.txt', 'w')
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
t0 = time.time()
SRC = [('rugby_union', f'{B}/rugby_union/data'), ('rugby_r2', f'{B}/rugby_r2/data')]

EV = ['tries_ev', 'penalty_tries_ev', 'conversions', 'penalty_goals', 'drop_goals', 'yellow_cards_ev', 'red_cards_ev']
ST = ['points', 'tries', 'try_assists', 'carries', 'carries_metres', 'clean_breaks', 'defenders_beaten', 'offloads', 'passes', 'total_kicks', 'total_tackles',
      'completed_tackles', 'missed_tackles', 'dominant_tackles', 'turnovers_won', 'turnovers_conceded', 'ruck_turnovers', 'lineouts_won', 'penalties_conceded',
      'yellow_cards', 'red_cards']
NOMINAL_END = 80.0

G, P, S = [], [], []
for tag, d in SRC:
    g = pd.read_csv(f'{d}/games.csv', dtype=str, keep_default_na=False); g['source_table'] = f'{tag}/data/player_game_stats.csv'; G.append(g)
    p = pd.read_csv(f'{d}/player_game_stats.csv', dtype=str); p['source_table'] = f'{tag}/data/player_game_stats.csv'; P.append(p)
    s = pd.read_csv(f'{d}/substitutions.csv.gz', dtype=str); S.append(s)
g = pd.concat(G, ignore_index=True); p = pd.concat(P, ignore_index=True); subs = pd.concat(S, ignore_index=True)
log('games', len(g), 'unique game ids', g.game_id.nunique(), 'player rows', len(p), 'sub rows', len(subs))
assert g.game_id.is_unique
g['date'] = g.kickoff_utc.str[:10]
undated = (g.date == '').sum(); late = (g.date > CUTOFF).sum()
log('games undated (excluded):', undated, '; games with kickoff date after', CUTOFF, '(excluded):', late)
gk = g[(g.date != '') & (g.date <= CUTOFF)].copy()
gk['year'] = gk.date.str[:4].astype(int)
p = p[p.game_id.isin(set(gk.game_id))].copy()
p = p.merge(gk[['game_id', 'date', 'year']], on='game_id', how='left')
log('games kept', len(gk), 'player rows kept', len(p), '; latest kickoff date kept', gk.date.max())
for c in ['starter', 'played']: p[c] = p[c].astype(int)
for c in EV + ST + ['sub_on_minute', 'sub_off_minute']: p[c] = pd.to_numeric(p[c])
assert not p.duplicated(['game_id', 'player_id']).any()

# ---------------------------------------------------------------- minutes (estimate from substitution timeline, nominal 80-minute match)
subs = subs[subs.game_id.isin(set(gk.game_id))]
subs['t'] = subs.minute.astype(float) + subs.second.astype(float) / 60.0
ev = {}
for r in subs.itertuples():
    if isinstance(r.player_off_id, str): ev.setdefault((r.game_id, r.player_off_id), []).append((r.t, 0))
    if isinstance(r.player_on_id, str): ev.setdefault((r.game_id, r.player_on_id), []).append((r.t, 1))
mins = []; src_m = []
for r in p.itertuples():
    if r.played != 1:
        mins.append(0.0); src_m.append('not_played'); continue
    e = sorted(ev.get((r.game_id, r.player_id), []), key=lambda x: (x[0], x[1]))
    if e:
        inside = bool(r.starter); ts = 0.0 if inside else None; tot = 0.0; ok = True
        for t, kind in e:
            if kind == 0 and inside: tot += t - ts; inside = False
            elif kind == 1 and not inside: ts = t; inside = True
            else: ok = False
        if inside: tot += max(NOMINAL_END, e[-1][0]) - ts
        mins.append(tot); src_m.append('sub_events' if ok else 'sub_events_inconsistent')
    elif r.starter:
        mins.append(NOMINAL_END); src_m.append('starter_no_sub_event')
    elif not np.isnan(r.sub_on_minute):
        end = r.sub_off_minute if not np.isnan(r.sub_off_minute) else NOMINAL_END
        mins.append(max(0.0, end - r.sub_on_minute)); src_m.append('row_sub_minutes')
    else:
        mins.append(np.nan); src_m.append('unknown')
p['minutes_est'] = mins; p['minutes_source'] = src_m
log('minutes source breakdown:', p.minutes_source.value_counts().to_dict())
p['start'] = ((p.starter == 1) & (p.played == 1)).astype(int)
p['bench_app'] = ((p.starter == 0) & (p.played == 1)).astype(int)
p['squad'] = 1
p['minutes_unknown'] = (p.minutes_source == 'unknown').astype(int)
p['has_player_stats'] = ((p.played == 1) & p.carries.notna()).astype(int)
p['has_points_stat'] = ((p.played == 1) & p.points.notna()).astype(int)
p.drop(columns=['source_url']).to_csv(f'{OUT}/_intermediate/player_game.csv.gz', index=False)

# ---------------------------------------------------------------- aggregate
key = ['comp_uri', 'year', 'team_id', 'player_id']
p = p.sort_values(['date', 'game_id'])
agg = dict(
    competition=('competition', 'first'), team=('team', lambda s: s.mode().iloc[0]), player_name=('player', lambda s: s.mode().iloc[0]), player_uri=('player_uri', lambda s: (s.dropna().mode().iloc[0] if s.notna().any() else '')),
    position_group=('position_group', lambda s: (s.dropna().mode().iloc[0] if s.notna().any() else '')),
    seasons=('season', lambda s: ';'.join(sorted(set(s)))),
    first_game_date=('date', 'min'), last_game_date=('date', 'max'),
    games_squad=('squad', 'sum'), games_played=('played', 'sum'), starts=('start', 'sum'), bench_appearances=('bench_app', 'sum'),
    minutes_est=('minutes_est', lambda s: s.sum(min_count=1)), games_minutes_unknown=('minutes_unknown', 'sum'),
    games_with_player_stats=('has_player_stats', 'sum'), games_with_points_stat=('has_points_stat', 'sum'),
    source_table=('source_table', 'first'), game_ids=('game_id', lambda s: ';'.join(s)))
for c in EV: agg[c] = (c, 'sum')
for c in ST: agg[c] = (c, lambda s: s.sum(min_count=1))
out = p.groupby(key, sort=True).agg(**agg).reset_index()
out['minutes_est'] = out.minutes_est.round().astype('Int64')
out = out.rename(columns={'player_id': 'source_player_id', 'year': 'calendar_year', 'tries_ev': 'tries_events', 'penalty_tries_ev': 'penalty_tries_events', 'yellow_cards_ev': 'yellow_cards_events', 'red_cards_ev': 'red_cards_events',
                          'tries': 'tries_stat', 'points': 'points_stat', 'yellow_cards': 'yellow_cards_stat', 'red_cards': 'red_cards_stat', 'conversions': 'conversions_events', 'penalty_goals': 'penalty_goals_events', 'drop_goals': 'drop_goals_events',
                          'carries_metres': 'carry_metres'})
out.insert(0, 'source', 'RugbyPass')
out['provenance'] = 'RugbyPass match-centre pages via ' + out.source_table + ' (game_ids -> games.csv source_url)'
front = ['source', 'source_player_id', 'player_name', 'player_uri', 'competition', 'comp_uri', 'calendar_year', 'seasons', 'team', 'team_id', 'position_group', 'first_game_date', 'last_game_date',
         'games_squad', 'games_played', 'starts', 'bench_appearances', 'minutes_est', 'games_minutes_unknown', 'games_with_player_stats', 'games_with_points_stat']
ev_c = ['tries_events', 'penalty_tries_events', 'conversions_events', 'penalty_goals_events', 'drop_goals_events', 'yellow_cards_events', 'red_cards_events']
st_c = ['points_stat', 'tries_stat', 'try_assists', 'carries', 'carry_metres', 'clean_breaks', 'defenders_beaten', 'offloads', 'passes', 'total_kicks', 'total_tackles', 'completed_tackles', 'missed_tackles',
        'dominant_tackles', 'turnovers_won', 'turnovers_conceded', 'ruck_turnovers', 'lineouts_won', 'penalties_conceded', 'yellow_cards_stat', 'red_cards_stat']
out = out[front + ev_c + st_c + ['game_ids', 'source_table', 'provenance']]
for c in st_c: out[c] = out[c].astype('Int64')
out = out.sort_values(['comp_uri', 'calendar_year', 'team', 'player_name', 'source_player_id']).reset_index(drop=True)
out.to_csv(f'{OUT}/rugby_union_player_year.csv.gz', index=False)
log('FINAL rows', len(out), 'players', out.source_player_id.nunique(), 'comps', out.comp_uri.nunique(), 'years', sorted(out.calendar_year.unique()))
log('player rows with a player in >1 team in same comp-year:', int(out.duplicated(['source_player_id', 'comp_uri', 'calendar_year'], keep=False).sum()))
log('done', round(time.time() - t0), 's')
