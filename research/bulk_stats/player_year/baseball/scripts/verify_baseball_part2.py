"""Checks 2 and 3 for the baseball player-year tables (offline).
 check2(say): 20 random output rows per source recomputed from the GAME-LEVEL rows of the raw tables with plain csv code (no pandas aggregation).
              -> data/check_random_rows_baseball.csv  (one row per sampled output row)
 coverage(say): -> data/coverage_by_competition_year.csv
"""
import csv, glob, gzip, os, random, re, sys
from collections import defaultdict
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from build_baseball import NPB_STAGE, BAT_SUM, PIT_SUM, GT as GTB

OUT = os.path.join(BASE, 'player_year', 'baseball', 'data')
R2 = os.path.join(BASE, 'baseball_r2', 'data'); FOXB = os.path.join(BASE, 'fox_r2', 'data', 'baseball')
csv.field_size_limit(10 ** 9)
SEED = 20261209
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def read_out(base):
    fs = sorted(glob.glob(f'{OUT}/{base}.csv') + glob.glob(f'{OUT}/{base}.csv.gz') + glob.glob(f'{OUT}/{base}_part*.csv.gz'))
    return pd.concat([pd.read_csv(f, dtype={'source_player_id': str, 'season_label': str, 'team_id': str, 'team': str}, keep_default_na=False, na_values=[''], low_memory=False) for f in fs], ignore_index=True)


def opencsv(path):
    f = gzip.open(path, 'rt', encoding='utf-8', newline='') if path.endswith('.gz') else open(path, encoding='utf-8', newline='')
    return f, csv.DictReader(f)


def ok_date(d):
    return bool(d) and bool(DATE_RE.match(d)) and '2021-01-01' <= d <= '2026-12-09'


def fnum(x):
    if x is None: return None
    x = str(x).strip()
    if x == '' or x.lower() in ('nan', 'none'): return None
    try: return float(x)
    except ValueError: return None


def ssum(vals):
    v = [x for x in vals if x is not None]
    return sum(v) if v else None


def same(a, b):
    a = None if (a is None or (isinstance(a, float) and np.isnan(a))) else a
    b = None if (b is None or (isinstance(b, float) and np.isnan(b))) else b
    if a is None and b is None: return True
    if a is None or b is None: return False
    try: return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError): return str(a) == str(b)


def outs_ip(s):
    s = (s or '').strip()
    if s == '': return None
    w, _, f = s.partition('.')
    try: return int(w) * 3 + (int(f) if f else 0)
    except ValueError: return None


RESULTS = []


def record(source, table, key, expected, outrow, note=''):
    """expected: {outcol: recomputed value}; compare with the output row."""
    bad = []
    for c, v in expected.items():
        o = outrow.get(c)
        if not same(o, v): bad.append(f'{c}: table={o} recomputed={v}')
    RESULTS.append({'source': source, 'table': table, 'row_key': key, 'columns_compared': len(expected), 'columns_equal': len(expected) - len(bad),
                    'verdict': 'match' if not bad else 'MISMATCH', 'differences': ' | '.join(bad), 'recomputed_from': note})


def sample(df, n=20, seed=SEED):
    idx = list(range(len(df))); random.Random(seed).shuffle(idx)
    return df.iloc[sorted(idx[:n])].reset_index(drop=True)


# ---------------------------------------------------------------- statsapi
def check_statsapi(say):
    gdate = {}; gtype = {}
    f, r = opencsv(f'{R2}/games.csv.gz')
    for row in r:
        k = (row['competition'], row['season'], row['game_pk']); d = row['game_date_local']
        if k not in gtype: gtype[k] = row['game_type']
        if DATE_RE.match(d or '') and (k not in gdate or d < gdate[k]): gdate[k] = d
    f.close()
    for name, fn, mp, tab in (('batters', 'player_game_batting.csv.gz', BAT_SUM, 'statsapi_batters_by_year'), ('pitchers', 'player_game_pitching.csv.gz', PIT_SUM, 'statsapi_pitchers_by_year')):
        o = read_out(tab); s = sample(o)
        want = defaultdict(list)
        for i, row in s.iterrows(): want[(row.competition, row.season_label, str(row.team_id), str(row.source_player_id))].append(i)
        acc = defaultdict(list); seen = set()
        f, r = opencsv(f'{R2}/{fn}')
        for row in r:
            k = (row['competition'], row['season'], row['team_id'], row['player_id'])
            if k not in want: continue
            kk = k + (row['game_pk'],)
            if kk in seen: continue
            seen.add(kk)
            gk = (row['competition'], row['season'], row['game_pk'])
            d = gdate.get(gk)
            if not ok_date(d): continue
            acc[k].append((d, gtype.get(gk), row))
        f.close()
        for i, row in s.iterrows():
            k = (row.competition, row.season_label, str(row.team_id), str(row.source_player_id))
            rows = [x for x in acc[k] if x[0][:4] == str(row.calendar_year) and x[1] == row.game_type]
            exp = {'games_in_box_score': len(rows)}
            for raw, col in mp.items(): exp[col] = ssum([fnum(x[2].get(raw)) for x in rows])
            exp['games_started_listed_as_starter'] = sum(1 for x in rows if x[2].get('starter') == 'True')
            if name == 'pitchers': exp['outs_pitched'] = ssum([outs_ip(x[2].get('inningsPitched')) for x in rows])
            exp['first_game_date'] = min(x[0] for x in rows) if rows else None; exp['last_game_date'] = max(x[0] for x in rows) if rows else None
            record('statsapi', tab, f'{row.competition}|{row.game_type}|{row.season_label}|{row.calendar_year}|team {row.team_id}|player {row.source_player_id} {row.player_name}', exp, row.to_dict(),
                   f'{fn} + games.csv.gz; {len(rows)} game rows')
    say('[check2] statsapi done')


# ---------------------------------------------------------------- NPB
def check_npb(say):
    gs = {}
    f, r = opencsv(f'{R2}/npb_games.csv.gz')
    for row in r:
        if row['game_key'] not in gs: gs[row['game_key']] = NPB_STAGE.get(row['competition'], row['competition'])
    f.close()
    for name, fn, tab in (('batters', 'npb_batting_box.csv.gz', 'npb_batters_by_year'), ('pitchers', 'npb_pitching_box.csv.gz', 'npb_pitchers_by_year')):
        o = read_out(tab); o['source_player_id'] = o.source_player_id.astype(str); s = sample(o)
        want = defaultdict(list)
        for i, row in s.iterrows(): want[(str(row.team), str(row.source_player_id))].append(i)
        acc = defaultdict(list); seen = set()
        f, r = opencsv(f'{R2}/{fn}')
        for row in r:
            if 'チーム計' in (row['player_name'] or '') or not row['player_id']: continue
            k = (row['team_code'], row['player_id'])
            if k not in want: continue
            kk = (row['game_key'],) + k
            if kk in seen: continue
            seen.add(kk)
            if not ok_date(row['game_date']): continue
            acc[k].append(row)
        f.close()
        for i, row in s.iterrows():
            k = (str(row.team), str(row.source_player_id))
            rows = [x for x in acc[k] if x['game_date'][:4] == str(row.calendar_year) and gs.get(x['game_key']) == row.stage]
            exp = {'games_in_box_score': len(rows)}
            if name == 'batters':
                for a, b in (('ab', 'at_bats'), ('r', 'runs'), ('h', 'hits'), ('rbi', 'rbi'), ('sb', 'stolen_bases')): exp[b] = ssum([fnum(x[a]) for x in rows])
            else:
                for a, b in (('pitches', 'pitches'), ('batters_faced', 'batters_faced'), ('h', 'hits'), ('hr', 'home_runs'), ('bb', 'walks'), ('hbp', 'hit_by_pitch'), ('so', 'strikeouts'), ('wp', 'wild_pitches'),
                             ('bk', 'balks'), ('r', 'runs'), ('er', 'earned_runs')): exp[b] = ssum([fnum(x[a]) for x in rows])
                fr = {'.1': 1, '.2': 2, '+': 0, '': 0}
                exp['outs_pitched'] = ssum([(fnum(x['ip_whole']) * 3 + fr.get(x['ip_fraction'], 0)) if fnum(x['ip_whole']) is not None else None for x in rows])
                exp['wins'] = sum(1 for x in rows if x['decision'] == '○'); exp['losses'] = sum(1 for x in rows if x['decision'] == '●')
                exp['saves'] = sum(1 for x in rows if x['decision'] == 'S'); exp['holds'] = sum(1 for x in rows if x['decision'] == 'H')
            record('npb', tab, f'{row.stage}|{row.calendar_year}|team {row.team}|player {row.source_player_id} {row.player_name}', exp, row.to_dict(), f'{fn} + npb_games.csv.gz; {len(rows)} game rows')
    say('[check2] npb done')


# ---------------------------------------------------------------- KBO
def check_kbo(say):
    games = {}
    f, r = opencsv(f'{R2}/kbo_games.csv')
    for row in r:
        if row['game_key'] not in games: games[row['game_key']] = row
    f.close()
    o = read_out('kbo_pitcher_decisions_by_year'); s = sample(o)
    dec = []
    f, r = opencsv(f'{R2}/kbo_pitcher_decisions.csv')
    seen = set()
    for row in r:
        k = (row['game_key'], row['decision'], row['pitcher_name'])
        if k in seen: continue
        seen.add(k); dec.append(row)
    f.close()
    for i, row in s.iterrows():
        n = {'W': 0, 'L': 0, 'S': 0}; ng = 0; dates = []
        for d in dec:
            g = games.get(d['game_key'])
            if g is None or g['game_state'] != 'FINAL' or d['pitcher_name'] != row.player_name or not ok_date(d['game_date']) or d['game_date'][:4] != str(row.calendar_year): continue
            a, h = fnum(g['away_score']), fnum(g['home_score'])
            if a is None or h is None or a == h: continue
            win = 'away' if a > h else 'home'
            side = win if d['decision'] in ('W', 'S') else ('home' if win == 'away' else 'away')
            team = g['away_team'] if side == 'away' else g['home_team']
            if team != row.team: continue
            n[d['decision']] += 1; ng += 1; dates.append(d['game_date'])
        record('kbo', 'kbo_pitcher_decisions_by_year', f'{row.calendar_year}|team {row.team}|pitcher {row.player_name}',
               {'wins': n['W'], 'losses': n['L'], 'saves': n['S'], 'games_with_decision_row': ng, 'first_game_date': min(dates) if dates else None, 'last_game_date': max(dates) if dates else None}, row.to_dict(),
               'kbo_pitcher_decisions.csv + kbo_games.csv (team derived from final score)')
    say('[check2] kbo done')


# ---------------------------------------------------------------- Fox MLB
def check_fox(say):
    gt = {}
    f, r = opencsv(f'{FOXB}/games.csv')
    for row in r:
        gt.setdefault(row['game_id'], row['game_type'])
    f.close()
    stg = {'regular': 'regular_season', 'postseason': 'postseason', 'exhibition': 'exhibition'}
    for name, fn, tab in (('batters', 'player_game_stats_batters.csv', 'fox_mlb_batters_by_year'), ('pitchers', 'player_game_stats_pitchers.csv', 'fox_mlb_pitchers_by_year')):
        o = read_out(tab); s = sample(o)
        want = defaultdict(list)
        for i, row in s.iterrows(): want[(str(row.team), str(row.source_player_id))].append(i)
        acc = defaultdict(list); seen = set()
        f, r = opencsv(f'{FOXB}/{fn}')
        for row in r:
            k = (row['team_abbr'], row['player_uri'])
            if k not in want: continue
            kk = (row['game_id'],) + k
            if kk in seen: continue
            seen.add(kk)
            if not ok_date(row['date']): continue
            acc[k].append(row)
        f.close()
        for i, row in s.iterrows():
            k = (str(row.team), str(row.source_player_id))
            rows = [x for x in acc[k] if x['date'][:4] == str(row.calendar_year) and stg.get(gt.get(x['game_id']), gt.get(x['game_id'])) == row.stage]
            exp = {'games_in_box_score': len(rows)}
            if name == 'batters':
                for a, b in (('AB', 'at_bats'), ('R', 'runs'), ('H', 'hits'), ('RBI', 'rbi'), ('BB', 'walks'), ('SO', 'strikeouts'), ('LOB', 'left_on_base')): exp[b] = ssum([fnum(x[a]) for x in rows])
            else:
                for a, b in (('H', 'hits'), ('R', 'runs'), ('ER', 'earned_runs'), ('BB', 'walks'), ('SO', 'strikeouts'), ('HR', 'home_runs')): exp[b] = ssum([fnum(x[a]) for x in rows])
                exp['outs_pitched'] = ssum([outs_ip(x['IP']) for x in rows])
                for pat, b in ((r'^W\b', 'wins'), (r'^L\b', 'losses'), (r'^S\b', 'saves'), (r'^H\b', 'holds'), (r'^BS\b', 'blown_saves')): exp[b] = sum(1 for x in rows if re.match(pat, x['position'] or ''))
            record('fox_mlb', tab, f'{row.stage}|{row.calendar_year}|team {row.team}|player {row.source_player_id} {row.player_name}', exp, row.to_dict(), f'{fn} + games.csv; {len(rows)} game rows')
    say('[check2] fox done')


# ---------------------------------------------------------------- Retrosheet (independent plain-code classifier)
NONBAT = re.compile(r'^(NP|SB|CS|PO|POCS|WP|PB|BK|OA|DI|FLE|CSH|SBH|POCSH)')


def classify(play):
    ev = (play or '').split('.')[0]; segs = ev.split('/'); first = segs[0]; mods = set(segs[1:])
    head = re.split(r'[+;]', first)[0]
    z = dict(pa=0, ab=0, hits=0, doubles=0, triples=0, home_runs=0, walks=0, intentional_walks=0, hit_by_pitch=0, strikeouts=0, sac_bunts=0, sac_flies=0, gidp=0, catchers_interference=0)
    if NONBAT.match(first): return z
    kind = None
    if head.startswith('K'): kind = 'K'
    elif head == 'W': kind = 'W'
    elif head in ('IW', 'I'): kind = 'IW'
    elif head == 'HP': kind = 'HP'
    elif head == 'C' or re.match(r'^C/E', first): kind = 'C'
    elif re.match(r'^S\d*$', head): kind = 'S'
    elif re.match(r'^(D|DGR)\d*$', head): kind = 'D'
    elif re.match(r'^T\d*$', head): kind = 'T'
    elif re.match(r'^(H|HR)\d*$', head): kind = 'H'
    elif re.match(r'^(\d|E\d|FC)', head): kind = 'OUT'
    if kind is None: return z
    z['pa'] = 1
    z['strikeouts'] = kind == 'K'; z['hit_by_pitch'] = kind == 'HP'; z['catchers_interference'] = kind == 'C'
    z['walks'] = kind in ('W', 'IW'); z['intentional_walks'] = kind == 'IW'
    z['hits'] = kind in ('S', 'D', 'T', 'H'); z['doubles'] = kind == 'D'; z['triples'] = kind == 'T'; z['home_runs'] = kind == 'H'
    z['sac_bunts'] = 'SH' in mods; z['sac_flies'] = 'SF' in mods; z['gidp'] = 'GDP' in mods
    z['ab'] = max(0, 1 - int(z['walks']) - int(z['hit_by_pitch']) - int(z['sac_bunts']) - int(z['sac_flies']) - int(z['catchers_interference']))
    return {k: int(v) for k, v in z.items()}


def check_retro(say):
    info = defaultdict(dict)
    f, r = opencsv(f'{R2}/retrosheet_game_info.csv.gz')
    for row in r:
        if row['key'] in ('visteam', 'hometeam', 'date', 'wp', 'lp', 'save') and row['key'] not in info[row['game_id']]: info[row['game_id']][row['key']] = row['value']
    f.close()
    gdate = {g: v['date'].replace('/', '-') for g, v in info.items() if 'date' in v}
    ok = {g for g, d in gdate.items() if ok_date(d)}
    team_of = lambda g, hf: info[g].get('hometeam' if hf == '1' else 'visteam')
    ob = read_out('retrosheet_batters_by_year'); op = read_out('retrosheet_pitchers_by_year')
    sb = sample(ob); sp = sample(op)
    # a sampled output row is one stage; the check recomputes the whole player-team-calendar-year across stages and compares with the sum of the output rows of that group
    bkeys = {(r_.team, int(r_.calendar_year), str(r_.source_player_id)) for r_ in sb.itertuples()}
    pkeys = {(r_.team, int(r_.calendar_year), str(r_.source_player_id)) for r_ in sp.itertuples()}
    ids = {k[2] for k in bkeys} | {k[2] for k in pkeys}
    bat = defaultdict(lambda: defaultdict(float)); lu_rows = defaultdict(set); lu_start = defaultdict(set)
    pit_lu = defaultdict(lambda: [0, set()]); side = {}
    f, r = opencsv(f'{R2}/retrosheet_lineups.csv.gz'); seen = set()
    for row in r:
        key = tuple(row.values())
        if key in seen: continue
        seen.add(key)
        if row['game_id'] not in ok: continue
        if row['player_id'] in ids and (row['game_id'], row['player_id']) not in side: side[(row['game_id'], row['player_id'])] = row['home_flag']
        if row['player_id'] not in ids: continue
        t = (team_of(row['game_id'], row['home_flag']), int(gdate[row['game_id']][:4]), row['player_id'])
        bo = fnum(row['batting_order'])
        if bo is not None and bo > 0:
            lu_rows[t].add(row['game_id'])
            if row['event'] == 'start': lu_start[t].add(row['game_id'])
        if row['field_position'] == '1':
            pit_lu[t][0] += 1; pit_lu[t][1].add(row['game_id'])
            if row['event'] == 'start': pit_lu[t].append(row['game_id'])
    f.close(); del seen
    play_games = defaultdict(set); seen = set()
    f, r = opencsv(f'{R2}/retrosheet_plays.csv.gz')
    for row in r:
        if row['player_id'] not in ids or row['game_id'] not in ok: continue
        k = (row['game_id'], row['seq'])
        if k in seen: continue
        seen.add(k)
        c = classify(row['play'])
        t = (team_of(row['game_id'], row['home_flag']), int(gdate[row['game_id']][:4]), row['player_id'])
        for a, v in c.items(): bat[t][a] += v
        play_games[t].add(row['game_id'])
    f.close()
    # earned runs and decisions
    er = defaultdict(float); er_games = defaultdict(set); seen = set()
    f, r = opencsv(f'{R2}/retrosheet_earned_runs.csv.gz')
    for row in r:
        if row['pitcher_id'] not in ids or row['game_id'] not in ok: continue
        k = (row['game_id'], row['pitcher_id'])
        if k in seen: continue
        seen.add(k)
        hf = side.get(k)
        if hf is None: continue
        t = (team_of(row['game_id'], hf), int(gdate[row['game_id']][:4]), row['pitcher_id'])
        er[t] += fnum(row['earned_runs']) or 0; er_games[t].add(row['game_id'])
    f.close()
    dec = defaultdict(lambda: {'wp': 0, 'lp': 0, 'save': 0}); dec_games = defaultdict(set)
    for g in ok:
        for key in ('wp', 'lp', 'save'):
            p = info[g].get(key)
            if p and p in ids and (g, p) in side:
                t = (team_of(g, side[(g, p)]), int(gdate[g][:4]), p); dec[t][key] += 1; dec_games[t].add(g)
    done = set()
    for r_ in sb.itertuples():
        t = (r_.team, int(r_.calendar_year), str(r_.source_player_id))
        if t in done: continue
        done.add(t)
        grp = ob[(ob.team == t[0]) & (ob.calendar_year == t[1]) & (ob.source_player_id.astype(str) == t[2])]
        b = bat[t]
        exp = {'plate_appearances': b['pa'], 'at_bats': b['ab'], 'hits': b['hits'], 'doubles': b['doubles'], 'triples': b['triples'], 'home_runs': b['home_runs'], 'walks': b['walks'], 'intentional_walks': b['intentional_walks'],
               'hit_by_pitch': b['hit_by_pitch'], 'strikeouts': b['strikeouts'], 'sac_bunts': b['sac_bunts'], 'sac_flies': b['sac_flies'], 'gidp': b['gidp'], 'catchers_interference': b['catchers_interference'],
               'games_in_lineup': len(lu_rows[t]), 'games_started': len(lu_start[t]), 'games_with_lineup_or_play_row': len(lu_rows[t] | play_games[t])}
        sums = {c: float(grp[c].sum()) for c in exp}
        record('retrosheet', 'retrosheet_batters_by_year', f'{t[0]}|{t[1]}|player {t[2]} {grp.player_name.iloc[-1]} (all {len(grp)} stage row(s) summed)', exp, sums, f'plays/lineups/game_info recomputed over all stages; plain regex classifier')
    done = set()
    for r_ in sp.itertuples():
        t = (r_.team, int(r_.calendar_year), str(r_.source_player_id))
        if t in done: continue
        done.add(t)
        grp = op[(op.team == t[0]) & (op.calendar_year == t[1]) & (op.source_player_id.astype(str) == t[2])]
        p = pit_lu[t]
        starts = len(set(p[2:]))
        games = set(p[1]) | er_games[t] | dec_games[t]
        exp = {'earned_runs': er[t] if t in er else None, 'appearances_as_pitcher': p[0], 'games_started_as_pitcher': starts, 'wins': dec[t]['wp'], 'losses': dec[t]['lp'], 'saves': dec[t]['save'], 'games_with_pitcher_row': len(games)}
        sums = {c: (float(grp[c].sum(min_count=1)) if grp[c].notna().any() else None) for c in exp}
        record('retrosheet', 'retrosheet_pitchers_by_year', f'{t[0]}|{t[1]}|pitcher {t[2]} {grp.player_name.iloc[-1]} (all {len(grp)} stage row(s) summed)', exp, sums, 'lineups (field pos 1), earned-run lines, game_info wp/lp/save')
    say('[check2] retrosheet done')


# ---------------------------------------------------------------- Savant
def check_savant(say):
    ob = read_out('savant_batters_by_year'); op = read_out('savant_pitchers_by_year')
    sb = sample(ob); sp = sample(op)
    bk = defaultdict(list); pk = defaultdict(list)
    for r_ in sb.itertuples(): bk[str(r_.source_player_id)].append(r_.Index)
    for r_ in sp.itertuples(): pk[str(r_.source_player_id)].append(r_.Index)
    brows = defaultdict(dict); prows = defaultdict(dict)
    for fpath in sorted(glob.glob(f'{R2}/statcast_pitches_*_part*.csv.gz')):
        f = gzip.open(fpath, 'rt', encoding='utf-8', newline=''); rd_ = csv.reader(f); h = next(rd_)
        ix = {c: h.index(c) for c in ('game_pk', 'game_date', 'game_type', 'batter', 'pitcher', 'events', 'home_team', 'away_team', 'inning_topbot', 'at_bat_number', 'pitch_number', 'type', 'season')}
        for row in rd_:
            b = row[ix['batter']]; p = row[ix['pitcher']]
            if b not in bk and p not in pk: continue
            k = (row[ix['game_pk']], row[ix['at_bat_number']], row[ix['pitch_number']])
            rec = (row[ix['game_date']], row[ix['game_type']], row[ix['events']], row[ix['type']], row[ix['inning_topbot']], row[ix['home_team']], row[ix['away_team']], row[ix['season']], k[0])
            if b in bk: brows[b].setdefault(k, rec)
            if p in pk: prows[p].setdefault(k, rec)
        f.close()
    for name, s, rows, tab, idc in (('batters', sb, brows, 'savant_batters_by_year', 'batter'), ('pitchers', sp, prows, 'savant_pitchers_by_year', 'pitcher')):
        evcols = [c for c in s.columns if c.startswith('ev_')]
        for i, row in s.iterrows():
            sel = []
            for k, rec in rows[str(row.source_player_id)].items():
                d, gt, ev, ty, tb, home, away, season, gpk = rec
                if not ok_date(d) or d[:4] != str(row.calendar_year) or gt != row.game_type: continue
                team = (away if tb == 'Top' else home) if name == 'batters' else (home if tb == 'Top' else away)
                if team != row.team: continue
                sel.append(rec)
            exp = {}
            if name == 'batters': exp['pitches_seen'] = len(sel); exp['plate_appearances'] = sum(1 for x in sel if x[2])
            else:
                exp['pitches_thrown'] = len(sel); exp['batters_faced'] = sum(1 for x in sel if x[2])
                for t_, c in (('B', 'pitches_type_B_ball'), ('S', 'pitches_type_S_strike'), ('X', 'pitches_type_X_in_play')): exp[c] = sum(1 for x in sel if x[3] == t_)
            for c in evcols: exp[c] = sum(1 for x in sel if x[2] == c[3:])
            exp['games'] = len({x[8] for x in sel}); exp['first_game_date'] = min(x[0] for x in sel) if sel else None; exp['last_game_date'] = max(x[0] for x in sel) if sel else None
            record('savant', tab, f'{row.game_type}|{row.calendar_year}|team {row.team}|{idc} {row.source_player_id}', exp, row.to_dict(), f'{len(sel)} pitch rows from statcast_pitches_*_part*.csv.gz (de-duplicated on game_pk, at_bat_number, pitch_number)')
    say('[check2] savant done')


# ---------------------------------------------------------------- FanGraphs (published season rows copied verbatim)
def check_fangraphs(say):
    specs = [('mlb', 'batters', 'fangraphs_mlb_batting.csv.gz', 'xMLBAMID'), ('mlb', 'pitchers', 'fangraphs_mlb_pitching.csv.gz', 'xMLBAMID'), ('kbo', 'batters', 'fangraphs_kbo_batting.csv', 'playerids'),
             ('kbo', 'pitchers', 'fangraphs_kbo_pitching.csv', 'playerids'), ('npb', 'batters', 'fangraphs_npb_batting.csv', 'playerids'), ('npb', 'pitchers', 'fangraphs_npb_pitching.csv', 'playerids')]
    for lg, grp, fn, idc in specs:
        tab = f'fangraphs_{lg}_{grp}_season'
        o = read_out(tab); s = sample(o)
        raw = defaultdict(list)
        f, r = opencsv(f'{R2}/{fn}')
        for row in r: raw[(row['season_query'], row[idc], row['Team'])].append(row)
        f.close()
        statcols = [c for c in s.columns if c.startswith('stat_')]
        for i, row in s.iterrows():
            cands = raw.get((str(int(row.calendar_year)), str(row.source_player_id), str(row.team)), [])
            exp = {}
            if cands:
                x = cands[0]
                for c in statcols:
                    rawc = [h for h in x if h.lower().replace('1b', 'singles').replace('2b', 'doubles').replace('3b', 'triples') == c[5:]]
                    exp[c] = fnum(x[rawc[0]]) if rawc else 'RAW COLUMN NOT FOUND'
                if grp == 'pitchers':
                    ip = x['IP']; w, _, fr = ip.partition('.'); exp['outs_pitched'] = (int(w) * 3 + (int(fr) if fr else 0)) if w.isdigit() else None
                    exp['ip_text_as_published'] = ip
                exp['player_name'] = x['Name']
            else: exp['raw_row_found'] = 'NOT FOUND'
            record('fangraphs', tab, f'{row.calendar_year}|{row.team}|player {row.source_player_id} {row.player_name}', exp, row.to_dict(), f'{fn}: {len(cands)} raw row(s) with the same season / id / team (copied verbatim, not summed)')
    say('[check2] fangraphs done')


def check2(say):
    for fn in (check_statsapi, check_npb, check_kbo, check_fox, check_retro, check_savant, check_fangraphs): fn(say)
    df = pd.DataFrame(RESULTS)
    df.to_csv(f'{OUT}/check_random_rows_baseball.csv', index=False)
    for (src, tab), g in df.groupby(['source', 'table'], sort=False):
        say(f'[check2] {src} / {tab}: {int((g.verdict == "match").sum())}/{len(g)} sampled rows recomputed exactly from game-level rows' + ('' if (g.verdict == 'match').all() else '; mismatches: ' + ' || '.join((g[g.verdict != 'match'].row_key + ' -> ' + g[g.verdict != 'match'].differences).head(5))))
    return df


# ====================================================================== coverage
def coverage(say):
    rows = []

    def add_src(source, comp_col, gl, out_tabs, has_players, note, status_hint=None):
        """gl: DataFrame [competition, stage, season_label, game_id, game_date]; out_tabs: {'batter_rows': df, 'pitcher_rows': df} output tables; has_players: set of game ids with player rows."""
        gl = gl.copy(); d = gl.game_date.astype('string').fillna('')
        gl['status'] = np.where(~d.str.match(r'^\d{4}-\d{2}-\d{2}$').fillna(False).astype(bool), 'undated', np.where(d > CUTOFF, 'after_cutoff', np.where(d < FIRST_DATE, 'before_window', 'ok')))
        gl['calendar_year'] = np.where(gl.status.isin(['undated']), np.nan, pd.to_numeric(d.str[:4], errors='coerce'))
        gl['has_players'] = gl.game_id.isin(has_players) & (gl.status == 'ok')
        gl['season_label'] = gl.season_label.astype(str)
        gl['ok_id'] = np.where(gl.status == 'ok', gl.game_id, None); gl['late_id'] = np.where(gl.status == 'after_cutoff', gl.game_id, None); gl['un_id'] = np.where(gl.status == 'undated', gl.game_id, None)
        gl['ok_date'] = np.where(gl.status == 'ok', d, None)
        gl['pl_id'] = np.where(gl.has_players, gl.game_id, None)
        a = gl.groupby(['competition', 'stage', 'season_label', 'calendar_year'], dropna=False).agg(games_in_game_list=('ok_id', 'nunique'), games_with_player_rows=('pl_id', 'nunique'), first_game_date=('ok_date', 'min'), last_game_date=('ok_date', 'max'),
                                                                                                    undated_games_excluded=('un_id', 'nunique'), after_cutoff_games_excluded=('late_id', 'nunique')).reset_index()
        for nm, t in out_tabs.items():
            t = t.copy(); t['season_label'] = t.season_label.astype(str)
            c = t.groupby(['competition', 'stage', 'season_label', 'calendar_year']).size().rename(nm).reset_index()
            a = a.merge(c, how='outer', on=['competition', 'stage', 'season_label', 'calendar_year'])
        a.insert(0, 'source', source); a['note'] = note
        for nm in out_tabs: a[nm] = a[nm].fillna(0)
        a['games_in_game_list'] = a.games_in_game_list.fillna(0); a['games_with_player_rows'] = a.games_with_player_rows.fillna(0)
        a['per_player_data'] = status_hint or np.where(a.games_with_player_rows >= a.games_in_game_list, 'complete_for_listed_games', np.where(a.games_with_player_rows > 0, 'partial', 'none'))
        rows.append(a)

    # ---- statsapi
    g = rd(f'{R2}/games.csv.gz', usecols=['competition', 'season', 'game_pk', 'game_type', 'game_date_local'])
    g = g.sort_values('game_date_local', kind='stable').drop_duplicates(['competition', 'season', 'game_pk'])
    g['stage'] = g.game_type.map(GTB).fillna(g.game_type); g['season_label'] = g.season; g['game_id'] = g.competition + '|' + g.season + '|' + g.game_pk; g['game_date'] = g.game_date_local
    pl = set()
    for fn in ('player_game_batting.csv.gz', 'player_game_pitching.csv.gz'):
        x = rd(f'{R2}/{fn}', usecols=['competition', 'season', 'game_pk']).drop_duplicates(); pl |= set(x.competition + '|' + x.season + '|' + x.game_pk)
    sb = read_out('statsapi_batters_by_year'); sp = read_out('statsapi_pitchers_by_year')
    add_src('statsapi', 'competition', g, {'batter_rows': sb, 'pitcher_rows': sp}, pl, 'MLB StatsAPI game feeds; games.csv.gz de-duplicated on (competition, season, game_pk) before counting')
    # ---- NPB
    n = rd(f'{R2}/npb_games.csv.gz', usecols=['game_key', 'game_date', 'competition']).drop_duplicates('game_key')
    n['stage'] = n.competition.map(NPB_STAGE).fillna(n.competition); n['competition'] = 'NPB'; n['season_label'] = n.game_date.astype('string').str[:4].fillna('undated'); n['game_id'] = n.game_key
    bx = set(rd(f'{R2}/npb_batting_box.csv.gz', usecols=['game_key']).game_key) | set(rd(f'{R2}/npb_pitching_box.csv.gz', usecols=['game_key']).game_key)
    add_src('npb', 'competition', n, {'batter_rows': read_out('npb_batters_by_year'), 'pitcher_rows': read_out('npb_pitchers_by_year')}, bx, 'npb.jp box pages; batters print only AB/R/H/RBI/SB')
    # ---- KBO
    k = rd(f'{R2}/kbo_games.csv').drop_duplicates('game_key'); k['competition'] = 'KBO'; k['stage'] = 'not_labelled_by_source'; k['season_label'] = k.game_date.astype('string').str[:4].fillna('undated'); k['game_id'] = k.game_key
    kd = set(rd(f'{R2}/kbo_pitcher_decisions.csv').game_key)
    add_src('kbo', 'competition', k, {'pitcher_rows': read_out('kbo_pitcher_decisions_by_year')}, kd, 'KBO scoreboard pages: ONLY W/L/S pitcher names per game exist (no batting or pitching lines); tied FINAL games have no decision and no row', 'decisions_only')
    # ---- Fox
    fg = rd(f'{FOXB}/games.csv').drop_duplicates('game_id'); fg['stage'] = fg.game_type.map({'regular': 'regular_season', 'postseason': 'postseason', 'exhibition': 'exhibition'}).fillna(fg.game_type)
    fg['season_label'] = fg.season; fg['game_date'] = fg.date
    fp = set(rd(f'{FOXB}/player_game_stats_batters.csv', usecols=['game_id']).game_id) | set(rd(f'{FOXB}/player_game_stats_pitchers.csv', usecols=['game_id']).game_id)
    add_src('fox_mlb', 'competition', fg, {'batter_rows': read_out('fox_mlb_batters_by_year'), 'pitcher_rows': read_out('fox_mlb_pitchers_by_year')}, fp, 'Fox Sports box pages, 2026 only')
    # ---- Retrosheet
    gi = rd(f'{R2}/retrosheet_game_info.csv.gz', usecols=['game_id', 'key', 'value'])
    gi = gi[gi.key.isin(['date', 'gametype'])].drop_duplicates(['game_id', 'key']).pivot(index='game_id', columns='key', values='value').reset_index()
    gl_ = rd(f'{R2}/retrosheet_gamelog.csv.gz', usecols=['home', 'date', 'game_number']); in_log = set(gl_.home + gl_.date + gl_.game_number)
    smap = {'regular': 'regular_season', 'divisionseries': 'division_series', 'lcs': 'league_championship', 'worldseries': 'world_series', 'wildcard': 'wild_card'}
    gi['stage'] = gi.gametype.map(smap) if 'gametype' in gi.columns else np.nan
    gi['stage'] = gi.stage.fillna(pd.Series(np.where(gi.game_id.isin(in_log), 'regular_season', 'unlabelled_by_source'), index=gi.index))
    gi['game_date'] = gi.date.str.replace('/', '-'); gi['competition'] = 'MLB'; gi['season_label'] = gi.game_date.str[:4]
    lu = set(rd(f'{R2}/retrosheet_lineups.csv.gz', usecols=['game_id']).game_id)
    add_src('retrosheet', 'competition', gi, {'batter_rows': read_out('retrosheet_batters_by_year'), 'pitcher_rows': read_out('retrosheet_pitchers_by_year')}, lu,
            'Retrosheet (chadwickbureau GitHub copy, workaround): 2021-2025 only; the game list is its own game_info records (no separate schedule)')
    # ---- Savant
    sv = []
    for fpath in sorted(glob.glob(f'{R2}/statcast_pitches_*_part*.csv.gz')):
        sv.append(pd.read_csv(fpath, usecols=['game_pk', 'game_date', 'game_type'], dtype=str, low_memory=False).drop_duplicates('game_pk'))
    sv = pd.concat(sv).drop_duplicates('game_pk'); sv['stage'] = sv.game_type.map(GTB).fillna(sv.game_type); sv['competition'] = 'MLB'; sv['season_label'] = sv.game_date.str[:4]; sv['game_id'] = sv.game_pk
    add_src('savant', 'competition', sv, {'batter_rows': read_out('savant_batters_by_year'), 'pitcher_rows': read_out('savant_pitchers_by_year')}, set(sv.game_id), 'Statcast pitch rows; the game list is the set of games present in the pitch rows (no separate schedule); MLB only')
    cov = pd.concat(rows, ignore_index=True)
    # ---- FanGraphs: season totals only
    fgs = []
    for lg in ('mlb', 'kbo', 'npb'):
        b = read_out(f'fangraphs_{lg}_batters_season'); p = read_out(f'fangraphs_{lg}_pitchers_season')
        x = b.groupby(['competition', 'stage', 'season_label', 'calendar_year']).size().rename('batter_rows').reset_index().merge(p.groupby(['competition', 'stage', 'season_label', 'calendar_year']).size().rename('pitcher_rows').reset_index(), how='outer', on=['competition', 'stage', 'season_label', 'calendar_year'])
        fgs.append(x)
    fgs = pd.concat(fgs); fgs.insert(0, 'source', 'fangraphs_season_totals'); fgs['per_player_data'] = 'season_totals_as_published_only'
    fgs['note'] = 'FanGraphs publishes season totals per player, not games; MLB table is the regular season only; rows copied, not summed'
    cov = pd.concat([cov, fgs], ignore_index=True)
    # ---- Wikipedia game lists (no players)
    w = rd(f'{R2}/wiki_series_games.csv')
    ds = w.date_text.fillna('') + ' ' + w.season.fillna('')
    parsed = pd.to_datetime(ds, format='%B %d %Y', errors='coerce')
    w['game_date'] = parsed.dt.strftime('%Y-%m-%d'); w['game_id'] = w.competition + '|' + w.season + '|' + w.page + '|' + w.game_label.astype(str) + '|' + w.team_1.fillna('') + '|' + w.date_text.fillna('')
    w['stage'] = 'series_game_table'; w['season_label'] = w.season
    ls = rd(f'{R2}/wiki_linescores.csv')
    ls['game_id'] = ls.competition + '|' + ls.season + '|' + ls.page + '|' + ls.table_index.astype(str)
    ls = ls.drop_duplicates('game_id'); cap = ls.caption.fillna('')
    ls['game_date'] = pd.to_datetime(cap.str.extract(r'((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})')[0], format='%B %d, %Y', errors='coerce').dt.strftime('%Y-%m-%d')
    ls['stage'] = 'linescore_table'; ls['season_label'] = ls.season
    wk = pd.concat([w[['competition', 'stage', 'season_label', 'game_id', 'game_date']], ls[['competition', 'stage', 'season_label', 'game_id', 'game_date']]], ignore_index=True).drop_duplicates('game_id')
    before = len(rows)
    add_src('wikipedia_game_lists (baseball_r2 wiki_series_games.csv, wiki_linescores.csv)', 'competition', wk, {}, set(), 'Wikipedia game lists and line scores: no player rows in any extracted table', 'none')
    wcov = rows[-1]
    see = {'MLB', 'NPB', 'KBO', 'LMB', 'WBC', 'NCAA', 'WINTER'}
    wcov['per_player_data'] = np.where(wcov.competition.isin(see), 'see_other_source_rows', 'none')
    wcov['note'] = np.where(wcov.competition.isin(see), 'Wikipedia game list only; player rows for this competition, where they exist, are in other sources listed (KBO: decisions only; WINTER/NCAA: only the statsapi competitions named there)',
                            'NO per-player data in any extracted table')
    wp = rd(f'{R2}/wiki_pages.csv')
    pre = wp[wp.competition == 'PREMIER12'][['competition', 'season']].drop_duplicates().rename(columns={'season': 'season_label'})
    pre['source'] = 'wikipedia_pages (wiki_pages.csv)'; pre['stage'] = 'not_extracted'; pre['per_player_data'] = 'none'; pre['note'] = 'Premier12 pages are listed but no game table or player table was extracted'
    cov = pd.concat([cov, wcov.iloc[0:0], pre], ignore_index=True) if False else pd.concat([cov[~cov.source.str.startswith('wikipedia_game_lists')], wcov, pre], ignore_index=True)
    for c in ('calendar_year', 'games_in_game_list', 'games_with_player_rows', 'batter_rows', 'pitcher_rows', 'undated_games_excluded', 'after_cutoff_games_excluded'):
        cov[c] = pd.to_numeric(cov[c]).round().astype('Int64')
    cols = ['source', 'competition', 'stage', 'season_label', 'calendar_year', 'games_in_game_list', 'games_with_player_rows', 'batter_rows', 'pitcher_rows', 'per_player_data', 'first_game_date', 'last_game_date',
            'undated_games_excluded', 'after_cutoff_games_excluded', 'note']
    cov = cov[cols].sort_values(['source', 'competition', 'season_label', 'calendar_year', 'stage'], na_position='last')
    cov.to_csv(f'{OUT}/coverage_by_competition_year.csv', index=False)
    nop = sorted(set(cov[cov.per_player_data == 'none'].competition.dropna()))
    say(f'[coverage] {len(cov)} rows; competitions (source rows) with NO per-player data: ' + ', '.join(nop))
    return cov
