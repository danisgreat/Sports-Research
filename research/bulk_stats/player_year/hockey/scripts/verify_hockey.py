"""Checks for the hockey player-year tables (offline).

 (1) player goals vs team totals and final scores, per team-game and per competition-year  -> data/check_goals_vs_scores_hockey.csv
 (2) 20 random player rows per source recomputed from the game-level rows with plain csv code (no pandas groupby) -> data/check_random_rows_hockey.csv
 (3) coverage table                                                                          -> data/coverage_by_competition_year.csv
Run: python3 -I scripts/verify_hockey.py      (after build_hockey.py).  Log: verify_log_hockey.txt
"""
import csv, gzip, json, os, random, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = os.path.join(BASE, 'player_year', 'hockey', 'data')
R2 = os.path.join(BASE, 'ice_hockey_r2', 'data'); LIIGA = os.path.join(BASE, 'ice_hockey', 'data'); FOX = os.path.join(BASE, 'fox_r2', 'data', 'nhl')
csv.field_size_limit(10 ** 9)
LOG = []


def say(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)


def read_out(base):
    import glob
    fs = sorted(glob.glob(f'{OUT}/{base}.csv') + glob.glob(f'{OUT}/{base}.csv.gz') + glob.glob(f'{OUT}/{base}_part*.csv.gz'))
    return pd.concat([pd.read_csv(f, dtype={'source_player_id': str, 'season_label': str}, low_memory=False) for f in fs], ignore_index=True)


# ====================================================================== (1) team-game frames
def tg_nhl():
    sch = rd(f'{R2}/nhl_schedule.csv.gz')[['game_id', 'game_type', 'home_team_abbr', 'away_team_abbr', 'home_score', 'away_score']]
    tb = rd(f'{R2}/nhl_team_box.csv.gz').drop_duplicates(['game_id', 'team_abbrev'])
    sk = rd(f'{R2}/nhl_skater_box.csv.gz'); gk = rd(f'{R2}/nhl_goalie_box.csv.gz')
    sc = rd(f'{R2}/nhl_scoring.csv.gz'); so_games = set(sc.loc[sc.period_type == 'SO', 'game_id'])
    p = sk.assign(goals=num(sk.goals)).groupby(['game_id', 'team_abbrev']).goals.sum().rename('sk_goals').reset_index()
    ga = gk.assign(g=num(gk.goals_against)).groupby(['game_id', 'team_abbrev']).g.sum().rename('gk_ga').reset_index()
    d = tb[['game_id', 'team_abbrev', 'goals', 'game_date', 'season']].rename(columns={'goals': 'team_goals_src'}).merge(p, how='left').merge(ga, how='left').merge(sch, on='game_id', how='left')
    d['team_goals_src'] = num(d.team_goals_src)
    home = d.team_abbrev == d.home_team_abbr
    d['final_for'] = np.where(home, num(d.home_score), num(d.away_score)); d['final_against'] = np.where(home, num(d.away_score), num(d.home_score))
    d['so_flag'] = d.game_id.isin(so_games)
    d['competition'] = 'NHL'; d['stage'] = d.game_type.map({'R': 'regular_season', 'P': 'playoffs'}); d['season_label'] = d.season; d['team'] = d.team_abbrev
    return d


def tg_fox():
    g = rd(f'{FOX}/games.csv'); sk = rd(f'{FOX}/player_game_stats_skaters.csv'); gk = rd(f'{FOX}/player_game_stats_goalkeepers.csv')
    p = sk.assign(G=num(sk.G)).groupby(['game_id', 'team_abbr']).G.sum().rename('sk_goals').reset_index()
    ga = gk.assign(g=num(gk.GA)).groupby(['game_id', 'team_abbr']).g.sum().rename('gk_ga').reset_index()
    rows = []
    for side in ('home', 'away'):
        o = 'away' if side == 'home' else 'home'
        rows.append(pd.DataFrame({'game_id': g.game_id, 'team': g[f'{side}_abbr'], 'team_abbr': g[f'{side}_abbr'], 'final_for': num(g[f'{side}_score']), 'final_against': num(g[f'{o}_score']),
                                  'game_date': g.date, 'stage': g.game_type.map({'regular': 'regular_season', 'postseason': 'playoffs'}), 'season_label': g.season}))
    d = pd.concat(rows).merge(p, how='left').merge(ga, how='left')
    d['competition'] = 'NHL'; d['so_flag'] = np.nan; d['team_goals_src'] = np.nan
    return d


def tg_liiga():
    g = rd(f'{LIIGA}/games.csv'); p = rd(f'{LIIGA}/player_game_stats.csv'); t = rd(f'{LIIGA}/team_game_stats.csv')
    g['_pref'] = (g.tournament.str.lower() == g.serie.str.lower()).astype(int)
    g = g.sort_values(['season', 'game_id', '_pref'], ascending=[True, True, False]).drop_duplicates(['season', 'game_id'])
    p = p.merge(g[['season', 'game_id', 'tournament']].rename(columns={'tournament': 'tg'}), on=['season', 'game_id'], how='left')
    p = p[p.tournament == p.tg].drop_duplicates(['season', 'game_id', 'player_id', 'team_id'])
    st = p[p.has_stats == 'True']
    sk = st[st.goalie_stats != 'True']; gk = st[st.goalie_stats == 'True']
    a = sk.assign(x=num(sk.goals)).groupby(['season', 'game_id', 'team_id']).x.sum().rename('sk_goals').reset_index()
    b = gk.assign(x=num(gk.goals_allowed)).groupby(['season', 'game_id', 'team_id']).x.sum().rename('gk_ga').reset_index()
    t = t.merge(g[['season', 'game_id', 'tournament']].rename(columns={'tournament': 'tg'}), on=['season', 'game_id'], how='left')
    t = t[t.tournament == t.tg].drop_duplicates(['season', 'game_id', 'team_id'])
    rows = []
    for side, o in (('home', 'away'), ('away', 'home')):
        rows.append(pd.DataFrame({'season': g.season, 'game_id': g.game_id, 'team_id': g[f'{side}_team_id'], 'team': g[f'{side}_team_id'], 'final_for': num(g[f'{side}_goals']), 'final_against': num(g[f'{o}_goals']),
                                  'game_date': g.date_local, 'stage': g.tournament.map({'runkosarja': 'regular_season', 'playoffs': 'playoffs', 'playout': 'playout', 'qualifications': 'qualifications'}),
                                  'so_flag': g.finished_type == 'ENDED_DURING_WINNING_SHOT_COMPETITION'}))
    d = pd.concat(rows).merge(a, how='left').merge(b, how='left').merge(t[['season', 'game_id', 'team_id', 'goals']].rename(columns={'goals': 'team_goals_src'}), how='left')
    d['team_goals_src'] = num(d.team_goals_src)
    d['competition'] = 'Liiga'; d['season_label'] = d.season
    return d


def tg_chl():
    m = rd(f'{R2}/chl_matches.csv'); p = rd(f'{R2}/chl_player_stats.csv.gz').drop_duplicates()
    grp = m.stage_group.fillna('')
    m['stage'] = np.where(grp.str.startswith('Group') | (grp == 'Regular Season'), 'group_or_regular', 'knockout')
    sk = p[p.position_short != 'GK']; gk = p[p.position_short == 'GK']
    a = sk.assign(x=num(sk.goals)).groupby(['match_id', 'team_id']).x.sum().rename('sk_goals').reset_index()
    b = gk.assign(x=num(gk.goals_against)).groupby(['match_id', 'team_id']).x.sum().rename('gk_ga').reset_index()
    rows = []
    for side, o in (('home', 'away'), ('away', 'home')):
        rows.append(pd.DataFrame({'game_id': m.match_id, 'team_id': m[f'{side}_team_id'], 'team': m[f'{side}_team_short'], 'final_for': num(m[f'{side}_score']), 'final_against': num(m[f'{o}_score']),
                                  'game_date': m.start_date_utc.str[:10], 'stage': m.stage, 'season_label': m.season, 'so_flag': m.state == 'Shootout'}))
    d = pd.concat(rows).merge(a, left_on=['game_id', 'team_id'], right_on=['match_id', 'team_id'], how='left').drop(columns='match_id').merge(b, left_on=['game_id', 'team_id'], right_on=['match_id', 'team_id'], how='left').drop(columns='match_id')
    d['competition'] = 'Champions Hockey League'; d['team_goals_src'] = np.nan
    return d


def tg_del():
    g = rd(f'{R2}/del_games.csv'); p = rd(f'{R2}/del_player_games.csv')
    sk = p[p.position_group != 'Torhüter']; gk = p[p.position_group == 'Torhüter']
    a = sk.assign(x=num(sk.g)).groupby(['game_id', 'team']).x.sum().rename('sk_goals').reset_index()
    b = gk.assign(x=num(gk['gt'])).groupby(['game_id', 'team']).x.sum().rename('gk_ga').reset_index()
    rows = []
    for side, o in (('home', 'away'), ('away', 'home')):
        rows.append(pd.DataFrame({'game_id': g.game_id, 'team': g[f'{side}_team'], 'final_for': num(g[f'{side}_goals']), 'final_against': num(g[f'{o}_goals']), 'game_date': g.game_date, 'stage': 'regular_season', 'season_label': g.season}))
    d = pd.concat(rows).merge(a, how='left').merge(b, how='left')
    d['competition'] = 'DEL'; d['so_flag'] = np.nan; d['team_goals_src'] = np.nan
    return d


def tg_shl():
    g = rd(f'{R2}/shl_games.csv'); e = rd(f'{R2}/shl_events.csv.gz')
    codemap = json.load(open(f'{OUT}/build_log_shl.json'))['team_code_to_name']
    e['team_name'] = e.team.map(codemap); ev = e.event.fillna('')
    e['g'] = ev.str.match(r'^\d+-\d+ \((EQ|PP\d|SH\d|PS|GWS)\)').astype(int)   # includes shootout winning shot rows
    a = e.groupby(['game_id', 'team_name']).g.sum().rename('sk_goals').reset_index().rename(columns={'team_name': 'team'})
    gws = e[ev.str.contains(r'\(GWS\)')].groupby(['game_id', 'team_name']).size().rename('gws').reset_index().rename(columns={'team_name': 'team'})
    rows = []
    for side, o in (('home', 'away'), ('away', 'home')):
        rows.append(pd.DataFrame({'game_id': g.game_id, 'team': g[f'{side}_team'], 'final_for': num(g[f'{side}_goals']), 'final_against': num(g[f'{o}_goals']), 'game_date': g.date,
                                  'stage': g.series.map({'SHL': 'regular_season', 'SM-slutspel SHL': 'playoffs', 'Play Out SHL': 'playout'}), 'season_label': g.season}))
    d = pd.concat(rows).merge(a, how='left').merge(gws, how='left')
    d['so_flag'] = d.gws.fillna(0) > 0
    d['competition'] = 'SHL'; d['gk_ga'] = np.nan; d['team_goals_src'] = np.nan
    return d


def summarize(d, name, log):
    d = d[date_ok(d.game_date)].copy()
    d['calendar_year'] = year_of(d.game_date).astype(int)
    d['has_player_rows'] = d.sk_goals.notna()
    x = d[d.has_player_rows].copy()
    x['diff'] = x.final_for - x.sk_goals
    x['m_final'] = x['diff'] == 0
    x['m_teambox'] = np.where(x.team_goals_src.notna(), x.team_goals_src == x.sk_goals, np.nan)
    so = x.so_flag.fillna(False).astype(bool)
    x['m_final_excl_so'] = np.where(~so, x.m_final, np.nan)
    x['pat_plus1_winner'] = (x['diff'] == 1) & (x.final_for > x.final_against)
    # goalie: goals against vs opponent final
    y = x[x.gk_ga.notna()].copy()
    y['gdiff'] = y.final_against - y.gk_ga
    y['gm'] = y.gdiff == 0
    y['gpat'] = (y.gdiff == 1) & (y.final_against > y.final_for)
    y['glt'] = y.gdiff > 0
    y['ggt'] = y.gdiff < 0
    keys = ['competition', 'stage', 'season_label', 'calendar_year']
    s = x.groupby(keys).agg(team_games_with_player_rows=('m_final', 'size'), player_goals_sum=('sk_goals', 'sum'), final_score_sum=('final_for', 'sum'),
                            match_final=('m_final', 'sum'), shootout_games_flagged=('so_flag', lambda v: int(v.fillna(False).astype(bool).sum())),
                            mismatch_plus1_to_winner=('pat_plus1_winner', 'sum'),
                            team_box_compared=('m_teambox', lambda v: int(v.notna().sum())), match_team_box=('m_teambox', lambda v: int(v.fillna(0).astype(bool).sum())),
                            ).reset_index()
    s2 = x[~x.so_flag.fillna(False).astype(bool)].groupby(keys).agg(nonSO_team_games=('m_final', 'size'), nonSO_match_final=('m_final', 'sum')).reset_index()
    s3 = y.groupby(keys).agg(gk_team_games=('gm', 'size'), gk_match_opp_final=('gm', 'sum'), gk_short_by_1_opp_won=('gpat', 'sum'), gk_ga_below_opp_final=('glt', 'sum'), gk_ga_above_opp_final=('ggt', 'sum')).reset_index()
    t = d.groupby(keys).agg(team_games_in_game_list=('has_player_rows', 'size'), team_games_without_player_rows=('has_player_rows', lambda v: int((~v).sum()))).reset_index()
    r = t.merge(s, how='left', on=keys).merge(s2, how='left', on=keys).merge(s3, how='left', on=keys)
    r.insert(0, 'source', name)
    r['rate_match_final'] = (r.match_final / r.team_games_with_player_rows).round(4)
    r['rate_match_final_nonSO'] = (r.nonSO_match_final / r.nonSO_team_games).round(4)
    r['rate_gk_match'] = (r.gk_match_opp_final / r.gk_team_games).round(4)
    return r, x


def check1():
    frames = []; raws = {}
    for name, fn in (('nhl_mirror', tg_nhl), ('fox_nhl', tg_fox), ('liiga', tg_liiga), ('chl', tg_chl), ('del', tg_del), ('shl', tg_shl)):
        d = fn(); r, x = summarize(d, name, None); frames.append(r); raws[name] = x
        say(f'[check1] {name}: team-games {len(d)}, with player rows {len(x)}, exact match to final score {int(x.m_final.sum())} ({x.m_final.mean():.4f}); '
            f'shootout-flagged {int(x.so_flag.fillna(False).astype(bool).sum())}; +1-to-winner pattern {int(x.pat_plus1_winner.sum())}; other {int((~x.m_final & ~x.pat_plus1_winner).sum())}')
        nso = x[~x.so_flag.fillna(False).astype(bool)]
        if x.so_flag.notna().any(): say(f'          excluding shootout-flagged games: {int(nso.m_final.sum())}/{len(nso)} = {nso.m_final.mean():.4f}')
        tb = x[x.team_goals_src.notna()]
        if len(tb): say(f'          player goals == team box goals: {int((tb.team_goals_src == tb.sk_goals).sum())}/{len(tb)}')
        gk = x[x.gk_ga.notna()]
        if len(gk): say(f'          goalie goals against == opponent final score: {int((gk.final_against == gk.gk_ga).sum())}/{len(gk)}; below opponent score {int((gk.final_against > gk.gk_ga).sum())} (goalie GA excludes empty-net / shootout goals), above {int((gk.final_against < gk.gk_ga).sum())}')
    res = pd.concat(frames, ignore_index=True)
    # output-table consistency: sum of goals in the output table vs sum recomputed from raw game rows (same filters)
    cons = []
    for name, sk_base, gcol in (('nhl_mirror', 'nhl_mirror_skaters_by_year', 'goals'), ('fox_nhl', 'fox_nhl_skaters_by_year', 'goals'), ('liiga', 'liiga_skaters_by_year', 'goals'),
                                ('chl', 'chl_skaters_by_year', 'goals'), ('del', 'del_skaters_by_year', 'goals'), ('shl', 'shl_skaters_by_year', 'goals')):
        o = read_out(sk_base)
        if name == 'shl':
            o['pg'] = o.goals + o.shootout_goals
            o2 = read_out('shl_goalies_by_year'); o2['pg'] = o2.goals
            o = pd.concat([o[['competition', 'stage', 'season_label', 'calendar_year', 'pg']], o2[['competition', 'stage', 'season_label', 'calendar_year', 'pg']]])
            og = o.groupby(['competition', 'stage', 'season_label', 'calendar_year']).pg.sum().rename('output_table_player_goals').reset_index()
        else:
            og = o.groupby(['competition', 'stage', 'season_label', 'calendar_year'])[gcol].sum().rename('output_table_player_goals').reset_index()
        rr = raws[name].groupby(['competition', 'stage', 'season_label', 'calendar_year']).sk_goals.sum().rename('raw_team_game_player_goals').reset_index()
        m = og.merge(rr, how='outer', on=['competition', 'stage', 'season_label', 'calendar_year']); m.insert(0, 'source', name)
        # goalies' goals (SHL) would not be in skaters: noted
        cons.append(m)
    cons = pd.concat(cons)
    cons['equal'] = cons.output_table_player_goals == cons.raw_team_game_player_goals
    res = res.merge(cons.drop(columns=['equal']), how='left', on=['source', 'competition', 'stage', 'season_label', 'calendar_year'])
    res.to_csv(f'{OUT}/check_goals_vs_scores_hockey.csv', index=False)
    say(f'[check1] output-table goals equal to raw team-game player goals in {int(cons.equal.sum())}/{len(cons)} competition-years; non-equal rows:')
    for _, r in cons[~cons.equal].iterrows():
        say('   ', r.source, r.stage, r.season_label, r.calendar_year, r.output_table_player_goals, r.raw_team_game_player_goals)
    return res


# ====================================================================== (2) hand checks with plain csv code
def rows_csv(path, filt=None):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            yield r


def fnum(x):
    try: return float(x)
    except Exception: return None


def secs(x):
    try:
        p = [int(v) for v in x.split(':')]
        return p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]
    except Exception: return None


def add(acc, k, v):
    if v is None: return
    acc[k] = acc.get(k, 0) + v


def check2(seed=20261212):
    rng = random.Random(seed)
    outrows = []
    sources = [('nhl_mirror', 'nhl_mirror_skaters_by_year', 'nhl_mirror_goalies_by_year'), ('fox_nhl', 'fox_nhl_skaters_by_year', 'fox_nhl_goalies_by_year'), ('liiga', 'liiga_skaters_by_year', 'liiga_goalies_by_year'),
               ('chl', 'chl_skaters_by_year', 'chl_goalies_by_year'), ('del', 'del_skaters_by_year', 'del_goalies_by_year'), ('shl', 'shl_skaters_by_year', 'shl_goalies_by_year')]
    sched = {r['game_id']: r['game_type'] for r in rows_csv(f'{R2}/nhl_schedule.csv.gz')}
    fox_type = {r['game_id']: r['game_type'] for r in rows_csv(f'{FOX}/games.csv')}
    chl_m = {r['match_id']: r for r in rows_csv(f'{R2}/chl_matches.csv')}
    lg_g = {}
    for r in rows_csv(f'{LIIGA}/games.csv'):
        k = (r['season'], r['game_id']); pref = r['tournament'].lower() == r['serie'].lower()
        if k not in lg_g or (pref and not lg_g[k][1]): lg_g[k] = (r, pref)
    for name, sb, gb in sources:
        sk = read_out(sb); gk = read_out(gb)
        picks = [('skater', sk.iloc[i].to_dict()) for i in rng.sample(range(len(sk)), 14)] + [('goalie', gk.iloc[i].to_dict()) for i in rng.sample(range(len(gk)), 6)]
        # collect raw game rows per pick by scanning each raw file once
        accs = [dict() for _ in picks]; seen = [set() for _ in picks]; cnt = [0] * len(picks)

        def pid(p): return str(p['source_player_id']) if str(p['source_player_id']) not in ('nan', '') else None
        if name == 'nhl_mirror':
            for tab, kind, fn in (('nhl_skater_box.csv.gz', 'skater', ['goals', 'assists', 'points', 'plus_minus', 'pim', 'hits', 'power_play_goals', 'shots_on_goal', 'blocked_shots', 'shifts', 'giveaways', 'takeaways']),
                                  ('nhl_goalie_box.csv.gz', 'goalie', ['pim', 'goals_against', 'shots_against', 'saves'])):
                for r in rows_csv(f'{R2}/{tab}'):
                    gt = sched.get(r['game_id']); st = {'R': 'regular_season', 'P': 'playoffs'}.get(gt); yr = int(r['game_date'][:4])
                    if r['game_date'] > CUTOFF: continue
                    for i, (k, p) in enumerate(picks):
                        if k != kind: continue
                        if (str(p['source_player_id']) == r['player_id'] and str(p['team_id']) == r['team_id'] and p['stage'] == st and p['season_label'] == r['season'] and p['calendar_year'] == yr):
                            key = r['game_id']
                            if key in seen[i]: continue
                            seen[i].add(key); cnt[i] += 1
                            for c in fn: add(accs[i], c, fnum(r[c]))
                            add(accs[i], 'toi_seconds', secs(r['toi']))
                            if kind == 'goalie':
                                add(accs[i], 'games_started', 1 if r['starter'] == 'TRUE' else 0)
                                for dcn, col in (('wins', 'W'), ('losses', 'L'), ('ot_losses_decision_O', 'O')): add(accs[i], dcn, 1 if r['decision'] == col else 0)
                                for pre, c2 in (('es', 'even_strength_shots_against'), ('pp', 'power_play_shots_against'), ('sh', 'shorthanded_shots_against')):
                                    a, b = r[c2].split('/'); add(accs[i], f'{pre}_saves', float(a)); add(accs[i], f'{pre}_shots_against', float(b))
                                for pre, c2 in (('es', 'even_strength_goals_against'), ('pp', 'power_play_goals_against'), ('sh', 'shorthanded_goals_against')): add(accs[i], f'{pre}_goals_against', fnum(r[c2]))
        elif name == 'fox_nhl':
            for tab, kind, mp in (('player_game_stats_skaters.csv', 'skater', {'G': 'goals', 'A': 'assists', '+/-': 'plus_minus', 'S': 'shots', 'PIM': 'pim', 'H': 'hits', 'BS': 'blocked_shots', 'TA': 'ta_as_labelled', 'GA': 'ga_as_labelled'}),
                                  ('player_game_stats_goalkeepers.csv', 'goalie', {'SA': 'shots_against', 'SV': 'saves', 'GA': 'goals_against'})):
                for r in rows_csv(f'{FOX}/{tab}'):
                    st = {'regular': 'regular_season', 'postseason': 'playoffs'}.get(fox_type.get(r['game_id'])); yr = int(r['date'][:4])
                    if r['date'] > CUTOFF: continue
                    for i, (k, p) in enumerate(picks):
                        if k != kind: continue
                        if p['source_player_id'] == r['player_uri'] and p['team'] == r['team_abbr'] and p['stage'] == st and p['season_label'] == r['season'] and p['calendar_year'] == yr:
                            if r['game_id'] in seen[i]: continue
                            seen[i].add(r['game_id']); cnt[i] += 1
                            for a, b in mp.items(): add(accs[i], b, fnum(r[a]))
                            if kind == 'skater': add(accs[i], 'toi_seconds', secs(r['TOI']))
        elif name == 'liiga':
            tmap = {'runkosarja': 'regular_season', 'playoffs': 'playoffs', 'playout': 'playout', 'qualifications': 'qualifications'}
            fs = ['goals', 'assists', 'points', 'plus_minus', 'plus', 'minus', 'shots', 'penalty_minutes', 'toi_s', 'pp_goals', 'sh_goals', 'blocked_shots', 'faceoffs_total', 'faceoffs_won', 'corsi_for', 'corsi_against',
                  'zone_starts_oz', 'zone_starts_dz', 'pp_assists', 'pk_assists', 'empty_net_goals', 'distance_m', 'passes', 'passes_successful']
            fg = ['toi_s', 'saves', 'goals_allowed', 'shots_against', 'penalty_minutes', 'goals', 'assists', 'points']
            for r in rows_csv(f'{LIIGA}/player_game_stats.csv'):
                gg = lg_g.get((r['season'], r['game_id']))
                if not gg or gg[0]['tournament'] != r['tournament'] or r['has_stats'] != 'True': continue
                d = gg[0]['date_local']
                if d > CUTOFF: continue
                kind = 'goalie' if r['goalie_stats'] == 'True' else 'skater'
                for i, (k, p) in enumerate(picks):
                    if k != kind: continue
                    if str(p['source_player_id']) == r['player_id'] and p['team'] == r['team_id'] and p['stage'] == tmap[r['tournament']] and p['season_label'] == r['season'] and p['calendar_year'] == int(d[:4]):
                        key = r['game_id']
                        if key in seen[i]: continue
                        seen[i].add(key); cnt[i] += 1
                        for c in (fs if kind == 'skater' else fg): add(accs[i], {'toi_s': 'toi_seconds', 'goals_allowed': 'goals_against'}.get(c, c), fnum(r[c]))
                        if kind == 'skater':
                            add(accs[i], 'winning_goals', 1 if r['winning_goal'] == 'True' else 0)
                            add(accs[i], 'games_toi_gt0', 1 if (fnum(r['toi_s']) or 0) > 0 else 0)
                        else: add(accs[i], 'games_toi_gt0', 1 if (fnum(r['toi_s']) or 0) > 0 else 0)
        elif name == 'chl':
            seen_row = set()
            for r in rows_csv(f'{R2}/chl_player_stats.csv.gz'):
                m = chl_m[r['match_id']]; d = m['start_date_utc'][:10]
                if d > CUTOFF: continue
                grp = m['stage_group']; stg = 'group_or_regular' if (grp.startswith('Group') or grp == 'Regular Season') else 'knockout'
                kind = 'goalie' if r['position_short'] == 'GK' else 'skater'
                for i, (k, p) in enumerate(picks):
                    if k != kind: continue
                    if p['source_player_id'] == r['player_id'] and p['team_id'] == r['team_id'] and p['stage'] == stg and p['season_label'] == m['season'] and p['calendar_year'] == int(d[:4]):
                        if r['match_id'] in seen[i]: continue
                        seen[i].add(r['match_id']); cnt[i] += 1
                        for c in (['goals', 'assists', 'pim', 'shots', 'shots_on_goal', 'blocked_shots', 'faceoffs', 'faceoffs_won'] if kind == 'skater' else ['saves', 'goals_against']): add(accs[i], c, fnum(r[c]))
                        add(accs[i], 'toi_seconds', fnum(r['toi_sec'])); add(accs[i], 'games_toi_gt0', 1 if (fnum(r['toi_sec']) or 0) > 0 else 0)
        elif name == 'del':
            for r in rows_csv(f'{R2}/del_player_games.csv'):
                if r['game_date'] > CUTOFF: continue
                kind = 'goalie' if r['position_group'] == 'Torhüter' else 'skater'
                for i, (k, p) in enumerate(picks):
                    if k != kind: continue
                    same = (str(p['source_player_id']) == r['player_id']) if r['player_id'] else (pid(p) is None and p['player_name'] == r['player_name'])
                    if same and p['team'] == r['team'] and p['calendar_year'] == int(r['game_date'][:4]):
                        if r['game_id'] in seen[i]: continue
                        seen[i].add(r['game_id']); cnt[i] += 1
                        if kind == 'skater':
                            for a, b in (('g', 'goals'), ('a', 'assists'), ('pts', 'points'), ('plus_minus', 'plus_minus'), ('pim', 'pim'), ('sog', 'shots_on_goal'), ('blks', 'blocked_shots'), ('fow', 'faceoffs_won'), ('fol', 'faceoffs_lost'), ('shifts', 'shifts')): add(accs[i], b, fnum(r[a]))
                            add(accs[i], 'toi_seconds', secs(r['toi']) if r['toi'] else None); add(accs[i], 'pp_toi_seconds', secs(r['pp_toi']) if r['pp_toi'] else None); add(accs[i], 'sh_toi_seconds', secs(r['sh_toi']) if r['sh_toi'] else None)
                            add(accs[i], 'games_toi_gt0', 1 if (secs(r['toi']) or 0) > 0 else 0)
                        else:
                            add(accs[i], 'saves', fnum(r['saves'])); add(accs[i], 'goals_against', fnum(r['gt'])); add(accs[i], 'toi_seconds', secs(r['min']) if r['min'] else None)
                            add(accs[i], 'games_with_toi_recorded', 1 if r['min'] else 0)
        elif name == 'shl':
            import re
            gm = {r['game_id']: r for r in rows_csv(f'{R2}/shl_games.csv')}
            codemap = json.load(open(f'{OUT}/build_log_shl.json'))['team_code_to_name']
            smap = {'SHL': 'regular_season', 'SM-slutspel SHL': 'playoffs', 'Play Out SHL': 'playout'}
            strip = lambda x: re.sub(r'^\s*\d+\.\s*', '', x or '').strip()
            byp = {}
            for r in rows_csv(f'{R2}/shl_lineups.csv.gz'):
                t = re.sub(r'\s*\(.*\)\s*$', '', r['team_section']).strip()
                d = byp.setdefault((t, strip(r['player'])), {}); d.setdefault(r['game_id'], r['group'])
            evs = {}
            for r in rows_csv(f'{R2}/shl_events.csv.gz'): evs.setdefault(r['game_id'], []).append(r)
            kb = {}
            for r in rows_csv(f'{R2}/shl_goalkeeper_summary.csv'): kb.setdefault((codemap.get(r['team']), strip(r['goalkeeper'])), {}).setdefault(r['game_id'], r)

            def attrib(r):
                """(what, name) tuples this event row contributes to"""
                ev = r['event'] or ''; out = []
                ms = re.match(r'^\d+-\d+ \((EQ|PP\d|SH\d|PS|GWS)\)', ev)
                if ms:
                    if ms.group(1) == 'GWS': out.append(('gws', strip(r['player'])))
                    else:
                        out.append(('goal:' + ms.group(1) + ('|ENG' if ('ENG' in ev or 'ENG' in (r['extra'] or '')) else ''), strip(r['player'])))
                        for c in ('assist1', 'assist2'):
                            if (r[c] or '').strip(): out.append(('assist', strip(r[c])))
                mp = re.match(r'^(\d+) min$', ev)
                if mp and strip(r['player']) != 'Team penalty' and (r['player'] or '').strip(): out.append(('pen' + mp.group(1), strip(r['player'])))
                return out
            for i, (k, p) in enumerate(picks):
                tn, nm = p['team'], p['player_name']; acc = accs[i]
                def gok(gid):
                    g = gm[gid]; return g['date'] <= CUTOFF and smap[g['series']] == p['stage'] and g['season'] == p['season_label'] and int(g['date'][:4]) == p['calendar_year']
                games = {gid: grp for gid, grp in byp.get((tn, nm), {}).items() if gok(gid)}
                if k == 'skater':
                    games = {gid: grp for gid, grp in games.items() if grp != 'Goalies'}
                    for gid, lst in evs.items():
                        if gid in games or gid in byp.get((tn, nm), {}) or not gok(gid): continue
                        if any(codemap.get(r['team']) == tn and nm == n and w != 'xx' for r in lst for (w, n) in attrib(r)): games[gid] = 'not_in_lineup_page'
                else:
                    games = {gid: grp for gid, grp in games.items() if grp == 'Goalies'}
                for gid, grp in games.items():
                    cnt[i] += 1; add(acc, 'games_in_lineup', 0 if grp == 'not_in_lineup_page' else 1)
                    for r in evs.get(gid, []):
                        if codemap.get(r['team']) != tn: continue
                        for what, n in attrib(r):
                            if n != nm: continue
                            if what == 'gws': add(acc, 'shootout_goals', 1)
                            elif what.startswith('goal:'):
                                add(acc, 'goals', 1)
                                if what[5:7] == 'PP': add(acc, 'pp_goals', 1)
                                if what[5:7] == 'SH': add(acc, 'sh_goals', 1)
                                if what.endswith('|ENG'): add(acc, 'empty_net_goals', 1)
                            elif what == 'assist': add(acc, 'assists', 1)
                            elif what.startswith('pen'): add(acc, 'penalties', 1); add(acc, 'pim_minutes', float(what[3:]))
                    if k == 'goalie':
                        kr = kb.get((tn, nm), {}).get(gid)
                        if kr:
                            a_, b_ = kr['saves_shots'].split('/'); add(acc, 'saves', float(a_)); add(acc, 'shots_against', float(b_)); add(acc, 'games_with_summary_row', 1)
                        else: add(acc, 'games_with_summary_row', 0)
        # compare
        for i, (k, p) in enumerate(picks):
            exp = accs[i]; bad = []; nchk = 0
            if name != 'shl' and cnt[i] != p['games']:
                bad.append(f'games raw {cnt[i]} vs table {p["games"]}')
            if name == 'shl':
                gl = int(exp.get('games_in_lineup', 0))
                if k == 'skater' and gl != p['games_in_lineup']: bad.append(f'games_in_lineup raw {gl} vs table {p["games_in_lineup"]}')
                if k == 'skater' and cnt[i] != p['games_with_lineup_or_event_row']: bad.append(f'games_with_lineup_or_event_row raw {cnt[i]} vs {p["games_with_lineup_or_event_row"]}')
                if k == 'goalie' and cnt[i] != p['games_in_lineup']: bad.append(f'games_in_lineup(goalie) raw {cnt[i]} vs {p["games_in_lineup"]}')
            for c, v in exp.items():
                if c in p and not (isinstance(p[c], float) and np.isnan(p[c])):
                    nchk += 1
                    if abs(float(p[c]) - v) > 1e-6: bad.append(f'{c}: raw {v} vs table {p[c]}')
                elif c in p and v != 0 and not (c in ('games_in_lineup',)):
                    bad.append(f'{c}: raw {v} vs table blank')
            for c in ('games_toi_gt0', 'games_started', 'wins', 'losses'):
                pass
            outrows.append({'source': name, 'table': k, 'competition': p['competition'], 'stage': p['stage'], 'season_label': p['season_label'], 'calendar_year': p['calendar_year'], 'team': p['team'],
                            'player': p.get('player_name'), 'source_player_id': p['source_player_id'], 'games_table': p['games'] if 'games' in p else p.get('games_in_lineup'),
                            'fields_compared': nchk, 'result': 'OK' if not bad else 'DIFF', 'differences': '; '.join(bad)})
        say(f'[check2] {name}: {sum(1 for o in outrows if o["source"] == name and o["result"] == "OK")}/20 random rows verified')
        for o in outrows:
            if o['source'] == name and o['result'] != 'OK': say('    DIFF', o['table'], o['player'], o['season_label'], o['calendar_year'], o['team'], o['differences'][:300])
    pd.DataFrame(outrows).to_csv(f'{OUT}/check_random_rows_hockey.csv', index=False)


# ====================================================================== (3) coverage
def coverage():
    rows = []
    def add_src(source, comp, gl, sk, gk, has_note, player_games):
        """gl: game list df [game_id, stage, season_label, game_date]; player_games: set of game ids with player rows (after filters)."""
        gl = gl[date_ok(gl.game_date)].copy(); gl['calendar_year'] = year_of(gl.game_date).astype(int)
        gl['has_players'] = gl.game_id.isin(player_games)
        a = gl.groupby(['stage', 'season_label', 'calendar_year']).agg(games_in_game_list=('game_id', 'nunique'), games_with_player_rows=('has_players', 'sum'), first_game_date=('game_date', 'min'), last_game_date=('game_date', 'max')).reset_index()
        s = sk.groupby(['stage', 'season_label', 'calendar_year']).agg(skater_rows=('source_player_id', 'size')).reset_index()
        g = gk.groupby(['stage', 'season_label', 'calendar_year']).agg(goalie_rows=('source_player_id', 'size')).reset_index()
        for c in ('season_label',):
            for df in (a, s, g): df[c] = df[c].astype(str)
        m = a.merge(s, how='outer', on=['stage', 'season_label', 'calendar_year']).merge(g, how='outer', on=['stage', 'season_label', 'calendar_year'])
        m.insert(0, 'competition', comp); m.insert(0, 'source', source)
        m['per_player_data'] = np.where(m.games_with_player_rows.fillna(0) >= m.games_in_game_list.fillna(1e9), 'complete_for_listed_games', np.where(m.games_with_player_rows.fillna(0) > 0, 'partial', 'none'))
        m['note'] = has_note
        rows.append(m)
    # NHL mirror
    gi = rd(f'{R2}/nhl_game_info.csv'); gi = gi.assign(stage=gi.game_type.map({'R': 'regular_season', 'P': 'playoffs'}), season_label=gi.season)
    sk = read_out('nhl_mirror_skaters_by_year'); gk = read_out('nhl_mirror_goalies_by_year')
    add_src('nhl_mirror', 'NHL', gi[['game_id', 'stage', 'season_label', 'game_date']], sk, gk, 'workaround mirror of the NHL API; every completed game has a box score', set(rd(f'{R2}/nhl_skater_box.csv.gz').game_id))
    # Fox
    g = rd(f'{FOX}/games.csv'); g = g.assign(stage=g.game_type.map({'regular': 'regular_season', 'postseason': 'playoffs'}), season_label=g.season, game_date=g.date)
    add_src('fox_nhl', 'NHL', g[['game_id', 'stage', 'season_label', 'game_date']], read_out('fox_nhl_skaters_by_year'), read_out('fox_nhl_goalies_by_year'), 'Fox box pages: 2025-26 partial (not all games crawled), 2026-27 to 9 Dec', set(rd(f'{FOX}/player_game_stats_skaters.csv').game_id))
    # Liiga
    lg = rd(f'{LIIGA}/games.csv'); lg['_p'] = (lg.tournament.str.lower() == lg.serie.str.lower()).astype(int)
    lg = lg.sort_values(['season', 'game_id', '_p'], ascending=[True, True, False]).drop_duplicates(['season', 'game_id'])
    lg['stage'] = lg.tournament.map({'runkosarja': 'regular_season', 'playoffs': 'playoffs', 'playout': 'playout', 'qualifications': 'qualifications'}); lg['season_label'] = lg.season; lg['game_date'] = lg.date_local; lg['gid'] = lg.season + '|' + lg.game_id
    lp = rd(f'{LIIGA}/player_game_stats.csv', usecols=['season', 'game_id', 'has_stats']); lp = lp[lp.has_stats == 'True']
    add_src('liiga', 'Liiga', lg.assign(game_id=lg.gid)[['game_id', 'stage', 'season_label', 'game_date']], read_out('liiga_skaters_by_year'), read_out('liiga_goalies_by_year'), '', set(lp.season + '|' + lp.game_id))
    # CHL
    m = rd(f'{R2}/chl_matches.csv'); grp = m.stage_group.fillna('')
    m['stage'] = np.where(grp.str.startswith('Group') | (grp == 'Regular Season'), 'group_or_regular', 'knockout'); m['game_id'] = m.match_id; m['season_label'] = m.season; m['game_date'] = m.start_date_utc.str[:10]
    add_src('chl', 'Champions Hockey League', m[['game_id', 'stage', 'season_label', 'game_date']], read_out('chl_skaters_by_year'), read_out('chl_goalies_by_year'), 'finished matches only (2 forfeits recorded 3-0 have no player rows); cancelled matches are not in the match table', set(rd(f'{R2}/chl_player_stats.csv.gz').match_id))
    # DEL
    dg = rd(f'{R2}/del_games.csv'); dg['stage'] = 'regular_season'; dg['season_label'] = dg.season; dg['game_date'] = dg.game_date
    add_src('del', 'DEL', dg[['game_id', 'stage', 'season_label', 'game_date']], read_out('del_skaters_by_year'), read_out('del_goalies_by_year'), 'only the 169 Hauptrunde 2026-27 games crawled from del.org', set(rd(f'{R2}/del_player_games.csv').game_id))
    # SHL
    sg = rd(f'{R2}/shl_games.csv'); sg['stage'] = sg.series.map({'SHL': 'regular_season', 'SM-slutspel SHL': 'playoffs', 'Play Out SHL': 'playout'}); sg['season_label'] = sg.season; sg['game_date'] = sg.date
    sl = set(rd(f'{R2}/shl_lineups.csv.gz', usecols=['game_id']).game_id)
    add_src('shl', 'SHL', sg[['game_id', 'stage', 'season_label', 'game_date']], read_out('shl_skaters_by_year'), read_out('shl_goalies_by_year'), 'no per-player box score on the source: lines are line-up appearances + counted event rows (see README)', sl)
    cov = pd.concat(rows, ignore_index=True)
    # leagues without any per-player table: Wikipedia game list
    w = rd(f'{R2}/games.csv')
    und = w[~w.date.astype('string').str.match(r'^\d{4}-\d{2}-\d{2}$').fillna(False)]
    w2 = w[date_ok(w.date)].copy(); w2['calendar_year'] = year_of(w2.date).astype(int)
    perp = {'CHL', 'DEL', 'SHL'}  # these have player tables from other sources; the wikipedia list is only a game list
    nw = w2.groupby(['competition', 'season', 'calendar_year']).agg(games_in_game_list=('game_id', 'nunique'), first_game_date=('date', 'min'), last_game_date=('date', 'max')).reset_index().rename(columns={'season': 'season_label'})
    nw.insert(0, 'source', 'wikipedia_game_list (ice_hockey_r2/data/games.csv)'); nw['stage'] = 'all'
    nw['games_with_player_rows'] = 0; nw['skater_rows'] = 0; nw['goalie_rows'] = 0
    nw['per_player_data'] = np.where(nw.competition.isin(perp), 'see_other_source_rows', 'none')
    nw['note'] = np.where(nw.competition.isin(perp), 'Wikipedia game list only; player rows for this competition come from the other source listed above (this row is a different source)',
                          'NO per-player data in any extracted table (games.csv holds scores / goal-event surnames only)')
    # undated games counted
    ud = und.groupby(['competition', 'season']).size().rename('undated_games_excluded').reset_index().rename(columns={'season': 'season_label'})
    nw = nw.merge(ud, how='outer', on=['competition', 'season_label']); nw['source'] = nw.source.fillna('wikipedia_game_list (ice_hockey_r2/data/games.csv)')
    nw['per_player_data'] = nw.per_player_data.fillna(pd.Series(np.where(nw.competition.isin(perp), 'see_other_source_rows', 'none'), index=nw.index)); nw['stage'] = nw.stage.fillna('all')
    late = w[w.date.astype('string').str.match(r'^\d{4}-\d{2}-\d{2}$').fillna(False) & (w.date > CUTOFF)].groupby(['competition', 'season']).size().rename('after_cutoff_games_excluded').reset_index().rename(columns={'season': 'season_label'})
    nw = nw.merge(late, how='left', on=['competition', 'season_label'])
    cov = pd.concat([cov, nw], ignore_index=True)
    for c in ('calendar_year', 'games_in_game_list', 'games_with_player_rows', 'skater_rows', 'goalie_rows', 'undated_games_excluded', 'after_cutoff_games_excluded'):
        cov[c] = pd.to_numeric(cov[c]).round().astype('Int64')
    cols = ['source', 'competition', 'stage', 'season_label', 'calendar_year', 'games_in_game_list', 'games_with_player_rows', 'skater_rows', 'goalie_rows', 'per_player_data', 'first_game_date', 'last_game_date', 'undated_games_excluded', 'after_cutoff_games_excluded', 'note']
    cov = cov[cols].sort_values(['source', 'competition', 'season_label', 'calendar_year', 'stage'], na_position='last')
    cov.to_csv(f'{OUT}/coverage_by_competition_year.csv', index=False)
    say(f'[coverage] {len(cov)} rows; competitions with NO per-player data: ' + ', '.join(sorted(set(cov[cov.per_player_data == "none"].competition) - perp)))
    return cov


if __name__ == '__main__':
    which = sys.argv[1:] or ['1', '2', '3']
    if '1' in which: check1()
    if '2' in which: check2()
    if '3' in which: coverage()
    if len(which) == 3:
        open(os.path.join(os.path.dirname(OUT), 'verify_log_hockey.txt'), 'w').write('\n'.join(LOG) + '\n')
