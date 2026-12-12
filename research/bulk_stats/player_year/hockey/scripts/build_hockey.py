"""Build year-by-year player tables for ice hockey, one table pair (skaters / goalies) per source.

Run:  python3 -I scripts/build_hockey.py            (all sources)
      python3 -I scripts/build_hockey.py nhl liiga  (selected sources: nhl liiga chl del shl fox)
Offline.  Reads only the extracted tables of ice_hockey_r2/data (never QUARANTINE_blocked_path), ice_hockey/data
and fox_r2/data/nhl.  Writes only into player_year/hockey/data.

Row = player x competition x stage x season label x calendar year x team.  Only counting stats that the source
records per game are summed (sum with min_count=1: stays blank when the source never records the stat).
No ratios, percentages, model values, odds, prices, salaries.  Games dated after 2026-12-09 and undated games are
dropped and counted (data/build_log_<source>.json).
"""
import os, sys, re
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = os.path.join(BASE, 'player_year', 'hockey', 'data')
R2 = os.path.join(BASE, 'ice_hockey_r2', 'data')
LIIGA = os.path.join(BASE, 'ice_hockey', 'data')
FOX = os.path.join(BASE, 'fox_r2', 'data', 'nhl')


def first_nonnull_last(s):
    s = s.dropna()
    return s.iloc[-1] if len(s) else np.nan


def aggregate(df, keys, sumcols, text_last=(), mode_cols=(), extra_counts=None):
    """df is game-level (one row per player-game, already de-duplicated and date-filtered)."""
    df = df.sort_values('game_date', kind='stable')
    agg = {'games': ('game_date', 'size'), 'first_game_date': ('game_date', 'min'), 'last_game_date': ('game_date', 'max')}
    for c in sumcols:
        agg[c] = (c, lambda x: x.sum(min_count=1))
    for c in text_last:
        agg[c] = (c, first_nonnull_last)
    for c in mode_cols:
        agg[c] = (c, lambda x: '|'.join(sorted(set(x.dropna().astype(str)))))
    if extra_counts:
        for name, col in extra_counts.items():
            agg[name] = (col, 'sum')
    return df.groupby(keys, dropna=False, sort=True).agg(**agg).reset_index()


def finish(df, source_name, source_type, source_tables, url_base, extra=None):
    df.insert(0, 'source_name', source_name)
    df.insert(1, 'source_type', source_type)
    df['source_tables'] = source_tables
    df['source_url_base'] = url_base
    if extra:
        for k, v in extra.items():
            df[k] = v
    return df


def date_filter(g, log, key, what='rows'):
    """g has game_date; drop undated and after-cutoff, count by unique game key."""
    d = g['game_date']
    undated = ~d.astype('string').str.match(r'^\d{4}-\d{2}-\d{2}$').fillna(False)
    late = ~undated & (d.astype('string') > CUTOFF)
    early = ~undated & (d.astype('string') < FIRST_DATE)
    log['undated_games_excluded'] = int(g.loc[undated, key].nunique())
    log['undated_rows_excluded'] = int(undated.sum())
    log['after_cutoff_games_excluded'] = int(g.loc[late, key].nunique())
    log['after_cutoff_rows_excluded'] = int(late.sum())
    log['before_2021_games_excluded'] = int(g.loc[early, key].nunique())
    return g[~(undated | late | early)].copy()


# ---------------------------------------------------------------- NHL mirror
def build_nhl():
    log = {'source': 'nhl_mirror'}
    sched = rd(f'{R2}/nhl_schedule.csv.gz')[['game_id', 'game_type']]
    stage = {'R': 'regular_season', 'P': 'playoffs'}
    sk = rd(f'{R2}/nhl_skater_box.csv.gz')
    gk = rd(f'{R2}/nhl_goalie_box.csv.gz')
    stype = sk['source_type'].iloc[0]; prov = sk['original_provider'].iloc[0]
    urlb = 'https://raw.githubusercontent.com/sportsdataverse/fastRhockey-nhl-data/main/nhl/{skater_box,goalie_box}/parquet/*_<season>.parquet'
    for name, df in (('skaters', sk), ('goalies', gk)):
        l = {}
        l['input_rows'] = len(df)
        n0 = len(df)
        df = df.drop_duplicates()
        l['exact_duplicate_rows_removed'] = n0 - len(df)
        n1 = len(df)
        df = df.drop_duplicates(['game_id', 'player_id', 'team_id'])
        l['dup_game_player_rows_removed'] = n1 - len(df)
        df = df.merge(sched, on='game_id', how='left')
        l['rows_game_not_in_schedule'] = int(df.game_type.isna().sum())
        df['stage'] = df.game_type.map(stage)
        df = df.rename(columns={'game_date': 'game_date'})
        df = date_filter(df, l, 'game_id')
        df['calendar_year'] = year_of(df.game_date).astype(int)
        df['toi_seconds'] = mmss(df['toi'])
        keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team_abbrev', 'team_id', 'source_player_id']
        df['competition'] = 'NHL'
        df['season_label'] = df['season']
        df['source_player_id'] = df['player_id']
        if name == 'skaters':
            for c in ['goals', 'assists', 'points', 'plus_minus', 'pim', 'hits', 'power_play_goals', 'shots_on_goal', 'blocked_shots', 'shifts', 'giveaways', 'takeaways']:
                df[c] = num(df[c])
            df['toi_gt0'] = (df['toi_seconds'] > 0).astype(int)
            out = aggregate(df, keys, ['goals', 'assists', 'points', 'plus_minus', 'pim', 'hits', 'power_play_goals', 'shots_on_goal', 'blocked_shots', 'shifts', 'giveaways', 'takeaways', 'toi_seconds'],
                            text_last=['player_name'], mode_cols=['position'], extra_counts={'games_toi_gt0': 'toi_gt0'})
        else:
            for c in ['pim', 'goals_against', 'shots_against', 'saves']:
                df[c] = num(df[c])
            for pre, col in (('es', 'even_strength_shots_against'), ('pp', 'power_play_shots_against'), ('sh', 'shorthanded_shots_against')):
                sp = df[col].str.split('/', expand=True)
                df[f'{pre}_saves'] = num(sp[0]); df[f'{pre}_shots_against'] = num(sp[1])
            for pre, col in (('es', 'even_strength_goals_against'), ('pp', 'power_play_goals_against'), ('sh', 'shorthanded_goals_against')):
                df[f'{pre}_goals_against'] = num(df[col])
            df['games_started'] = (df.starter == 'TRUE').astype(int)
            df['decision_W'] = (df.decision == 'W').astype(int)
            df['decision_L'] = (df.decision == 'L').astype(int)
            df['decision_O'] = (df.decision == 'O').astype(int)
            df['toi_gt0'] = (df['toi_seconds'] > 0).astype(int)
            sc = ['toi_seconds', 'shots_against', 'saves', 'goals_against', 'es_saves', 'es_shots_against', 'es_goals_against', 'pp_saves', 'pp_shots_against', 'pp_goals_against',
                  'sh_saves', 'sh_shots_against', 'sh_goals_against', 'pim']
            out = aggregate(df, keys, sc, text_last=['player_name'],
                            extra_counts={'games_started': 'games_started', 'wins': 'decision_W', 'losses': 'decision_L', 'ot_losses_decision_O': 'decision_O', 'games_toi_gt0': 'toi_gt0'})
        out = out.rename(columns={'team_abbrev': 'team'})
        out = finish(out, 'NHL (api-web.nhle.com) via fastRhockey mirror', stype,
                     'nhl_skater_box.csv.gz + nhl_schedule.csv.gz (stage)' if name == 'skaters' else 'nhl_goalie_box.csv.gz + nhl_schedule.csv.gz (stage)', urlb,
                     {'original_provider': prov})
        l['output_rows'] = len(out)
        log[name] = l
        write_table(out, OUT, f'nhl_mirror_{name}_by_year', log)
    log['notes'] = ['calendar year = box game_date (local date); the schedule table dates 251 playoff games one day later (UTC).',
                    'decision O = the mirror code for an overtime / shoot-out loss, kept as recorded.']
    save_log(log, f'{OUT}/build_log_nhl_mirror.json')
    return log


# ---------------------------------------------------------------- Fox NHL
def build_fox():
    log = {'source': 'fox_nhl'}
    g = rd(f'{FOX}/games.csv')[['game_id', 'date', 'game_type', 'season']].rename(columns={'date': 'gdate', 'season': 'gseason'})
    log['fox_games_listed'] = int(len(g)); log['fox_games_duplicate_ids'] = int(g.game_id.duplicated().sum())
    g = g.drop_duplicates('game_id')
    sk = rd(f'{FOX}/player_game_stats_skaters.csv')
    gk = rd(f'{FOX}/player_game_stats_goalkeepers.csv')
    stage = {'regular': 'regular_season', 'postseason': 'playoffs'}
    for name, df in (('skaters', sk), ('goalies', gk)):
        l = {'input_rows': len(df)}
        n0 = len(df); df = df.drop_duplicates(); l['exact_duplicate_rows_removed'] = n0 - len(df)
        n1 = len(df); df = df.drop_duplicates(['game_id', 'player_uri', 'team_abbr']); l['dup_game_player_rows_removed'] = n1 - len(df)
        df = df.merge(g[['game_id', 'game_type']], on='game_id', how='left')
        l['rows_game_not_in_games_table'] = int(df.game_type.isna().sum())
        df['stage'] = df.game_type.map(stage)
        df['game_date'] = df['date']
        df = date_filter(df, l, 'game_id')
        df['calendar_year'] = year_of(df.game_date).astype(int)
        df['competition'] = 'NHL'; df['season_label'] = df['season']; df['source_player_id'] = df['player_uri']
        keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team_abbr', 'source_player_id']
        if name == 'skaters':
            m = {'G': 'goals', 'A': 'assists', '+/-': 'plus_minus', 'S': 'shots', 'PIM': 'pim', 'H': 'hits', 'BS': 'blocked_shots', 'TA': 'ta_as_labelled', 'GA': 'ga_as_labelled'}
            for k, v in m.items(): df[v] = num(df[k])
            df['toi_seconds'] = mmss(df['TOI']); df['toi_gt0'] = (df['toi_seconds'] > 0).astype(int)
            out = aggregate(df, keys, list(m.values()) + ['toi_seconds'], text_last=['player', 'team'], extra_counts={'games_toi_gt0': 'toi_gt0'})
        else:
            m = {'SA': 'shots_against', 'SV': 'saves', 'GA': 'goals_against'}
            for k, v in m.items(): df[v] = num(df[k])
            out = aggregate(df, keys, list(m.values()), text_last=['player', 'team'])
        out = out.rename(columns={'player': 'player_name', 'team_abbr': 'team', 'team': 'team_name'})
        out = finish(out, 'Fox Sports NHL box score pages (foxsports.com)', 'original',
                     'player_game_stats_skaters.csv + games.csv (stage)' if name == 'skaters' else 'player_game_stats_goalkeepers.csv + games.csv (stage)',
                     'https://www.foxsports.com/nhl/<slug>-game-boxscore-<id>')
        l['output_rows'] = len(out)
        log[name] = l
        write_table(out, OUT, f'fox_nhl_{name}_by_year', log)
    log['notes'] = ['Fox skater columns TA and GA kept under the page labels (ta_as_labelled, ga_as_labelled); the page does not define them (takeaways / giveaways likely).',
                    'Fox NHL box pages cover 2025-26 (partial) and 2026-27 only.']
    save_log(log, f'{OUT}/build_log_fox_nhl.json')
    return log


# ---------------------------------------------------------------- Liiga
def build_liiga():
    log = {'source': 'liiga'}
    g = rd(f'{LIIGA}/games.csv')
    p = rd(f'{LIIGA}/player_game_stats.csv')
    log['games_rows'] = len(g)
    g['_pref'] = (g.tournament.str.lower() == g.serie.str.lower()).astype(int)
    d = g[g.duplicated(['season', 'game_id'], keep=False)]
    log['duplicated_game_keys_in_games_csv'] = int(g.duplicated(['season', 'game_id']).sum())
    log['duplicated_games_tournament_labels'] = sorted(set(zip(d.tournament, d.serie)))
    g = g.sort_values(['season', 'game_id', '_pref'], ascending=[True, True, False]).drop_duplicates(['season', 'game_id'])
    gm = g[['season', 'game_id', 'tournament', 'date_local']].rename(columns={'tournament': 'tournament_game', 'date_local': 'game_date'})
    l_in = len(p)
    p['_pref'] = 0
    p = p.merge(gm, on=['season', 'game_id'], how='left')
    p['_keep'] = (p.tournament == p.tournament_game)
    log['player_rows_input'] = l_in
    p = p[p._keep | p.tournament_game.isna()]
    log['player_rows_after_game_dedupe'] = len(p)
    log['exact_duplicate_player_rows_remaining'] = int(p.duplicated(['season', 'game_id', 'player_id', 'team_id']).sum())
    p = p.drop_duplicates(['season', 'game_id', 'player_id', 'team_id'])
    log['player_rows_without_game_row'] = int(p.game_date.isna().sum())
    p = date_filter(p, log, 'game_id')
    stage = {'runkosarja': 'regular_season', 'playoffs': 'playoffs', 'playout': 'playout', 'qualifications': 'qualifications'}
    p['stage'] = p.tournament.map(stage)
    p['calendar_year'] = year_of(p.game_date).astype(int)
    p['competition'] = 'Liiga'; p['season_label'] = p['season']; p['source_player_id'] = p['player_id']
    p['player_name'] = (p.first_name.fillna('') + ' ' + p.last_name.fillna('')).str.strip()
    p['team_name'] = p['team']; p['team'] = p['team_id']
    p['squad_listed'] = (p.in_squad_list == 'True').astype(int)
    st = p[p.has_stats == 'True'].copy()
    st['toi_s'] = num(st.toi_s); st['toi_gt0'] = (st.toi_s > 0).astype(int)
    keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'team_name', 'source_player_id']
    sk = st[st.goalie_stats != 'True'].copy()
    sc = ['goals', 'assists', 'points', 'plus_minus', 'plus', 'minus', 'shots', 'penalty_minutes', 'toi_s', 'pp_goals', 'sh_goals', 'blocked_shots', 'faceoffs_total', 'faceoffs_won',
          'corsi_for', 'corsi_against', 'zone_starts_oz', 'zone_starts_dz', 'pp_assists', 'pk_assists', 'empty_net_goals', 'distance_m', 'passes', 'passes_successful']
    for c in sc: sk[c] = num(sk[c])
    sk['winning_goal_count'] = (sk.winning_goal == 'True').astype(int)
    out = aggregate(sk, keys, sc, text_last=['player_name'], mode_cols=['role'], extra_counts={'games_toi_gt0': 'toi_gt0', 'winning_goals': 'winning_goal_count'})
    out = out.rename(columns={'toi_s': 'toi_seconds'})
    out = finish(out, 'Liiga (liiga.fi API games/stats)', 'original', 'player_game_stats.csv + games.csv (tournament / date)', 'https://liiga.fi/api/v2/games/stats/<season_param>/<game_id>')
    log['skaters_rows'] = len(out)
    write_table(out, OUT, 'liiga_skaters_by_year', log)
    gk = st[st.goalie_stats == 'True'].copy()
    gs = ['toi_s', 'saves', 'goals_allowed', 'shots_against', 'penalty_minutes', 'goals', 'assists', 'points']
    for c in gs: gk[c] = num(gk[c])
    gk['sa_gt0'] = (gk.shots_against > 0).astype(int)
    out = aggregate(gk, keys, gs, text_last=['player_name'], extra_counts={'games_toi_gt0': 'toi_gt0', 'games_shots_against_gt0': 'sa_gt0'})
    out = out.rename(columns={'toi_s': 'toi_seconds', 'goals_allowed': 'goals_against'})
    out = finish(out, 'Liiga (liiga.fi API games/stats)', 'original', 'player_game_stats.csv + games.csv (tournament / date)', 'https://liiga.fi/api/v2/games/stats/<season_param>/<game_id>')
    log['goalies_rows'] = len(out)
    write_table(out, OUT, 'liiga_goalies_by_year', log)
    log['notes'] = ['games = rows with has_stats=True; rows only in the squad list (has_stats False) are not counted. games_toi_gt0 counts games with time on ice above 0.',
                    'xG, expected-goals-against, zone / puck-control model fields are NOT summed. corsi, zone starts, faceoffs, passes, distance are the tracking counts the feed gives per game.',
                    'Liiga goalie rows: the feed stores 0 (not blank) for shots against / goals allowed / toi where it did not record them: 2021-22 and 2022-23 have no goalie shots-against or goals-allowed at all, 2022-23 no goalie toi, 2023-24 onward only part of the goalie rows. Zeros are kept as recorded; use games_toi_gt0 and games_shots_against_gt0 to see how many games carry data. Skater corsi is 0 in 2021-22 (not recorded) and shots are blank for part of the rows.',
                    'team column = the feed team id (<number>:<slug>); team_name = display name.']
    save_log(log, f'{OUT}/build_log_liiga.json')
    return log


# ---------------------------------------------------------------- CHL
def build_chl():
    log = {'source': 'chl'}
    m = rd(f'{R2}/chl_matches.csv')
    p = rd(f'{R2}/chl_player_stats.csv.gz')
    log['matches'] = len(m)
    m['game_date'] = m.start_date_utc.str[:10]
    grp = m.stage_group.fillna('')
    m['stage'] = np.where(grp.str.startswith('Group') | (grp == 'Regular Season'), 'group_or_regular', 'knockout')
    m = m.drop_duplicates('match_id')
    n0 = len(p); p = p.drop_duplicates(); log['exact_duplicate_rows_removed'] = n0 - len(p)
    n1 = len(p); p = p.drop_duplicates(['match_id', 'player_id', 'team_id']); log['dup_match_player_rows_removed'] = n1 - len(p)
    p = p.merge(m[['match_id', 'game_date', 'stage', 'season']].rename(columns={'season': 'season_label'}), on='match_id', how='left')
    log['rows_without_match'] = int(p.game_date.isna().sum())
    p = date_filter(p, log, 'match_id')
    p['calendar_year'] = year_of(p.game_date).astype(int)
    p['competition'] = 'Champions Hockey League'
    p['source_player_id'] = p['player_id']
    p['player_name'] = (p.first_name.fillna('') + ' ' + p.last_name.fillna('')).str.strip()
    p['team_name'] = p['team_short']; p['team'] = p['team_short']
    p['toi_seconds'] = num(p.toi_sec); p['toi_gt0'] = (p.toi_seconds > 0).astype(int)
    keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'team_id', 'source_player_id']
    sk = p[p.position_short != 'GK'].copy()
    sc = ['goals', 'assists', 'pim', 'shots', 'shots_on_goal', 'blocked_shots', 'faceoffs', 'faceoffs_won']
    for c in sc: sk[c] = num(sk[c])
    out = aggregate(sk, keys, sc + ['toi_seconds'], text_last=['player_name', 'player_external_id'], mode_cols=['position_short'], extra_counts={'games_toi_gt0': 'toi_gt0'})
    out = out.rename(columns={'player_external_id': 'source_player_external_id'})
    out = finish(out, 'Champions Hockey League (chl.hockey JSON feeds)', 'original', 'chl_player_stats.csv.gz + chl_matches.csv (date / stage)', 'https://www.chl.hockey/api/s3/live?q=live-event-<match_id>-players.json')
    log['skaters_rows'] = len(out); write_table(out, OUT, 'chl_skaters_by_year', log)
    gk = p[p.position_short == 'GK'].copy()
    for c in ['saves', 'goals_against']: gk[c] = num(gk[c])
    out = aggregate(gk, keys, ['toi_seconds', 'saves', 'goals_against'], text_last=['player_name', 'player_external_id'], extra_counts={'games_toi_gt0': 'toi_gt0'})
    out = out.rename(columns={'player_external_id': 'source_player_external_id'})
    out = finish(out, 'Champions Hockey League (chl.hockey JSON feeds)', 'original', 'chl_player_stats.csv.gz + chl_matches.csv (date / stage)', 'https://www.chl.hockey/api/s3/live?q=live-event-<match_id>-players.json')
    log['goalies_rows'] = len(out); write_table(out, OUT, 'chl_goalies_by_year', log)
    log['notes'] = ['calendar year = UTC date of the scheduled start (feed gives UTC only).',
                    'stage: group_or_regular = Regular Season + Group A-H; knockout = Round of 16 / Quarter-Finals / Semi-Finals / Final.',
                    'The feed has no points column and no goalie shots-against: not derived. games counts every player row of a match (players with toi 0 included); games_toi_gt0 counts those with time on ice.']
    save_log(log, f'{OUT}/build_log_chl.json')
    return log


# ---------------------------------------------------------------- DEL
def build_del():
    log = {'source': 'del'}
    g = rd(f'{R2}/del_games.csv')
    p = rd(f'{R2}/del_player_games.csv')
    log['games'] = len(g)
    n0 = len(p); p = p.drop_duplicates(); log['exact_duplicate_rows_removed'] = n0 - len(p)
    p['_k'] = p.player_id.fillna('name:' + p.player_name.fillna('') + '|' + p.team.fillna(''))
    n1 = len(p); p = p.drop_duplicates(['game_id', '_k', 'team']); log['dup_game_player_rows_removed'] = n1 - len(p)
    log['rows_without_player_id'] = int(p.player_id.isna().sum())
    p = date_filter(p, log, 'game_id')
    p['calendar_year'] = year_of(p.game_date).astype(int)
    p = p.merge(g[['game_id', 'phase']], on='game_id', how='left')
    p['stage'] = p.phase.map({'hauptrunde': 'regular_season'}).fillna(p.phase)
    p['competition'] = 'DEL'; p['season_label'] = p['season']; p['source_player_id'] = p['player_id']
    keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'source_player_id', '_k']
    sk = p[p.position_group != 'Torhüter'].copy()
    sc = ['g', 'a', 'pts', 'plus_minus', 'pim', 'sog', 'blks', 'fow', 'fol', 'shifts']
    for c in sc: sk[c] = num(sk[c])
    sk['toi_seconds'] = mmss(sk.toi); sk['pp_toi_seconds'] = mmss(sk.pp_toi); sk['sh_toi_seconds'] = mmss(sk.sh_toi)
    sk['toi_gt0'] = (sk.toi_seconds > 0).astype(int)
    sk = sk.rename(columns={'g': 'goals', 'a': 'assists', 'pts': 'points', 'sog': 'shots_on_goal', 'blks': 'blocked_shots', 'fow': 'faceoffs_won', 'fol': 'faceoffs_lost'})
    sc2 = ['goals', 'assists', 'points', 'plus_minus', 'pim', 'shots_on_goal', 'blocked_shots', 'faceoffs_won', 'faceoffs_lost', 'shifts', 'toi_seconds', 'pp_toi_seconds', 'sh_toi_seconds']
    out = aggregate(sk, keys, sc2, text_last=['player_name'], mode_cols=['position_group'], extra_counts={'games_toi_gt0': 'toi_gt0'})
    out = out.drop(columns=['_k'])
    out = finish(out, 'DEL (www.del.org statistik boxscore pages)', 'original', 'del_player_games.csv + del_games.csv', 'https://www.del.org/statistik/spieldetails/<slug>/boxscore')
    log['skaters_rows'] = len(out); write_table(out, OUT, 'del_skaters_by_year', log)
    gk = p[p.position_group == 'Torhüter'].copy()
    gk['saves'] = num(gk['saves']); gk['goals_against'] = num(gk['gt']); gk['toi_seconds'] = mmss(gk['min'])
    gk['played'] = gk.toi_seconds.notna().astype(int)
    out = aggregate(gk, keys, ['saves', 'goals_against', 'toi_seconds'], text_last=['player_name'], extra_counts={'games_with_toi_recorded': 'played'})
    out = out.drop(columns=['_k'])
    out = finish(out, 'DEL (www.del.org statistik boxscore pages)', 'original', 'del_player_games.csv + del_games.csv', 'https://www.del.org/statistik/spieldetails/<slug>/boxscore')
    log['goalies_rows'] = len(out); write_table(out, OUT, 'del_goalies_by_year', log)
    log['notes'] = ['DEL per-game player lines exist only for the 169 Hauptrunde games of 2026-27 up to 2026-12-08; earlier DEL seasons have only Wikipedia game results (no players).',
                    'goalie goals_against = the page column GT; shots against are not recorded (only saves); toi_seconds = the page column Min.',
                    'One skater row has no player id on the page; it is keyed by name + team.']
    save_log(log, f'{OUT}/build_log_del.json')
    return log


# ---------------------------------------------------------------- SHL
def build_shl():
    log = {'source': 'shl'}
    g = rd(f'{R2}/shl_games.csv'); e = rd(f'{R2}/shl_events.csv.gz'); l = rd(f'{R2}/shl_lineups.csv.gz'); k = rd(f'{R2}/shl_goalkeeper_summary.csv')
    g = g.drop_duplicates('game_id'); log['games'] = len(g)
    g['game_date'] = g['date']
    sermap = {'SHL': 'regular_season', 'SM-slutspel SHL': 'playoffs', 'Play Out SHL': 'playout'}
    g['stage'] = g.series.map(sermap)
    gm = g[['game_id', 'game_date', 'stage', 'season']].rename(columns={'season': 'season_label'})
    gm = date_filter(gm, log, 'game_id')
    ok = set(gm.game_id)
    l = l[l.game_id.isin(ok)].copy(); e = e[e.game_id.isin(ok)].copy(); k = k[k.game_id.isin(ok)].copy()
    l['team'] = l.team_section.str.replace(r'\s*\(.*\)\s*$', '', regex=True).str.strip()
    l['pname'] = l.player.str.replace(r'^\s*\d+\.\s*', '', regex=True).str.strip()
    l = l.drop_duplicates(['game_id', 'team', 'player'])
    # team code -> team name (majority vote of players seen in lineup and events)
    e['pname'] = e.player.str.replace(r'^\s*\d+\.\s*', '', regex=True).str.strip()
    j = e[e.pname.notna() & e.team.notna()][['game_id', 'team', 'pname']].drop_duplicates().merge(l[['game_id', 'team', 'pname']].rename(columns={'team': 'team_name'}), on=['game_id', 'pname'])
    vc = j.groupby(['team', 'team_name']).size().reset_index(name='n').sort_values('n', ascending=False)
    codemap = vc.drop_duplicates('team').set_index('team').team_name.to_dict()
    log['team_code_to_name'] = codemap
    log['team_code_ambiguous'] = vc[vc.duplicated('team', keep=False)].to_dict('records')
    e['team_name'] = e.team.map(codemap)
    # ---- skaters
    ls = l[l.group != 'Goalies'].merge(gm, on='game_id')
    ls['team_name'] = ls['team']
    ls['calendar_year'] = year_of(ls.game_date).astype(int)
    ev = e.merge(gm, on='game_id'); ev['calendar_year'] = year_of(ev.game_date).astype(int)
    ev['event'] = ev.event.fillna('')
    goal = ev.event.str.match(r'^\d+-\d+ \((EQ|PP\d|SH\d|PS|GWS)\)')
    gws = ev.event.str.contains(r'\(GWS\)')
    ev['is_goal'] = (goal & ~gws).astype(int); ev['is_gws_goal'] = gws.astype(int)
    ev['is_pp'] = ev.event.str.contains(r'\(PP\d\)').astype(int); ev['is_sh'] = ev.event.str.contains(r'\(SH\d\)').astype(int)
    ev['is_eng'] = ev.extra.fillna('').str.contains('ENG') | ev.event.str.contains(r'\| ENG')
    ev['is_eng'] = ev.is_eng.astype(int)
    keycols = ['game_id', 'team_name', 'pname']
    gdf = ev[ev.is_goal == 1].groupby(keycols).agg(goals=('is_goal', 'sum'), pp_goals=('is_pp', 'sum'), sh_goals=('is_sh', 'sum'), empty_net_goals=('is_eng', 'sum')).reset_index()
    gwsdf = ev[ev.is_gws_goal == 1].groupby(keycols).size().reset_index(name='shootout_goals')
    a = []
    for c in ('assist1', 'assist2'):
        x = ev[(ev.is_goal == 1)][['game_id', 'team_name', c]].dropna()
        x['pname'] = x[c].str.replace(r'^\s*\d+\.\s*', '', regex=True).str.strip()
        a.append(x[['game_id', 'team_name', 'pname']])
    adf = pd.concat(a).groupby(keycols).size().reset_index(name='assists')
    pen = ev[ev.event.str.match(r'^\d+ min$') & ev.pname.notna() & (ev.pname != 'Team penalty')].copy()
    pen['pim_min'] = num(pen.event.str.extract(r'^(\d+)')[0]); pen['n_pen'] = 1
    pdf = pen.groupby(keycols).agg(penalties=('n_pen', 'sum'), pim=('pim_min', 'sum')).reset_index()
    ls['in_lineup'] = 1
    # union of line-up rows and event-attributed player-games (players named in events but absent from the line-up page)
    evkeys = pd.concat([d[keycols] for d in (gdf, gwsdf, adf, pdf)]).drop_duplicates()
    glk = l[l.group == 'Goalies'][['game_id', 'team', 'pname']].rename(columns={'team': 'team_name'}).assign(is_gk=1)
    evkeys = evkeys.merge(glk, on=keycols, how='left')
    log['event_player_games_that_are_goalies_dropped'] = int(evkeys.is_gk.notna().sum())
    evkeys = evkeys[evkeys.is_gk.isna()].drop(columns='is_gk')
    only = evkeys.merge(ls[keycols].assign(_x=1), on=keycols, how='left')
    only = only[only._x.isna()].drop(columns='_x').merge(gm, on='game_id', how='left')
    only['calendar_year'] = year_of(only.game_date).astype(int); only['in_lineup'] = 0
    only['team'] = only['team_name']; only['group'] = 'not_in_lineup_page'
    log['event_player_games_not_in_lineup_page'] = int(len(only))
    ls = pd.concat([ls, only], ignore_index=True)
    for d in (gdf, gwsdf, adf, pdf):
        ls = ls.merge(d, on=keycols, how='left')
    for c in ['goals', 'pp_goals', 'sh_goals', 'empty_net_goals', 'shootout_goals', 'assists', 'penalties', 'pim']:
        ls[c] = ls[c].fillna(0)
    # event rows of team penalties (no player) are not attributed to anyone
    log['team_penalty_event_rows_not_attributed'] = int((ev.event.str.match(r'^\d+ min$') & (ev.pname == 'Team penalty')).sum())
    ls['competition'] = 'SHL'; ls['source_player_id'] = ''
    ls['player_name'] = ls.pname
    keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'player_name']
    ls['n'] = 1
    out = aggregate(ls, keys, ['goals', 'pp_goals', 'sh_goals', 'empty_net_goals', 'shootout_goals', 'assists', 'penalties', 'pim'], mode_cols=['group'], extra_counts={'games_in_lineup': 'in_lineup'})
    out = out.rename(columns={'games': 'games_with_lineup_or_event_row', 'group': 'lineup_groups_seen', 'pim': 'pim_minutes'})
    out['source_player_id'] = ''
    out = finish(out, 'SHL (stats.swehockey.se)', 'original', 'shl_lineups.csv.gz (appearance) + shl_events.csv.gz (goals, assists, penalty minutes counted from event rows) + shl_games.csv',
                 'https://stats.swehockey.se/Game/{LineUps,Events}/<game_id>', {'basis': 'event_row_counts_and_lineup_appearances'})
    log['skaters_rows'] = len(out); write_table(out, OUT, 'shl_skaters_by_year', log)
    # ---- goalies
    lg = l[l.group == 'Goalies'].merge(gm, on='game_id')
    lg['calendar_year'] = year_of(lg.game_date).astype(int)
    lg['team_name'] = lg['team']
    for d in (gdf, adf, pdf):
        lg = lg.merge(d, on=keycols, how='left')
    for c in ['goals', 'assists', 'penalties', 'pim']:
        lg[c] = lg[c].fillna(0)
    k['pname'] = k.goalkeeper.str.replace(r'^\s*\d+\.\s*', '', regex=True).str.strip()
    k['team_name'] = k.team.map(codemap)
    ss = k.saves_shots.str.split('/', expand=True)
    k['saves'] = num(ss[0]); k['shots_against'] = num(ss[1]); k['played'] = 1
    kd = k.drop_duplicates(['game_id', 'team_name', 'pname'])
    log['goalkeeper_summary_rows_team_code_unmapped'] = int(kd.team_name.isna().sum())
    lg = lg.merge(kd[['game_id', 'team_name', 'pname', 'saves', 'shots_against', 'played']], left_on=['game_id', 'team', 'pname'], right_on=['game_id', 'team_name', 'pname'], how='left', suffixes=('', '_k'))
    lg = lg.drop(columns=[c for c in lg.columns if c.endswith('_k')])
    mm = kd.merge(lg[['game_id', 'team', 'pname']].rename(columns={'team': 'team_name'}), on=['game_id', 'team_name', 'pname'], how='left', indicator=True)
    log['goalkeeper_summary_rows_without_lineup_row'] = int((mm._merge == 'left_only').sum())
    lg['competition'] = 'SHL'; lg['player_name'] = lg.pname; lg['played'] = lg.played.fillna(0)
    out = aggregate(lg, keys, ['saves', 'shots_against', 'goals', 'assists', 'penalties', 'pim'], extra_counts={'games_with_summary_row': 'played'})
    out = out.rename(columns={'games': 'games_in_lineup', 'pim': 'pim_minutes'})
    out['source_player_id'] = ''
    out = finish(out, 'SHL (stats.swehockey.se)', 'original', 'shl_lineups.csv.gz (Goalies group) + shl_goalkeeper_summary.csv (saves/shots as printed) + shl_games.csv',
                 'https://stats.swehockey.se/Game/{LineUps,Events}/<game_id>', {'basis': 'lineup_appearances_and_goalkeeper_summary'})
    log['goalies_rows'] = len(out); write_table(out, OUT, 'shl_goalies_by_year', log)
    log['notes'] = ['SHL pages have no per-player box-score table and no player id. Skater goals, assists, penalties and PIM are COUNTS OF EVENT ROWS (goals incl. PP/SH/EN/PS, shootout goals separately), games_in_lineup = line-up page appearances.',
                    'players are keyed by team + name string (no id): same name on two teams = two rows; two players with the same name on a team would merge.',
                    'goalie saves / shots_against come from the goalkeeper summary block (only goalkeepers who played); no TOI, no goals against column (not derived).']
    save_log(log, f'{OUT}/build_log_shl.json')
    return log


if __name__ == '__main__':
    todo = sys.argv[1:] or ['nhl', 'fox', 'liiga', 'chl', 'del', 'shl']
    fn = {'nhl': build_nhl, 'fox': build_fox, 'liiga': build_liiga, 'chl': build_chl, 'del': build_del, 'shl': build_shl}
    for t in todo:
        print('==', t, flush=True)
        lg = fn[t]()
        print(json.dumps({k: v for k, v in lg.items() if k != 'tables'}, default=str, ensure_ascii=False)[:1500])
        print(lg.get('tables'))
