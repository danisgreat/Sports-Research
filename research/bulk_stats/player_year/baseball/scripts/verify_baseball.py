"""Checks for the baseball player-year tables (offline).
 (1) summed player stats vs team totals / final scores (per team-game, rolled up to competition-year) and vs published season stats
        -> data/check_players_vs_team_totals_baseball.csv  (long format: one row per source / competition / stage / year / comparison)
 (2) 20 random player rows per source recomputed from the game-level rows with plain csv code
        -> data/check_random_rows_baseball.csv
 (3) coverage table -> data/coverage_by_competition_year.csv
Run: python3 -I scripts/verify_baseball.py [1] [2] [3]      Log: verify_log_baseball.txt
"""
import csv, glob, gzip, json, os, random, re, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = os.path.join(BASE, 'player_year', 'baseball', 'data')
R2 = os.path.join(BASE, 'baseball_r2', 'data'); FOXB = os.path.join(BASE, 'fox_r2', 'data', 'baseball')
csv.field_size_limit(10 ** 9)
LOG = []
GT = {'R': 'regular_season', 'S': 'spring_training', 'E': 'exhibition', 'A': 'all_star', 'F': 'wild_card', 'D': 'division_series', 'L': 'league_championship', 'W': 'world_series', 'C': 'championship_series'}


def say(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)


def read_out(base):
    fs = sorted(glob.glob(f'{OUT}/{base}.csv') + glob.glob(f'{OUT}/{base}.csv.gz') + glob.glob(f'{OUT}/{base}_part*.csv.gz'))
    return pd.concat([pd.read_csv(f, dtype={'source_player_id': str, 'season_label': str, 'team_id': str}, low_memory=False) for f in fs], ignore_index=True)


RES = []   # long-format results


def compare(source, keys_df, comparison, a, b, sum_a=None, sum_b=None):
    """keys_df: frame with competition, stage, season_label, calendar_year; a, b: Series to compare (equal = match)."""
    d = keys_df.copy(); d['is_eq'] = (a.values == b.values); d['a'] = a.values; d['b'] = b.values
    g = d.groupby(['competition', 'stage', 'season_label', 'calendar_year']).agg(n_compared=('is_eq', 'size'), n_equal=('is_eq', 'sum'), sum_player_side=('a', 'sum'), sum_other_side=('b', 'sum')).reset_index()
    g.insert(0, 'comparison', comparison); g.insert(0, 'source', source)
    g['rate_equal'] = (g.n_equal / g.n_compared).round(4)
    RES.append(g)
    say(f"[check1] {source}: {comparison}: {int(d['is_eq'].sum())}/{len(d)} equal ({d['is_eq'].mean():.4f}); sums {pd.to_numeric(d['a'], errors='coerce').sum():.0f} vs {pd.to_numeric(d['b'], errors='coerce').sum():.0f}")


# ====================================================================== (1) statsapi
def check1_statsapi():
    g = rd(f'{R2}/games.csv.gz').sort_values('game_date_local', kind='stable').drop_duplicates(['competition', 'season', 'game_pk'])
    g = g[date_ok(g.game_date_local)]
    g['calendar_year'] = year_of(g.game_date_local).astype(int); g['stage'] = g.game_type.map(GT).fillna(g.game_type); g['season_label'] = g.season
    tg = rd(f'{R2}/team_game_stats.csv.gz').drop_duplicates(['competition', 'season', 'game_pk', 'side', 'group'])
    for pg, grp, cols in (('player_game_batting.csv.gz', 'batting', {'runs': 'runs', 'hits': 'hits', 'atBats': 'atBats', 'homeRuns': 'homeRuns', 'rbi': 'rbi', 'baseOnBalls': 'baseOnBalls', 'strikeOuts': 'strikeOuts',
                                                                  'doubles': 'doubles', 'triples': 'triples', 'stolenBases': 'stolenBases', 'plateAppearances': 'plateAppearances'}),
                          ('player_game_pitching.csv.gz', 'pitching', {'earnedRuns': 'earnedRuns', 'strikeOuts': 'strikeOuts', 'baseOnBalls': 'baseOnBalls', 'hits': 'hits', 'homeRuns': 'homeRuns', 'runs': 'runs', 'battersFaced': 'battersFaced', 'outs': 'outs'})):
        p = rd(f'{R2}/{pg}').drop_duplicates()
        for c in cols: p[c] = num(p[c])
        s = p.groupby(['competition', 'season', 'game_pk', 'side'])[list(cols)].sum().reset_index()
        t = tg[tg.group == grp][['competition', 'season', 'game_pk', 'side'] + list(cols)].copy()
        for c in cols: t[c] = num(t[c])
        m = s.merge(t, on=['competition', 'season', 'game_pk', 'side'], suffixes=('_p', '_t')).merge(g[['competition', 'season', 'game_pk', 'stage', 'season_label', 'calendar_year', 'away_score', 'home_score', 'away_hits', 'home_hits']], on=['competition', 'season', 'game_pk'])
        m['away_score'] = num(m.away_score); m['home_score'] = num(m.home_score); m['away_hits'] = num(m.away_hits); m['home_hits'] = num(m.home_hits)
        keys = m[['competition', 'stage', 'season_label', 'calendar_year']]
        for c in cols:
            if grp == 'pitching' and c == 'outs':
                # team outs recorded by the feed are only present for some groups: compare when present
                mm = m[m.outs_t.notna()]
                if len(mm): compare('statsapi', mm[['competition', 'stage', 'season_label', 'calendar_year']], f'{grp}: sum of player outs = team_game_stats outs', mm.outs_p, mm.outs_t)
                continue
            compare('statsapi', keys, f'{grp}: sum of player {c} = team_game_stats {c}', m[c + '_p'], m[c + '_t'])
        if grp == 'batting':
            own = np.where(m.side == 'away', m.away_score, m.home_score)
            compare('statsapi', keys, 'batting: sum of player runs = final score of own team (games.csv)', m.runs_p, pd.Series(own, index=m.index))
            hits = np.where(m.side == 'away', m.away_hits, m.home_hits)
            compare('statsapi', keys, 'batting: sum of player hits = team hits in games.csv', m.hits_p, pd.Series(hits, index=m.index))
        else:
            opp = np.where(m.side == 'away', m.home_score, m.away_score)
            compare('statsapi', keys, 'pitching: sum of pitcher runs allowed = final score of opponent (games.csv)', m.runs_p, pd.Series(opp, index=m.index))
            hits = np.where(m.side == 'away', m.home_hits, m.away_hits)
            compare('statsapi', keys, 'pitching: sum of pitcher hits allowed = opponent hits in games.csv', m.hits_p, pd.Series(hits, index=m.index))
    # --- season level, MLB regular season: output table vs statsapi published season stats
    sh = rd(f'{R2}/season_player_hitting.csv.gz'); sp = rd(f'{R2}/season_player_pitching.csv.gz')
    sh = sh[(sh.game_type == 'R') & sh.team_id.notna() & (sh.sport_id == '1')]; sp = sp[(sp.game_type == 'R') & sp.team_id.notna() & (sp.sport_id == '1')]
    ob = read_out('statsapi_batters_by_year'); op = read_out('statsapi_pitchers_by_year')
    ob = ob[(ob.competition == 'MLB') & (ob.game_type == 'R')].copy(); op = op[(op.competition == 'MLB') & (op.game_type == 'R')].copy()
    for df in (ob, op): df['pk'] = df.season_label.astype(str) + '|' + df.source_player_id.astype(str) + '|' + df.team_id.astype(str)
    sh['pk'] = sh.season + '|' + sh.player_id + '|' + sh.team_id; sp['pk'] = sp.season + '|' + sp.player_id + '|' + sp.team_id
    say(f'[check1] statsapi season-level: published hitting rows {len(sh)}, output batter rows (MLB regular) {len(ob)}; published pitching rows {len(sp)}, output pitcher rows {len(op)}')
    for nm, o, s, mp in (('batters', ob, sh, {'games_played': 'stat_gamesPlayed', 'at_bats': 'stat_atBats', 'hits': 'stat_hits', 'home_runs': 'stat_homeRuns', 'runs': 'stat_runs', 'rbi': 'stat_rbi', 'walks': 'stat_baseOnBalls',
                                               'strikeouts': 'stat_strikeOuts', 'stolen_bases': 'stat_stolenBases', 'plate_appearances': 'stat_plateAppearances', 'doubles': 'stat_doubles', 'total_bases': 'stat_totalBases'}),
                         ('pitchers', op, sp, {'games_pitched': 'stat_gamesPitched', 'games_started': 'stat_gamesStarted', 'wins': 'stat_wins', 'losses': 'stat_losses', 'saves': 'stat_saves', 'earned_runs': 'stat_earnedRuns',
                                               'strikeouts': 'stat_strikeOuts', 'walks': 'stat_baseOnBalls', 'hits': 'stat_hits', 'outs_pitched': 'stat_outs', 'batters_faced': 'stat_battersFaced', 'home_runs': 'stat_homeRuns'})):
        m = o.merge(s, on='pk', how='outer', indicator=True)
        say(f'[check1] statsapi season-level {nm}: player-team-seasons in both {int((m._merge == "both").sum())}, only in per-game sums {int((m._merge == "left_only").sum())}, only in published season table {int((m._merge == "right_only").sum())}')
        b = m[m._merge == 'both']
        keys = b[['competition', 'stage', 'season_label', 'calendar_year']]
        for mine, theirs in mp.items():
            a = b[mine].fillna(0); c = num(b[theirs]).fillna(0)
            compare('statsapi_vs_published_season', keys, f'season {nm}: per-game sum of {mine} = published {theirs.replace("stat_", "")}', a, c)


# ====================================================================== other sources
def check1_npb():
    g = rd(f'{R2}/npb_games.csv.gz', usecols=['game_key', 'game_date', 'competition', 'visitor_r', 'visitor_h', 'home_r', 'home_h', 'status'])
    g = g[date_ok(g.game_date)]
    NS = {'JERA セ・リーグ公式戦': 'central_league_regular_season', 'パーソル パ・リーグ公式戦': 'pacific_league_regular_season', 'パ・リーグ公式戦': 'pacific_league_regular_season', '日本生命セ・パ交流戦': 'interleague',
          'CS ファイナルステージ': 'climax_series_final_stage', 'CS ファーストステージ': 'climax_series_first_stage', 'SMBC日本シリーズ': 'japan_series', 'オールスターゲーム': 'all_star'}
    g['stage'] = g.competition.map(NS).fillna(g.competition); g['competition'] = 'NPB'; g['calendar_year'] = year_of(g.game_date).astype(int); g['season_label'] = g.calendar_year.astype(str)
    for nm, f, cols in (('batting', 'npb_batting_box.csv.gz', {'r': ('r', 'visitor_r', 'home_r'), 'h': ('h', 'visitor_h', 'home_h')}), ('pitching', 'npb_pitching_box.csv.gz', {'r': ('r', 'home_r', 'visitor_r'), 'h': ('h', 'home_h', 'visitor_h')})):
        d = rd(f'{R2}/{f}'); d = d[~(d.player_name.str.contains('チーム計', na=False) | d.player_id.isna())]
        d = d.drop_duplicates(['game_key', 'team_code', 'player_id'])
        for c in ('r', 'h'): d[c] = num(d[c])
        s = d.groupby(['game_key', 'home_visitor'])[['r', 'h']].sum().reset_index().merge(g, on='game_key')
        keys = s[['competition', 'stage', 'season_label', 'calendar_year']]
        for c, (col, vis, hom) in cols.items():
            tgt = np.where(s.home_visitor == 'visitor', num(s[vis]), num(s[hom]))
            lab = {'r': 'runs' if nm == 'batting' else 'runs allowed', 'h': 'hits' if nm == 'batting' else 'hits allowed'}[c]
            compare('npb', keys, f'{nm}: sum of player {lab} = {"own" if nm == "batting" else "opponent"} line-score {c.upper()}', s[c], pd.Series(tgt, index=s.index))


def check1_kbo():
    g = rd(f'{R2}/kbo_games.csv'); d = rd(f'{R2}/kbo_pitcher_decisions.csv')
    g = g[(g.game_state == 'FINAL') & date_ok(g.game_date)].copy(); g['away_score'] = num(g.away_score); g['home_score'] = num(g.home_score)
    g['calendar_year'] = year_of(g.game_date).astype(int); g['competition'] = 'KBO'; g['stage'] = 'not_labelled_by_source'; g['season_label'] = g.calendar_year.astype(str)
    dd = d.drop_duplicates(['game_key', 'decision', 'pitcher_name'])
    cnt = dd.pivot_table(index='game_key', columns='decision', values='pitcher_name', aggfunc='size', fill_value=0).reset_index()
    m = g.merge(cnt, on='game_key', how='left').fillna({'W': 0, 'L': 0, 'S': 0})
    nt = m[m.away_score != m.home_score]
    keys = nt[['competition', 'stage', 'season_label', 'calendar_year']]
    compare('kbo', keys, 'decisions: non-tied FINAL game has exactly one W row', nt.W, pd.Series(1, index=nt.index))
    compare('kbo', keys, 'decisions: non-tied FINAL game has exactly one L row', nt.L, pd.Series(1, index=nt.index))
    ti = m[m.away_score == m.home_score]
    compare('kbo', ti[['competition', 'stage', 'season_label', 'calendar_year']], 'decisions: tied FINAL game has no decision row', ti.W + ti.L + ti.S, pd.Series(0, index=ti.index))
    # names: decision rows vs the printed winning / losing / save pitcher columns of the same game row
    for dec, col in (('W', 'winning_pitcher'), ('L', 'losing_pitcher'), ('S', 'save_pitcher')):
        x = dd[dd.decision == dec].merge(g[['game_key', col, 'competition', 'stage', 'season_label', 'calendar_year']], on='game_key')
        compare('kbo', x[['competition', 'stage', 'season_label', 'calendar_year']], f'decision {dec} name = {col} printed in kbo_games', x.pitcher_name, x[col])
    # output table: team-year wins by pitchers vs games won by the team
    o = read_out('kbo_pitcher_decisions_by_year')
    ow = o.groupby(['team', 'calendar_year']).wins.sum().rename('pitcher_wins').reset_index()
    gw = pd.concat([g[g.away_score > g.home_score][['away_team', 'calendar_year']].rename(columns={'away_team': 'team'}), g[g.home_score > g.away_score][['home_team', 'calendar_year']].rename(columns={'home_team': 'team'})])
    gw = gw.groupby(['team', 'calendar_year']).size().rename('team_wins').reset_index()
    x = ow.merge(gw, on=['team', 'calendar_year'], how='outer').fillna(0)
    x['competition'] = 'KBO'; x['stage'] = 'not_labelled_by_source'; x['season_label'] = x.calendar_year.astype(str)
    compare('kbo', x[['competition', 'stage', 'season_label', 'calendar_year']], 'output table: sum of pitcher wins per team-year = games won by the team (final score)', x.pitcher_wins, x.team_wins)


def check1_fox():
    g = rd(f'{FOXB}/games.csv'); b = rd(f'{FOXB}/player_game_stats_batters.csv'); p = rd(f'{FOXB}/player_game_stats_pitchers.csv')
    g = g[date_ok(g.date)]; g['stage'] = g.game_type.map({'regular': 'regular_season', 'postseason': 'postseason', 'exhibition': 'exhibition'}); g['calendar_year'] = year_of(g.date).astype(int)
    g['season_label'] = g.season; g['hs'] = num(g.home_score); g['as_'] = num(g.away_score)
    for nm, d, col, tgt in (('batters', b, 'R', 'own'), ('pitchers', p, 'R', 'opp')):
        d = d.drop_duplicates(['game_id', 'player_uri', 'team_abbr']); d['x'] = num(d[col])
        s = d.groupby(['game_id', 'side']).x.sum().reset_index().merge(g[['game_id', 'competition', 'stage', 'season_label', 'calendar_year', 'hs', 'as_']], on='game_id')
        own = np.where(s.side == 'away', s.as_, s.hs); opp = np.where(s.side == 'away', s.hs, s.as_)
        compare('fox_mlb', s[['competition', 'stage', 'season_label', 'calendar_year']], f'{nm}: sum of player R = {"own" if tgt == "own" else "opponent"} final score', s.x, pd.Series(own if tgt == 'own' else opp, index=s.index))


def check1_retro():
    gi = rd(f'{R2}/retrosheet_game_info.csv.gz', usecols=['game_id', 'key', 'value']); gi = gi[gi.key.isin(['date', 'gametype'])].drop_duplicates(['game_id', 'key']).pivot(index='game_id', columns='key', values='value').reset_index()
    gl = rd(f'{R2}/retrosheet_gamelog.csv.gz'); gl['game_id'] = gl.home + gl.date + gl.game_number
    ob = read_out('retrosheet_batters_by_year'); op = read_out('retrosheet_pitchers_by_year')
    # re-derive game-level sums from the raw play rows with the output-table logic is not possible; sum the output by team-year instead and compare with gamelog team-year sums
    gl['calendar_year'] = year_of(gl.date.str[:4] + '-' + gl.date.str[4:6] + '-' + gl.date.str[6:]).astype(int)
    gl['season_label'] = gl.calendar_year.astype(str)
    rows = []
    for side, pre, tc in (('v', 'v', 'visitor'), ('h', 'h', 'home')):
        x = pd.DataFrame({'team': gl[tc], 'calendar_year': gl.calendar_year, 'season_label': gl.season_label})
        for a, b in (('ab', 'at_bats'), ('h', 'hits'), ('2b', 'doubles'), ('3b', 'triples'), ('hr', 'home_runs'), ('bb', 'walks'), ('ibb', 'intentional_walks'), ('so', 'strikeouts'), ('hbp', 'hit_by_pitch'), ('sh', 'sac_bunts'), ('sf', 'sac_flies'), ('gidp', 'gidp'), ('ci', 'catchers_interference')):
            x[b] = num(gl[f'{pre}_{a}'])
        x['earned_runs_ind'] = num(gl[f'{pre}_ind_er']); x['earned_runs_team'] = num(gl[f'{pre}_team_er'])
        rows.append(x)
    t = pd.concat(rows)
    t = t.groupby(['team', 'calendar_year', 'season_label']).sum().reset_index()
    o = ob[ob.stage == 'regular_season'].groupby(['team', 'calendar_year', 'season_label'])[['at_bats', 'hits', 'doubles', 'triples', 'home_runs', 'walks', 'intentional_walks', 'strikeouts', 'hit_by_pitch', 'sac_bunts', 'sac_flies', 'gidp', 'catchers_interference']].sum().reset_index()
    m = o.merge(t, on=['team', 'calendar_year', 'season_label'], suffixes=('_p', '_g'), how='outer')
    m['competition'] = 'MLB'; m['stage'] = 'regular_season'
    keys = m[['competition', 'stage', 'season_label', 'calendar_year']]
    for c in ['at_bats', 'hits', 'doubles', 'triples', 'home_runs', 'walks', 'intentional_walks', 'strikeouts', 'hit_by_pitch', 'sac_bunts', 'sac_flies', 'gidp', 'catchers_interference']:
        compare('retrosheet', keys, f'batters (regular season, team-year): output sum of {c} = Retrosheet game-log team total', m[c + '_p'].fillna(0), m[c + '_g'].fillna(0))
    op2 = op[op.stage == 'regular_season'].groupby(['team', 'calendar_year', 'season_label']).earned_runs.sum().rename('er_p').reset_index()
    m2 = op2.merge(t[['team', 'calendar_year', 'season_label', 'earned_runs_ind', 'earned_runs_team']], on=['team', 'calendar_year', 'season_label'], how='outer'); m2['competition'] = 'MLB'; m2['stage'] = 'regular_season'
    k2 = m2[['competition', 'stage', 'season_label', 'calendar_year']]
    compare('retrosheet', k2, 'pitchers (regular season, team-year): output sum of earned runs = game-log individual earned runs of the staff', m2.er_p.fillna(0), m2.earned_runs_ind.fillna(0))
    compare('retrosheet', k2, 'pitchers (regular season, team-year): output sum of earned runs = game-log team earned runs', m2.er_p.fillna(0), m2.earned_runs_team.fillna(0))


def check1_savant():
    # cross-check on the shared game id only (not a merge): pitch rows per game in the Savant table source vs statsapi pitch counts
    files = sorted(glob.glob(f'{R2}/statcast_pitches_*_part*.csv.gz'))
    parts = [pd.read_csv(f, usecols=['game_pk', 'at_bat_number', 'pitch_number', 'game_date', 'events', 'game_type'], dtype=str, low_memory=False) for f in files]
    d = pd.concat(parts).drop_duplicates(['game_pk', 'at_bat_number', 'pitch_number']); d = d[date_ok(d.game_date)]
    s = d.groupby('game_pk').agg(sv_pitches=('pitch_number', 'size'), sv_pa=('events', lambda x: int(x.notna().sum())), game_date=('game_date', 'first'), game_type=('game_type', 'first')).reset_index()
    p = rd(f'{R2}/player_game_pitching.csv.gz', usecols=['competition', 'game_pk', 'team_id', 'player_id', 'numberOfPitches', 'battersFaced']).drop_duplicates()
    p = p[p.competition == 'MLB']; p['np'] = num(p.numberOfPitches); p['bf'] = num(p.battersFaced)
    ps = p.groupby('game_pk').agg(api_pitches=('np', 'sum'), api_bf=('bf', 'sum')).reset_index()
    m = s.merge(ps, on='game_pk', how='inner')
    m['competition'] = 'MLB'; m['stage'] = m.game_type.map(GT).fillna(m.game_type); m['calendar_year'] = year_of(m.game_date).astype(int); m['season_label'] = m.calendar_year.astype(str)
    k = m[['competition', 'stage', 'season_label', 'calendar_year']]
    compare('savant', k, 'games on both sides: Savant pitch rows per game = sum of statsapi pitcher numberOfPitches (shared game_pk, check only)', m.sv_pitches, m.api_pitches)
    compare('savant', k, 'games on both sides: Savant PA-ending events per game = sum of statsapi pitcher battersFaced (shared game_pk, check only)', m.sv_pa, m.api_bf)
    say(f'[check1] savant: games in Savant {len(s)}, of which in statsapi MLB pitching rows {len(m)}')


def check1():
    check1_statsapi(); check1_npb(); check1_kbo(); check1_fox(); check1_retro(); check1_savant()
    pd.concat(RES, ignore_index=True).to_csv(f'{OUT}/check_players_vs_team_totals_baseball.csv', index=False)


if __name__ == '__main__':
    which = sys.argv[1:] or ['1', '2', '3']
    if '1' in which: check1()
    if '2' in which:
        import verify_baseball_part2 as v2
        v2.check2(say)
    if '3' in which:
        import verify_baseball_part2 as v2
        v2.coverage(say)
    if len(which) == 3:
        open(os.path.join(os.path.dirname(OUT), 'verify_log_baseball.txt'), 'w').write('\n'.join(LOG) + '\n')
