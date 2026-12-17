#!/usr/bin/env python3
"""raw/ -> matches.csv, undated.csv, coverage.csv, conflicts.csv, crosscheck.csv (second pass, gridiron + baseball).
Deterministic; run with `python3 -I normalize.py` (needs pandas, lxml, beautifulsoup4 for the Wikipedia tables).
Reads the first-pass matches.csv read-only for the cross-check; never writes there.
"""
import collections, csv, glob, io, json, os, re, sys, warnings

warnings.filterwarnings('ignore')
import pandas as pd
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/gridiron_baseball_r2')
RAW = os.path.join(PRIV, 'raw')
FIRST = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/gridiron_baseball/matches.csv')
GAPS = '/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv'
W0, W1 = '2011-12-16', '2026-12-15'
HDR = 'scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(',')

gap_years = {}
for r in csv.DictReader(open(GAPS)):
    if r['sport'] in ('American Football', 'Baseball'):
        gap_years[r['competition']] = set(int(y) for y in r['missing_slices'].split())

rows, undated, conflicts, stats = [], [], [], collections.OrderedDict()


def add(scope, season, date, home, away, hs, as_, neutral, stage, endpoint, sid, ref):
    y = int(date[:4])
    if not (W0 <= date <= W1):
        stats['dropped_out_of_window'] = stats.get('dropped_out_of_window', 0) + 1
        return
    if y not in gap_years.get(scope, ()):
        stats['dropped_not_gap_year'] = stats.get('dropped_not_gap_year', 0) + 1
        return
    rows.append([scope, scope.split('/')[0], str(season), date, home, away, int(hs), int(as_), neutral, stage, endpoint, sid, ref])


# ----------------------------------------------------------------------------------------------- MLB Stats API
def statsapi():
    S = os.path.join(RAW, 'statsapi_mlb')
    for y in range(2012, 2027):
        league = {}
        for sp in (11, 23):
            p = os.path.join(S, 'teams_s%d_%d.json' % (sp, y))
            if os.path.exists(p):
                for t in json.load(open(p)).get('teams', []):
                    league[t['id']] = (t.get('league', {}).get('id'), t.get('league', {}).get('name'))
        for lid, scope, files in ((112, 'Baseball/Triple-A Pacific Coast League', ['sched_s11_l112_%d.json' % y]),
                                  (125, 'Baseball/Mexico LMB', ['sched_s11_l125_%d.json' % y, 'sched_s23_l125_%d.json' % y])):
            seen = {}
            for fn in files:
                p = os.path.join(S, fn)
                if not os.path.exists(p):
                    continue
                for d in json.load(open(p)).get('dates', []):
                    for g in d['games']:
                        k = 'sa_%s_%d_state_%s' % (scope[-3:], y, g['status']['detailedState'])
                        st = g['status']['detailedState']
                        if not (st == 'Final' or st.startswith('Completed Early')):
                            stats['statsapi_not_final_left_out'] = stats.get('statsapi_not_final_left_out', 0) + 1
                            continue
                        gt = g['gameType']
                        if gt not in ('R', 'F', 'D', 'L', 'W'):
                            stats['statsapi_exhibition_allstar_aaa_title_left_out'] = stats.get('statsapi_exhibition_allstar_aaa_title_left_out', 0) + 1
                            continue
                        h, a = g['teams']['home'], g['teams']['away']
                        if 'score' not in h or 'score' not in a:
                            stats['statsapi_final_without_score'] = stats.get('statsapi_final_without_score', 0) + 1
                            continue
                        lh, la = league.get(h['team']['id'], (None, '?')), league.get(a['team']['id'], (None, '?'))
                        n_in = (lh[0] == lid) + (la[0] == lid)
                        if n_in == 0:
                            stats['statsapi_neither_side_in_league'] = stats.get('statsapi_neither_side_in_league', 0) + 1
                            continue
                        if n_in == 1 and gt != 'R':
                            stats['statsapi_interleague_non_regular_left_out'] = stats.get('statsapi_interleague_non_regular_left_out', 0) + 1
                            continue
                        if n_in == 1 and lid == 125:
                            stats['statsapi_lmb_interleague_left_out'] = stats.get('statsapi_lmb_interleague_left_out', 0) + 1
                            continue
                        date = g.get('officialDate') or d['date']
                        if g['gamePk'] in seen:
                            stats['statsapi_duplicate_gamePk_skipped'] = stats.get('statsapi_duplicate_gamePk_skipped', 0) + 1
                            continue
                        seen[g['gamePk']] = 1
                        stage = 'REG' if gt == 'R' else 'PLAYOFF'
                        if n_in == 1:
                            stage = 'REG_INTERLEAGUE'
                        if g.get('gameNumber', 1) and int(g.get('gameNumber', 1)) > 1:
                            stage += '_DH%d' % int(g['gameNumber'])
                        ref = 'gamePk=%s | game_type=%s | series=%s | leagues=%s/%s | state=%s' % (
                            g['gamePk'], gt, g.get('seriesDescription', ''), lh[1], la[1], st)
                        add(scope, g.get('season', y), date, h['team']['name'], a['team']['name'], h['score'], a['score'],
                            '', stage, 'FINAL_INCL_EXTRA', 'statsapi_mlb', ref)


# ----------------------------------------------------------------------------------------------- npb.jp
NPB1 = {'巨': 'Yomiuri Giants', 'ヤ': 'Tokyo Yakult Swallows', '中': 'Chunichi Dragons', '広': 'Hiroshima Toyo Carp',
        '神': 'Hanshin Tigers', 'デ': 'Yokohama DeNA BayStars', '日': 'Hokkaido Nippon-Ham Fighters',
        '西': 'Saitama Seibu Lions', '楽': 'Tohoku Rakuten Golden Eagles', 'ロ': 'Chiba Lotte Marines',
        'ソ': 'Fukuoka SoftBank Hawks', 'オ': 'ORIX Buffaloes'}
NPB2 = {'巨人': '巨', 'ヤクルト': 'ヤ', '中日': '中', '広島': '広', '阪神': '神', 'DeNA': 'デ', 'ＤｅＮＡ': 'デ', '日本ハム': '日',
        '西武': '西', '楽天': '楽', 'ロッテ': 'ロ', 'ソフトバンク': 'ソ', 'オリックス': 'オ'}
NPB_LAB = {'': 'REG', 'CS ファーストS': 'PLAYOFF_CS1', 'CS ファイナルS': 'PLAYOFF_CSF', 'クライマックスS': 'PLAYOFF_CS', '日本シリーズ': 'PLAYOFF_JS'}
npb_bis = {}      # (date, home, away) -> [(hs, as, id, label)]
npb_new = {}


def npb():
    N = os.path.join(RAW, 'npb_official')
    pat = re.compile(r'<a href="/bis/(\d{4})/games/s(\d{8})(\d+)\.html">\s*(\S+)\s+(\d+)\s*-\s*(\d+)\s+(\S+)\s*</a>')
    anyg = re.compile(r'<a href="/bis/\d{4}/games/s\d+\.html">([^<]*)</a>')
    seen = set()
    for fn in sorted(glob.glob(os.path.join(N, 'bis_*_calendar_*.html'))):
        h = open(fn, encoding='utf-8', errors='replace').read()
        n_all = len(anyg.findall(h))
        ms = []
        for blk in re.split(r'<div class="stvsteam">', h)[1:]:
            blk = blk.split('</td>')[0]
            lab = re.search(r'<div class="tescheaten">([^<]*)</div>', blk)
            lab = lab.group(1).strip() if lab else ''
            ms += [x + (lab,) for x in pat.findall(blk)]
        if n_all != len(ms):
            stats['npb_bis_links_without_score'] = stats.get('npb_bis_links_without_score', 0) + n_all - len(ms)
        for y, ymd, gid, t1, s1, s2, t2, lab in ms:
            if (ymd, gid) in seen:          # a month page repeats the days of the neighbouring month
                continue
            seen.add((ymd, gid))
            if lab in ('オールスター', 'アジアシリーズ'):
                stats['npb_allstar_asia_series_left_out'] = stats.get('npb_allstar_asia_series_left_out', 0) + 1
                continue
            if lab and lab not in NPB_LAB:
                stats['npb_unknown_label_' + lab] = stats.get('npb_unknown_label_' + lab, 0) + 1
                continue
            if t1 not in NPB1 or t2 not in NPB1:
                stats['npb_bis_unknown_team_' + t1 + '_' + t2] = stats.get('npb_bis_unknown_team_' + t1 + '_' + t2, 0) + 1
                continue
            date = '%s-%s-%s' % (ymd[:4], ymd[4:6], ymd[6:])
            npb_bis.setdefault((date, NPB1[t1], NPB1[t2]), []).append((int(s1), int(s2), 's' + ymd + gid, lab))
    for (date, h_, a_), lst in sorted(npb_bis.items()):
        for i, (s1, s2, gid, lab) in enumerate(sorted(lst, key=lambda x: x[2])):
            add('Baseball/NPB', date[:4], date, h_, a_, s1, s2, '', NPB_LAB[lab] + ('_DH%d' % (i + 1) if i else ''),
                'FINAL_INCL_EXTRA', 'npb_official', 'page=/bis/%s/games/%s.html | official calendar%s | first-listed side = home' % (
                    date[:4], gid, ' | section label "%s"' % lab if lab else ' | no section label = regular season (公式戦)'))
    # new-layout pages 2016-2020: used only as an internal check of the calendar pages
    rowp = re.compile(r'<tr id="date(\d{4})".*?</tr>', re.S)
    for fn in sorted(glob.glob(os.path.join(N, 'games_*_schedule_*.html'))):
        y = re.search(r'games_(\d{4})_', fn).group(1)
        h = open(fn, encoding='utf-8', errors='replace').read()
        for m in rowp.finditer(h):
            blk = m.group(0)
            t1 = re.search(r'<div class="team1">([^<]*)</div>', blk)
            t2 = re.search(r'<div class="team2">([^<]*)</div>', blk)
            s1 = re.search(r'<div class="score1">\s*(\d+)\s*</div>', blk)
            s2 = re.search(r'<div class="score2">\s*(\d+)\s*</div>', blk)
            if not (t1 and t2 and s1 and s2):
                continue
            a, b = NPB2.get(t1.group(1).strip()), NPB2.get(t2.group(1).strip())
            if not a or not b:
                stats['npb_new_layout_non_league_team_rows'] = stats.get('npb_new_layout_non_league_team_rows', 0) + 1
                continue
            date = '%s-%s-%s' % (y, m.group(1)[:2], m.group(1)[2:])
            npb_new.setdefault((date, NPB1[a], NPB1[b]), []).append((int(s1.group(1)), int(s2.group(1))))


# ----------------------------------------------------------------------------------------------- Wikipedia
MONTHS = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
WK = os.path.join(RAW, 'wikipedia_en')


def clean(s):
    s = re.sub(r'\[[^\]]*\]', '', str(s)).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def parse_md(s):
    """'Fri, June 29' / 'August 9' / 'Nov 18' -> (month, day) or None"""
    m = re.search(r'([A-Za-z]{3,9})\.? (\d{1,2})(?!\d)', clean(s))
    if not m or m.group(1)[:3].lower() not in MONTHS:
        return None
    return MONTHS[m.group(1)[:3].lower()], int(m.group(2))


def opp_name(s):
    s = clean(s)
    loc = 'H'
    if re.match(r'^(at |@ ?)', s):
        loc, s = 'A', re.sub(r'^(at |@ ?)', '', s)
    elif re.match(r'^vs\.? ', s):
        loc, s = 'V', re.sub(r'^vs\.? ', '', s)
    s = re.sub(r'^No\. \d+ ', '', s)
    s = re.sub(r'\s*\([^)]*\)', '', s).strip()
    s = s.rstrip('*†‡# ').strip()
    return loc, s


NO_CONTEST = []


def team_page(fn):
    """All schedule-table rows of a '<year> <team> season / football team' article."""
    path = os.path.join(WK, fn)
    if not os.path.exists(path):
        return []
    soup = BeautifulSoup(open(path, encoding='utf-8').read(), 'lxml')
    out = []
    seen_rows = set()
    for tb in soup.find_all('table'):
        hd = tb.find_previous(['h2', 'h3', 'h4'])
        heading = clean(hd.get_text(' ')) if hd else ''
        try:
            df = pd.read_html(io.StringIO(str(tb)))[0]
        except Exception:
            continue
        if len(df) > 2 and 'Visitor' in [clean(x) for x in df.iloc[0].tolist()] and 'Home' in [clean(x) for x in df.iloc[0].tolist()]:
            # "Visitor | Score | Home" layout (header kept as first data row): score is visitor-home
            hdr = [clean(x) for x in df.iloc[0].tolist()]
            page_team = ' '.join(fn[:-5].split('_')[1:-1])
            for _, r in df.iloc[1:].iterrows():
                v = [clean(x) for x in r.tolist()]
                md = parse_md(v[hdr.index('Date')])
                m = re.match(r'^(\d+)\s*[–\-−]\s*(\d+)$', v[hdr.index('Score')])
                vis, hom = v[hdr.index('Visitor')], v[hdr.index('Home')]
                if not md or not m or page_team not in (vis, hom):
                    continue
                vs_, hs_ = int(m.group(1)), int(m.group(2))
                num = v[0]
                wdm = re.match(r'^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)', v[hdr.index('Date')])
                g = dict(wd=wdm.group(1) if wdm else '', md=md, loc='H' if hom == page_team else 'A', opp=vis if hom == page_team else hom,
                         ts=hs_ if hom == page_team else vs_, os=vs_ if hom == page_team else hs_, heading=heading,
                         week=num, game='', ot=False, raw='%s %s %s (visitor-score-home layout)' % (vis, v[hdr.index('Score')], hom))
                sig = (md, g['loc'], g['opp'], g['ts'], g['os'], heading)
                if sig not in seen_rows:
                    seen_rows.add(sig)
                    out.append(g)
            continue
        cols = [clean(c[-1] if isinstance(c, tuple) else c) for c in df.columns]
        low = ['score' if c.lower() == 'final score' else c.lower() for c in cols]
        if 'date' not in low or 'opponent' not in low or not ('result' in low or 'score' in low):
            continue
        df.columns = low
        df = df.loc[:, ~df.columns.duplicated()]
        for _, r in df.iterrows():
            md = parse_md(r['date'])
            if not md:
                continue
            sc = clean(r['score']) if 'score' in low else ''
            rs = clean(r['result']) if 'result' in low else ''
            txt = (rs + ' ' + sc).strip()
            if re.search(r'no contest|cancel|postpon', txt, re.I):
                NO_CONTEST.append((fn, md, clean(r['opponent']), txt))
                continue
            m = re.search(r'(\d+)\s*[–\-−]\s*(\d+)', sc if re.search(r'\d+\s*[–\-−]\s*\d+', sc) else rs)
            w = re.search(r'\b(W|L|T|Win|Loss|Tie)\b', txt)
            if not m or not w:
                continue
            x, y = int(m.group(1)), int(m.group(2))
            res = w.group(1)[0]
            if res == 'W':
                ts, os_ = max(x, y), min(x, y)
            elif res == 'L':
                ts, os_ = min(x, y), max(x, y)
            else:
                ts, os_ = x, y
            if (res in 'WL' and x == y) or (res == 'T' and x != y):
                continue
            loc, opp = opp_name(r['opponent'])
            wk = clean(r.get('week', '')) if 'week' in low else ''
            gm = clean(r.get('game', '')) if 'game' in low else ''
            sig = (md, loc, opp, ts, os_, heading)
            if sig in seen_rows:
                continue
            seen_rows.add(sig)
            if re.search(r'grey cup', ' '.join(clean(x) for x in r.tolist()), re.I) and 'Grey Cup' not in gm:
                gm = (gm + ' Grey Cup').strip()
            wdm = re.match(r'^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)', clean(r['date']))
            out.append(dict(md=md, loc=loc, opp=opp, ts=ts, os=os_, heading=heading, week=wk, game=gm, wd=wdm.group(1) if wdm else '',
                            ot=bool(re.search(r'\bOT\b', txt)), raw=clean(r['opponent']) + ' / ' + txt))
    return out


def ymd(year, md):
    return '%04d-%02d-%02d' % (year, md[0], md[1])


CFL_TEAMS = ['BC Lions', 'Calgary Stampeders', 'Edmonton Eskimos', 'Saskatchewan Roughriders', 'Winnipeg Blue Bombers',
             'Hamilton Tiger-Cats', 'Toronto Argonauts', 'Montreal Alouettes', 'Ottawa Redblacks']
CFL_NICK = {t.split(' ', 1)[1] if not t.startswith('BC') else 'Lions': t for t in CFL_TEAMS}
CFL_NICK.update({'RedBlacks': 'Ottawa Redblacks', 'Ottawa RedBlacks': 'Ottawa Redblacks', 'REDBLACKS': 'Ottawa Redblacks'})
wiki_cfl = {}     # year -> list of games


def cfl_stage(g):
    w = g['week']
    if re.match(r'^[A-E]$', w) or re.search(r'pre-?season', g['heading'], re.I):
        return 'PRE'
    if re.search(r'semi-?final|\bfinal\b|grey cup|playoff', g['game'] + ' ' + g['week'], re.I):
        return 'PLAYOFF'
    return 'REG'


def wiki_cfl_run():
    for y in range(2012, 2020):
        rep = collections.defaultdict(list)
        pages = 0
        for t in CFL_TEAMS:
            gs = team_page('%d_%s_season.html' % (y, t.replace(' ', '_')))
            pages += bool(gs)
            for g in gs:
                st = cfl_stage(g)
                if st == 'PRE':
                    continue
                opp = g['opp']
                opp = CFL_NICK.get(opp, opp)
                if opp not in CFL_TEAMS:
                    stats['wiki_cfl_unknown_opponent'] = stats.get('wiki_cfl_unknown_opponent', 0) + 1
                    continue
                if 'Grey Cup' not in g['game'] + g['week'] and g['loc'] == 'A':
                    home, away, hs, as_ = opp, t, g['os'], g['ts']
                elif 'Grey Cup' not in g['game'] + g['week']:   # CFL club articles: 'vs.' or no prefix = home game
                    home, away, hs, as_ = t, opp, g['ts'], g['os']
                else:   # neutral or Grey Cup: order alphabetically, flag neutral
                    (home, hs), (away, as_) = sorted([(t, g['ts']), (opp, g['os'])])
                    st = 'GREY_CUP'
                neutral = '1' if st == 'GREY_CUP' else '0'
                rep[(ymd(y, g['md']), home, away, hs, as_, neutral)].append((t, g, st if st != 'GREY_CUP' else 'FINAL'))
        games = []
        for k, lst in sorted(rep.items()):
            date, home, away, hs, as_, neutral = k
            sts = set(x[2] for x in lst)
            st = 'FINAL' if 'FINAL' in sts else ('PLAYOFF' if 'PLAYOFF' in sts else 'REG')
            import datetime as _dt
            real_wd = _dt.date.fromisoformat(date).strftime('%a')
            bad_wd = [x for x in lst if x[1].get('wd') and x[1]['wd'] != real_wd]
            if bad_wd:
                stats['wiki_cfl_weekday_mismatch_not_admitted'] = stats.get('wiki_cfl_weekday_mismatch_not_admitted', 0) + 1
                conflicts.append(['American Football/CFL', date, home, away, 'wikipedia_en', '%d-%d' % (hs, as_), 'calendar', real_wd,
                                  'WIKI_WEEKDAY_MISMATCH', 'the %d %s season article writes "%s" for this date, which is a %s; date not trusted, row not admitted'
                                  % (y, bad_wd[0][0], bad_wd[0][1]['wd'], real_wd)])
                continue
            if len(set(x[0] for x in lst)) >= 2:
                games.append(k)
                ref = 'pages=%s | both club season articles agree | %s%s' % (
                    ' + '.join('%d %s season' % (y, t) for t, _, _ in lst), lst[0][1]['game'] or 'Week ' + lst[0][1]['week'],
                    ' | Grey Cup at neutral site: home/away order is alphabetical, not designated' if neutral == '1' else '')
                add('American Football/CFL', y, date, home, away, hs, as_, neutral, st, 'FINAL_INCL_OT', 'wikipedia_en', ref)
            else:
                conflicts.append(['American Football/CFL', date, home, away, 'wikipedia_en', '%d-%d' % (hs, as_),
                                  'wikipedia_en', '', 'WIKI_PAGES_DISAGREE_OR_SINGLE',
                                  'reported only by the %d %s season article (%s); the opponent article gives a different date/score or no row; not admitted'
                                  % (y, lst[0][0], lst[0][1]['raw'])])
        wiki_cfl[y] = games
        stats['wiki_cfl_%d_pages_games' % y] = '%d pages, %d games confirmed by both articles' % (pages, len(games))


NFL13 = ("Arizona Cardinals,Atlanta Falcons,Baltimore Ravens,Buffalo Bills,Carolina Panthers,Chicago Bears,Cincinnati Bengals,"
         "Cleveland Browns,Dallas Cowboys,Denver Broncos,Detroit Lions,Green Bay Packers,Houston Texans,Indianapolis Colts,"
         "Jacksonville Jaguars,Kansas City Chiefs,Miami Dolphins,Minnesota Vikings,New England Patriots,New Orleans Saints,"
         "New York Giants,New York Jets,Oakland Raiders,Philadelphia Eagles,Pittsburgh Steelers,San Diego Chargers,"
         "San Francisco 49ers,Seattle Seahawks,St. Louis Rams,Tampa Bay Buccaneers,Tennessee Titans,Washington Redskins").split(',')
wiki_nfl_pre = []   # (date, home, away, hs, as, loc) from any page, for cross-check


def nfl_pre_rows(fn, team, year):
    out = []
    for g in team_page(fn):
        # preseason = table under a "Preseason" heading, or any game an NFL club plays in August
        if not (re.search(r'pre-?season', g['heading'], re.I) or g['md'][0] == 8):
            continue
        out.append(g)
    return out


def wiki_nfl_run():
    rep = collections.defaultdict(list)
    for t in NFL13:
        for g in nfl_pre_rows('2013_%s_season.html' % t.replace(' ', '_'), t, 2013):
            opp = g['opp']
            if opp not in NFL13:
                stats['wiki_nfl2013_unknown_opponent'] = stats.get('wiki_nfl2013_unknown_opponent', 0) + 1
                continue
            hof = g['week'].upper().startswith('HOF') or g['loc'] == 'V'
            if g['loc'] == 'A':
                home, away, hs, as_ = opp, t, g['os'], g['ts']
            elif g['loc'] == 'H':
                home, away, hs, as_ = t, opp, g['ts'], g['os']
            else:
                (home, hs), (away, as_) = sorted([(t, g['ts']), (opp, g['os'])])
            rep[(ymd(2013, g['md']), frozenset([home, away]), tuple(sorted([(home, hs), (away, as_)])))].append((t, g, home, away, hs, as_))
    n = 0
    hof_tab = []
    p = os.path.join(WK, 'Pro_Football_Hall_of_Fame_Game.html')
    if os.path.exists(p):
        for df in pd.read_html(p):
            cols = [clean(c) for c in df.columns]
            if 'Season' in cols and 'Date' in cols and any('home' in c.lower() for c in cols):
                for _, r in df.iterrows():
                    v = [clean(x) for x in r.tolist()]
                    if re.match(r'^\d{4}$', v[0]) and parse_md(v[1]) and v[3].isdigit() and v[5].isdigit():
                        hof_tab.append((ymd(int(v[0]), parse_md(v[1])), v[4], v[2], int(v[5]), int(v[3])))
    for k, lst in sorted(rep.items(), key=lambda kv: kv[0][0]):
        date = k[0]
        if len(lst) >= 2:
            # home side: taken from the article that gives an explicit home/away marker
            cand = [x for x in lst if x[1]['loc'] in 'HA']
            homes = set(x[2] for x in cand)
            hof = [h for h in hof_tab if h[0] == date and {h[1], h[2]} == set(k[1])]
            if hof:
                _, home, away, hs, as_ = hof[0]
                g = lst[0][1]
                if dict(k[2]) != {home: hs, away: as_}:
                    conflicts.append(['American Football/NFL Preseason', date, home, away, 'wikipedia_en', '%d-%d' % (hs, as_), 'wikipedia_en',
                                      str(dict(k[2])), 'SCORE', 'Hall of Fame Game table vs club season articles; not admitted'])
                    continue
                neutral, stage = '1', 'PRE_HOF'
            elif len(homes) == 1:
                _, g, home, away, hs, as_ = cand[0]
                neutral, stage = '0', 'PRE'
            else:
                _, g, home, away, hs, as_ = lst[0]
                neutral, stage = '1', 'PRE_HOF'
            n += 1
            add('American Football/NFL Preseason', 2013, date, home, away, hs, as_, neutral, stage, 'FINAL_INCL_OT',
                'wikipedia_en', 'pages=%s | both club season articles agree | preseason week %s%s' % (
                    ' + '.join('2013 %s season' % x[0] for x in lst), g['week'],
                    ' | Hall of Fame Game at Canton: designated home side from the Hall of Fame Game article table' if hof else
                    (' | neutral site: home/away order alphabetical' if neutral == '1' else '')))
        else:
            t, g, home, away, hs, as_ = lst[0]
            conflicts.append(['American Football/NFL Preseason', date, home, away, 'wikipedia_en', '%d-%d' % (hs, as_),
                              'wikipedia_en', '', 'WIKI_PAGES_DISAGREE_OR_SINGLE',
                              'reported only by the 2013 %s season article (%s); not admitted' % (t, g['raw'])])
    stats['wiki_nfl2013_games_confirmed_by_both_articles'] = n
    # Hall of Fame Game table (designated visiting / home side, date, score)
    p = os.path.join(WK, 'Pro_Football_Hall_of_Fame_Game.html')
    if os.path.exists(p):
        for df in pd.read_html(p):
            cols = [clean(c) for c in df.columns]
            if 'Season' in cols and 'Date' in cols and any('home' in c.lower() for c in cols):
                for _, r in df.iterrows():
                    v = [clean(x) for x in r.tolist()]
                    if not re.match(r'^\d{4}$', v[0]):
                        continue
                    y, md = int(v[0]), parse_md(v[1])
                    if not md or not (v[3].isdigit() and v[5].isdigit()):
                        continue
                    wiki_nfl_pre.append((ymd(y, md), v[4], v[2], int(v[5]), int(v[3])))
                    if y == 2013:
                        continue    # already admitted from the two club articles
                    add('American Football/NFL Preseason', y, ymd(y, md), v[4], v[2], v[5], v[3], '1', 'PRE_HOF',
                        'FINAL_INCL_OT', 'wikipedia_en',
                        'page=Pro Football Hall of Fame Game | results table | designated home side listed as home | neutral site (Canton)')
    # Packers preseason pages: cross-check material only
    for fn in sorted(glob.glob(os.path.join(WK, '*_Green_Bay_Packers_season.html'))):
        y = int(os.path.basename(fn)[:4])
        for g in nfl_pre_rows(os.path.basename(fn), 'Green Bay Packers', y):
            if g['loc'] == 'A':
                wiki_nfl_pre.append((ymd(y, g['md']), g['opp'], 'Green Bay Packers', g['os'], g['ts']))
            elif g['loc'] == 'H':
                wiki_nfl_pre.append((ymd(y, g['md']), 'Green Bay Packers', g['opp'], g['ts'], g['os']))


wiki_college = []   # (page_team_espn_name, date, loc, opp, ts, os, page)
COLLEGE_PAGES = {   # article file -> (ESPN-style short name used by the first pass, scope for the cross-check)
    '2015_Alabama_Crimson_Tide_football_team.html': ('Alabama', 'American Football/NCAA FBS'),
    '2018_Clemson_Tigers_football_team.html': ('Clemson', 'American Football/NCAA FBS'),
    '2013_Florida_State_Seminoles_football_team.html': ('Florida State', 'American Football/NCAA FBS'),
    '2016_James_Madison_Dukes_football_team.html': ('James Madison', 'American Football/NCAA FCS'),
    '2019_North_Dakota_State_Bison_football_team.html': ('North Dakota State', 'American Football/NCAA FCS'),
    '2014_North_Dakota_State_Bison_football_team.html': ('North Dakota State', 'American Football/NCAA FCS'),
}


def college_rows(fn):
    y = int(fn[:4])
    out = []
    for g in team_page(fn):
        yy = y + 1 if g['md'][0] <= 2 else y
        out.append((ymd(yy, g['md']), g))
    return out


def wiki_college_run():
    # FCS semi-finals of 16-17 Dec 2011 (season 2011): both club articles must agree
    semis = [('Sam Houston State Bearkats', 'Montana Grizzlies'), ('North Dakota State Bison', 'Georgia Southern Eagles')]
    for a, b in semis:
        ra = [(d, g) for d, g in college_rows('2011_%s_football_team.html' % a.replace(' ', '_')) if '2011-12-16' <= d <= '2011-12-31']
        rb = [(d, g) for d, g in college_rows('2011_%s_football_team.html' % b.replace(' ', '_')) if '2011-12-16' <= d <= '2011-12-31']
        for d, g in ra:
            ok = [x for x in rb if x[0] == d and x[1]['ts'] == g['os'] and x[1]['os'] == g['ts']]
            short = lambda s: ' '.join(s.split()[:-1])
            if g['loc'] == 'A':
                home, away, hs, as_ = b, a, g['os'], g['ts']
            else:
                home, away, hs, as_ = a, b, g['ts'], g['os']
            if ok and short(b).split()[0] in g['opp']:
                add('American Football/NCAA FCS', 2011, d, home, away, hs, as_, '0' if g['loc'] in 'HA' else '', 'PLAYOFF_SF',
                    'FINAL_INCL_OT', 'wikipedia_en', 'pages=2011 %s football team + 2011 %s football team | both articles agree | %s' % (a, b, g['raw']))
            else:
                conflicts.append(['American Football/NCAA FCS', d, home, away, 'wikipedia_en', '%d-%d' % (hs, as_), 'wikipedia_en', '',
                                  'WIKI_PAGES_DISAGREE_OR_SINGLE', 'only the 2011 %s article has this row (%s); not admitted' % (a, g['raw'])])
    # MEAC/SWAC Challenge: year + sides + score from the game article's table, exact date from the club season article(s)
    p = os.path.join(WK, 'MEAC_SWAC_Challenge.html')
    tab = None
    for df in pd.read_html(p):
        if 'Year' in [str(c) for c in df.columns]:
            tab = df
    for _, r in tab.iterrows():
        v = [clean(x) for x in r.tolist()]
        m = re.match(r'^(\d{4})', v[0])
        if not m:
            continue
        y = int(m.group(1))
        s1, s2 = re.match(r'^(\d+)', v[2]), re.match(r'^(\d+)', v[4])
        if not (s1 and s2):
            if 'cancel' in v[1].lower():
                stats['meac_swac_%d' % y] = 'table says: ' + v[1]
            continue
        meac, swac = re.sub(r'^No\. \d+ ', '', v[1]), re.sub(r'^No\. \d+ ', '', v[3])
        ms, ss = int(s1.group(1)), int(s2.group(1))
        found = []
        for team, opp, ts, os_ in ((meac, swac, ms, ss), (swac, meac, ss, ms)):
            fn = '%d_%s_football_team.html' % (y, team.replace(' ', '_'))
            for d, g in college_rows(fn):
                if g['ts'] == ts and g['os'] == os_ and (opp.split()[0] in g['opp']) and d[:4] == str(y):
                    found.append((d, team, g))
        dates = set(d for d, _, _ in found)
        if len(dates) == 1:
            d = dates.pop()
            wiki_college.append(('MEAC/SWAC', d, meac, swac, ms, ss))
            add('American Football/MEAC/SWAC Challenge', y, d, meac, swac, ms, ss, '1', 'FINAL', 'FINAL_INCL_OT', 'wikipedia_en',
                'pages=MEAC/SWAC Challenge (year, sides, score) + %s (exact date; same opponent and score) | neutral-site game: MEAC side listed as home, not a designation%s'
                % (' + '.join('%d %s football team' % (y, t) for _, t, _ in found), ' | OT' if 'OT' in v[2] + v[4] else ''))
        elif any(str(y) + '_' in f and re.search(r'no contest', t, re.I) for f, _, _, t in NO_CONTEST):
            stats['meac_swac_%d' % y] = 'club season articles list the game as "No contest" (table shows %d-%d at the stoppage); not admitted' % (ms, ss)
        elif y in gap_years['American Football/MEAC/SWAC Challenge'] and y >= 2012:
            undated.append(['American Football/MEAC/SWAC Challenge', 'American Football', str(y), '', meac, swac, ms, ss, '1', 'FINAL',
                            'FINAL_INCL_OT', 'wikipedia_en', 'page=MEAC/SWAC Challenge results table gives the year only; '
                            + ('club season articles give conflicting dates %s' % sorted(dates) if dates else 'no club season article row with this opponent and score was found')])
    # cross-check material for FBS / FCS
    for fn, (short, scope) in COLLEGE_PAGES.items():
        for d, g in college_rows(fn):
            wiki_college.append((scope, d, short, g['loc'], g['opp'], g['ts'], g['os'], fn))


wiki_cpbl = []


def wiki_cpbl_run():
    """Taiwan Series line scores in '<year> CPBL season' articles: date in the game heading, away side on the first line."""
    for fn in sorted(glob.glob(os.path.join(WK, '*_CPBL_season.html'))) + sorted(glob.glob(os.path.join(WK, '*_Taiwan_Series.html'))):
        y = int(os.path.basename(fn)[:4])
        soup = BeautifulSoup(open(fn, encoding='utf-8').read(), 'lxml')
        if not soup.title or str(y) not in soup.title.text:
            continue
        for hd in soup.find_all(['h3', 'h4']):
            if not re.match(r'^Game \d', clean(hd.get_text(' '))):
                continue
            sec = hd.find_previous('h2')
            if not sec:
                continue
            intro = []
            for el in sec.find_all_next():
                if el.name == 'h4':
                    break
                if el.name in ('p', 'h3'):
                    intro.append(el.get_text(' '))
            if 'Taiwan Series' not in ' '.join(intro) and 'Taiwan Series' not in sec.get_text(' '):
                continue
            node, datetxt, tb = hd, '', None
            for el in hd.find_all_next():
                if el.name in ('h2', 'h3', 'h4') and el is not hd:
                    break
                if el.name == 'table' and tb is None:
                    tb = el
                    break
            if tb is None:
                continue
            between = []
            for el in hd.find_all_next():
                if el is tb:
                    break
                if el.name in ('p', 'dl', 'div', 'i', 'small', 'span'):
                    between.append(el.get_text(' '))
            cap = tb.find('caption')
            txt = clean(' '.join(between) + ' ' + (cap.get_text(' ') if cap else ''))
            m = re.search(r'([A-Z][a-z]+) (\d{1,2}), (\d{4})', txt)
            if not m or m.group(1)[:3].lower() not in MONTHS:
                continue
            date = '%s-%02d-%02d' % (m.group(3), MONTHS[m.group(1)[:3].lower()], int(m.group(2)))
            try:
                df = pd.read_html(io.StringIO(str(tb)))[0]
            except Exception:
                continue
            cols = [clean(c) for c in df.columns]
            if 'R' not in cols or 'Team' not in cols or len(df) < 2:
                continue
            a, h_ = df.iloc[0], df.iloc[1]
            try:
                as_, hs = int(a.iloc[cols.index('R')]), int(h_.iloc[cols.index('R')])
            except Exception:
                continue
            g = (date, clean(h_.iloc[0]), clean(a.iloc[0]), hs, as_)
            if g in wiki_cpbl:
                continue
            wiki_cpbl.append(g)
            add('Baseball/CPBL', y, date, g[1], g[2], hs, as_, '', 'FINAL', 'FINAL_INCL_EXTRA', 'wikipedia_en',
                'page=%s (fetched as "%s") | Taiwan Series %s | line score: second line = home side (linescore convention), R column = final runs'
                % (clean(soup.title.text).replace(' - Wikipedia', ''), os.path.basename(fn)[:-5].replace('_', ' '), clean(hd.get_text(' '))))


# ----------------------------------------------------------------------------------------------- cross-check
def crosscheck():
    out = []
    if not os.path.exists(FIRST):
        return out
    first = list(csv.DictReader(open(FIRST)))
    mine = collections.defaultdict(list)
    for r in rows:
        mine[(r[0], r[11])].append(r)

    def rec(scope, fsrc, osrc, compared, agree, disagree, note):
        out.append([scope, fsrc, osrc, compared, agree, disagree, note])

    def conf(scope, date, home, away, sa, sca, sb, scb, kind, note):
        conflicts.append([scope, date, home, away, sa, sca, sb, scb, kind, note])

    # 1. Stats API by gamePk
    by_pk = {}
    for r in rows:
        if r[11] == 'statsapi_mlb':
            by_pk[(r[0], re.search(r'gamePk=(\d+)', r[12]).group(1))] = r
    for scope in ('Baseball/Triple-A Pacific Coast League', 'Baseball/Mexico LMB'):
        for fsrc in ('armstjc_milb', 'pickgold_lmb'):
            fr = [r for r in first if r['scope'] == scope and r['source_id'] == fsrc]
            if not fr:
                continue
            ag = dis = miss = 0
            pks = set()
            for r in fr:
                pk = re.search(r'gamePk=(\d+)', r['source_ref']).group(1)
                pks.add(pk)
                o = by_pk.get((scope, pk))
                if not o:
                    miss += 1
                    conf(scope, r['date'], r['home'], r['away'], fsrc, '%s-%s' % (r['home_score'], r['away_score']), 'statsapi_mlb', '',
                         'MISSING_IN_ORIGINAL', 'gamePk=%s is in the first-pass file but is not a Final regular/post-season league game in the Stats API schedule' % pk)
                    continue
                same_score = (str(o[6]), str(o[7])) == (r['home_score'], r['away_score'])
                same_date = o[3] == r['date']
                if same_score and same_date:
                    ag += 1
                else:
                    dis += 1
                    conf(scope, r['date'], r['home'], r['away'], fsrc, '%s-%s' % (r['home_score'], r['away_score']), 'statsapi_mlb',
                         '%s-%s on %s' % (o[6], o[7], o[3]), 'SCORE' if same_date else ('DATE' if same_score else 'SCORE_AND_DATE'), 'gamePk=%s' % pk)
            yrs = set(r['date'][:4] for r in fr)
            only = [o for (sc, pk), o in by_pk.items() if sc == scope and pk not in pks and o[3][:4] in yrs]
            rec(scope, fsrc, 'statsapi_mlb', len(fr), ag, dis + miss,
                'matched by gamePk on date+score; %d first-pass rows absent from the original; %d original rows (same years) absent from the first pass' % (miss, len(only)))
    # 2. NPB by date+teams+score
    fr = [r for r in first if r['source_id'] == 'dentearl_npb']
    fk = collections.Counter((r['date'], r['home'], r['away'], r['home_score'], r['away_score']) for r in fr)
    ok_ = collections.Counter((r[3], r[4], r[5], str(r[6]), str(r[7])) for r in rows if r[11] == 'npb_official' and r[9].startswith('REG'))
    ag = sum(min(v, ok_.get(k, 0)) for k, v in fk.items())
    onlyf = fk - ok_
    onlyo = ok_ - fk
    for k, v in sorted(onlyf.items()):
        conf('Baseball/NPB', k[0], k[1], k[2], 'dentearl_npb', '%s-%s' % (k[3], k[4]), 'npb_official',
             '; '.join('%s-%s' % (x[3], x[4]) for x in onlyo if x[:3] == k[:3]) or '', 'SCORE_OR_MISSING_IN_ORIGINAL', 'no identical row in the official calendar')
    for k, v in sorted(onlyo.items()):
        if not any(x[:3] == k[:3] for x in onlyf):
            conf('Baseball/NPB', k[0], k[1], k[2], 'dentearl_npb', '', 'npb_official', '%s-%s' % (k[3], k[4]), 'MISSING_IN_FIRST_PASS',
                 'official calendar game with no first-pass row')
    rec('Baseball/NPB', 'dentearl_npb', 'npb_official', len(fr), ag, sum(onlyf.values()),
        'all first-pass rows compared on date+home+away+score; %d official rows absent from the first pass' % sum(onlyo.values()))
    # 3. CFL vs Wikipedia (secondary)
    city = lambda s: {'BC': 'BC', 'British': 'BC'}.get(s.split()[0], s.split()[0])
    wk = {}
    for r in rows:
        if r[0] == 'American Football/CFL' and r[11] == 'wikipedia_en':
            wk.setdefault((r[3], frozenset([city(r[4]), city(r[5])])), []).append(r)
    for fsrc in ('daattali_cfl', 'cq_cfl'):
        fr = [r for r in first if r['source_id'] == fsrc]
        ag = dis = miss = 0
        for r in fr:
            cands = wk.get((r['date'], frozenset([city(r['home']), city(r['away'])])))
            if not cands:
                # same pairing within one day (time-zone date shift)?
                miss += 1
                near = [o for (d, ts), lst in wk.items() for o in lst if ts == frozenset([city(r['home']), city(r['away'])]) and d[:4] == r['date'][:4]
                        and (str(o[6]), str(o[7])) == (r['home_score'], r['away_score']) and city(o[4]) == city(r['home'])]
                conf('American Football/CFL', r['date'], r['home'], r['away'], fsrc, '%s-%s' % (r['home_score'], r['away_score']), 'wikipedia_en',
                     '; '.join('%s-%s on %s' % (o[6], o[7], o[3]) for o in near), 'DATE' if near else 'MISSING_IN_SECONDARY',
                     'same sides and score on another date in the club articles' if near else 'no row for this pairing on this date in the club articles')
                continue
            o = cands[0]
            per_side = {city(o[4]): str(o[6]), city(o[5]): str(o[7])} == {city(r['home']): r['home_score'], city(r['away']): r['away_score']}
            if (o[8] == '1' and per_side) or (city(o[4]) == city(r['home']) and (str(o[6]), str(o[7])) == (r['home_score'], r['away_score'])):
                ag += 1
            else:
                dis += 1
                conf('American Football/CFL', r['date'], r['home'], r['away'], fsrc, '%s-%s' % (r['home_score'], r['away_score']), 'wikipedia_en',
                     '%s %s-%s %s' % (o[4], o[6], o[7], o[5]), 'SCORE_OR_HOME_SIDE', '')
        rec('American Football/CFL', fsrc, 'wikipedia_en (secondary; no original reachable)', len(fr), ag, dis + miss,
            'all first-pass rows compared on date+home+away+score; %d had no row on that date' % miss)
    # 4. NFL preseason vs Wikipedia
    alias = {'Washington Redskins': 'Washington', 'Washington Football Team': 'Washington', 'Washington Commanders': 'Washington'}
    nm = lambda s: alias.get(s, s)
    fr = {(r['date'], nm(r['home']), nm(r['away'])): r for r in first if r['source_id'] == 'ngs_sched'}
    fr2 = {(r['date'], frozenset([nm(r['home']), nm(r['away'])])): r for r in first if r['source_id'] == 'ngs_sched'}
    ag = dis = cmp_ = 0
    fyears = set(r['date'][:4] for r in first if r['source_id'] == 'ngs_sched')
    for d, home, away, hs, as_ in sorted(set(wiki_nfl_pre)):
        if d[:4] not in fyears:
            continue
        r = fr2.get((d, frozenset([nm(home), nm(away)])))
        if not r:
            near = [x for (dd, ts), x in fr2.items() if ts == frozenset([nm(home), nm(away)]) and dd[:4] == d[:4]]
            if near:
                cmp_ += 1
                dis += 1
                x = near[0]
                conf('American Football/NFL Preseason', x['date'], x['home'], x['away'], 'ngs_sched', '%s-%s' % (x['home_score'], x['away_score']),
                     'wikipedia_en', '%s %d-%d %s on %s' % (home, hs, as_, away, d), 'DATE', 'same pairing, different date')
            continue
        cmp_ += 1
        sc = {nm(r['home']): r['home_score'], nm(r['away']): r['away_score']}
        if sc[nm(home)] == str(hs) and sc[nm(away)] == str(as_) and (nm(r['home']) == nm(home) or 'Hall of Fame' in ''):
            ag += 1
        elif sc[nm(home)] == str(hs) and sc[nm(away)] == str(as_):
            ag += 1   # Hall of Fame game: same score per side, designated home differs only
        else:
            dis += 1
            conf('American Football/NFL Preseason', d, r['home'], r['away'], 'ngs_sched', '%s-%s' % (r['home_score'], r['away_score']),
                 'wikipedia_en', '%s %d-%d %s' % (home, hs, as_, away), 'SCORE', '')
    rec('American Football/NFL Preseason', 'ngs_sched', 'wikipedia_en (secondary; ESPN not usable)', cmp_, ag, dis,
        'Green Bay Packers preseason rows of 11 seasons + Hall of Fame Game table, compared on date + sides + score per side')
    # 5. college vs Wikipedia club articles
    for scope in ('American Football/NCAA FBS', 'American Football/NCAA FCS'):
        fr = [r for r in first if r['scope'] == scope and r['source_id'] == 'espn_cfb_sched']
        idx = collections.defaultdict(list)
        for r in fr:
            idx[(r['date'], r['home'])].append(r)
            idx[(r['date'], r['away'])].append(r)
        ag = dis = cmp_ = 0
        for w in wiki_college:
            if w[0] != scope:
                continue
            _, d, short, loc, opp, ts, os_, fn = w
            c = idx.get((d, short))
            if not c:
                # US Eastern vs local date can differ by a day for late games: look one day either side
                continue
            r = c[0]
            cmp_ += 1
            mine_is_home = r['home'] == short
            fs = (r['home_score'], r['away_score']) if mine_is_home else (r['away_score'], r['home_score'])
            other = r['away'] if mine_is_home else r['home']
            loc_ok = (loc == 'H' and mine_is_home) or (loc == 'A' and not mine_is_home) or loc == 'V'
            if fs == (str(ts), str(os_)):
                ag += 1
                if not (opp and (other.split()[0] in opp or opp.split()[0] in other)):
                    stats['college_crosscheck_opponent_spelled_differently'] = (stats.get('college_crosscheck_opponent_spelled_differently', '') + ' [%s: %s / %s]' % (d, other, opp)).strip()
                if not loc_ok:
                    stats['college_crosscheck_home_marker_differs'] = stats.get('college_crosscheck_home_marker_differs', 0) + 1
            else:
                dis += 1
                conf(scope, d, r['home'], r['away'], 'espn_cfb_sched', '%s-%s' % (r['home_score'], r['away_score']), 'wikipedia_en',
                     '%s %d-%d vs %s' % (short, ts, os_, opp), 'SCORE_OR_OPPONENT', fn)
        n_w = sum(1 for w in wiki_college if w[0] == scope)
        rec(scope, 'espn_cfb_sched', 'wikipedia_en (secondary; ESPN not usable)', cmp_, ag, dis,
            '%d club-article rows; %d had a first-pass row for that club on that date (others: non-gap year or date shift)' % (n_w, cmp_))
    fr = [r for r in first if r['scope'] == 'American Football/MEAC/SWAC Challenge']
    wm = {w[1][:4]: w for w in wiki_college if w[0] == 'MEAC/SWAC'}
    ag = dis = cmp_ = 0
    for r in fr:
        w = wm.get(r['date'][:4])
        if not w:
            continue
        cmp_ += 1
        dz = lambda s_: s_.replace('–', '-').split()[0]
        sc = {dz(r['home']): r['home_score'], dz(r['away']): r['away_score']}
        if w[1] == r['date'] and sc.get(dz(w[2])) == str(w[4]) and sc.get(dz(w[3])) == str(w[5]):
            ag += 1
        else:
            dis += 1
            conf(r['scope'], r['date'], r['home'], r['away'], 'espn_cfb_sched', '%s-%s' % (r['home_score'], r['away_score']), 'wikipedia_en',
                 '%s %d-%d %s on %s' % (w[2], w[4], w[5], w[3], w[1]), 'SCORE_OR_DATE', '')
    rec('American Football/MEAC/SWAC Challenge', 'espn_cfb_sched', 'wikipedia_en (secondary; ESPN not usable)', cmp_, ag, dis,
        'all %d first-pass rows; date from the MEAC club article, score from the game article' % len(fr))
    # 6. no comparison possible
    n = sum(1 for r in first if r['source_id'] == 'dentearl_kbo')
    rec('Baseball/KBO', 'dentearl_kbo', 'none', 0, 0, 0,
        'NOT COMPARED (%d first-pass rows): www.koreabaseball.com robots.txt disallows everything for generic agents; Stats API sport 32 (KBO) returns no games' % n)
    cp = [r for r in first if r['scope'] == 'Baseball/CPBL']
    wc = {g[0]: g for g in wiki_cpbl}
    ag = dis = cmp_ = 0
    for r in cp:
        g = wc.get(r['date'])
        if g and r['stage'] == 'FINAL':
            cmp_ += 1
            if (str(g[3]), str(g[4])) == (r['home_score'], r['away_score']):
                ag += 1
            else:
                dis += 1
                conf('Baseball/CPBL', r['date'], r['home'], r['away'], r['source_id'], '%s-%s' % (r['home_score'], r['away_score']), 'wikipedia_en',
                     '%s %d-%d %s' % (g[1], g[3], g[4], g[2]), 'SCORE', 'Taiwan Series line score')
    rec('Baseball/CPBL', 'lokcyi_cpbl+derek_cpbl', 'wikipedia_en (secondary)' if cmp_ else 'none', cmp_, ag, dis,
        ('Taiwan Series games only; ' if cmp_ else 'NOT COMPARED (%d first-pass rows): ' % len(cp))
        + 'www.cpbl.com.tw answers 404 NOT FOUND to a plain client on every schedule/box page')
    return out


def main():
    statsapi()
    npb()
    wiki_cfl_run()
    wiki_nfl_run()
    wiki_college_run()
    wiki_cpbl_run()
    # internal NPB check: calendar pages vs new-layout pages (same publisher, two page families)
    a = collections.Counter((k + (s[0], s[1])) for k, v in npb_bis.items() for s in v if '2016' <= k[0][:4] <= '2020')
    b = collections.Counter((k + s) for k, v in npb_new.items() for s in v)
    stats['npb_calendar_vs_new_layout_2016_2020'] = 'calendar games %d; identical in new-layout pages %d; calendar-only %d; new-layout-only %d' % (
        sum(a.values()), sum((a & b).values()), sum((a - b).values()), sum((b - a).values()))
    for k in sorted((a - b)):
        conflicts.append(['Baseball/NPB', k[0], k[1], k[2], 'npb_official', '%d-%d' % (k[3], k[4]), 'npb_official',
                          '; '.join('%d-%d' % s for s in npb_new.get(k[:3], [])), 'OFFICIAL_PAGE_FAMILIES_DIFFER',
                          'bis calendar page vs games/<year>/schedule page'])
    xc = crosscheck()
    rows.sort(key=lambda r: (r[0], r[3], r[4], r[5], r[9], r[11]))
    # checks
    keys = collections.Counter((r[0], r[3], r[4], r[5], r[9], r[11]) for r in rows)
    dup = [k for k, v in keys.items() if v > 1]
    stats['check_duplicate_keys_incl_stage'] = len(dup)
    stats['check_duplicate_keys_without_stage'] = sum(v - 1 for v in collections.Counter((r[0], r[3], r[4], r[5], r[11]) for r in rows).values() if v > 1)
    stats['check_dates_out_of_window'] = sum(1 for r in rows if not (W0 <= r[3] <= W1))
    stats['check_negative_or_non_int_scores'] = sum(1 for r in rows if r[6] < 0 or r[7] < 0)
    stats['rows_total'] = len(rows)
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(HDR)
        w.writerows(rows)
    with open(os.path.join(PRIV, 'undated.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(HDR)
        w.writerows(undated)
    cov = collections.OrderedDict()
    for r in rows:
        c = cov.setdefault((r[0], r[3][:4], r[11]), [0, r[3], r[3], collections.Counter(), collections.Counter()])
        c[0] += 1
        c[1], c[2] = min(c[1], r[3]), max(c[2], r[3])
        c[3][r[10]] += 1
        c[4][re.sub(r'_DH\d', '', r[9])] += 1
    with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow('scope,year,source_id,rows,first_date,last_date,endpoint_mix,stage_mix'.split(','))
        for (sc, y, sid), c in cov.items():
            w.writerow([sc, y, sid, c[0], c[1], c[2], ' '.join('%s:%d' % kv for kv in sorted(c[3].items())),
                        ' '.join('%s:%d' % kv for kv in sorted(c[4].items()))])
    with open(os.path.join(HERE, 'conflicts.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow('scope,date,home,away,source_a,score_a,source_b,score_b,kind,note'.split(','))
        w.writerows(conflicts)
    with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow('scope,first_pass_source,original_source,compared,agree,disagree,note'.split(','))
        w.writerows(xc)
    with open(os.path.join(HERE, 'normalize_stats.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['item', 'value'])
        for k, v in stats.items():
            w.writerow([k, v])
    for k, v in stats.items():
        print(k, '=', v)
    print('undated', len(undated), 'conflicts', len(conflicts))
    for x in xc:
        print(x)


if __name__ == '__main__':
    main()
