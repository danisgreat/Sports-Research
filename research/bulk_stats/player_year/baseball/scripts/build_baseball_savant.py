"""Baseball Savant (Statcast pitch-by-pitch) player-year tables for MLB 2021-2026.

Counted per player and year from the pitch rows (nothing is a rate, rating or model value):
  batters : pitches seen, games, plate appearances (= pitch rows that carry a PA-ending `events` value) and the count of
            each `events` value (single, double, home_run, walk, strikeout, field_out, ...).
  pitchers: pitches thrown, games, batters faced (same rule) and the same per-event counts, plus the count of pitches by
            the feed's own result type (B ball, S strike, X in play).
Dropped: velocity, spin, movement, launch, expected-stat, run-expectancy and win-probability fields (measurements / model values).
Rows are de-duplicated on (game_pk, at_bat_number, pitch_number) before counting.  Team of a batter = away team when the
half-inning is the top, else home team; the pitcher is the other team.  Savant's player_name column holds the PITCHER's
name only, so the batter table carries the id only.
"""
import glob, os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from build_baseball import aggregate, finish, date_filter, OUT, R2, GT

COLS = ['game_pk', 'game_date', 'game_type', 'player_name', 'batter', 'pitcher', 'events', 'home_team', 'away_team', 'inning_topbot', 'at_bat_number', 'pitch_number', 'type', 'season']


def build_savant():
    log = {'source': 'savant'}
    files = sorted(glob.glob(f'{R2}/statcast_pitches_*_part*.csv.gz'))
    parts = []
    for f in files:
        d = pd.read_csv(f, usecols=COLS, dtype=str, low_memory=False)
        for c in ('game_type', 'events', 'home_team', 'away_team', 'inning_topbot', 'type', 'season'): d[c] = d[c].astype('category')
        parts.append(d)
    d = pd.concat(parts, ignore_index=True); del parts
    log['input_files'] = [os.path.basename(f) for f in files]
    log['input_pitch_rows'] = len(d)
    n0 = len(d); d = d.drop_duplicates(['game_pk', 'at_bat_number', 'pitch_number']); log['duplicate_pitch_rows_removed'] = n0 - len(d)
    d['game_date'] = d['game_date'].astype('string')
    d = date_filter(d, log, 'game_pk')
    d['calendar_year'] = year_of(d.game_date).astype(int)
    d['stage'] = d.game_type.astype(str).map(GT).fillna(d.game_type.astype(str))
    top = d.inning_topbot.astype(str) == 'Top'
    d['team_bat'] = np.where(top, d.away_team.astype(str), d.home_team.astype(str)); d['team_pit'] = np.where(top, d.home_team.astype(str), d.away_team.astype(str))
    ev = d.events.astype(str).where(d.events.notna(), None)
    d['pa_row'] = d.events.notna().astype(int)
    evtypes = sorted(d.events.dropna().astype(str).unique())
    log['event_types'] = evtypes
    for e in evtypes: d['ev_' + e] = (d.events.astype(str) == e).astype(int)
    d['pitches'] = 1
    for t in ('B', 'S', 'X'): d['pitch_' + t] = (d.type.astype(str) == t).astype(int)
    d['competition'] = 'MLB'; d['season_label'] = d.season.astype(str)
    evc = ['ev_' + e for e in evtypes]
    # batters
    b = d.copy(); b['source_player_id'] = b.batter; b['team'] = b.team_bat
    keys = ['competition', 'game_type', 'stage', 'season_label', 'calendar_year', 'team', 'source_player_id']
    out = aggregate(b, keys, ['pitches', 'pa_row'] + evc)
    out = out.rename(columns={'games_listed': 'pitch_rows', 'pitches': 'pitches_seen', 'pa_row': 'plate_appearances'})
    gcount = b.groupby(keys).game_pk.nunique().rename('games').reset_index()
    out = out.merge(gcount, on=keys, how='left').drop(columns=['pitch_rows'])
    out = finish(out, 'Baseball Savant Statcast search CSV (baseballsavant.mlb.com)', 'original', 'statcast_pitches_<yyyy>_part*.csv.gz', 'https://baseballsavant.mlb.com/statcast_search/csv?...&game_date_gt=<d>&game_date_lt=<d>&type=details')
    log['batters_rows'] = len(out); write_table(out, OUT, 'savant_batters_by_year', log)
    # pitchers
    p = d.copy(); p['source_player_id'] = p.pitcher; p['team'] = p.team_pit
    out = aggregate(p, keys, ['pitches', 'pa_row', 'pitch_B', 'pitch_S', 'pitch_X'] + evc, text_last=['player_name'])
    out = out.rename(columns={'pitches': 'pitches_thrown', 'pa_row': 'batters_faced', 'pitch_B': 'pitches_type_B_ball', 'pitch_S': 'pitches_type_S_strike', 'pitch_X': 'pitches_type_X_in_play', 'player_name': 'player_name'})
    gcount = p.groupby(keys).game_pk.nunique().rename('games').reset_index()
    out = out.merge(gcount, on=keys, how='left').drop(columns=['games_listed'])
    out = finish(out, 'Baseball Savant Statcast search CSV (baseballsavant.mlb.com)', 'original', 'statcast_pitches_<yyyy>_part*.csv.gz', 'https://baseballsavant.mlb.com/statcast_search/csv?...&game_date_gt=<d>&game_date_lt=<d>&type=details')
    log['pitchers_rows'] = len(out); write_table(out, OUT, 'savant_pitchers_by_year', log)
    log['notes'] = ['Savant has no box score: counts are of pitch rows and of the PA-ending `events` value. Statcast covers MLB only (regular season and postseason game types as given), pitch-tracking days fetched 2021-03 to 2026-11.',
                    "'truncated_pa' (ev_truncated_pa) = a PA cut short by the end of the half-inning on a runner out; it is a PA row without a batter result.",
                    'Batter names are not on the Savant rows (player_name is the pitcher). A few pitches have no tracked event value: they are counted as pitches only.']
    save_log(log, f'{OUT}/build_log_savant.json')
    return log
