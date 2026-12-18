#!/usr/bin/env python3
"""Basketball gap-fill, third pass: cached Wikipedia wikitext -> matches.csv / undated.csv (private folder) and the
small report files in this folder. Deterministic, no network. Run: python3 -I normalize.py
A row is written only when the page gives an explicit date, both teams and both scores in a game box."""
import csv, glob, os, re, sys, collections, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wikiparse as W
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r3')
RAW = os.path.join(PRIV, 'raw', 'wikipedia_raw')
GAPS = '/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv'
PREV = [os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball/matches.csv'),
        os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r2/matches.csv')]
LO, HI = '2011-12-16', '2026-12-15'
COLS = 'scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(',')
SRC = 'wikipedia_raw'
W.load_codes(os.path.join(HERE, 'fiba_codes.csv'))

TITLE_RULES = [  # (regex on page title, scope or callable(title, path))
    (r'^\d{4}\u2013\d\d Basketball Bundesliga$|^\d{4} BBL Playoffs$', 'Basketball/Germany Bundesliga'),
    (r'^\d{4}\u2013\d\d ACB season$|^\d{4} ACB Playoffs$|^\d{4} ACB Finals$', 'Basketball/Liga ACB'),
    (r'^\d{4}\u2013\d\d (Lega Basket Serie A|LBA season)$|^\d{4} (LBA|Lega Basket Serie A) ([Pp]layoffs|Finals)$', 'Basketball/LBA Serie A'),
    (r'^\d{4}\u2013\d\d Greek Basket League( [Pp]layoffs)?$|^\d{4} Greek Basket League ([Pp]layoffs|Finals)$', 'Basketball/Greek Basket League'),
    (r'^\d{4}(\u2013\d\d)? ABA League( First Division)?( [Pp]layoffs| Finals)?$', 'Basketball/ABA League'),
    (r'^\d{4}\u2013\d\d EuroLeague Women\b|^\d{4} EuroLeague Women Final (Four|Six|Eight)$', 'ELW'),
    (r'^\d{4} FIBA Basketball World Cup.*[Qq]ualif.*(Africa)', 'WCQ:African'),
    (r'^\d{4} FIBA Basketball World Cup.*[Qq]ualif.*(Asia)', 'WCQ:Asian'),
    (r'^\d{4} FIBA Basketball World Cup.*[Qq]ualif.*(Europe)', 'WCQ:European'),
    (r"^2014 FIBA World Championship for Women$|^\d{4} FIBA Women's Basketball World Cup( final round| final| Final| knockout stage| Group [A-D])?$", "Basketball/FIBA Women's World Cup"),
    (r'FIBA Asia Cup', 'ASIAPRE'),
    (r'^\d{4}\u2013\d\d Basketball Champions League\b', 'BCLQ'),
    (r'^\d{4}\u2013\d\d Korisliiga season$', 'Basketball/Finland Korisliiga'),
    (r'^\d{4}\u2013\d\d LKL (season|[Pp]layoffs)$|^\d{4} LKL ([Pp]lay-?offs|Finals)$', 'Basketball/Lithuania LKL'),
    (r'^\d{4}\u2013\d\d NKL season$', 'Basketball/Lithuania NKL'),
    (r'^\d{4}\u2013\d\d Israeli Basketball (Super|Premier) League$|^\d{4}\u2013\d{2,4} Israeli Basketball Super League Final$|^\d{4} Israeli Final Four$', 'Basketball/Israel Super League'),
    (r'^\d{4}(\u2013\d\d)? LNBP (season|[Pp]layoffs|Finals)$', 'Basketball/Mexico LNBP'),
    (r'National Basketball League \(China\)', 'Basketball/China NBL'),
    (r"^\d{4}(\u2013\d\d)? PBA Governors' Cup( [Ff]inals| [Pp]layoffs)?$", "Basketball/PBA Governors' Cup"),
    (r'^\d{4}(\u2013\d\d)? WNBL season$|^\d{4}(\u2013\d\d)? WNBL (Finals|Grand Final)$', 'Basketball/WNBL'),
    (r"^Basketball at the \d{4} Asian Games \u2013 Men's tournament$", 'Basketball/Asian Games Men'),
]
SKIP_HEAD = re.compile(r'pre-?season|exhibition|friendl|all-star|super ?cup|warm-?up|test match', re.I)

OTHER_COMP = re.compile(r'\bcup\b|euroleague|eurocup|champions league|europe cup|eurochallenge', re.I)

def scope_for(title, path):
    for rx, sc in TITLE_RULES:
        if re.search(rx, title):
            both = title + ' > ' + path
            if sc == 'ELW':
                return 'Basketball/EuroLeague Women Qualifiers' if re.search(r'qualif', both, re.I) else 'Basketball/EuroLeague Women'
            if sc.startswith('WCQ:'):
                if re.search(r'pre-?qualif', both, re.I):
                    return 'HELD:FIBA World Cup %s Pre-Qualifiers (not a GAPS scope)' % sc[4:]
                return 'Basketball/FIBA World Cup %s Qualifiers' % sc[4:]
            if sc == 'ASIAPRE':
                return 'Basketball/FIBA Asia Cup Pre-Qualifiers' if re.search(r'pre-?qualif', both, re.I) else None
            if sc == 'BCLQ':
                if re.search(r'qualifying round|qualification (group|round)|pre-qualifier', both, re.I) and not re.search(r'play-?offs?', both, re.I):
                    return 'Basketball/Basketball Champions League Qualification'
                return None
            return sc
    return None

def stage_for(path, title):
    """Stage from the nearest section heading that names one (innermost first), then from the page title."""
    for seg in [x.strip().lower() for x in reversed(path.split(' > '))] + [title.lower()]:
        if re.search(r'third|bronze|3rd', seg): return 'THIRD_PLACE'
        if re.search(r'\b(5th|7th|9th|fifth|seventh|ninth|eleventh|classification|placement|\d+(st|nd|rd|th)?[\u2013-]\d+(st|nd|rd|th)? place)', seg): return 'CLASSIFICATION'
        if re.search(r'quarter', seg): return 'QF'
        if re.search(r'semi', seg): return 'SF'
        if re.search(r'\bfinals?$|\bfinals?\b(?! round| four| six| eight| phase| stage)|championship game|gold medal', seg): return 'FINAL'
        if re.search(r'play-?offs?|play-?ins?|knockout|final round|final four|final six|final eight|final phase|final stage|relegation', seg): return 'PLAYOFF'
        if re.search(r'pre-?qualif|qualif', seg): return 'QUAL'
        if re.search(r'regular season|elimination', seg): return 'REG'
        if re.search(r'group|round|window|preliminary', seg): return 'GROUP'
    return ''

def season_of(title):
    m = re.search(r'\d{4}\u2013\d\d|\d{4}', title)
    return m.group(0).replace('\u2013', '-') if m else ''

def page_year(title):
    """A single calendar year only when the title names one tournament year and no split season."""
    if re.search(r'\d{4}\u2013\d\d', title):
        return None
    ys = re.findall(r'\b(20\d\d)\b', title)
    return int(ys[0]) if len(ys) == 1 else None

BOXES = {'basketballbox', 'basketballbox collapsible', 'basketball box', 'basketballbox2'}
def pick(d, *keys):
    for k in keys:
        if k in d and d[k].strip():
            return d[k]
    return ''

def main():
    gaps = {}
    for r in csv.DictReader(open(GAPS, encoding='utf-8')):
        if r['sport'] == 'Basketball':
            gaps[r['competition']] = set(r['missing_slices'].split())
    prev, prev_sy = collections.defaultdict(list), set()
    for p in PREV:
        for r in csv.DictReader(open(p, encoding='utf-8')):
            prev[(r['scope'], r['date'])].append(r)
            prev_sy.add((r['scope'], r['date'][:4]))
    rows, held, drops, undated = [], [], collections.Counter(), []
    dropped_rows = []
    pages = {}
    for f in sorted(glob.glob(os.path.join(RAW, '*.wiki'))):
        title = urllib.parse.unquote(os.path.basename(f)[:-5]).replace('_', ' ')
        if title.startswith('Template:'):
            title = title[9:]
        text = open(f, encoding='utf-8', errors='replace').read()
        text_nc = re.sub(r'<!--.*?-->', lambda m: ' ' * len(m.group(0)), text, flags=re.S)
        heads = W.headings(text_nc)
        pages[title] = text_nc
        if scope_for(title, '') is None and scope_for(title, 'qualif pre-qualif') is None:
            continue
        py = page_year(title)
        dur = duration_range(text_nc)
        if dur is None and re.search(r' [Ff]inals$', title):     # finals sub-page: use the parent page's stated duration
            pf = os.path.join(RAW, urllib.parse.quote(re.sub(r' [Ff]inals$', '', title).replace(' ', '_'), safe='') + '.wiki')
            if os.path.exists(pf):
                dur = duration_range(open(pf, encoding='utf-8', errors='replace').read())
        n = 0
        for pos, name, body in W.find_templates(text_nc, BOXES):
            n += 1
            path = W.heading_path(heads, pos)
            ref = '%s#box%d | %s' % (title.replace(' ', '_'), n, path)
            sc = scope_for(title, path)
            if sc is None:
                drops['not_in_scope_section'] += 1; continue
            if SKIP_HEAD.search(path) or (OTHER_COMP.search(path) and not re.search(r'FIBA|Asian Games|PBA', sc)):
                drops['excluded_section(preseason/exhibition/all-star/supercup/other competition)'] += 1; continue
            d = W.split_params(body)
            h = W.clean_team(pick(d, 'teama', 'team1', 'home'))
            a = W.clean_team(pick(d, 'teamb', 'team2', 'away'))
            hs = W.clean_score(pick(d, 'scorea', 'score1'))
            as_ = W.clean_score(pick(d, 'scoreb', 'score2'))
            date, how = W.parse_date(pick(d, 'date'), None)
            if date is None and how == 'no_year':
                if dur:
                    date, how = duration_date(dur, pick(d, 'date'))
                if date is None and py and 'PBA' not in title:
                    date, how = W.parse_date(pick(d, 'date'), py)
                if date is None:
                    date, how = season_year_date(title, pick(d, 'date'))
            why = None
            if not h or not a: why = 'missing_team'
            elif hs is None or as_ is None: why = 'no_score(unplayed/blank)'
            elif date is None: why = 'date_' + how
            elif hs == 0 and as_ == 0: why = 'zero_zero'
            if why:
                drops[why] += 1
                dropped_rows.append([sc, title, path, pick(d, 'date')[:40], h, a, pick(d, 'scorea', 'score1')[:20], pick(d, 'scoreb', 'score2')[:20], why])
                continue
            ep = 'FINAL_INCL_OT'
            if hs == as_: ep = 'TIE_AS_SOURCE_TWO_LEG_SUSPECTED'
            elif {hs, as_} in ({20, 0}, {2, 0}) or min(hs, as_) == 0: ep = 'TECHNICAL_RESULT_SUSPECTED'
            if re.search(r'abandon', body, re.I): ep = 'ABANDONED_SCORE_AS_SOURCE'
            if how == 'year_from_page': ref += ' | year_from_page_title'
            if how == 'year_from_season': ref += ' | year_from_season_title'
            if how == 'year_from_duration': ref += ' | year_from_page_duration(%s..%s)' % dur
            stage = stage_for(path, title)
            if sc == 'Basketball/WNBL' and stage == 'GROUP': stage = 'REG'
            if stage == 'GROUP' and re.search(r'[Pp]lay-?offs$|Finals$', title): stage = 'PLAYOFF'
            if sc == "Basketball/FIBA Women's World Cup" and stage == 'REG': stage = 'PLAYOFF'
            seg = text_nc[max([p for p, l, t in heads if p <= pos] or [0]):pos]
            if re.search(r'regular season series|regular season games|season series', seg, re.I):
                stage = 'REG'
            season = season_of(title)
            ty = re.match(r'(\d{4})(\u2013\d\d)? ', title)
            if ty and (ty.group(2) or re.search(r'[Pp]lay-?offs$|Finals$', title)) and 'PBA' not in title:
                y0 = int(ty.group(1))
                lo_, hi_ = ('%d-07-01' % y0, '%d-10-31' % (y0 + 1)) if ty.group(2) else ('%d-07-01' % (y0 - 1), '%d-12-31' % y0)
                if not (lo_ <= date <= hi_):     # a box from another season, or a mistyped year on the page: not admitted
                    drops['date_outside_page_season(not written)'] += 1
                    dropped_rows.append([sc, title, path, pick(d, 'date')[:40], h, a, str(hs), str(as_), 'date_outside_page_season'])
                    continue
            rows.append(dict(scope=sc, sport='Basketball', season=season, date=date, home=h, away=a, home_score=hs,
                             away_score=as_, neutral='', stage=stage, endpoint=ep, source_id=SRC, source_ref=ref))
        # results cross-tables (no dates) -> undated
        for pos, name, body in W.find_templates(text_nc, {'#invoke:sports results'}):
            path = W.heading_path(heads, pos)
            sc = scope_for(title, path)
            if sc is None or sc.startswith('HELD') or SKIP_HEAD.search(path):
                continue
            d = W.split_params(body)
            names = {k[5:].upper(): W.clean_team(v) for k, v in d.items() if k.startswith('name_')}
            for k, v in d.items():
                m = re.fullmatch(r'match_([a-z0-9]+)_([a-z0-9]+)', k)
                if not m: continue
                s = re.fullmatch(r"\s*'*(\d{1,3})\s*[\u2013-]\s*(\d{1,3})'*\s*", W.strip_refs(v))
                if not s: continue
                undated.append(dict(scope=sc, sport='Basketball', season=season_of(title), date='',
                                    home=names.get(m.group(1).upper(), m.group(1).upper()),
                                    away=names.get(m.group(2).upper(), m.group(2).upper()),
                                    home_score=s.group(1), away_score=s.group(2), neutral='', stage=stage_for(path, title) or 'REG',
                                    endpoint='FINAL_INCL_OT', source_id=SRC,
                                    source_ref='%s#results_grid | %s' % (title.replace(' ', '_'), path)))
    # NBA preseason (two-page agreement) handled in nba_preseason()
    pre_rows, pre_unconf, pre_conf = nba_preseason(pages)
    rows += pre_rows
    # ---- window, dedupe, split by gap status
    out, overlap, conflicts, seen = [], [], [], {}
    for r in rows:
        if r['scope'].startswith('HELD:'):
            held.append(r); continue
        if not (LO <= r['date'] <= HI):
            drops['out_of_window'] += 1; continue
        k = (r['scope'], r['date'], r['home'], r['away'])
        if k in seen:
            o = seen[k]
            if (o['home_score'], o['away_score']) != (r['home_score'], r['away_score']):
                conflicts.append([r['scope'], r['date'], r['home'], r['away'], SRC + ':' + o['source_ref'].split(' | ')[0],
                                  '%s-%s' % (o['home_score'], o['away_score']), SRC + ':' + r['source_ref'].split(' | ')[0],
                                  '%s-%s' % (r['home_score'], r['away_score']), '', 'same game boxed twice with different scores; both rows dropped'])
                o['_bad'] = True
            else:
                drops['duplicate_box_same_score'] += 1
            continue
        seen[k] = r
    # same day, same pair reversed
    rev = {}
    for k, r in seen.items():
        kk = (k[0], k[1], frozenset((k[2], k[3])))
        if kk in rev and not r.get('_bad'):
            o = rev[kk]
            if (o['home_score'], o['away_score']) == (r['away_score'], r['home_score']):
                drops['duplicate_box_teams_listed_in_reverse_same_score'] += 1
            else:
                conflicts.append([r['scope'], r['date'], o['home'], o['away'], SRC + ':' + o['source_ref'].split(' | ')[0],
                                  '%s-%s' % (o['home_score'], o['away_score']), SRC + ':' + r['source_ref'].split(' | ')[0],
                                  '%s-%s' % (r['home_score'], r['away_score']), '', 'same pair twice on one day, different scores; second row dropped'])
            r['_bad'] = True
        else:
            rev[kk] = r
    import unicodedata, datetime
    STOP = {'basket', 'basketball', 'club', 'team', 'women', 'city', 'united', 'sporting', 'sport', 'spor', 'kulubu'}
    def tok(x):
        x = unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode().lower()
        return set(w for w in re.findall(r'[a-z]+', x) if len(w) > 3) - STOP
    def near(scope, date):
        d = datetime.date.fromisoformat(date)
        out_ = []
        for k in (-1, 0, 1):
            out_ += prev.get((scope, (d + datetime.timedelta(days=k)).isoformat()), [])
        return out_
    cc = collections.defaultdict(lambda: [0, 0, 0])
    for r in seen.values():
        if r.get('_bad'): continue
        y = r['date'][:4]
        if y not in gaps.get(r['scope'], set()):
            drops['year_not_in_GAPS'] += 1; overlap.append(r); continue
        if (r['scope'], y) not in prev_sy:
            out.append(r); continue
        # scope-year already has rows from an earlier pass: compare, and write only games the earlier pass lacks
        mine = (tok(r['home']), tok(r['away']))
        ps = near(r['scope'], r['date'])
        named = [p for p in ps if (tok(p['home']) & mine[0] and tok(p['away']) & mine[1]) or (tok(p['home']) & mine[1] and tok(p['away']) & mine[0])]
        mysc = {int(r['home_score']), int(r['away_score'])}
        same_day = [p for p in named if p['date'] == r['date']]
        other_day_same_score = [p for p in named if p['date'] != r['date'] and {int(p['home_score']), int(p['away_score'])} == mysc]
        if same_day or other_day_same_score:
            p = (same_day or other_day_same_score)[0]
            cc[r['scope']][0] += 1
            if {int(p['home_score']), int(p['away_score'])} == mysc and p['date'] == r['date']:
                cc[r['scope']][1] += 1
            else:
                cc[r['scope']][2] += 1
                conflicts.append([r['scope'], r['date'], r['home'], r['away'], SRC + ':' + r['source_ref'].split(' | ')[0],
                                  '%s-%s' % (r['home_score'], r['away_score']), p['source_id'] + ':' + p['source_ref'][:60],
                                  '%s-%s on %s (%s v %s)' % (p['home_score'], p['away_score'], p['date'], p['home'], p['away']), '',
                                  'cross-check with earlier pass: same teams, different score or date; not settled; row not written here'])
            overlap.append(r); continue
        if any({int(p['home_score']), int(p['away_score'])} == mysc for p in prev.get((r['scope'], r['date']), [])):
            drops['same_date_same_score_as_earlier_pass_names_differ(not written)'] += 1
            overlap.append(r); continue
        r['source_ref'] += ' | complements_earlier_pass'
        out.append(r)
    out.sort(key=lambda r: (r['scope'], r['date'], r['home'], r['away']))
    # ---- dated regular-season boxes against the undated results grid of the same season (same site, different table)
    def tk(x):
        x = unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode().lower()
        return frozenset(w for w in re.findall(r'[a-z]+', x) if len(w) > 2)
    grid = collections.defaultdict(list)
    for u in undated: grid[(u['scope'], u['season'])].append(u)
    gc = collections.defaultdict(lambda: [0, 0, 0]); keep = []
    for r in out:
        if r['stage'] == 'REG':
            y, m = int(r['date'][:4]), int(r['date'][5:7])
            ssn = '%d-%02d' % ((y, (y + 1) % 100) if m >= 8 else (y - 1, y % 100))
            c = [u for u in grid.get((r['scope'], ssn), []) if tk(u['home']) & tk(r['home']) and tk(u['away']) & tk(r['away'])]
            if len(c) == 1:
                u = c[0]
                if (str(u['home_score']), str(u['away_score'])) == (str(r['home_score']), str(r['away_score'])):
                    gc[r['scope']][0] += 1
                else:
                    gc[r['scope']][1] += 1
                    conflicts.append([r['scope'], r['date'], r['home'], r['away'], SRC + ':' + r['source_ref'].split(' | ')[0],
                                      '%s-%s' % (r['home_score'], r['away_score']), SRC + ':' + u['source_ref'].split(' | ')[0],
                                      '%s-%s' % (u['home_score'], u['away_score']), '',
                                      'dated game box and the season results grid on Wikipedia give different scores; row not written'])
                    continue
            else:
                gc[r['scope']][2] += 1
        keep.append(r)
    out = keep
    with open(os.path.join(HERE, 'grid_crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['scope', 'agree', 'disagree', 'no_single_grid_cell'])
        for k_, v_ in sorted(gc.items()): w.writerow([k_] + v_)
    for c in pre_conf: conflicts.append(c)
    # ---- write
    def wcsv(path, cols, data):
        with open(path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f); w.writerow(cols)
            for r in data:
                w.writerow([r[c] for c in cols] if isinstance(r, dict) else r)
    wcsv(os.path.join(PRIV, 'matches.csv'), COLS, out)
    wcsv(os.path.join(PRIV, 'undated.csv'), COLS, undated)
    wcsv(os.path.join(PRIV, 'overlap_rows_not_written.csv'), COLS, overlap)
    wcsv(os.path.join(PRIV, 'held_out_of_scope.csv'), COLS, held)
    wcsv(os.path.join(PRIV, 'dropped_boxes.csv'), ['scope', 'page', 'section', 'date_raw', 'home', 'away', 'score1_raw', 'score2_raw', 'reason'], dropped_rows)
    wcsv(os.path.join(PRIV, 'nba_preseason_unconfirmed.csv'), ['season', 'date', 'page_team', 'opponent', 'at', 'team_score', 'opp_score', 'reason'], pre_unconf)
    wcsv(os.path.join(HERE, 'conflicts.csv'), ['scope', 'date', 'home', 'away', 'source_a', 'score_a', 'source_b', 'score_b', 'ref', 'note'], conflicts)
    cov = collections.defaultdict(list)
    for r in out: cov[(r['scope'], r['date'][:4])].append(r)
    with open(os.path.join(HERE, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
        for (sc, y), rs in sorted(cov.items()):
            em = collections.Counter(r['endpoint'] for r in rs)
            w.writerow([sc, y, SRC, len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs),
                        ';'.join('%s=%d' % kv for kv in sorted(em.items()))])
    with open(os.path.join(HERE, 'crosscheck.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['scope', 'compared', 'agree', 'disagree'])
        for k, v in sorted(cc.items()): w.writerow([k] + v)
    log = ['rows written %d; overlap (not written) %d; held %d; undated %d; conflicts %d' % (len(out), len(overlap), len(held), len(undated), len(conflicts)),
           'drops: ' + ', '.join('%s=%d' % kv for kv in sorted(drops.items())),
           'unknown country codes kept as code: ' + ' '.join(sorted(W.UNKNOWN_CODES)),
           'scope-years: %d' % len(cov), NBA_STATS]
    open(os.path.join(PRIV, 'normalize_log.txt'), 'w').write('\n'.join(log) + '\n')
    print('\n'.join(log))

def duration_range(text):
    """(start_iso, end_iso) from the infobox 'duration' / 'dates' line when it names full dates spanning < 13 months."""
    m = re.search(r'^\|\s*(?:duration|dates?|season_dates)\s*=\s*(.+)$', text[:6000], re.M)
    if not m:
        return None
    v = re.sub(r'<br\s*/?>', ' ; ', W.strip_refs(m.group(1)))
    v = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', v); v = re.sub(r'\{\{[^{}]*\}\}', ' ', v)
    full = []
    for x in re.finditer(r'([A-Z][a-z]{2,8}) (\d{1,2})(?:\s*[\u2013-]\s*\d{1,2})?, (\d{4})|(\d{1,2}) ([A-Z][a-z]{2,8}) (\d{4})', v):
        d, _ = W.parse_date('%s %s %s' % ((x.group(2), x.group(1), x.group(3)) if x.group(1) else (x.group(4), x.group(5), x.group(6))))
        if d: full.append(d)
    if not full:
        return None
    end = max(full)
    if re.search(r'present', v, re.I):
        end = HI
    first = re.search(r'([A-Z][a-z]{2,8}) (\d{1,2})|(\d{1,2}) ([A-Z][a-z]{2,8})', v)
    mon, day = (first.group(1), first.group(2)) if first.group(1) else (first.group(4), first.group(3))
    y0 = int(min(full)[:4])
    start = None
    for yy in (y0, y0 - 1):
        d, _ = W.parse_date('%s %s %d' % (day, mon, yy))
        if d and d <= min(full):
            start = d; break
    if not start or start > end:
        return None
    import datetime
    if (datetime.date.fromisoformat(end) - datetime.date.fromisoformat(start)).days > 395:
        return None
    return (start, end)

def duration_date(dur, raw):
    import datetime
    lo = (datetime.date.fromisoformat(dur[0]) - datetime.timedelta(days=3)).isoformat()
    hi = (datetime.date.fromisoformat(dur[1]) + datetime.timedelta(days=3)).isoformat()
    hits = []
    for yy in range(int(dur[0][:4]), int(dur[1][:4]) + 1):
        d, how = W.parse_date(raw, yy)
        if d and lo <= d <= hi:
            hits.append(d)
    if len(hits) == 1:
        return hits[0], 'year_from_duration'
    return None, 'no_year'

def season_year_date(title, raw):
    """Day-and-month dates on a split-season page 'Y-YY ...': September-December -> Y, January-July -> Y+1.
    Not applied to 2019-20 and 2020-21 (seasons moved by the pandemic) nor to August dates."""
    m = re.match(r'(\d{4})\u2013\d\d ', title)
    if not m or m.group(1) in ('2019', '2020'):
        return None, 'no_year'
    y = int(m.group(1))
    for yy in (y, y + 1):
        d, how = W.parse_date(raw, yy)
        if d:
            mo = int(d[5:7])
            if (yy == y and mo >= 9) or (yy == y + 1 and mo <= 7):
                return d, 'year_from_season'
    return None, 'no_year'

NBA_NICK2 = {'Trail Blazers'}
def nba_aliases(teams):
    al = collections.defaultdict(set)
    for t in teams:
        nick = ' '.join(t.split()[-2:]) if ' '.join(t.split()[-2:]) in NBA_NICK2 else t.split()[-1]
        city = t[:-len(nick)].strip()
        for a in (t, nick, city, city.replace('Los Angeles', 'L.A.') + ' ' + nick, city.replace('Los Angeles', 'LA') + ' ' + nick):
            al[a.lower()].add(t)
    return {k: list(v)[0] for k, v in al.items() if len(v) == 1}

def nba_preseason(pages):
    """NBA pre-season: a game is written only when both teams' season pages list it with the same date and score and
    exactly one of them marks it as an away game ('@')."""
    tp = {}
    for title, text in pages.items():
        m = re.match(r'(\d{4})\u2013(\d{2}) (.+) season$', title)
        if m and '{{NBA game log' in text:
            tp[(int(m.group(1)), m.group(3))] = (title, text)
    by_season = collections.defaultdict(set)
    for (y, t) in tp: by_season[y].add(t)
    claims, unconf, conf, rows = collections.defaultdict(list), [], [], []
    st = collections.Counter()
    for (y, team), (title, text) in sorted(tp.items()):
        al = nba_aliases(by_season[y])
        m = re.search(r'\{\{NBA game log start\|[^}]*pre-?season\s*=\s*yes.*?\{\{NBA game log end', text, re.S | re.I)
        if not m:
            m2 = re.search(r'^==\s*Pre-?season\s*==\s*$(.*?)(?=^==[^=])', text, re.S | re.M | re.I)
            m = re.search(r'\{\{NBA game log start.*?\{\{NBA game log end', m2.group(1), re.S) if m2 else None
        if not m:
            st['pages_without_preseason_log'] += 1; continue
        for r in re.split(r'\n\|-', m.group(0))[1:]:
            cells = [c.strip() for c in re.split(r'\n\|', r)]
            style, cells = cells[0].lower(), cells[1:]
            if len(cells) < 4 or not re.match(r'\d+$', cells[0]):
                continue
            st['log_rows'] += 1
            oppc = W.strip_refs(cells[2])
            at = oppc.lstrip().startswith('@') or oppc.lstrip().lower().startswith('at ')
            lm = re.search(r'\[\[([^\]|]+)', oppc)
            opp = None
            if lm:
                o = re.sub(r' season$', '', re.sub(r'^\d{4}[\u2013-]\d{2,4} ', '', lm.group(1).strip()))
                opp = o if o in by_season[y] else al.get(o.lower())
            if opp is None:
                opp = al.get(W.clean_team(oppc).lstrip('@ ').replace('vs. ', '').replace('vs ', '').strip().lower())
            if opp is None or opp == team:
                st['opponent_not_an_nba_page_team'] += 1
                unconf.append([y, cells[1][:20], team, W.clean_team(oppc)[:40], '@' if at else '', '', '', 'OPPONENT_NOT_AN_NBA_TEAM_PAGE'])
                continue
            g = re.search(r'\{\{NBA game\|([^}]*)\}\}', cells[3])
            date = pf = pa = None
            if g:
                prm = W.split_params('|' + g.group(1))
                if prm.get('pf', '').isdigit() and prm.get('pa', '').isdigit():
                    pf, pa = int(prm['pf']), int(prm['pa'])
                if re.fullmatch(r'\d{8}', prm.get('date', '')):
                    d = prm['date']; date = '%s-%s-%s' % (d[:4], d[4:6], d[6:])
            if pf is None:
                sm = re.search(r"\b([WL])\s*'*\s*(\d{2,3})\s*[\u2013-]\s*(\d{2,3})", re.sub(r'https?://\S+', '', W.strip_refs(cells[3])))
                if not sm or sm.group(2) == sm.group(3):
                    st['no_score'] += 1; continue
                x, z = int(sm.group(2)), int(sm.group(3))
                pf, pa = (max(x, z), min(x, z)) if sm.group(1) == 'W' else (min(x, z), max(x, z))
            d2, how = W.parse_date(cells[1], y)
            if date is None:
                date = d2
            elif d2 and d2 != date:
                st['date_cell_vs_template_differ'] += 1; date = None
            if not date or not (8 <= int(date[5:7]) <= 12) or int(date[:4]) != y:
                st['no_date_or_implausible'] += 1; continue
            claims[(date, frozenset((team, opp)))].append(dict(team=team, opp=opp, at=at, pf=pf, pa=pa, page=title.replace(' ', '_')))
    for (date, pair), cl in sorted(claims.items(), key=lambda kv: (kv[0][0], sorted(kv[0][1]))):
        by = {}
        for c in cl: by.setdefault(c['team'], c)
        y = int(date[:4])
        if len(by) < 2:
            c = cl[0]; st['single_page_only'] += 1
            unconf.append([y, date, c['team'], c['opp'], '@' if c['at'] else '', c['pf'], c['pa'], 'ONE_PAGE_ONLY']); continue
        a, b = [by[t] for t in sorted(by)]
        if (a['pf'], a['pa']) != (b['pa'], b['pf']):
            st['pages_disagree_score'] += 1
            conf.append(['Basketball/NBA Preseason', date, a['team'], b['team'], SRC + ':' + a['page'], '%d-%d' % (a['pf'], a['pa']),
                         SRC + ':' + b['page'], '%d-%d' % (b['pa'], b['pf']), '', 'two team pages give different scores; row not written'])
            continue
        if a['at'] == b['at']:
            st['home_side_unclear'] += 1
            unconf.append([y, date, a['team'], b['team'], '', a['pf'], a['pa'], 'HOME_SIDE_UNCLEAR(both or neither page marks @)']); continue
        home, away = (b, a) if a['at'] else (a, b)
        rows.append(dict(scope='Basketball/NBA Preseason', sport='Basketball', season='%d-%02d' % (y, (y + 1) % 100), date=date,
                         home=home['team'], away=away['team'], home_score=home['pf'], away_score=home['pa'], neutral='',
                         stage='PRESEASON', endpoint='FINAL_INCL_OT' if home['pf'] + home['pa'] >= 120 else 'ABANDONED_OR_PARTIAL_SUSPECTED',
                         source_id=SRC, source_ref='%s + %s | both team pages agree | year_from_season_title' % (home['page'], away['page'])))
        st['confirmed'] += 1
    global NBA_STATS
    NBA_STATS = 'nba_preseason: team pages=%d %s' % (len(tp), dict(sorted(st.items())))
    return rows, unconf, conf

NBA_STATS = ''
if __name__ == '__main__':
    main()
