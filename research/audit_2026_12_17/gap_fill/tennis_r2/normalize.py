#!/usr/bin/env python3
"""Tennis gap fill, second pass: raw cache -> matches.csv, coverage.csv, crosscheck.csv, conflicts.csv.

Run with `python3 -I normalize.py`. Deterministic; no network. Reads
  ~/sports_private_data/audit_20261217/gap_fill/tennis_r2/raw/espn/*.json       (ESPN scoreboard JSON)
  ~/sports_private_data/audit_20261217/gap_fill/tennis_r2/raw/wikipedia/*.wiki  (Wikipedia wikitext)
  ~/sports_private_data/audit_20261217/gap_fill/tennis/matches.csv              (first pass, read only)

Sources are kept apart by source_id:
  espn_scoreboard   original feed; real match start time (UTC) -> endpoint MATCH_DATE_UTC
  wikipedia_draws   secondary; draw brackets, no match dates -> endpoint TOURNEY_DATE (calendar "week of" date)
  wikipedia_itf     secondary; ITF calendar pages, singles finals only -> endpoint TOURNEY_DATE
"""
import os, re, csv, json, glob, hashlib, datetime, unicodedata, collections

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/tennis_r2')
RAW = os.path.join(PRIV, 'raw')
FIRST = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/tennis/matches.csv')
W0, W1 = '2011-12-16', '2026-12-15'
HEAD = 'scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(',')
MONTHS = 'January February March April May June July August September October November December'.split()

rows, rejects, undated, candidates = [], [], [], []


def fold(s):
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return s.replace('ø', 'o').replace('Ø', 'O').replace('đ', 'd').replace('Đ', 'D').replace('ł', 'l').replace('Ł', 'L').replace('ß', 'ss').lower()


def wiki_file(t):
    return os.path.join(RAW, 'wikipedia', hashlib.sha1(t.encode()).hexdigest()[:12] + '_' + ''.join(c if c.isalnum() else '_' for c in t)[:80] + '.wiki')


def read_wiki(t):
    p = wiki_file(t)
    if not os.path.exists(p):
        return None
    s = open(p, encoding='utf-8').read()
    m = re.match(r'\s*#REDIRECT\s*\[\[([^\]]+)\]\]', s, re.I)
    if m:
        return read_wiki(m.group(1).strip())
    return s


def strip_markup(s):
    s = re.sub(r'<ref[^>]*/>', '', s)
    s = re.sub(r'<ref.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{\s*(?:flagicon|flagg|#invoke:flag|flagdeco|flagu)[^}]*\}\}', '', s, flags=re.I)
    s = re.sub(r'\{\{nowrap\|([^}]*)\}\}', r'\1', s, flags=re.I)
    s = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[\[([^\]]*)\]\]', r'\1', s)
    s = s.replace("'''", '').replace("''", '')
    return re.sub(r'\s+', ' ', s.replace('&nbsp;', ' ')).strip()


# ---------------------------------------------------------------- Wikipedia calendars
WEEK_RE = re.compile(r"^\|\s*(?:rowspan\s*=\s*\"?\d+\"?\s*\|)?\s*(%s) (\d{1,2})\s*(?:\{\{efn.*?\}\}|<ref.*?(?:/>|</ref>))?\s*(?:\|\||$)" % '|'.join(MONTHS))
SINGLES_RE = re.compile(r"\[\[([^\]|]*(?:Singles|singles))\|Singles\]\]")


def calendar_rows(title, year):
    """[(week_date, singles_page_title, city, cell)] for each tournament row of a season calendar page."""
    txt = read_wiki(title)
    out, week = [], None
    if txt is None:
        return out
    for line in txt.split('\n'):
        m = WEEK_RE.match(line)
        if m:
            week = datetime.date(year, MONTHS.index(m.group(1)) + 1, int(m.group(2)))
        s = SINGLES_RE.search(line)
        if s and week:
            cell = line.split('||')[1] if WEEK_RE.match(line) and '||' in line else line
            parts = re.split(r'<br\s*/?>', cell)
            city = strip_markup(parts[1]) if len(parts) > 1 else ''
            name = strip_markup(re.sub(r'^\|?\s*(?:rowspan\s*=\s*"?\d+"?\s*\|)?', '', parts[0]))
            out.append((week, s.group(1).strip(), city, name))
    return out


WTA125_CAL = {('%d WTA 125K series' % y): y for y in range(2012, 2021)}
WTA125_CAL.update({('%d WTA 125 tournaments' % y): y for y in (2021, 2022, 2023, 2024, 2026)})
WTA125_CAL['2025 WTA 125 Circuit'] = 2025

# ---------------------------------------------------------------- Wikipedia brackets
PARAM_RE = re.compile(r'\|\s*RD(\d+)-(seed|team|score)(\d+)(?:-(\d+))?\s*=')
ROUND_RE = re.compile(r'\|\s*RD(\d+)\s*=\s*([^\n|]*)')


def clean_score(v):
    """-> (games:int|None, tiebreak:str, flag) flag in '', 'r' (retired), 'w' (walkover)"""
    v = v.replace("'''", '').strip()
    flag = ''
    low = v.lower()
    if 'w/o' in low or low in ('w', 'wo'):
        return None, '', 'w'
    tb = ''
    m = re.search(r'<sup>\s*\(?\s*(\d+)\s*\)?\s*</sup>|\{\{sup\|\s*\(?(\d+)\)?\s*\}\}', v)
    if m:
        tb = m.group(1) or m.group(2)
    if re.search(r'<sup>\s*r\s*</sup>|\{\{sup\|r\}\}|\dr\b|ret', low):
        flag = 'r'
    if re.search(r'<sup>\s*d\s*</sup>|def', low):
        flag = 'r'
    v2 = re.sub(r'<sup>.*?</sup>|\{\{sup\|[^}]*\}\}', '', v)
    m = re.match(r'\s*(\d+)', v2)
    return (int(m.group(1)) if m else None), tb, flag


def parse_brackets(txt):
    """Yield dict(round, p1, p2, bold1, bold2, sets=[(g1,g2,tb)], flag, section) for every bracket pairing."""
    # split into template blocks beginning with a *Bracket* template
    pos = [(m.start(), m.group(0)) for m in re.finditer(r'\{\{\s*\d+TeamBracket[^\n|]*', txt)]
    heads = [(m.start(), m.group(1).strip()) for m in re.finditer(r'^==+\s*(.*?)\s*==+\s*$', txt, re.M)]
    h2 = [(m.start(), m.group(1).strip()) for m in re.finditer(r'^==\s*([^=].*?)\s*==\s*$', txt, re.M)]
    for i, (st, _) in enumerate(pos):
        en = pos[i + 1][0] if i + 1 < len(pos) else len(txt)
        nxt = [h for h in heads if st < h[0] < en]
        if nxt:
            en = nxt[0][0]
        blk = txt[st:en]
        sec2 = ([h[1] for h in h2 if h[0] < st] or [''])[-1]
        sec = ([h[1] for h in heads if h[0] < st] or [''])[-1]
        rnames = {int(a): strip_markup(b) for a, b in ROUND_RE.findall(blk)}
        teams, scores = {}, collections.defaultdict(dict)
        ms = list(PARAM_RE.finditer(blk))
        for j, pm in enumerate(ms):
            rd, kind, n, k = pm.groups()
            val = blk[pm.end():ms[j + 1].start() if j + 1 < len(ms) else len(blk)]
            val = val.split('\n')[0]
            rd, n = int(rd), int(n)
            if kind == 'team':
                teams[(rd, n)] = val.strip()
            elif k:
                scores[(rd, n)][int(k)] = val.strip()
        for (rd, n) in sorted(teams):
            if n % 2 == 0:
                continue
            t1, t2 = teams.get((rd, n), ''), teams.get((rd, n + 1), '')
            p1, p2 = team_name(t1), team_name(t2)
            if not p1 or not p2 or fold(p1) in ('bye', 'tba', 'qualifier') or fold(p2) in ('bye', 'tba', 'qualifier'):
                continue
            sets, flag = [], ''
            for k in sorted(set(scores[(rd, n)]) | set(scores[(rd, n + 1)])):
                a, tba, fa = clean_score(scores[(rd, n)].get(k, ''))
                b, tbb, fb = clean_score(scores[(rd, n + 1)].get(k, ''))
                flag = flag or fa or fb
                if a is None and b is None:
                    continue
                tbs = [int(x) for x in (tba, tbb) if x]
                sets.append((a, b, str(min(tbs)) if tbs else '', (tba, tbb)))      # tiebreak shown as the loser's points
            yield dict(round=rnames.get(rd, 'RD%d' % rd), p1=p1, p2=p2, bold1="'''" in t1, bold2="'''" in t2,
                       sets=sets, flag=flag, section=sec, section2=sec2)


def team_name(cell):
    """Player name of a bracket cell. Compact brackets show 'J Fearnley' but link to the full name: use the link target
    (minus a disambiguation suffix such as ' (tennis)'). Unlinked players keep the text as shown."""
    m = re.search(r'\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]', cell)
    if m:
        return re.sub(r'\s*\([^)]*\)\s*$', '', m.group(1)).strip()
    return re.sub(r'^\(?\d+\)?\s+|\s*\((?:WC|Q|LL|PR|Alt|SE|JE|CO)\)\s*$', '', strip_markup(cell)).strip()


def set_won(a, b):
    """1 if a wins a finished set a-b, 2 if b, 0 if unfinished/unclear."""
    if a is None or b is None:
        return 0
    hi, lo = max(a, b), min(a, b)
    ok = (hi == 6 and lo <= 4) or (hi == 7 and lo in (5, 6)) or (hi >= 8 and hi - lo == 2) or (hi >= 10 and lo <= hi - 2)
    if not ok:
        return 0
    return 1 if a > b else 2


def bracket_to_match(m):
    """-> (winner, loser, wsets, lsets, score_string, endpoint_suffix) or (None, reason)"""
    if m['flag'] == 'w':
        return None, 'walkover'
    if m['bold1'] == m['bold2']:
        return None, 'winner_not_marked'
    if not m['sets'] or any(a is None or b is None for a, b, _, _ in m['sets']):
        return None, 'score_missing'
    w1 = m['bold1']
    s1 = sum(1 for a, b, _, _ in m['sets'] if set_won(a, b) == 1)
    s2 = sum(1 for a, b, _, _ in m['sets'] if set_won(a, b) == 2)
    ws, ls = (s1, s2) if w1 else (s2, s1)
    unfinished = any(set_won(a, b) == 0 for a, b, _, _ in m['sets'])
    suffix = ''
    if m['flag'] == 'r' or unfinished:
        if m['flag'] != 'r':
            return None, 'unfinished_set_without_retirement_mark'
        suffix = '_RET'
    elif ws != 2 or ls > 1:        # every scope handled here is best of three sets
        return None, 'bold_winner_disagrees_with_set_count_or_not_best_of_three'
    parts = []
    for a, b, tb, _ in m['sets']:
        x, y = (a, b) if w1 else (b, a)
        parts.append('%d-%d%s' % (x, y, '(%s)' % tb if tb else ''))
    return (m['p1'], m['p2']) if w1 else (m['p2'], m['p1']), ws, ls, ' '.join(parts) + (' RET' if suffix else ''), suffix


def add(scope, season, date, w, l, ws, ls, stage, endpoint, sid, ref):
    if not (W0 <= date <= W1):
        rejects.append((sid, scope, date, w, l, 'out_of_window', ref)); return
    rows.append(dict(zip(HEAD, [scope, 'Tennis', str(season), date, w, l, str(ws), str(ls), '', stage, endpoint, sid, ref])))


def wiki_draw(page, scope_list, season, week, qualifying_page=False, label=''):
    txt = read_wiki(page)
    if txt is None:
        return -1
    if week is not None and (week + datetime.timedelta(days=6)).isoformat() > W1:
        # no match dates in the draw: an event still being played when the window closes cannot be split by day
        rejects.append(('wikipedia_draws', scope_list[0], week.isoformat(), '', '', 'event_week_runs_past_window_end_and_draw_has_no_match_dates', page))
        return -2
    seen, n = [], 0
    for m in parse_brackets(txt):
        is_q = 'ualif' in m['section2'] or 'ualif' in m['section'] or 'ucky loser' in m['section']
        if is_q != qualifying_page:
            continue
        r = bracket_to_match(m)
        if r[0] is None:
            rejects.append(('wikipedia_draws', scope_list[0], week.isoformat() if week else '', m['p1'], m['p2'], r[1], page)); continue
        (w, l), ws, ls, sc, suf = r
        g = re.sub(r'\([^)]*\)', '', sc)
        if any(g == g0 and (same_player(w, w0) or same_player(l, l0) or (fold(w), fold(l)) == (fold(w0), fold(l0))) for g0, w0, l0 in seen):
            continue          # the same match shown again in the Finals / section bracket
        seen.append((g, w, l))
        for scope in scope_list:
            if week is None:
                undated.append(dict(zip(HEAD, [scope, 'Tennis', str(season), '', w, l, str(ws), str(ls), '', m['round'], 'NO_DATE' + suf, 'wikipedia_draws',
                                               'en.wikipedia.org/wiki/%s#%s | %s' % (page.replace(' ', '_'), label or m['section'], sc)])))
                continue
            add(scope, season, week.isoformat(), w, l, ws, ls, m['round'], 'TOURNEY_DATE' + suf, 'wikipedia_draws',
                'en.wikipedia.org/wiki/%s#%s | %s' % (page.replace(' ', '_'), label or m['section'], sc))
        n += 1
    return n


# ---------------------------------------------------------------- ESPN
MAIN_ROUNDS = {'Round 1': 'R1', 'Round 2': 'R2', 'Round 3': 'R3', 'Round 4': 'R4', 'Quarterfinal': 'QF', 'Semifinal': 'SF', 'Final': 'F'}
QUAL_ROUNDS = {'Qualifying 1st Round': 'Q1', 'Qualifying 2nd Round': 'Q2', 'Qualifying 3rd Round': 'Q3', 'Qualifying Final': 'QF_QUAL'}
espn_events = {}   # (league, event id) -> dict(name, venue, start, year, matches{cid: comp})


def load_espn():
    for p in sorted(glob.glob(os.path.join(RAW, 'espn', '*.json'))):
        lg = os.path.basename(p).split('_')[0]
        try:
            d = json.load(open(p, encoding='utf-8'))
        except ValueError:
            rejects.append(('espn_scoreboard', '', '', '', '', 'unreadable_json', os.path.basename(p))); continue
        for e in d.get('events', []):
            ev = espn_events.setdefault((lg, e['id']), dict(name=e.get('name', ''), venue=(e.get('venue') or {}).get('displayName', ''),
                                                            start=e.get('date', '')[:10], year=(e.get('season') or {}).get('year'), m={}, files=set()))
            ev['files'].add(os.path.basename(p))
            for g in e.get('groupings', []):
                slug = g['grouping']['slug']
                if slug not in ('mens-singles', 'womens-singles'):
                    continue
                for c in g.get('competitions', []):
                    c['_slug'] = slug
                    ev['m'][c['id']] = c


def espn_match(c):
    """-> (winner, loser, ws, ls, score, suffix, utc) or (None, reason)"""
    st = c.get('status', {}).get('type', {}).get('name')
    if st == 'STATUS_WALKOVER':
        return None, 'walkover'
    if st not in ('STATUS_FINAL', 'STATUS_RETIRED'):
        return None, 'status_' + str(st)
    cs = c.get('competitors', [])
    if len(cs) != 2 or any(not (x.get('athlete') or {}).get('displayName') for x in cs):
        return None, 'competitors_not_two_named_players'
    wn = [x for x in cs if x.get('winner') is True]
    if len(wn) != 1:
        return None, 'winner_flag_not_unique'
    w = wn[0]; l = [x for x in cs if x is not w][0]
    lw, ll = w.get('linescores') or [], l.get('linescores') or []
    if not lw or len(lw) != len(ll):
        return None, 'linescores_missing'
    ws = ls = 0; parts = []; unfinished = False
    for a, b in zip(lw, ll):
        x, y = int(a.get('value', -1)), int(b.get('value', -1))
        if x < 0 or y < 0:
            return None, 'linescore_value_missing'
        r = set_won(x, y)
        if r == 1: ws += 1
        elif r == 2: ls += 1
        else: unfinished = True
        tb = ''
        if 'tiebreak' in a and 'tiebreak' in b:
            tb = '(%d)' % min(int(a['tiebreak']), int(b['tiebreak']))
        parts.append('%d-%d%s' % (x, y, tb))
    suffix = ''
    if st == 'STATUS_RETIRED':
        suffix = '_RET'
    else:
        if unfinished:
            return None, 'final_status_but_unfinished_set'
        if ws != 2 or ls > 1:      # every scope handled here is best of three sets
            return None, 'winner_flag_disagrees_with_set_count_or_not_best_of_three'
    # second witness inside the same record: the note text "<winner> bt <loser> <score>"
    note = ' '.join(n.get('text', '') for n in c.get('notes', []) or [])
    if ' bt ' in note:
        left = fold(note.split(' bt ')[0])
        wl = fold(w['athlete']['displayName']).replace('-', ' ').split()
        ll_ = fold(l['athlete']['displayName']).replace('-', ' ').split()
        hit_w = any(t in left for t in wl if len(t) > 2)
        hit_l = any(t in left for t in ll_ if len(t) > 2)
        if hit_l and not hit_w:
            return None, 'winner_flag_disagrees_with_note_text'
    utc = c.get('date', '')
    if not re.match(r'\d{4}-\d\d-\d\dT\d\d:\d\dZ', utc):
        return None, 'no_start_time'
    return w['athlete']['displayName'], l['athlete']['displayName'], ws, ls, ' '.join(parts) + (' RET' if suffix else ''), suffix, utc


def espn_emit(key, scopes, want='main'):
    lg, eid = key
    ev = espn_events[key]
    n = 0
    lo = datetime.date.fromisoformat(ev['start']) - datetime.timedelta(days=7)
    hi = datetime.date.fromisoformat(ev['start']) + datetime.timedelta(days=24)
    for cid in sorted(ev['m'], key=lambda x: (ev['m'][x].get('date', ''), x)):
        c = ev['m'][cid]
        if scopes and scopes[0].startswith('Tennis/US Open Men') and c['_slug'] != 'mens-singles':
            continue
        rn = (c.get('round') or {}).get('displayName')
        table = MAIN_ROUNDS if want == 'main' else QUAL_ROUNDS
        if rn not in table:
            if rn is None:
                rejects.append(('espn_scoreboard', scopes[0], c.get('date', '')[:10], '', '', 'no_round_label', '%s %s#%s' % (lg, eid, cid)))
            continue
        r = espn_match(c)
        if r[0] is None:
            rejects.append(('espn_scoreboard', scopes[0], c.get('date', '')[:10], '', '', r[1], '%s %s#%s' % (lg, eid, cid))); continue
        w, l, ws, ls, sc, suf, utc = r
        d = datetime.date.fromisoformat(utc[:10])
        if not (lo <= d <= hi):
            rejects.append(('espn_scoreboard', scopes[0], utc[:10], w, l, 'match_date_outside_event_dates', '%s %s#%s' % (lg, eid, cid))); continue
        for scope in scopes:
            add(scope, ev['year'], utc[:10], w, l, ws, ls, table[rn], 'MATCH_DATE_UTC' + suf, 'espn_scoreboard',
                'espn %s event %s comp %s %s start %s | %s' % (lg, eid, cid, ev['name'], utc, sc))
        n += 1
    return n


# ---------------------------------------------------------------- build
def build():
    load_espn()
    report = []
    f = lambda s: fold(s)
    used125 = {}
    # WTA 125: calendar entry (Wikipedia, secondary) -> ESPN event in the same city within 6 days of the "week of" date
    cal = []
    for title, year in sorted(WTA125_CAL.items(), key=lambda x: x[1]):
        for week, page, city, name in calendar_rows(title, year):
            cal.append((year, week, page, city, name))
    for year, week, page, city, name in cal:
        ctok = f(city.split(',')[0]).strip()
        hit = None
        for key, ev in espn_events.items():
            if key[0] != 'wta' or not ev['start'] or not ctok:
                continue
            dd = abs((datetime.date.fromisoformat(ev['start']) - week).days)
            if dd <= 6 and (ctok in f(ev['venue']) or ctok in f(ev['name'])):
                hit = key if hit is None or dd < abs((datetime.date.fromisoformat(espn_events[hit]['start']) - week).days) else hit
        scopes = ['Tennis/WTA 125']
        if 'limoges' in ctok:
            scopes.append('Tennis/WTA Limoges (date conflict)')
        if ctok == 'seoul' and 'korea open' in f(name):
            scopes.append('Tennis/WTA Korea Open')
        ne = espn_emit(hit, scopes) if hit else 0
        if hit:
            used125[hit] = scopes
        nw = wiki_draw(page, scopes, year, week)
        report.append(('WTA125', year, week.isoformat(), name, city, hit[1] if hit else '', ne, nw))
    # tour-level scopes straight from ESPN event names / venues
    for key, ev in sorted(espn_events.items()):
        lg = key[0]; nm, vn = f(ev['name']), f(ev['venue'])
        scopes = None; want = 'main'
        if lg == 'atp' and ('stockholm' in nm or 'stockholm' in vn):
            scopes = ['Tennis/ATP Stockholm Open']
        elif lg == 'atp' and ('winston-salem' in nm or 'winston-salem' in vn or 'winston salem' in nm):
            scopes = ['Tennis/ATP Winston-Salem']
        elif lg == 'atp' and 'almaty' in vn:      # played in Almaty; ESPN also names the 2022-23 Astana editions 'Almaty Open'
            scopes = ['Tennis/ATP Almaty']
        elif lg == 'atp' and 'shanghai' in nm + vn and 'masters' in nm:
            scopes = ['Tennis/ATP Shanghai Masters']
        elif lg == 'wta' and 'seoul' in nm + vn and key not in used125:
            scopes = ['Tennis/WTA Korea Open']
        elif lg == 'wta' and 'singapore' in nm + vn and 'finals' not in nm and 'championships' not in nm and key not in used125:
            scopes = ['Tennis/WTA Singapore']
        elif lg == 'wta' and 'limoges' in nm + vn and key not in used125:
            scopes = ['Tennis/WTA Limoges (date conflict)']
        if lg == 'atp' and ('astana' in nm + vn or 'nur-sultan' in nm + vn or 'almaty' in nm) and scopes is None:
            # Wikipedia: the Almaty Open is the former Astana Open (played in Nur-Sultan/Astana 2020-2023). Another city and
            # name, so these rows are NOT admitted to the Almaty scope; they are written to candidates_astana.csv only.
            k0 = len(rows); kc = len(candidates); espn_emit(key, ['Tennis/ATP Almaty'])
            candidates.extend(rows[k0:]); del rows[k0:]
            report.append(('ASTANA_CANDIDATE', ev['year'], ev['start'], ev['name'], ev['venue'], key[1], len(rows) - k0 + len(candidates) - kc, ''))
        if scopes:
            n = espn_emit(key, scopes)
            report.append(('TOUR', ev['year'], ev['start'], ev['name'], ev['venue'], key[1], n, ''))
        if lg == 'atp' and nm.strip() == 'us open':
            n = espn_emit(key, ["Tennis/US Open Men's Qualifying"], want='qual')
            report.append(('USOQ', ev['year'], ev['start'], ev['name'], ev['venue'], key[1], n, ''))
    # Challenger 2026 from Wikipedia draws
    for week, page, city, name in calendar_rows('2026 ATP Challenger Tour', 2026):
        n = wiki_draw(page, ['Tennis/ATP Challenger Tour'], 2026, week)
        report.append(('CHALL', 2026, week.isoformat(), name, city, '', '', n))
    # US Open men's qualifying draws (Wikipedia): the page gives no dates, so the rows go to undated.csv
    for y in (2015, 2024, 2025):
        n = wiki_draw("%d US Open – Men's singles qualifying" % y, ["Tennis/US Open Men's Qualifying"], y, None, qualifying_page=True)
        report.append(('USOQ_WIKI', y, '', 'US Open qualifying (no dates on the page: undated.csv, cross-check only)', '', '', '', n))
    # ITF finals
    for y in (2024, 2026):
        for q in ('January–March', 'April–June', 'July–September', 'October–December'):
            itf_finals("%d ITF Men's World Tennis Tour (%s)" % (y, q), y)
    return report


def itf_finals(title, year):
    txt = read_wiki(title)
    if txt is None:
        return
    week = None
    lines = txt.split('\n')
    for i, line in enumerate(lines):
        m = WEEK_RE.match(line)
        if m:
            week = datetime.date(year, MONTHS.index(m.group(1)) + 1, int(m.group(2)))
        if week is None or 'itftennis.com' not in line and '<br' not in line:
            continue
        tm = re.search(r'<br\s*/?>\s*(M15|M25)(\+H)?\s*<br', line)
        if not tm:
            continue
        cells = [x for x in lines[i + 1:i + 3]]
        if len(cells) < 2 or not cells[0].startswith('|') or not cells[1].startswith('|'):
            continue
        wcell, lcell = cells[0][1:], cells[1][1:]
        if "'''" not in wcell:
            continue
        parts = re.split(r'<br\s*/?>', wcell)
        if len(parts) != 2:
            rejects.append(('wikipedia_itf', 'Tennis/ITF ' + tm.group(1), week.isoformat(), '', '', 'winner_cell_not_name_plus_score', title)); continue
        w, l = strip_markup(parts[0]), strip_markup(lcell)
        raw = strip_markup(re.sub(r'<sup>\s*\(?(\d+)[–-]?(\d*)\)?\s*</sup>', lambda m_: '(%s)' % min(int(m_.group(1)), int(m_.group(2) or m_.group(1))), parts[1]))
        low = raw.lower()
        if not w or not l or 'w/o' in low or 'walkover' in low:
            rejects.append(('wikipedia_itf', 'Tennis/ITF ' + tm.group(1), week.isoformat(), w, l, 'walkover_or_blank', title)); continue
        sets = re.findall(r'(\d+)[–-](\d+)(\(\d+\))?', raw)
        ws = sum(1 for a, b, _ in sets if set_won(int(a), int(b)) == 1)
        ls = sum(1 for a, b, _ in sets if set_won(int(a), int(b)) == 2)
        ret = 'ret' in low or 'def' in low
        unfinished = any(set_won(int(a), int(b)) == 0 for a, b, _ in sets)
        if not sets or (not ret and (unfinished or ws != 2 or ls > 1)):
            rejects.append(('wikipedia_itf', 'Tennis/ITF ' + tm.group(1), week.isoformat(), w, l, 'score_not_a_finished_best_of_three', title + ' | ' + raw)); continue
        city = strip_markup(re.split(r'<br\s*/?>', re.sub(r'^\|\s*(?:rowspan="?\d+"?)?\s*(?:style="[^"]*")?\s*\|', '', line))[0])
        sc = ' '.join('%s-%s%s' % s for s in sets) + (' RET' if ret else '')
        add('Tennis/ITF ' + tm.group(1), year, week.isoformat(), w, l, ws, ls, 'Final', 'TOURNEY_DATE' + ('_RET' if ret else ''), 'wikipedia_itf',
            'en.wikipedia.org/wiki/%s#%s %s %s | %s' % (title.replace(' ', '_'), week.isoformat(), tm.group(1) + (tm.group(2) or ''), city, sc))


# ---------------------------------------------------------------- cross-check against the first pass
def toks(name):
    t = [x for x in re.split(r'[\s\-\.\']+', fold(name)) if x]
    return t


def same_player(a, b):
    ta, tb = toks(a), toks(b)
    if ''.join(ta) == ''.join(tb):
        return True
    la = [x for x in ta if len(x) > 2]; lb = [x for x in tb if len(x) > 2]
    if not la or not lb:
        return False
    sa, sb = set(la), set(lb)
    common = sa & sb
    if not common:
        return False
    # surname-style overlap: the last long token of one name is in the other, and initials do not contradict
    if la[-1] in sb or lb[-1] in sa or la[0] in sb and len(ta[-1]) == 1 or lb[0] in sa and len(tb[-1]) == 1:
        ia, ib = ta[0][0], tb[0][0]
        if len(ta[-1]) == 1:       # "Surname F." form
            return ta[-1] == tb[0][0] or ta[-1] in [x[0] for x in tb]
        if len(tb[-1]) == 1:
            return tb[-1] == ta[0][0] or tb[-1] in [x[0] for x in ta]
        return ia == ib or len(common) >= 2
    return False


def games(ref):
    sc = ref.split(' | ')[-1]
    g = [(int(a), int(b)) for a, b in re.findall(r'(\d+)-(\d+)', re.sub(r'\([^)]*\)', '', sc))]
    return [x for x in g if x != (0, 0)]      # '6-4 0-0 RET' and '6-4 RET' are the same score


def crosscheck():
    orig = collections.defaultdict(list); have = set()
    for r in rows + undated:
        have.add((r['scope'], r['season'], r['source_id']))
        for t in set(x for x in toks(r['home']) + toks(r['away']) if len(x) > 2):
            orig[(r['scope'], r['season'], r['source_id'], t)].append(r)
    stats = collections.OrderedDict(); conflicts = []
    with open(FIRST, encoding='utf-8', newline='') as fh:
        first = list(csv.DictReader(fh))
    for sid in ('espn_scoreboard', 'wikipedia_draws', 'wikipedia_itf'):
        for fr in first:
            sc, se = fr['scope'], fr['season']
            # the first pass files the 2019-season M15/M25 events that began 31 Dec 2018 etc. under their own season label
            if (sc, se, sid) not in have:
                continue
            if sid == 'wikipedia_itf' and fr['stage'] != 'F':
                continue          # the ITF calendar pages give finals only
            cands = {}
            for t in set(x for x in toks(fr['home']) if len(x) > 2):
                for o in orig.get((sc, se, sid, t), ()):
                    cands[id(o)] = o
            cands = list(cands.values())
            k = (sc, fr['source_id'], sid)
            st = stats.setdefault(k, dict(overlap=0, compared=0, agree=0, disagree=0, notfound=0))
            st['overlap'] += 1
            fd = datetime.date.fromisoformat(fr['date'])
            best = None
            for o in cands:
                straight = same_player(fr['home'], o['home']) and same_player(fr['away'], o['away'])
                flipped = same_player(fr['home'], o['away']) and same_player(fr['away'], o['home'])
                if not (straight or flipped):
                    continue
                if not o['date']:
                    gap = 0
                else:
                    gap = (datetime.date.fromisoformat(o['date']) - fd).days
                    fp_r = fr['endpoint'].startswith('MATCH_DATE'); o_r = o['endpoint'].startswith('MATCH_DATE')
                    # the same two players can meet again a week later: a candidate with the identical score is the same
                    # match; otherwise only a date that fits the same tournament week is accepted
                    same_score = straight and games(fr['source_ref']) == games(o['source_ref'])
                    wide = (-2, 2) if fp_r and o_r else (-10, 21) if o_r else (-3, 3)
                    tight = (-2, 2) if fp_r and o_r else ((-10, 21) if 'Qualifying' in sc else (-1, 14)) if o_r else (-3, 3)
                    lo_, hi_ = wide if same_score else tight
                    if not (lo_ <= gap <= hi_):
                        continue
                    if same_score and (best is None or not best[3]):
                        best = (o, straight, gap, True); continue
                if best is None or (not best[3] and abs(gap) < abs(best[2])):
                    best = (o, straight, gap, False)
            if best is None:
                st['notfound'] += 1
                continue
            o, straight, gap = best[:3]
            st['compared'] += 1
            issues = []
            if not straight:
                issues.append('WINNER')
            else:
                if (fr['home_score'], fr['away_score']) != (o['home_score'], o['away_score']):
                    issues.append('SETS')
                if games(fr['source_ref']) != games(o['source_ref']):
                    issues.append('GAMES')
            fp_real = fr['endpoint'].startswith('MATCH_DATE'); o_real = o['endpoint'].startswith('MATCH_DATE')
            if not o['date']:
                pass                      # original has no date: winner and score compared only
            elif fp_real and o_real:
                # first pass = local calendar date, ESPN = UTC date of the start time: one day apart is the same day
                if abs(gap) > 1:
                    issues.append('DATE')
            elif o_real:
                if not (-3 <= gap <= 21):
                    issues.append('DATE_VS_TOURNEY_START')
            else:
                if abs(gap) > 3:
                    issues.append('TOURNEY_DATE')
            if issues:
                st['disagree'] += 1
                conflicts.append([sc, se, '+'.join(issues), fr['source_id'], fr['date'], fr['home'], fr['away'], fr['home_score'] + '-' + fr['away_score'],
                                  fr['source_ref'], sid, o['date'], o['home'], o['away'], o['home_score'] + '-' + o['away_score'], o['source_ref']])
            else:
                st['agree'] += 1
    return stats, conflicts


def internal_check():
    """ESPN v Wikipedia draws on the same scope-season (two second-pass sources)."""
    by = collections.defaultdict(list)
    for r in rows:
        by[(r['scope'], r['season'], r['source_id'])].append(r)
    tot = collections.Counter(); conf = []
    for (sc, se, sid), lst in sorted(by.items()):
        if sid != 'wikipedia_draws' or (sc, se, 'espn_scoreboard') not in by:
            continue
        for wr in lst:
            hit = None
            wt = set(x for x in toks(wr['home']) if len(x) > 2)
            for o in by[(sc, se, 'espn_scoreboard')]:
                if not (wt & set(toks(o['home']) + toks(o['away']))):
                    continue
                gap = (datetime.date.fromisoformat(o['date']) - datetime.date.fromisoformat(wr['date'])).days
                if not (-4 <= gap <= 10):
                    continue
                st = same_player(wr['home'], o['home']) and same_player(wr['away'], o['away'])
                fl = same_player(wr['home'], o['away']) and same_player(wr['away'], o['home'])
                if st and games(wr['source_ref']) == games(o['source_ref']):
                    hit = (o, st); break
                if (st or fl) and hit is None and -1 <= gap <= 8:
                    hit = (o, st)
            if not hit:
                tot[(sc, 'notfound')] += 1; continue
            o, st = hit
            tot[(sc, 'compared')] += 1
            iss = []
            if not st: iss.append('WINNER')
            elif games(wr['source_ref']) != games(o['source_ref']): iss.append('GAMES')
            if iss:
                tot[(sc, 'disagree')] += 1
                conf.append([sc, se, '+'.join(iss), 'wikipedia_draws', wr['date'], wr['home'], wr['away'], wr['home_score'] + '-' + wr['away_score'], wr['source_ref'],
                             'espn_scoreboard', o['date'], o['home'], o['away'], o['home_score'] + '-' + o['away_score'], o['source_ref']])
            else:
                tot[(sc, 'agree')] += 1
    return tot, conf


def main():
    report = build()
    # duplicate key guard
    seen = set(); out = []
    for r in rows:
        k = (r['scope'], r['date'], r['home'], r['away'], r['source_id'])
        if k in seen:
            rejects.append((r['source_id'], r['scope'], r['date'], r['home'], r['away'], 'duplicate_key', r['source_ref'])); continue
        seen.add(k); out.append(r)
    rows[:] = sorted(out, key=lambda r: (r['scope'], r['source_id'], r['date'], r['source_ref']))
    for r in rows:
        assert W0 <= r['date'] <= W1 and int(r['home_score']) >= 0 and int(r['away_score']) >= 0
    with open(os.path.join(PRIV, 'matches.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, HEAD, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    with open(os.path.join(PRIV, 'undated.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, HEAD, lineterminator='\n'); w.writeheader(); w.writerows(undated)
    with open(os.path.join(PRIV, 'candidates_astana.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, HEAD, lineterminator='\n'); w.writeheader(); w.writerows(candidates)
    with open(os.path.join(PRIV, 'rejects.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n'); w.writerow(['source_id', 'scope', 'date', 'p1', 'p2', 'reason', 'ref']); w.writerows(rejects)
    with open(os.path.join(PRIV, 'event_report.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n'); w.writerow(['kind', 'year', 'start_or_week', 'name', 'city_or_venue', 'espn_event', 'espn_rows', 'wikipedia_rows']); w.writerows(report)
    cov = collections.OrderedDict()
    for r in rows:
        c = cov.setdefault((r['scope'], r['date'][:4], r['source_id']), dict(n=0, a=r['date'], b=r['date'], e=collections.Counter()))
        c['n'] += 1; c['a'] = min(c['a'], r['date']); c['b'] = max(c['b'], r['date']); c['e'][r['endpoint']] += 1
    with open(os.path.join(HERE, 'coverage.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n'); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
        for (sc, y, sid), c in sorted(cov.items()):
            w.writerow([sc, y, sid, c['n'], c['a'], c['b'], ' '.join('%s:%d' % kv for kv in sorted(c['e'].items()))])
    stats, conflicts = crosscheck()
    tot, conf2 = internal_check()
    with open(os.path.join(HERE, 'crosscheck.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['scope', 'first_pass_source', 'original_source', 'compared', 'agree', 'disagree', 'first_pass_rows_in_overlap', 'not_found_in_original'])
        for (sc, fs, sid), s in sorted(stats.items()):
            w.writerow([sc, fs, sid, s['compared'], s['agree'], s['disagree'], s['overlap'], s['notfound']])
    with open(os.path.join(HERE, 'crosscheck_r2_internal.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n'); w.writerow(['scope', 'source_a', 'source_b', 'compared', 'agree', 'disagree', 'a_rows_not_found_in_b'])
        for sc in sorted(set(k[0] for k in tot)):
            w.writerow([sc, 'wikipedia_draws', 'espn_scoreboard', tot[(sc, 'compared')], tot[(sc, 'agree')], tot[(sc, 'disagree')], tot[(sc, 'notfound')]])
    with open(os.path.join(HERE, 'conflicts.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['scope', 'season', 'issue', 'source_a', 'date_a', 'winner_a', 'loser_a', 'sets_a', 'ref_a', 'source_b', 'date_b', 'winner_b', 'loser_b', 'sets_b', 'ref_b'])
        w.writerows(conflicts + conf2)
    print('rows', len(rows), 'rejects', len(rejects), 'conflicts', len(conflicts), '+', len(conf2))
    print(collections.Counter(r['source_id'] for r in rows))
    print(collections.Counter(x[5] for x in rejects).most_common(20))


if __name__ == '__main__':
    main()
