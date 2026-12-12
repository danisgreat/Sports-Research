"""Retrosheet player-year tables (batters, pitchers) from the extracted Retrosheet event files (2021-2025).

What Retrosheet records per game and is counted here
  batters : line-up appearances (starts / substitutions with a batting slot) and the plate-appearance outcome of every
            play record whose basic event is a batter event: PA, AB, H, 2B, 3B, HR, BB, IBB, HBP, SO, SH, SF, GDP,
            catcher's interference.  The counts are made by classifying the Retrosheet event code of each record
            (no model, no inference of runners).  Runs, RBI, SB, CS are NOT counted (they need runner tracking).
  pitchers: appearances and starts as pitcher (line-up field position 1), earned runs per pitcher (the 'data,er' lines),
            wins / losses / saves (the 'info,wp / lp / save' lines).  Pitching lines (outs, K, BB) cannot be attributed:
            the play records carry the batter only.
Provenance: the chadwickbureau/retrosheet GitHub copy of the Retrosheet files (source_type = workaround).
"""
import os, re, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from build_baseball import aggregate, finish, date_filter, OUT, R2


def classify_plays(pl):
    play = pl.play.fillna('')
    main = play.str.split('.', n=1).str[0]
    parts = main.str.split('/')
    basic_full = parts.str[0].fillna('')
    basic = basic_full.str.split(r'[+;]', n=1, regex=True).str[0]
    mods = parts.apply(lambda p: set(p[1:]) if isinstance(p, list) else set())
    is_k = basic.str.match(r'^K\d*(\([^)]*\))*$') | basic.str.match(r'^K\d')
    is_k = basic.str.startswith('K')
    is_single = basic.str.match(r'^S\d*$')
    is_double = basic.str.match(r'^(D\d*|DGR\d*)$')
    is_triple = basic.str.match(r'^T\d*$')
    is_hr = basic.str.match(r'^(H|HR)\d*$')
    is_w = basic.str.match(r'^W$')
    is_iw = basic.str.match(r'^(IW|I)$')
    is_hp = basic.str.match(r'^HP$')
    is_ci = basic.str.match(r'^C$') | basic_full.str.match(r'^C/E')
    is_out = basic.str.match(r'^\d') | basic.str.match(r'^E\d') | basic.str.match(r'^FC\d*')
    pa = is_k | is_single | is_double | is_triple | is_hr | is_w | is_iw | is_hp | is_ci | is_out
    sh = mods.apply(lambda s: 'SH' in s); sf = mods.apply(lambda s: 'SF' in s)
    gdp = mods.apply(lambda s: 'GDP' in s)
    df = pd.DataFrame({'pa': pa.astype(int), 'single': is_single.astype(int), 'double': is_double.astype(int), 'triple': is_triple.astype(int), 'home_run': is_hr.astype(int),
                       'walk': (is_w | is_iw).astype(int), 'intentional_walk': is_iw.astype(int), 'hit_by_pitch': is_hp.astype(int), 'strikeout': is_k.astype(int),
                       'sac_bunt': (sh & pa).astype(int), 'sac_fly': (sf & pa).astype(int), 'gidp': (gdp & pa).astype(int), 'catchers_interference': is_ci.astype(int)}, index=pl.index)
    df['hits'] = df.single + df.double + df.triple + df.home_run
    df['at_bats'] = df.pa - df.walk - df.hit_by_pitch - df.sac_bunt - df.sac_fly - df.catchers_interference
    # a sacrifice marker on a record that is not a PA never counts; at_bats cannot go below 0
    df['at_bats'] = df.at_bats.clip(lower=0)
    return df


def build_retrosheet():
    log = {'source': 'retrosheet'}
    gi = rd(f'{R2}/retrosheet_game_info.csv.gz', usecols=['game_id', 'key', 'value'])
    gi = gi[gi.key.isin(['visteam', 'hometeam', 'date', 'gametype', 'wp', 'lp', 'save'])]
    gi = gi.drop_duplicates(['game_id', 'key']).pivot(index='game_id', columns='key', values='value').reset_index()
    gl = rd(f'{R2}/retrosheet_gamelog.csv.gz', usecols=['home', 'date', 'game_number'])
    gl_ids = set(gl.home + gl.date + gl.game_number)
    gi['game_date'] = gi['date'].str.replace('/', '-')
    gi['in_gamelog'] = gi.game_id.isin(gl_ids)
    stage_map = {'regular': 'regular_season', 'divisionseries': 'division_series', 'lcs': 'league_championship', 'worldseries': 'world_series', 'wildcard': 'wild_card'}
    gi['stage'] = gi.gametype.map(stage_map)
    gi['stage'] = gi.stage.fillna(pd.Series(np.where(gi.in_gamelog, 'regular_season', 'unlabelled_by_source'), index=gi.index))
    log['games_in_game_info'] = len(gi); log['game_info_duplicate_game_ids'] = 0
    gi = date_filter(gi, log, 'game_id')
    ok = set(gi.game_id)
    # ---------------- batters
    pl = rd(f'{R2}/retrosheet_plays.csv.gz', usecols=['season', 'game_id', 'seq', 'home_flag', 'player_id', 'play'])
    l = {'input_play_rows': len(pl)}
    n0 = len(pl); pl = pl.drop_duplicates(['game_id', 'seq']); l['duplicate_play_rows_removed'] = n0 - len(pl)
    pl = pl[pl.game_id.isin(ok)]
    c = classify_plays(pl)
    l['play_rows_unclassified_not_pa_not_runner_event'] = int((~(c.pa.astype(bool) | pl.play.str.match(r'^(NP|SB|CS|PO|POCS|WP|PB|BK|OA|DI|FLE|CSH|SBH|POCSH)'))).sum())
    pl = pd.concat([pl[['season', 'game_id', 'home_flag', 'player_id']], c], axis=1)
    stats = ['pa', 'at_bats', 'hits', 'double', 'triple', 'home_run', 'walk', 'intentional_walk', 'hit_by_pitch', 'strikeout', 'sac_bunt', 'sac_fly', 'gidp', 'catchers_interference']
    pg = pl.groupby(['game_id', 'home_flag', 'player_id'], as_index=False)[stats].sum()
    lu = rd(f'{R2}/retrosheet_lineups.csv.gz', usecols=['game_id', 'event', 'player_id', 'player_name', 'home_flag', 'batting_order', 'field_position'])
    l['lineup_rows'] = len(lu); n0 = len(lu); lu = lu.drop_duplicates(); l['lineup_exact_duplicates_removed'] = n0 - len(lu)
    lu = lu[lu.game_id.isin(ok)]
    bl = lu[num(lu.batting_order) > 0]
    bgame = bl.groupby(['game_id', 'home_flag', 'player_id'], as_index=False).agg(player_name=('player_name', 'first'), lineup_rows=('event', 'size'), started=('event', lambda x: int((x == 'start').any())))
    allb = pg.merge(bgame, on=['game_id', 'home_flag', 'player_id'], how='outer')
    l['batter_games_with_plays_but_no_lineup_row'] = int(allb.lineup_rows.isna().sum())
    names = lu.drop_duplicates('player_id').set_index('player_id').player_name
    allb['player_name'] = allb.player_name.fillna(allb.player_id.map(names))
    allb['in_lineup'] = allb.lineup_rows.notna().astype(int); allb['started'] = allb.started.fillna(0)
    for s in stats: allb[s] = allb[s].fillna(0)
    allb = allb.merge(gi[['game_id', 'game_date', 'stage', 'visteam', 'hometeam']], on='game_id', how='left')
    allb['team'] = np.where(allb.home_flag == '1', allb.hometeam, allb.visteam)
    allb['calendar_year'] = year_of(allb.game_date).astype(int); allb['season_label'] = allb.game_date.str[:4]
    allb['competition'] = 'MLB'; allb['source_player_id'] = allb.player_id
    keys = ['competition', 'stage', 'season_label', 'calendar_year', 'team', 'source_player_id']
    out = aggregate(allb, keys, stats, text_last=['player_name'], counts={'games_in_lineup': 'in_lineup', 'games_started': 'started'})
    out = out.rename(columns={'games_listed': 'games_with_lineup_or_play_row', 'pa': 'plate_appearances', 'double': 'doubles', 'triple': 'triples', 'home_run': 'home_runs', 'walk': 'walks', 'intentional_walk': 'intentional_walks',
                              'hit_by_pitch': 'hit_by_pitch', 'strikeout': 'strikeouts', 'sac_bunt': 'sac_bunts', 'sac_fly': 'sac_flies'})
    out = finish(out, 'Retrosheet event files (chadwickbureau/retrosheet GitHub copy)', 'workaround', 'retrosheet_plays.csv.gz + retrosheet_lineups.csv.gz + retrosheet_game_info.csv.gz',
                 'https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons/<yyyy>/<yyyy><team>.EV[ANE]', {'basis': 'event_code_counts_and_lineup_appearances'})
    l['output_rows'] = len(out); log['batters'] = l
    write_table(out, OUT, 'retrosheet_batters_by_year', log)
    # ---------------- pitchers
    p = lu[lu.field_position == '1'].copy()
    p['started'] = (p.event == 'start').astype(int)
    pgm = p.groupby(['game_id', 'home_flag', 'player_id'], as_index=False).agg(player_name=('player_name', 'first'), appearances=('event', 'size'), started=('started', 'max'))
    er = rd(f'{R2}/retrosheet_earned_runs.csv.gz', usecols=['game_id', 'pitcher_id', 'earned_runs']).rename(columns={'pitcher_id': 'player_id'})
    er['earned_runs'] = num(er.earned_runs)
    n0 = len(er); er = er.drop_duplicates(['game_id', 'player_id']); l2 = {'earned_run_rows': n0, 'earned_run_duplicates_removed': n0 - len(er)}
    side = lu.drop_duplicates(['game_id', 'player_id'])[['game_id', 'player_id', 'home_flag']]
    er = er[er.game_id.isin(ok)].merge(side, on=['game_id', 'player_id'], how='left')
    l2['earned_run_rows_pitcher_not_in_lineup'] = int(er.home_flag.isna().sum())
    pitchers = pgm.merge(er, on=['game_id', 'home_flag', 'player_id'], how='outer')
    dec = []
    for key, col in (('wp', 'wins'), ('lp', 'losses'), ('save', 'saves')):
        d = gi[['game_id', key]].dropna().rename(columns={key: 'player_id'}); d[col] = 1
        d = d[d.player_id != ''].merge(side, on=['game_id', 'player_id'], how='left')
        l2[f'decision_{col}_pitcher_not_in_lineup'] = int(d.home_flag.isna().sum())
        dec.append(d)
    for d in dec:
        col = [c for c in d.columns if c in ('wins', 'losses', 'saves')][0]
        pitchers = pitchers.merge(d[['game_id', 'home_flag', 'player_id', col]], on=['game_id', 'home_flag', 'player_id'], how='outer')
    pitchers['player_name'] = pitchers.player_name.fillna(pitchers.player_id.map(names))
    for c in ('appearances', 'started', 'wins', 'losses', 'saves'): pitchers[c] = pitchers[c].fillna(0)
    pitchers = pitchers[pitchers.home_flag.notna()].merge(gi[['game_id', 'game_date', 'stage', 'visteam', 'hometeam']], on='game_id', how='left')
    pitchers['team'] = np.where(pitchers.home_flag == '1', pitchers.hometeam, pitchers.visteam)
    pitchers['calendar_year'] = year_of(pitchers.game_date).astype(int); pitchers['season_label'] = pitchers.game_date.str[:4]
    pitchers['competition'] = 'MLB'; pitchers['source_player_id'] = pitchers.player_id
    out = aggregate(pitchers, keys, ['earned_runs'], text_last=['player_name'], counts={'appearances_as_pitcher': 'appearances', 'games_started_as_pitcher': 'started', 'wins': 'wins', 'losses': 'losses', 'saves': 'saves'})
    out = out.rename(columns={'games_listed': 'games_with_pitcher_row'})
    out = finish(out, 'Retrosheet event files (chadwickbureau/retrosheet GitHub copy)', 'workaround', 'retrosheet_lineups.csv.gz (field position 1) + retrosheet_earned_runs.csv.gz + retrosheet_game_info.csv.gz (wp / lp / save)',
                 'https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons/<yyyy>/<yyyy><team>.EV[ANE]', {'basis': 'lineup_appearances_earned_run_lines_and_decisions'})
    l2['output_rows'] = len(out); log['pitchers'] = l2
    write_table(out, OUT, 'retrosheet_pitchers_by_year', log)
    log['notes'] = ['Retrosheet files cover 2021-2025 only (no 2026).',
                    'batters: PA / AB / H / 2B / 3B / HR / BB / IBB / HBP / SO / SH / SF / GIDP / CI are COUNTS OF CLASSIFIED PLAY RECORDS; run / RBI / SB / CS are not counted. games_in_lineup counts games with a line-up row with a batting slot (pitchers who bat included).',
                    'pitchers: no outs / K / BB / H allowed (play records carry no pitcher id). appearances_as_pitcher counts line-up rows at field position 1 (start or substitution).',
                    'stage comes from the game-info gametype line; games without it that are in the regular-season game log are regular_season, the rest are unlabelled_by_source.']
    save_log(log, f'{OUT}/build_log_retrosheet.json')
    return log
