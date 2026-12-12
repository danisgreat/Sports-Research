"""Build year-by-year player tables for baseball, one table pair (batters / pitchers) per source.

Run:  python3 -I scripts/build_baseball.py                  (all sources)
      python3 -I scripts/build_baseball.py statsapi npb     (selected: statsapi retrosheet npb kbo fox fangraphs savant)
Offline.  Reads only baseball_r2/data and fox_r2/data/baseball; writes only player_year/baseball/data.

Row = player x competition x stage x season label x calendar year x team.  Only counting stats that the source
records per game are summed (min_count=1, so a stat the source never records stays blank).  No ratios, rates, ratings,
model values, odds, prices, salaries, fantasy or prediction columns.  Innings pitched are carried as OUTS (3 x whole + thirds).
Games dated after 2026-12-09 and undated games are dropped and counted; duplicated game keys are removed before summing
(data/build_log_<source>.json).
"""
import os, re, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = os.path.join(BASE, 'player_year', 'baseball', 'data')
R2 = os.path.join(BASE, 'baseball_r2', 'data')
FOXB = os.path.join(BASE, 'fox_r2', 'data', 'baseball')


def last_nonnull(s):
    s = s.dropna()
    return s.iloc[-1] if len(s) else np.nan


def aggregate(df, keys, sumcols, text_last=(), mode_cols=(), counts=None):
    df = df.sort_values('game_date', kind='stable')
    agg = {'games_listed': ('game_date', 'size'), 'first_game_date': ('game_date', 'min'), 'last_game_date': ('game_date', 'max')}
    for c in sumcols:
        agg[c] = (c, lambda x: x.sum(min_count=1))
    for c in text_last:
        agg[c] = (c, last_nonnull)
    for c in mode_cols:
        agg[c] = (c, lambda x: '|'.join(sorted(set(x.dropna().astype(str)))))
    for name, col in (counts or {}).items():
        agg[name] = (col, 'sum')
    return df.groupby(keys, dropna=False, sort=True).agg(**agg).reset_index()


def finish(df, source_name, source_type, tables, url_base, extra=None):
    df.insert(0, 'source_name', source_name)
    df.insert(1, 'source_type', source_type)
    df['source_tables'] = tables
    df['source_url_base'] = url_base
    for k, v in (extra or {}).items():
        df[k] = v
    return df


def date_filter(g, log, key, datecol='game_date'):
    d = g[datecol].astype('string')
    undated = ~d.str.match(r'^\d{4}-\d{2}-\d{2}$').fillna(False).astype(bool)
    late = (~undated) & (d > CUTOFF).fillna(False).astype(bool)
    early = (~undated) & (d < FIRST_DATE).fillna(False).astype(bool)
    log['undated_games_excluded'] = int(g.loc[undated, key].nunique()); log['undated_rows_excluded'] = int(undated.sum())
    log['after_cutoff_games_excluded'] = int(g.loc[late, key].nunique()); log['after_cutoff_rows_excluded'] = int(late.sum())
    log['before_2021_games_excluded'] = int(g.loc[early, key].nunique())
    return g[~(undated | late | early)].copy()


def outs_from_ip(s):
    """'6.1' -> 19 outs ; blank -> NaN"""
    p = s.astype('string').str.split('.', expand=True)
    if p.shape[1] < 2: p[1] = '0'
    return pd.to_numeric(p[0], errors='coerce') * 3 + pd.to_numeric(p[1].fillna('0'), errors='coerce')


GT = {'R': 'regular_season', 'S': 'spring_training', 'E': 'exhibition', 'A': 'all_star', 'F': 'wild_card', 'D': 'division_series', 'L': 'league_championship', 'W': 'world_series', 'C': 'championship_series', 'P': 'postseason'}

# ---------------------------------------------------------------- statsapi.mlb.com
BAT_SUM = {'gamesPlayed': 'games_played', 'flyOuts': 'fly_outs', 'groundOuts': 'ground_outs', 'airOuts': 'air_outs', 'runs': 'runs', 'doubles': 'doubles', 'triples': 'triples', 'homeRuns': 'home_runs',
           'strikeOuts': 'strikeouts', 'baseOnBalls': 'walks', 'intentionalWalks': 'intentional_walks', 'hits': 'hits', 'hitByPitch': 'hit_by_pitch', 'atBats': 'at_bats', 'caughtStealing': 'caught_stealing',
           'stolenBases': 'stolen_bases', 'groundIntoDoublePlay': 'gidp', 'groundIntoTriplePlay': 'gitp', 'plateAppearances': 'plate_appearances', 'totalBases': 'total_bases', 'rbi': 'rbi',
           'leftOnBase': 'left_on_base', 'sacBunts': 'sac_bunts', 'sacFlies': 'sac_flies', 'catchersInterference': 'catchers_interference', 'pickoffs': 'pickoffs', 'popOuts': 'pop_outs', 'lineOuts': 'line_outs'}
PIT_SUM = {'gamesPlayed': 'games_played', 'gamesStarted': 'games_started', 'gamesPitched': 'games_pitched', 'completeGames': 'complete_games', 'shutouts': 'shutouts', 'gamesFinished': 'games_finished',
           'wins': 'wins', 'losses': 'losses', 'saves': 'saves', 'holds': 'holds', 'blownSaves': 'blown_saves', 'saveOpportunities': 'save_opportunities', 'battersFaced': 'batters_faced',
           'numberOfPitches': 'number_of_pitches', 'pitchesThrown': 'pitches_thrown', 'balls': 'balls', 'strikes': 'strikes', 'hitBatsmen': 'hit_batsmen', 'balks': 'balks', 'wildPitches': 'wild_pitches',
           'earnedRuns': 'earned_runs', 'runs': 'runs', 'hits': 'hits', 'homeRuns': 'home_runs', 'doubles': 'doubles', 'triples': 'triples', 'strikeOuts': 'strikeouts', 'baseOnBalls': 'walks',
           'intentionalWalks': 'intentional_walks', 'hitByPitch': 'hit_by_pitch', 'atBats': 'at_bats', 'stolenBases': 'stolen_bases', 'caughtStealing': 'caught_stealing', 'pickoffs': 'pickoffs', 'rbi': 'rbi',
           'inheritedRunners': 'inherited_runners', 'inheritedRunnersScored': 'inherited_runners_scored', 'sacBunts': 'sac_bunts', 'sacFlies': 'sac_flies', 'groundOuts': 'ground_outs', 'airOuts': 'air_outs',
           'flyOuts': 'fly_outs', 'popOuts': 'pop_outs', 'lineOuts': 'line_outs', 'catchersInterference': 'catchers_interference', 'passedBall': 'passed_balls'}


def build_statsapi():
    log = {'source': 'statsapi'}
    g = rd(f'{R2}/games.csv.gz', usecols=['competition', 'season', 'game_pk', 'game_type', 'game_date_local', 'status'])
    log['games_rows'] = len(g)
    log['games_duplicated_keys_removed'] = int(g.duplicated(['competition', 'season', 'game_pk']).sum())
    # other schedule-derived tables with duplicated keys (reported, not used)
    gd = rd(f'{R2}/game_details.csv.gz', usecols=['competition', 'season', 'game_pk'])
    log['game_details_duplicated_keys'] = int(gd.duplicated().sum())
    dd = g[g.duplicated(['competition', 'season', 'game_pk'], keep=False)]
    log['duplicated_keys_with_different_local_dates'] = int((dd.groupby(['competition', 'season', 'game_pk']).game_date_local.nunique() > 1).sum())
    g = g.sort_values('game_date_local', kind='stable').drop_duplicates(['competition', 'season', 'game_pk']).rename(columns={'game_date_local': 'game_date'})
    log['games_listed_after_cutoff_in_games_table'] = int((g.game_date > CUTOFF).sum())
    log['games_without_date_in_games_table'] = int(g.game_date.isna().sum())
    for name, fn, cols, ssum in (('batters', 'player_game_batting.csv.gz', BAT_SUM, BAT_SUM), ('pitchers', 'player_game_pitching.csv.gz', PIT_SUM, PIT_SUM)):
        l = {}
        df = rd(f'{R2}/{fn}')
        l['input_rows'] = len(df)
        n0 = len(df); df = df.drop_duplicates(); l['exact_duplicate_rows_removed'] = n0 - len(df)
        n1 = len(df); df = df.drop_duplicates(['competition', 'season', 'game_pk', 'team_id', 'player_id']); l['dup_game_player_rows_removed'] = n1 - len(df)
        df = df.merge(g[['competition', 'season', 'game_pk', 'game_type', 'game_date', 'status']], on=['competition', 'season', 'game_pk'], how='left')
        l['rows_game_not_in_games_table'] = int(df.game_date.isna().sum())
        l['rows_game_status_not_final'] = int((df.status.notna() & (df.status != 'Final')).sum())
        df = date_filter(df, l, 'game_pk')
        df['calendar_year'] = year_of(df.game_date).astype(int)
        df['season_label'] = df['season']; df['source_player_id'] = df['player_id']
        df['stage'] = df.game_type.map(GT).fillna(df.game_type)
        for k in cols: df[cols[k]] = num(df[k])
        df['games_started_flag'] = (df.starter == 'True').astype(int)
        keys = ['competition', 'game_type', 'stage', 'season_label', 'calendar_year', 'team_id', 'team', 'source_player_id']
        sc = list(cols.values())
        if name == 'pitchers':
            df['outs_pitched'] = outs_from_ip(df.inningsPitched)
            outs_col = num(df['outs'])
            l['rows_outs_column_differs_from_innings_pitched'] = int((outs_col.notna() & df.outs_pitched.notna() & (outs_col != df.outs_pitched)).sum())
            sc = sc + ['outs_pitched']
            counts = {'games_started_listed_as_starter': 'games_started_flag'}
        else:
            counts = {'games_started_listed_as_starter': 'games_started_flag'}
        out = aggregate(df, keys, sc, text_last=['player'], mode_cols=['position'] if name == 'batters' else [], counts=counts)
        out = out.rename(columns={'player': 'player_name', 'position': 'positions_seen', 'games_listed': 'games_in_box_score'})
        out = finish(out, 'MLB StatsAPI (statsapi.mlb.com game feeds)', 'original', f'{fn} + games.csv.gz (date, game type)', 'https://statsapi.mlb.com/api/v1.1/game/<game_pk>/feed/live')
        l['output_rows'] = len(out); log[name] = l
        write_table(out, OUT, f'statsapi_{name}_by_year', log)
    log['games_after_cutoff_with_player_rows'] = log['batters']['after_cutoff_games_excluded'] + log['pitchers']['after_cutoff_games_excluded']
    log['notes'] = ['when a duplicated key carries different local dates (suspended / resumed games) the earliest date is used.',
                    'games.csv.gz holds %d duplicated (competition, season, game_pk) keys; player rows of duplicated games were exact duplicates and are removed before summing.' % log['games_duplicated_keys_removed'],
                    'game_details.csv.gz holds %d exact duplicate rows (the 186 duplicated schedule-derived keys named in the brief); it is not used.' % log['game_details_duplicated_keys'],
                    'games_in_box_score = rows in the box score; games_played = sum of the feed gamesPlayed flag (0 for listed players who did not play).',
                    'IP is carried as outs_pitched = 3 x whole + thirds from inningsPitched; the feed outs column is not summed separately (it equals it in all rows when present).']
    save_log(log, f'{OUT}/build_log_statsapi.json')
    return log


# ---------------------------------------------------------------- NPB
NPB_STAGE = {'JERA セ・リーグ公式戦': 'central_league_regular_season', 'パーソル パ・リーグ公式戦': 'pacific_league_regular_season', 'パ・リーグ公式戦': 'pacific_league_regular_season', '日本生命セ・パ交流戦': 'interleague',
             'CS ファイナルステージ': 'climax_series_final_stage', 'CS ファーストステージ': 'climax_series_first_stage', 'SMBC日本シリーズ': 'japan_series', 'オールスターゲーム': 'all_star'}


def build_npb():
    log = {'source': 'npb'}
    g = rd(f'{R2}/npb_games.csv.gz', usecols=['game_key', 'game_date', 'competition', 'status'])
    log['games_rows'] = len(g); log['games_duplicate_keys'] = int(g.duplicated('game_key').sum())
    g = g.drop_duplicates('game_key').rename(columns={'competition': 'stage_label_source', 'status': 'game_status'})
    g['stage'] = g.stage_label_source.map(NPB_STAGE).fillna(g.stage_label_source)
    bt = rd(f'{R2}/npb_batting_box.csv.gz'); pt = rd(f'{R2}/npb_pitching_box.csv.gz')
    for name, df in (('batters', bt), ('pitchers', pt)):
        l = {'input_rows': len(df)}
        tot = df.player_name.str.contains('チーム計', na=False) | df.player_id.isna()
        l['team_total_rows_excluded'] = int(tot.sum()); df = df[~tot]
        n0 = len(df); df = df.drop_duplicates(); l['exact_duplicate_rows_removed'] = n0 - len(df)
        n1 = len(df); df = df.drop_duplicates(['game_key', 'team_code', 'player_id']); l['dup_game_player_rows_removed'] = n1 - len(df)
        df = df.merge(g[['game_key', 'stage', 'stage_label_source', 'game_status']], on='game_key', how='left')
        df['game_date'] = df['game_date'].astype('string')
        l['rows_game_not_in_games_table'] = int(df.stage.isna().sum())
        df = date_filter(df, l, 'game_key')
        df['calendar_year'] = year_of(df.game_date).astype(int)
        df['competition'] = 'NPB'; df['season_label'] = df.calendar_year.astype(str); df['source_player_id'] = df['player_id']
        df['team'] = df['team_code']; df['team_name'] = df['team']
        keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'team_name', 'source_player_id']
        if name == 'batters':
            m = {'ab': 'at_bats', 'r': 'runs', 'h': 'hits', 'rbi': 'rbi', 'sb': 'stolen_bases'}
            for k, v in m.items(): df[v] = num(df[k])
            out = aggregate(df, keys, list(m.values()), text_last=['player_name'])
        else:
            m = {'pitches': 'pitches', 'batters_faced': 'batters_faced', 'h': 'hits', 'hr': 'home_runs', 'bb': 'walks', 'hbp': 'hit_by_pitch', 'so': 'strikeouts', 'wp': 'wild_pitches', 'bk': 'balks', 'r': 'runs', 'er': 'earned_runs'}
            for k, v in m.items(): df[v] = num(df[k])
            frac = df.ip_fraction.map({'.1': 1, '.2': 2, '+': 0, '': 0}).fillna(0)
            df['outs_pitched'] = num(df.ip_whole) * 3 + frac
            df['wins'] = (df.decision == '○').astype(int); df['losses'] = (df.decision == '●').astype(int); df['saves'] = (df.decision == 'S').astype(int); df['holds'] = (df.decision == 'H').astype(int)
            l['rows_with_plus_mark_in_ip_fraction'] = int((df.ip_fraction == '+').sum())
            out = aggregate(df, keys, list(m.values()) + ['outs_pitched'], text_last=['player_name'], counts={'wins': 'wins', 'losses': 'losses', 'saves': 'saves', 'holds': 'holds'})
        out = out.rename(columns={'games_listed': 'games_in_box_score'})
        out = finish(out, 'NPB (npb.jp box score pages)', 'original', ('npb_batting_box.csv.gz' if name == 'batters' else 'npb_pitching_box.csv.gz') + ' + npb_games.csv.gz (date, competition)', 'https://npb.jp/scores/<yyyy>/<mmdd>/<game>/box.html')
        l['output_rows'] = len(out); log[name] = l
        write_table(out, OUT, f'npb_{name}_by_year', log)
    log['notes'] = ['Names are the surnames as printed on npb.jp (Japanese); player_id is the npb.jp /bis/players id; team = npb.jp team code (g, db, h, l, ...).',
                    "The box prints only AB / R / H / RBI / SB per batter (doubles, triples, HR, BB, SO are only in the free-text pa_results and are not parsed).",
                    "IP: ip_fraction '.1' / '.2' = one / two outs; '+' (971 rows) is printed for a pitcher who faced batters beyond the whole innings without a further out, counted as 0 extra outs (confirmed by 1-batter outings with 0 outs).",
                    'チーム計 (team total) rows are removed. Decisions: ○ win, ● loss, S save, H hold.']
    save_log(log, f'{OUT}/build_log_npb.json')
    return log


# ---------------------------------------------------------------- KBO
def build_kbo():
    log = {'source': 'kbo'}
    g = rd(f'{R2}/kbo_games.csv'); d = rd(f'{R2}/kbo_pitcher_decisions.csv')
    log['games_rows'] = len(g); log['games_duplicate_keys'] = int(g.duplicated('game_key').sum())
    g = g.drop_duplicates('game_key'); g['away_score'] = num(g.away_score); g['home_score'] = num(g.home_score)
    log['games_not_final_excluded'] = int((g.game_state != 'FINAL').sum())
    log['final_ties_no_decision'] = int(((g.game_state == 'FINAL') & (g.away_score == g.home_score)).sum())
    n0 = len(d); d = d.drop_duplicates(); log['exact_duplicate_decision_rows_removed'] = n0 - len(d)
    d = d.drop_duplicates(['game_key', 'decision', 'pitcher_name'])
    d = d.merge(g[['game_key', 'game_state', 'away_score', 'home_score']], on='game_key', how='left')
    log['decision_rows_game_missing'] = int(d.game_state.isna().sum())
    d = d[d.game_state == 'FINAL'].copy()
    d['game_date'] = d['game_date'].astype('string')
    d = date_filter(d, log, 'game_key')
    win_side = np.where(d.away_score > d.home_score, 'away', np.where(d.home_score > d.away_score, 'home', 'tie'))
    # W and S belong to the winning team, L to the losing team (the page gives no team for the pitcher)
    side = np.where(d.decision == 'L', np.where(win_side == 'away', 'home', np.where(win_side == 'home', 'away', 'tie')), win_side)
    d['team'] = np.where(side == 'away', d.away_team, np.where(side == 'home', d.home_team, None))
    log['decision_rows_team_not_derivable_tie'] = int(pd.isna(d.team).sum())
    d['calendar_year'] = year_of(d.game_date).astype(int)
    d['competition'] = 'KBO'; d['stage'] = 'not_labelled_by_source'; d['season_label'] = d.calendar_year.astype(str); d['source_player_id'] = ''
    for c in ('W', 'L', 'S'): d['dec_' + c] = (d.decision == c).astype(int)
    keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'source_player_id', 'pitcher_name']
    out = aggregate(d, keys, [], counts={'wins': 'dec_W', 'losses': 'dec_L', 'saves': 'dec_S'})
    out = out.rename(columns={'pitcher_name': 'player_name', 'games_listed': 'games_with_decision_row'})
    out = finish(out, 'KBO English site (eng.koreabaseball.com Scoreboard pages)', 'original', 'kbo_pitcher_decisions.csv + kbo_games.csv (final score, date)', 'https://eng.koreabaseball.com/Schedule/Scoreboard.aspx?searchDate=<yyyy-mm-dd>',
                 {'basis': 'decisions_only_no_batting_or_pitching_lines'})
    log['pitchers_rows'] = len(out)
    write_table(out, OUT, 'kbo_pitcher_decisions_by_year', log)
    log['notes'] = ['KBO: the source has ONLY the W / L / S pitcher names printed under each scoreboard game: no batter table, no innings, no strikeouts. The table holds wins / losses / saves counted from those names.',
                    'The page gives no team for a pitcher: team is DERIVED from the final score (W and S pitcher = winning team, L pitcher = losing team). 159 tied FINAL games have no decision.',
                    'Pitchers are keyed by the printed name (no id); two pitchers with the same printed name on one team would merge. No stage label on the pages (post-season and the two All-Star teams Nanum / Dream are inside).']
    save_log(log, f'{OUT}/build_log_kbo.json')
    return log


# ---------------------------------------------------------------- Fox MLB
def build_fox():
    log = {'source': 'fox_mlb'}
    g = rd(f'{FOXB}/games.csv')[['game_id', 'game_type']]
    log['fox_games_listed'] = len(g); log['fox_games_duplicate_ids'] = int(g.game_id.duplicated().sum()); g = g.drop_duplicates('game_id')
    stage = {'regular': 'regular_season', 'postseason': 'postseason', 'exhibition': 'exhibition'}
    for name, fn in (('batters', 'player_game_stats_batters.csv'), ('pitchers', 'player_game_stats_pitchers.csv')):
        df = rd(f'{FOXB}/{fn}'); l = {'input_rows': len(df)}
        n0 = len(df); df = df.drop_duplicates(); l['exact_duplicate_rows_removed'] = n0 - len(df)
        n1 = len(df); df = df.drop_duplicates(['game_id', 'player_uri', 'team_abbr']); l['dup_game_player_rows_removed'] = n1 - len(df)
        df = df.merge(g, on='game_id', how='left'); l['rows_game_not_in_games_table'] = int(df.game_type.isna().sum())
        df['stage'] = df.game_type.map(stage).fillna(df.game_type); df['game_date'] = df['date']
        df = date_filter(df, l, 'game_id')
        df['calendar_year'] = year_of(df.game_date).astype(int)
        df['season_label'] = df['season']; df['source_player_id'] = df['player_uri']; df['team_name'] = df['team']; df['team'] = df['team_abbr']
        keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'team_name', 'source_player_id']
        if name == 'batters':
            m = {'AB': 'at_bats', 'R': 'runs', 'H': 'hits', 'RBI': 'rbi', 'BB': 'walks', 'SO': 'strikeouts', 'LOB': 'left_on_base'}
            for k, v in m.items(): df[v] = num(df[k])
            out = aggregate(df, keys, list(m.values()), text_last=['player'], mode_cols=['position'])
            out = out.rename(columns={'position': 'positions_seen'})
        else:
            m = {'H': 'hits', 'R': 'runs', 'ER': 'earned_runs', 'BB': 'walks', 'SO': 'strikeouts', 'HR': 'home_runs'}
            for k, v in m.items(): df[v] = num(df[k])
            df['outs_pitched'] = outs_from_ip(df.IP)
            pos = df.position.fillna('')
            df['wins'] = pos.str.match(r'^W\b').astype(int); df['losses'] = pos.str.match(r'^L\b').astype(int); df['saves'] = pos.str.match(r'^S\b').astype(int)
            df['holds'] = pos.str.match(r'^H\b').astype(int); df['blown_saves'] = pos.str.match(r'^BS\b').astype(int)
            out = aggregate(df, keys, list(m.values()) + ['outs_pitched'], text_last=['player'], counts={'wins': 'wins', 'losses': 'losses', 'saves': 'saves', 'holds': 'holds', 'blown_saves': 'blown_saves'})
        out = out.rename(columns={'player': 'player_name', 'games_listed': 'games_in_box_score'})
        out = finish(out, 'Fox Sports MLB box score pages (foxsports.com)', 'original', ('player_game_stats_batters.csv' if name == 'batters' else 'player_game_stats_pitchers.csv') + ' + games.csv (stage)',
                     'https://www.foxsports.com/mlb/<slug>-game-boxscore-<id>')
        l['output_rows'] = len(out); log[name] = l
        write_table(out, OUT, f'fox_mlb_{name}_by_year', log)
    log['notes'] = ['Fox MLB box pages: 2026 season only. Pitcher decisions are counted from the page text in the pitcher row (W / L / S / H / BS prefix); IP converted to outs; ERA / AVG are not summed.']
    save_log(log, f'{OUT}/build_log_fox_mlb.json')
    return log


# ---------------------------------------------------------------- FanGraphs season tables (as published, NOT summed)
def build_fangraphs():
    log = {'source': 'fangraphs_season'}
    specs = [('mlb', 'batters', 'fangraphs_mlb_batting.csv.gz', ['G', 'AB', 'PA', 'H', '1B', '2B', '3B', 'HR', 'R', 'RBI', 'BB', 'IBB', 'SO', 'HBP', 'SF', 'SH', 'GDP', 'SB', 'CS'], 'xMLBAMID'),
             ('mlb', 'pitchers', 'fangraphs_mlb_pitching.csv.gz', ['W', 'L', 'G', 'GS', 'QS', 'CG', 'ShO', 'SV', 'BS', 'HLD', 'TBF', 'H', 'R', 'ER', 'HR', 'BB', 'IBB', 'HBP', 'WP', 'BK', 'SO', 'Pitches', 'Balls', 'Strikes'], 'xMLBAMID'),
             ('kbo', 'batters', 'fangraphs_kbo_batting.csv', ['G', 'AB', 'PA', 'H', '1B', '2B', '3B', 'HR', 'R', 'RBI', 'BB', 'IBB', 'SO', 'HBP', 'SF', 'SH', 'GDP', 'SB', 'CS'], 'playerids'),
             ('kbo', 'pitchers', 'fangraphs_kbo_pitching.csv', ['W', 'L', 'G', 'GS', 'CG', 'ShO', 'SV', 'HLD', 'BS', 'TBF', 'H', 'R', 'ER', 'HR', 'BB', 'IBB', 'HBP', 'WP', 'BK', 'SO', 'Pitches'], 'playerids'),
             ('npb', 'batters', 'fangraphs_npb_batting.csv', ['G', 'AB', 'PA', 'H', '1B', '2B', '3B', 'HR', 'R', 'RBI', 'BB', 'IBB', 'SO', 'HBP', 'SF', 'SH', 'GDP', 'SB', 'CS'], 'playerids'),
             ('npb', 'pitchers', 'fangraphs_npb_pitching.csv', ['W', 'L', 'G', 'GS', 'CG', 'ShO', 'SV', 'HLD', 'BS', 'TBF', 'H', 'R', 'ER', 'HR', 'BB', 'IBB', 'HBP', 'WP', 'BK', 'SO', 'Pitches'], 'playerids')]
    for lg, grp, fn, cols, idc in specs:
        df = rd(f'{R2}/{fn}'); l = {'input_rows': len(df)}
        n0 = len(df); df = df.drop_duplicates(); l['exact_duplicate_rows_removed'] = n0 - len(df)
        df['calendar_year'] = num(df.season_query).astype(int)
        df = df[(df.calendar_year >= 2021) & (df.calendar_year <= 2026)]
        out = pd.DataFrame({'source_name': 'FanGraphs leaders API (www.fangraphs.com)', 'source_type': 'original', 'competition': lg.upper(), 'stage': 'season_total_as_published',
                            'season_label': df.season_query, 'calendar_year': df.calendar_year, 'team': df.Team, 'source_player_id': df[idc], 'player_name': df.Name})
        if lg != 'mlb': out['player_id_note'] = 'FanGraphs player id (playerids)'
        for c in cols:
            v = num(df[c])
            out['stat_' + c.lower().replace('1b', 'singles').replace('2b', 'doubles').replace('3b', 'triples')] = v
        if grp == 'pitchers':
            ip = df.IP.astype('string').str.split('.', expand=True)
            out['outs_pitched'] = pd.to_numeric(ip[0], errors='coerce') * 3 + pd.to_numeric(ip[1].fillna('0') if ip.shape[1] > 1 else 0, errors='coerce')
            out['ip_text_as_published'] = df.IP
        out['team_is_multi_team_total'] = (df.Team == '- - -').astype(int).values
        out['basis'] = 'season_total_as_published_not_summed'
        out['source_tables'] = fn; out['source_url_base'] = df.source_url.str.replace(r'&season=.*$', '', regex=True).values
        l['output_rows'] = len(out); log[f'{lg}_{grp}'] = l
        write_table(out, OUT, f'fangraphs_{lg}_{grp}_season', log)
    log['notes'] = ['FanGraphs tables are SEASON totals as published (one row per player-season-team, or "- - -" = all teams of a multi-team season); nothing is summed from games. Counting columns only (G, AB, PA, H, ... ); rates, WAR, wOBA, wRC+, FIP etc. are not copied. MLB table = regular season only.',
                    'Prefix stat_ is kept to show these are published season stats; outs_pitched = 3 x whole + thirds from the published IP.']
    save_log(log, f'{OUT}/build_log_fangraphs_season.json')
    return log


if __name__ == '__main__':
    fn = {'statsapi': build_statsapi, 'npb': build_npb, 'kbo': build_kbo, 'fox': build_fox, 'fangraphs': build_fangraphs}
    try:
        import build_baseball_retro as _r; fn['retrosheet'] = _r.build_retrosheet
    except ImportError: pass
    try:
        import build_baseball_savant as _s; fn['savant'] = _s.build_savant
    except ImportError: pass
    todo = sys.argv[1:] or list(fn)
    for t in todo:
        print('==', t, flush=True)
        lg = fn[t]()
        print(json.dumps({k: v for k, v in lg.items() if k != 'tables'}, default=str, ensure_ascii=False)[:2500])
        print(lg.get('tables'))
