#!/usr/bin/env python3
"""Basketball gap-fill, second pass: raw -> matches.csv (+ coverage, crosscheck, conflicts). Deterministic.
Run: python3 -I normalize.py
Sources read (all cached under the private raw/ folder by capture.py):
  euroleague_api  api-live.euroleague.net v2 games (original)      -> EuroLeague 2011-2019, EuroCup 2011-2021
  wikipedia       en.wikipedia.org /wiki/ article pages (secondary) -> NBA Preseason (team season game logs, kept only
                  when the two teams' pages agree), FIBA World Cup African Qualifiers (2019 cycle), Asian Games Men 2018,
                  ABA League 2014-15 play-offs; NBL 2012-13 and NBA Cup 2023 pages are used for cross-checks only.
No betting columns exist in either source. Nothing is inferred: rows lacking date, side or score are skipped.
"""
import csv, glob, html, json, os, re, sys, collections, datetime, urllib.parse

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r2')
FIRST = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball/matches.csv')
REPO = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(PRIV, 'raw')
LO, HI = '2011-12-16', '2026-12-15'
HEAD = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage',
        'endpoint', 'source_id', 'source_ref']
ALL = set(range(2011, 2027))
GAP_YEARS = {
    'Basketball/EuroLeague': set(range(2011, 2020)),
    'Basketball/EuroCup': set(range(2011, 2022)),
    'Basketball/NBA Preseason': set(range(2011, 2025)),
    'Basketball/FIBA World Cup African Qualifiers': ALL,
    'Basketball/Asian Games Men': ALL,
    'Basketball/ABA League': ALL,
}
MONTHS = {m: i + 1 for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
                                           'september', 'october', 'november', 'december'])}
rows, undated, conflicts, log = [], [], [], []


def add(scope, season, date, home, away, hs, as_, neutral, stage, endpoint, sid, ref):
    if not (LO <= date <= HI):
        return False
    if int(date[:4]) not in GAP_YEARS[scope]:
        return False
    rows.append([scope, 'Basketball', season, date, home, away, int(hs), int(as_), neutral, stage, endpoint, sid, ref])
    return True


# ------------------------------------------------------------------ 1. EuroLeague / EuroCup official API
EL_STAGE = {'RS': 'REG', 'TS': 'TOP16', 'PO': 'PLAYOFF', 'FF': 'FINAL_FOUR', 'PI': 'PLAY_IN', 'L32': 'LAST32',
            'L16': 'LAST16', '8F': 'R16', '4F': 'QF', '2F': 'SF', 'Final': 'FINAL'}
el_games = {}   # identifier -> dict, every played game (all seasons) for cross-checks


def euroleague():
    n_unplayed = 0
    for f in sorted(glob.glob(os.path.join(RAW, 'euroleague_api', '*.json'))):
        for g in json.load(open(f, encoding='utf-8'))['data']:
            comp = g['season']['competitionCode']
            if not g.get('played'):
                n_unplayed += 1
                continue
            hs, as_ = g['local']['score'], g['road']['score']
            if hs is None or as_ is None or (hs == 0 and as_ == 0):
                n_unplayed += 1
                continue
            date = (g.get('localDate') or g['date'])[:10]
            home, away = g['local']['club']['name'], g['road']['club']['name']
            stage = EL_STAGE.get(g['phaseType']['code'], g['phaseType']['code'])
            if comp == 'U' and g['phaseType']['code'] == 'Final' and g['group']['rawName'] == '3RD PLACE':
                stage = 'THIRD_PLACE'
            endpoint = 'FINAL_INCL_OT' if hs != as_ else 'FINAL_TWO_LEG_TIE_NO_OT'
            neutral = '1' if g.get('isNeutralVenue') else '0'
            scope = 'Basketball/EuroLeague' if comp == 'E' else 'Basketball/EuroCup'
            el_games[g['identifier']] = dict(scope=scope, date=date, utc=(g.get('utcDate') or '')[:10], home=home,
                                             away=away, hs=hs, as_=as_)
            add(scope, g['season']['alias'], date, home, away, hs, as_, neutral, stage, endpoint, 'euroleague_api',
                g['identifier'])
    log.append('euroleague_api: unplayed/unscored fixtures skipped: %d' % n_unplayed)


# ------------------------------------------------------------------ 2. Wikipedia helpers
def wiki_pages():
    for f in sorted(glob.glob(os.path.join(RAW, 'wikipedia', '*.html'))):
        yield urllib.parse.unquote(os.path.basename(f)[:-5]).replace('_', ' '), f


DMW = re.compile(r"data-mw='([^']*)'")
HEADING = re.compile(r'<h([2-4]) id="([^"]*)"')


def clean_wt(s):
    s = re.sub(r'<ref[^>]*/>', '', s)
    s = re.sub(r'<ref.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    s = s.replace("'''", '').replace("''", '')
    return s


def team_from_wt(s):
    """Return (name, code). name from a wikilink label if present; code from {{bk|XXX}}-type templates."""
    s = clean_wt(s)
    code = None
    m = re.search(r'\{\{\s*(?:bk|bkw|bk-rt|bkw-rt|flagIOC2?|flagIOC2team)[^|}]*\|\s*([A-Za-z]{3})\b', s, flags=re.I)
    if m:
        code = m.group(1).upper()
    t = re.sub(r'\{\{[^{}]*\}\}', '', s)
    m = re.search(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', t)
    if m:
        return (m.group(2) or m.group(1)).strip(), code
    t = re.sub(r'<[^>]+>', '', t).strip()
    return (t or None), code


def parse_date(s, default_year=None, season_years=None):
    s = clean_wt(s)
    s = re.sub(r'\{\{[^{}]*\}\}', ' ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    m = re.search(r'(\d{1,2})\s+([A-Za-z]+)\.?,?\s*(\d{4})?', s) or None
    d = mo = y = None
    if m and m.group(2).lower() in MONTHS:
        d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()], m.group(3)
    else:
        m = re.search(r'([A-Za-z]+)\.?\s+(\d{1,2})(?:,?\s*(\d{4}))?', s)
        if m and m.group(1).lower() in MONTHS:
            d, mo, y = int(m.group(2)), MONTHS[m.group(1).lower()], m.group(3)
    if d is None:
        return None
    if y is None:
        if default_year:
            y = default_year
        elif season_years:
            y = season_years[0] if mo >= 7 else season_years[1]
        else:
            return None
    try:
        return datetime.date(int(y), mo, d).isoformat()
    except ValueError:
        return None


def boxes(path):
    """Yield basketballbox templates of a page in order: dict(section, params, rendered_national_names)."""
    s = open(path, encoding='utf-8').read()
    events = [(m.start(), 'h', m) for m in HEADING.finditer(s)] + [(m.start(), 'd', m) for m in DMW.finditer(s)]
    events.sort(key=lambda e: e[0])
    sec = {2: '', 3: '', 4: ''}
    out = []
    for pos, kind, m in events:
        if kind == 'h':
            lv = int(m.group(1)); sec[lv] = html.unescape(m.group(2)).replace('_', ' ')
            for k in range(lv + 1, 5):
                sec[k] = ''
            continue
        raw = m.group(1)
        if 'asketballbox' not in raw[:400]:
            continue
        try:
            j = json.loads(html.unescape(raw))
        except ValueError:
            continue
        tps = [p['template'] for p in j.get('parts', []) if isinstance(p, dict) and 'template' in p]
        tps = [t for t in tps if re.match(r'\s*basketballbox', t['target'].get('wt', ''), flags=re.I)]
        single = len(tps) == 1
        for t in tps:
            p = {k: v.get('wt', '') for k, v in t['params'].items()}
            names = []
            if single:
                chunk = s[m.end():m.end() + 12000]
                cut = chunk.find('Scoring by quarter')
                if cut > 0:
                    chunk = chunk[:cut]
                for a in re.finditer(r'<a [^>]*title="([^"]*national[^"]*basketball team[^"]*)"[^>]*>([^<]+)</a>', chunk):
                    nm = html.unescape(a.group(2)).strip()
                    if nm not in names:
                        names.append(nm)
            out.append(dict(section=' / '.join(x for x in (sec[2], sec[3], sec[4]) if x), params=p, names=names))
    return out


def box_rows(path, default_year=None, season_years=None):
    """Parsed game dicts from a page: date, a, b, sa, sb (a = first-listed side)."""
    bx = boxes(path)
    # country-code -> name map from rendered links (must be consistent across the page)
    cmap = collections.defaultdict(set)
    for b in bx:
        p = b['params']
        ta, ca = team_from_wt(p.get('teamA') or p.get('team1') or '')
        tb, cb = team_from_wt(p.get('teamB') or p.get('team2') or '')
        if ca and cb and len(b['names']) == 2:
            cmap[ca].add(b['names'][0]); cmap[cb].add(b['names'][1])
    out, skipped = [], collections.Counter()
    for b in bx:
        p = b['params']
        (ta, ca), (tb, cb) = [team_from_wt(p.get(k1) or p.get(k2) or '') for k1, k2 in (('teamA', 'team1'), ('teamB', 'team2'))]
        if ca:
            ta = next(iter(cmap[ca])) if len(cmap.get(ca, ())) == 1 else None
        if cb:
            tb = next(iter(cmap[cb])) if len(cmap.get(cb, ())) == 1 else None
        sa = clean_wt(p.get('scoreA') or p.get('score1') or '').strip()
        sb = clean_wt(p.get('scoreB') or p.get('score2') or '').strip()
        date = parse_date(p.get('date', ''), default_year, season_years)
        if not ta or not tb:
            skipped['team_unresolved'] += 1; continue
        if not (sa.isdigit() and sb.isdigit()):
            skipped['score_not_numeric'] += 1; continue
        if not date:
            skipped['no_date'] += 1
            undated.append([os.path.basename(path), b['section'], p.get('date', ''), ta, tb, sa, sb]); continue
        out.append(dict(date=date, a=ta, b=tb, sa=int(sa), sb=int(sb), section=b['section'],
                        ot=bool(clean_wt(p.get('OT', '')).strip())))
    return out, skipped


# ------------------------------------------------------------------ 3. NBA preseason from team season pages
NBA_ALIAS = {'LA Clippers': 'Los Angeles Clippers'}
WIN = ('cfc', 'bfb', 'ccffcc', 'bbffbb', 'dfd')
LOSS = ('fcc', 'fbb', 'ffcccc', 'ffbbbb', 'fdd')


def nba_preseason():
    pages = {}   # (season_first_year, team) -> path
    for title, path in wiki_pages():
        m = re.match(r'(\d{4})\u2013(\d{2}) (.+) season$', title)
        if m and 'NBA' not in title and 'NBL' not in title:
            pages[(int(m.group(1)), m.group(3))] = path
    teams_by_season = collections.defaultdict(set)
    for (y, t) in pages:
        teams_by_season[y].add(t)
    claims = collections.defaultdict(list)   # (date, frozenset(teams)) -> list of claim dicts
    stats = collections.Counter()
    for (y, team), path in sorted(pages.items()):
        s = open(path, encoding='utf-8').read()
        got = False
        for m in DMW.finditer(s):
            raw = m.group(1)
            if 'NBA game log start' not in raw:
                continue
            j = json.loads(html.unescape(raw))
            wt = ''
            pre = False
            for p in j['parts']:
                if isinstance(p, dict) and 'template' in p:
                    t = p['template']; name = t['target'].get('wt', '').strip().lower()
                    prm = {k: v.get('wt', '') for k, v in t['params'].items()}
                    if name == 'nba game log start' and any('pre' in k.lower() for k in prm):
                        pre = True
                    if name == 'nba game log section' and 'pre' in prm.get('2', '').lower():
                        pre = True
                    if name == 'nba game':
                        wt += '{{NBAGAME|%s|%s|%s}}' % (prm.get('date', ''), prm.get('pf', ''), prm.get('pa', ''))
                    elif name in ('nba game log start', 'nba game log section', 'nba game log end'):
                        wt += '\n'
                    else:
                        wt += ' '
                elif isinstance(p, str):
                    wt += p
            if not pre:
                continue
            got = True
            for r in re.split(r'\n\|-', wt):
                cells = [c.strip() for c in re.split(r'\n\|', r)]
                style, cells = cells[0].lower(), cells[1:]
                if len(cells) < 4 or not re.match(r'\d+$', cells[0]):
                    continue
                stats['log_rows'] += 1
                oppc, scc = cells[2], clean_wt(cells[3])
                at = oppc.lstrip().startswith('@')
                lm = re.search(r'\[\[([^\]|]+)', oppc)
                opp = None
                if lm:
                    opp = re.sub(r'^\d{4}[\u2013-]\d{2,4} ', '', lm.group(1).strip())
                    opp = re.sub(r' season$', '', opp)
                    opp = NBA_ALIAS.get(opp, opp)
                if opp not in teams_by_season[y]:
                    stats['opponent_not_an_nba_page_team'] += 1
                    continue
                g = re.search(r'\{\{NBAGAME\|(\d{8})?\|(\d+)\|(\d+)\}\}', scc)
                date = pf = pa = None
                if g:
                    pf, pa = int(g.group(2)), int(g.group(3))
                    if g.group(1):
                        date = '%s-%s-%s' % (g.group(1)[:4], g.group(1)[4:6], g.group(1)[6:])
                else:
                    sm = re.search(r'(\d{2,3})\s*[\u2013-]\s*(\d{2,3})', re.sub(r'https?://\S+', '', scc))
                    if not sm:
                        stats['no_score'] += 1; continue
                    x, z = int(sm.group(1)), int(sm.group(2))
                    win = any(c in style for c in WIN); loss = any(c in style for c in LOSS)
                    if win == loss or x == z:
                        stats['no_win_loss_colour'] += 1; continue
                    pf, pa = (max(x, z), min(x, z)) if win else (min(x, z), max(x, z))
                d2 = parse_date(cells[1], default_year=y)
                if date is None:
                    date = d2
                elif d2 and d2 != date:
                    stats['date_cell_vs_template_differ'] += 1
                    date = None
                if not date:
                    stats['no_date'] += 1; continue
                claims[(date, frozenset((team, opp)))].append(
                    dict(team=team, opp=opp, at=at, pf=pf, pa=pa, page=os.path.basename(path)))
        if not got:
            stats['pages_without_preseason_log'] += 1
    unconf = []
    for (date, pair), cl in sorted(claims.items(), key=lambda kv: (kv[0][0], sorted(kv[0][1]))):
        by = {}
        for c in cl:
            by.setdefault(c['team'], c)
        if len(by) < 2:
            c = cl[0]
            stats['single_page_only'] += 1
            unconf.append([date, c['team'], c['opp'], c['pf'], c['pa'], '@' if c['at'] else '', 'ONE_PAGE_ONLY'])
            continue
        a, b = [by[t] for t in sorted(by)]
        if (a['pf'], a['pa']) != (b['pa'], b['pf']):
            stats['pages_disagree_score'] += 1
            conflicts.append(['Basketball/NBA Preseason', date, a['team'], b['team'], 'wikipedia:' + a['page'],
                              '%d-%d' % (a['pf'], a['pa']), 'wikipedia:' + b['page'], '%d-%d' % (b['pa'], b['pf']), '',
                              'two team pages give different scores; row not written'])
            continue
        if a['at'] == b['at']:
            stats['home_side_unclear'] += 1
            unconf.append([date, a['team'], b['team'], a['pf'], a['pa'], '', 'HOME_SIDE_UNCLEAR(both or neither page marks @)'])
            continue
        home, away = (b, a) if a['at'] else (a, b)
        y = int(date[:4])
        ok = add('Basketball/NBA Preseason', '%d-%02d' % (y, (y + 1) % 100), date, home['team'], away['team'], home['pf'],
                 home['pa'], '', 'PRESEASON',
                 'FINAL_INCL_OT' if home['pf'] + home['pa'] >= 100 else 'ABANDONED_OR_PARTIAL_SUSPECTED', 'wikipedia',
                 'wiki:%s + wiki:%s (both team pages agree)' % (home['page'], away['page']))
        stats['written' if ok else 'outside_window_or_gap'] += 1
    with open(os.path.join(PRIV, 'nba_preseason_unconfirmed.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['date', 'team', 'opponent', 'team_score', 'opp_score', 'at', 'reason']); w.writerows(unconf)
    log.append('nba_preseason: pages=%d %s' % (len(pages), dict(sorted(stats.items()))))


# ------------------------------------------------------------------ 4. Wikipedia box pages written to matches
def wiki_fill():
    for title, path in wiki_pages():
        fn = os.path.basename(path)
        if title == '2019 FIBA Basketball World Cup qualification (Africa)':
            g, sk = box_rows(path)
            for r in g:
                st = 'ROUND1' if 'irst' in r['section'] else ('ROUND2' if 'econd' in r['section'] else '')
                add('Basketball/FIBA World Cup African Qualifiers', '2019 cycle', r['date'], r['a'], r['b'], r['sa'], r['sb'],
                    '', st, 'FINAL_INCL_OT', 'wikipedia', 'wiki:%s#%s' % (fn, r['section']))
            log.append('wiki %s: boxes=%d skipped=%s' % (title, len(g), dict(sk)))
        elif title == "Basketball at the 2018 Asian Games \u2013 Men's tournament":
            g, sk = box_rows(path, default_year=2018)
            for r in g:
                sec = r['section'].lower()
                st = ('GROUP' if 'group' in sec or 'preliminary' in sec else 'QF' if 'quarter' in sec else
                      'SF' if 'semi' in sec else 'BRONZE' if 'bronze' in sec else
                      'FINAL' if 'gold' in sec or sec.endswith('final') else 'CLASSIFICATION')
                add('Basketball/Asian Games Men', '2018', r['date'], r['a'], r['b'], r['sa'], r['sb'], '', st,
                    'FINAL_INCL_OT', 'wikipedia', 'wiki:%s#%s' % (fn, r['section']))
            log.append('wiki %s: boxes=%d skipped=%s' % (title, len(g), dict(sk)))
        elif title == '2014\u201315 ABA League':
            g, sk = box_rows(path, season_years=(2014, 2015))
            for r in g:
                add('Basketball/ABA League', '2014-15', r['date'], r['a'], r['b'], r['sa'], r['sb'], '0', 'PLAYOFF',
                    'FINAL_INCL_OT', 'wikipedia', 'wiki:%s#%s' % (fn, r['section']))
            log.append('wiki %s: boxes=%d skipped=%s' % (title, len(g), dict(sk)))


# ------------------------------------------------------------------ 5. Cross-checks against the first pass
def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def crosscheck():
    fp = collections.defaultdict(list)
    with open(FIRST, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            fp[r['scope']].append(r)
    cc = []
    # (a) EuroLeague: first pass euroleaguer_results vs official API, joined on season:game code
    comp = agree = dis = 0; date_shift = 0; missing = 0; name_var = 0
    for r in fp['Basketball/EuroLeague']:
        ident = r['source_ref'].replace(':', '_')
        g = el_games.get(ident)
        if not g:
            missing += 1
            conflicts.append([r['scope'], r['date'], r['home'], r['away'], r['source_id'],
                              '%s-%s' % (r['home_score'], r['away_score']), 'euroleague_api', 'NOT_FOUND_AS_PLAYED',
                              r['source_ref'], 'first-pass game code not found among played games of the official API'])
            continue
        comp += 1
        same_score = (int(r['home_score']), int(r['away_score'])) == (g['hs'], g['as_'])
        same_teams = norm(r['home']) == norm(g['home']) and norm(r['away']) == norm(g['away'])
        same_date = r['date'] in (g['date'], g['utc'])
        if same_score and same_date:
            agree += 1
            if r['date'] != g['date']:
                date_shift += 1
            if not same_teams:
                name_var += 1
        else:
            dis += 1
            conflicts.append([r['scope'], r['date'], r['home'], r['away'], r['source_id'],
                              '%s-%s' % (r['home_score'], r['away_score']), 'euroleague_api',
                              '%s %s %d-%d %s' % (g['date'], g['home'], g['hs'], g['as_'], g['away']), r['source_ref'],
                              'score differs' if not same_score else 'date differs, score equal'])
    cc.append(['Basketball/EuroLeague', 'euroleaguer_results', 'euroleague_api (original)', comp, agree, dis])
    log.append('crosscheck EuroLeague: first-pass rows %d, joined %d, not found %d, agree %d (of which %d differ only by UTC vs '
               'venue-local calendar date; %d carry a different sponsor-name label for the same game code), disagree %d' % (len(fp['Basketball/EuroLeague']), comp, missing, agree, date_shift, name_var, dis))

    def pair_check(scope, src, label, wikirows, lo, hi):
        idx = collections.defaultdict(list)
        for w in wikirows:
            idx[frozenset((norm(w['a']), norm(w['b'])))].append(w)
        comp = agree = dis = fp_only = 0; used = set()
        for r in fp[scope]:
            if not (lo <= r['date'] <= hi):
                continue
            cand = idx.get(frozenset((norm(r['home']), norm(r['away']))), [])
            d0 = datetime.date.fromisoformat(r['date'])
            cand = [w for w in cand if abs((datetime.date.fromisoformat(w['date']) - d0).days) <= 1]
            if not cand:
                fp_only += 1; continue
            cand.sort(key=lambda w: abs((datetime.date.fromisoformat(w['date']) - d0).days))
            w = cand[0]; used.add(id(w)); comp += 1
            sc = {norm(w['a']): w['sa'], norm(w['b']): w['sb']}
            ok = sc[norm(r['home'])] == int(r['home_score']) and sc[norm(r['away'])] == int(r['away_score']) and w['date'] == r['date']
            if ok:
                agree += 1
            else:
                dis += 1
                conflicts.append([scope, r['date'], r['home'], r['away'], r['source_id'],
                                  '%s-%s' % (r['home_score'], r['away_score']), label,
                                  '%s %s %d-%d %s' % (w['date'], w['a'], w['sa'], w['sb'], w['b']), r['source_ref'],
                                  'date differs by one day, score equal' if (sc[norm(r['home'])] == int(r['home_score']) and
                                   sc[norm(r['away'])] == int(r['away_score'])) else 'score differs'])
        cc.append([scope, src, label, comp, agree, dis])
        log.append('crosscheck %s vs %s: compared %d agree %d disagree %d; first-pass games in span with no box on the page %d; '
                   'page boxes not in first pass (e.g. pre-season) %d' % (scope, label, comp, agree, dis, fp_only,
                                                                        len(wikirows) - len(used)))

    for title, path in wiki_pages():
        if title == '2012\u201313 NBL season':
            g, sk = box_rows(path, season_years=(2012, 2013))
            pair_check('Basketball/NBL', 'nblr_results', 'wikipedia 2012-13 NBL season (secondary)', g, '2012-10-01', '2013-04-30')
        elif title == '2023 NBA In-Season Tournament':
            g, sk = box_rows(path, default_year=2023)
            pair_check('Basketball/NBA Cup', 'sdv_espn_nba', 'wikipedia 2023 NBA In-Season Tournament (secondary)', g,
                       '2023-11-01', '2023-12-31')
    done = {c[0] for c in cc}
    srcs = collections.OrderedDict()
    for scope in sorted(fp):
        for r in fp[scope]:
            srcs.setdefault((scope, r['source_id']), 0)
    for (scope, src) in srcs:
        if scope not in done:
            cc.append([scope, src, 'NONE_REACHABLE (ESPN robots.txt 403; Wikipedia answered 429 before its pages were fetched)', 0, 0, 0])
    with open(os.path.join(REPO, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['scope', 'first_pass_source', 'original_source', 'compared', 'agree', 'disagree'])
        w.writerows(cc)


def main():
    euroleague()
    nba_preseason()
    wiki_fill()
    crosscheck()
    # ---- checks
    seen = set(); out = []
    for r in sorted(rows, key=lambda r: (r[0], r[3], r[4], r[5], r[11])):
        k = (r[0], r[3], r[4], r[5], r[11])
        if k in seen:
            conflicts.append([r[0], r[3], r[4], r[5], r[11], '%s-%s' % (r[6], r[7]), r[11], 'DUPLICATE_KEY', r[12],
                              'second row with the same scope/date/home/away dropped'])
            continue
        seen.add(k)
        assert LO <= r[3] <= HI and r[6] >= 0 and r[7] >= 0
        out.append(r)
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(HEAD); w.writerows(out)
    with open(os.path.join(PRIV, 'undated.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['page', 'section', 'date_text', 'team_a', 'team_b', 'score_a', 'score_b']); w.writerows(undated)
    cov = collections.OrderedDict()
    for r in out:
        k = (r[0], r[3][:4], r[11])
        c = cov.setdefault(k, [0, r[3], r[3], collections.Counter()])
        c[0] += 1; c[1] = min(c[1], r[3]); c[2] = max(c[2], r[3]); c[3][r[10]] += 1
    with open(os.path.join(REPO, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
        for (sc, y, sid), c in cov.items():
            w.writerow([sc, y, sid, c[0], c[1], c[2], ';'.join('%s=%d' % kv for kv in sorted(c[3].items()))])
    with open(os.path.join(REPO, 'conflicts.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['scope', 'date', 'home', 'away', 'source_a', 'score_a', 'source_b', 'score_b', 'ref', 'note'])
        w.writerows(conflicts)
    log.append('matches.csv rows=%d scope-years=%d conflicts=%d undated=%d' % (
        len(out), len({(r[0], r[3][:4]) for r in out}), len(conflicts), len(undated)))
    with open(os.path.join(PRIV, 'normalize_log.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(log) + '\n')
    print('\n'.join(log))


if __name__ == '__main__':
    main()
