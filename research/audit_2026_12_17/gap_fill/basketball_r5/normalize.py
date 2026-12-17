#!/usr/bin/env python3
"""basketball_r5 normaliser: raw cache -> matches.csv (+ undated.csv, excluded.csv).  Run: python3 -I normalize.py
Sources:
  cba_datahub   official Chinese Basketball Association datahub JSON (NBL competitionId=58, seasons 2020..2026-27)
  wikipedia_zh  zh.wikipedia "<year>年全国男子篮球联赛" season pages (NBL 2012-2014 game tables)
  wikipedia_en  en.wikipedia "<season> Algerian Basketball Championship" pages (results matrix, day lists, game boxes)
  radioalgerie  news.radioalgerie.dz matchday reports (Algeria Super Division), only rows whose date is explicit
  elsalvador_news  Salvadoran press reports (LMB), only rows whose date is explicit
Deterministic: same cache -> same output.
"""
import os, re, csv, json, glob, hashlib, datetime, urllib.parse, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5')
RAW = os.path.join(PRIV, 'raw')
LO, HI = '2011-12-16', '2026-12-15'
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint', 'source_id', 'source_ref']
rows, undated, excluded = [], [], []

def cached(sid, url):
    p = os.path.join(RAW, sid, hashlib.sha1(url.encode()).hexdigest() + '.html')
    return open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else None

def add(scope, season, date, home, away, hs, as_, stage, endpoint, sid, ref, neutral=''):
    r = dict(scope=scope, sport='Basketball', season=season, date=date, home=home.strip(), away=away.strip(),
             home_score=str(hs), away_score=str(as_), neutral=neutral, stage=stage, endpoint=endpoint, source_id=sid, source_ref=ref)
    try:
        h, a = int(hs), int(as_)
    except Exception:
        excluded.append(dict(r, reason='NON_NUMERIC_SCORE')); return
    if {h, a} == {20, 0} or (h == 0 or a == 0):
        excluded.append(dict(r, reason='FORFEIT_AWARDED_20_0')); return
    if not date:
        if scope == 'Basketball/China NBL' and season == '2011':
            excluded.append(dict(r, reason='SEASON_2011_ENDED_BEFORE_WINDOW')); return
        undated.append(r); return
    if not (LO <= date <= HI):
        excluded.append(dict(r, reason='OUTSIDE_WINDOW')); return
    rows.append(r)

# ---------------------------------------------------------------- China NBL: CBA datahub
def do_cba():
    seen = {}
    for f in sorted(glob.glob(os.path.join(RAW, 'cba_datahub', '*.html'))):
        d = json.load(open(f))
        data = d.get('data')
        if not isinstance(data, list):
            continue
        for day in data:
            for g in day.get('games', []):
                seen[g['gameId']] = g
    for gid in sorted(seen):
        g = seen[gid]
        st, per, mins = g.get('gameStatus'), g.get('currentPeriod') or '', g.get('minutes') or ''
        finished = st == 4 or (st == 3 and mins == '00:00' and (per.startswith('第四节') or per.startswith('加时'))) or (st == 1 and mins == '已结束')
        stage = 'REG' if g['phase'] == '常规赛' else 'PLAYOFF'
        ref = f"gameId={gid} | {g['phaseNameNew']} {g['gameName']} | status={st} {per} | date_basis=local(Beijing)"
        if not finished:
            if g['gameDate'] <= HI:
                excluded.append(dict(scope='Basketball/China NBL', sport='Basketball', season=g['seasonName'], date=g['gameDate'], home=g['homeName'], away=g['awayName'],
                                     home_score=g['homeScore'], away_score=g['awayScore'], neutral='', stage=stage, endpoint='', source_id='cba_datahub', source_ref=ref, reason='NOT_FINISHED_STATUS'))
            continue
        add('Basketball/China NBL', g['seasonName'], g['gameDate'], g['homeName'], g['awayName'], g['homeScore'], g['awayScore'],
            stage, 'FINAL_INCL_OT', 'cba_datahub', ref)

# ---------------------------------------------------------------- shared table expansion
def expand(table):
    from bs4 import NavigableString
    grid = {}; r = 0
    for tr in table.find_all('tr'):
        if tr.find_parent('table') is not table:
            continue
        c = 0
        for cell in tr.find_all(['td', 'th'], recursive=False):
            while (r, c) in grid: c += 1
            for sup in cell.find_all('sup'): sup.decompose()
            txt = re.sub(r'\s+', ' ', cell.get_text(' ', strip=True))
            rs = int(re.sub(r'\D', '', cell.get('rowspan', '1')) or 1); cs = int(re.sub(r'\D', '', cell.get('colspan', '1')) or 1)
            for i in range(rs):
                for j in range(cs): grid[(r + i, c + j)] = txt
            c += cs
        r += 1
    out = []
    for i in range(r):
        cols = sorted(k[1] for k in grid if k[0] == i)
        out.append([grid.get((i, j), '') for j in range(max(cols) + 1)] if cols else [])
    return out

# ---------------------------------------------------------------- China NBL: zh.wikipedia 2012-2016
def zh_date(s, year):
    s = s.replace('（', '(')
    m = re.match(r'(\d{4})-(\d{1,2})-(\d{1,2})', s)
    if m:
        return '%04d-%02d-%02d' % tuple(map(int, m.groups())), 'page_full_date'
    m = re.match(r'(\d{1,2})月(\d{1,2})日', s)
    if m:
        return '%04d-%02d-%02d' % (year, int(m.group(1)), int(m.group(2))), 'month_day+season_year'
    return None, None

def do_zh():
    from bs4 import BeautifulSoup
    for year in range(2011, 2017):
        url = 'https://zh.wikipedia.org/wiki/' + urllib.parse.quote(f'{year}年全国男子篮球联赛')
        t = cached('wikipedia_zh', url)
        if not t: continue
        soup = BeautifulSoup(t, 'lxml')
        for k, tab in enumerate(soup.find_all('table')):
            g = expand(tab)
            if not g: continue
            hdr = g[0]
            if not ('主队' in hdr and '比分' in hdr and '客队' in hdr): continue
            ih, isc, ia = hdr.index('主队'), hdr.index('比分'), hdr.index('客队')
            idt = hdr.index('日期') if '日期' in hdr else None
            irnd = hdr.index('轮次') if '轮次' in hdr else None
            h = tab.find_previous(['h2', 'h3', 'h4']); head = h.get_text(' ', strip=True) if h else ''
            stage = 'PLAYOFF' if any(x in head for x in ('季后赛', '决赛')) or (irnd is not None and any(not re.fullmatch(r'\d+', row[irnd] or '0') for row in g[1:] if len(row) > irnd)) else ('QUALIFIER' if any(x in head for x in ('资格', '晋级', 'B组', '赛果')) else 'REG')
            for i, row in enumerate(g[1:], 1):
                if len(row) <= max(ih, isc, ia): continue
                m = re.fullmatch(r'(\d{2,3})\s*[:：\-–]\s*(\d{2,3})', row[isc])
                if not m: continue
                date, basis = zh_date(row[idt], year) if idt is not None else (None, None)
                ref = f"{year}年全国男子篮球联赛 table#{k} row{i} [{head}] | date_basis={basis}"
                add('Basketball/China NBL', str(year), date, row[ih], row[ia], m.group(1), m.group(2), stage, 'FINAL_INCL_OT', 'wikipedia_zh', ref)

# ---------------------------------------------------------------- Algeria: en.wikipedia
MON = {m: i for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}
MON.update({'avr': 4, 'mai': 5, 'juin': 6, 'juil': 7, 'fev': 2, 'fév': 2, 'janv': 1, 'déc': 12, 'sept': 9})
WD = {'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4, 'sat': 5, 'sun': 6, 'the': None}

def season_year(y1, month):
    return y1 if month >= 8 else y1 + 1

def resolve(y1, day, month, year=None, wd=None):
    """Return (date, basis) or (None, reason). Season y1-(y1+1); Aug-Dec -> y1, Jan-Jul -> y1+1."""
    sy = season_year(y1, month)
    try:
        dsy = datetime.date(sy, month, day)
    except ValueError:
        return None, 'BAD_DATE'
    if year is None:
        if wd is not None and dsy.weekday() != wd:
            return None, 'WEEKDAY_MISMATCH'
        return dsy.isoformat(), 'day_month+season_year' + ('+weekday_ok' if wd is not None else '')
    if year == sy:
        if wd is not None and dsy.weekday() != wd:
            return None, 'WEEKDAY_MISMATCH'
        return dsy.isoformat(), 'page_full_date' + ('+weekday_ok' if wd is not None else '')
    # page year contradicts season: accept season year only if a printed weekday confirms it
    if wd is not None and dsy.weekday() == wd:
        return dsy.isoformat(), f'page_year_{year}_contradicts_season;season_year_confirmed_by_weekday'
    return None, f'PAGE_YEAR_{year}_CONTRADICTS_SEASON'

DATE_RES = [
    re.compile(r'(?:(?P<wd>Mon|Tue|Wed|Thu|Fri|Sat|Sun|The)[a-z]*,?\s+)?(?<![\w])(?P<d>\d{1,2})\s+(?P<m>[A-Za-zéû]{3,9})\.?\s*(?P<y>\d{4})?'),
    re.compile(r'(?:(?P<wd>Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+)?(?P<m>[A-Z][a-z]{2,8})\s+(?P<d>\d{1,2})(?:,\s*(?P<y>\d{4}))?'),
]

def parse_date_text(s, y1):
    for rx in DATE_RES:
        for m in rx.finditer(s):
            mon = MON.get(m.group('m').lower()[:4]) or MON.get(m.group('m').lower()[:3])
            if not mon: continue
            wd = WD.get((m.group('wd') or '').lower()[:3]) if m.group('wd') else None
            y = int(m.group('y')) if m.group('y') else None
            return resolve(y1, int(m.group('d')), mon, y, wd)
    return None, 'NO_DATE_TEXT'

SC = re.compile(r'^(\d{1,3})\s*[–:\-]\s*(\d{1,3})(?:\s*\(OT\))?$')

def do_en_algeria():
    from bs4 import BeautifulSoup
    for y1 in range(2010, 2027):
        title = f'{y1}%E2%80%93{(y1 + 1) % 100:02d}_Algerian_Basketball_Championship'
        url = 'https://en.wikipedia.org/wiki/' + title
        t = cached('wikipedia_en', url)
        if not t or 'Algerian Basketball Championship' not in t[:5000] and 'Algerian_Basketball' not in t[:20000]:
            continue
        season = f'{y1}-{(y1 + 1) % 100:02d}'
        soup = BeautifulSoup(t, 'lxml')
        used_tables = set()
        tables = soup.find_all('table')
        for k, tab in enumerate(tables):
            g = expand(tab)
            if len(g) < 3: continue
            hdr = g[0]
            h = tab.find_previous(['h2', 'h3', 'h4']); head = h.get_text(' ', strip=True) if h else ''
            # (1) results matrix: header of 3-letter codes, rows = teams, cells 'h–a d Mon r(l)'
            codes = [c for c in hdr[1:] if c]
            if len(codes) >= 6 and all(re.fullmatch(r'[A-Z][A-Za-z+]{1,6}', c) for c in codes[:6]):
                teams = [r[0] for r in g[1:] if r and r[0] and r[0] not in ('Record',)]
                n = len(codes) - (1 if codes[-1].startswith('Rec') else 0)
                teams = teams[:n]
                if len(teams) != n:
                    continue
                diag_ok = all((g[i + 1][i + 1] if len(g[i + 1]) > i + 1 else '') in ('', '—', '–', '—') for i in range(n))
                for i in range(n):
                    row = g[i + 1]
                    for j in range(n):
                        if i == j or len(row) <= j + 1: continue
                        cell = row[j + 1]
                        m = re.match(r'^(\d{1,3})\s*[–\-]\s*(\d{1,3})(\s*\(OT\))?\s*(.*)$', cell)
                        if not m: continue
                        rest = m.group(4).replace('0ct', 'Oct')
                        md = re.match(r'(\d{1,2})\s+([A-Za-zé]{3,5})\b\s*(\d+)?\s*(\((\d)\))?', rest)
                        ref = f"{season} matrix table#{k} [{head}] {teams[i]} v {codes[j]} cell='{cell}' diag_ok={diag_ok}"
                        if md:
                            mon = MON.get(md.group(2).lower()[:4]) or MON.get(md.group(2).lower()[:3])
                            date, basis = resolve(y1, int(md.group(1)), mon) if mon else (None, 'BAD_MONTH')
                        else:
                            date, basis = None, 'NO_DATE_IN_CELL'
                        ref += f' | date_basis={basis}'
                        add('Basketball/Algeria Super Division', season, date, teams[i], teams[j], m.group(1), m.group(2), 'REG',
                            'FINAL_INCL_OT', 'wikipedia_en', ref)
                used_tables.add(k)
                continue
            # (2) day lists: a full-width date row followed by [home, 'h : a', away]
            if any(len(set(r)) == 1 and r and re.search(r'\d{4}|\d{1,2} [A-Z][a-z]+', r[0]) for r in g):
                cur = (None, 'NO_DATE_ROW'); cur_txt = ''
                for i, r in enumerate(g):
                    if r and len(set(r)) == 1 and r[0]:
                        cur = parse_date_text(r[0], y1); cur_txt = r[0]; continue
                    if len(r) >= 3:
                        m = SC.match(r[1])
                        if m and r[0] and r[2]:
                            date, basis = cur
                            ref = f"{season} daylist table#{k} [{head}] row{i} date_text='{cur_txt}' | date_basis={basis}"
                            h2 = tab.find_previous('h2'); head2 = h2.get_text(' ', strip=True) if h2 else ''
                            stage = 'PLAYDOWN' if re.search(r'(?i)play-?down|playdown|relegation', head + ' ' + head2) else ('PLAYOFF' if re.search(r'(?i)play-?off|final|tournament|results in detail', head) else 'REG')
                            add('Basketball/Algeria Super Division', season, date if date and date[:2] == '20' else None, r[0], r[2], m.group(1), m.group(2), stage, 'FINAL_INCL_OT', 'wikipedia_en', ref)
                used_tables.add(k)
                continue
        # (3) game boxes: a table whose first row is [.., home, 'h – a', away, ..] or 'Home 103 , Away 73'
        for k, tab in enumerate(tables):
            if k in used_tables: continue
            g = expand(tab)
            if not g or len(g) > 5: continue
            r0 = g[0]
            home = away = None
            for j in range(1, len(r0) - 1):
                m = SC.match(r0[j])
                if m and r0[j - 1] and r0[j + 1] and not SC.match(r0[j - 1]):
                    home, away, hs, as_ = r0[j - 1], r0[j + 1], m.group(1), m.group(2)
                    pre = ' '.join(r0[:j - 1]); break
            if home is None:
                m = re.match(r'^(.+?)\s+(\d{2,3})\s*,\s*(.+?)\s+(\d{2,3})$', r0[0]) if r0 else None
                if not m: continue
                home, hs, away, as_ = m.group(1), m.group(2), m.group(3), m.group(4); pre = ''
            if not any('Scoring by quarter' in c for r in g for c in r):
                continue
            # date: inside the row (e.g. 'May 31, 2024 Round 1') or in sibling tables of the same box div
            date_txt = pre
            if not re.search(r'\d', date_txt or ''):
                par = tab.parent
                sib = ' '.join(x.get_text(' ', strip=True) for x in par.find_all('table', recursive=False) if x is not tab) if par else ''
                date_txt = sib
                if not re.search(r'[A-Za-z]{3,9}\.? \d{1,2}|\d{1,2} [A-Za-z]{3,9}', date_txt):
                    prev = tab.find_previous(string=re.compile(r'(\d{1,2} (January|February|March|April|May|June|July|August|September|October|November|December))|((January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2})'))
                    date_txt = str(prev) if prev else ''
            date, basis = parse_date_text(date_txt, y1)
            h = tab.find_previous(['h2', 'h3', 'h4']); head = h.get_text(' ', strip=True) if h else ''
            h2 = tab.find_previous('h2'); head2 = h2.get_text(' ', strip=True) if h2 else ''
            stage = 'PLAYDOWN' if re.search(r'(?i)play-?down', head + ' ' + head2) else ('FINAL' if re.search(r'(?i)final|leg|decisive', head) else 'PLAYOFF')
            ref = f"{season} gamebox table#{k} [{head}] date_text='{date_txt[:60]}' | date_basis={basis}"
            add('Basketball/Algeria Super Division', season, date, home, away, hs, as_, stage, 'FINAL_INCL_OT', 'wikipedia_en', ref)

# ---------------------------------------------------------------- Algeria: Genius Sports hosted pages of FABB (official)
def do_genius():
    from bs4 import BeautifulSoup
    import capture
    seen = {}
    for comp, url in capture.genius_urls():
        t = cached('genius_fabb', url)
        if not t: continue
        soup = BeautifulSoup(t, 'lxml')
        for mw in soup.select('div.match-wrap'):
            mid = (mw.get('id') or '').replace('extfix_', '')
            if not mid or mid in seen: continue
            seen[mid] = (comp, url, mw)
    for mid in sorted(seen, key=int):
        comp, url, mw = seen[mid]
        status = [c for c in mw.get('class', []) if c.startswith('STATUS_')]
        tm = mw.select_one('div.match-time span'); tm = tm.get_text(' ', strip=True) if tm else ''
        ht = mw.select_one('div.home-team span.team-name-full'); at = mw.select_one('div.away-team span.team-name-full')
        hs = mw.select_one('div.homescore'); as_ = mw.select_one('div.awayscore')
        hs = hs.get_text(strip=True) if hs else ''; as_ = as_.get_text(strip=True) if as_ else ''
        try:
            dt = datetime.datetime.strptime(tm, '%b %d, %Y, %I:%M %p'); date = dt.date().isoformat()
        except ValueError:
            date = None
        season = '2025-26' if comp == 41620 else '2026-27'
        qs = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        stage = 'REG' if qs.get('matchType', [''])[0] == 'REGULAR' else 'PLAYOFF'
        ref = f"genius FABB competition {comp} match {mid} | {tm} | {status[0] if status else ''} | date_basis=local_time_as_listed"
        if 'STATUS_COMPLETE' not in status:
            if date and date <= HI:
                excluded.append(dict(scope='Basketball/Algeria Super Division', sport='Basketball', season=season, date=date, home=ht.get_text(strip=True) if ht else '',
                                     away=at.get_text(strip=True) if at else '', home_score=hs, away_score=as_, neutral='', stage=stage, endpoint='', source_id='genius_fabb', source_ref=ref, reason='NOT_COMPLETE'))
            continue
        add('Basketball/Algeria Super Division', season, date, ht.get_text(strip=True), at.get_text(strip=True), hs, as_, stage, 'FINAL_INCL_OT', 'genius_fabb', ref)

# ---------------------------------------------------------------- news-derived rows (hand-verified extraction files)
def do_news():
    for sid in ('radioalgerie', 'algerie360', 'elsalvador_news', 'china_news'):
        p = os.path.join(PRIV, f'news_rows_{sid}.csv')
        if not os.path.exists(p): continue
        for r in csv.DictReader(open(p, encoding='utf-8')):
            add(r['scope'], r['season'], r['date'], r['home'], r['away'], r['home_score'], r['away_score'], r['stage'], r['endpoint'], sid, r['source_ref'], neutral=r.get('neutral', ''))

def main():
    do_cba(); do_zh(); do_en_algeria(); do_genius(); do_news()
    # de-duplicate exact (scope,date,home,away,source_id); keep first, log the rest
    seen, out = set(), []
    for r in rows:
        k = (r['scope'], r['date'], r['home'], r['away'], r['source_id'])
        if k in seen:
            excluded.append(dict(r, reason='DUPLICATE_KEY')); continue
        seen.add(k); out.append(r)
    out.sort(key=lambda r: (r['scope'], r['date'], r['home'], r['away'], r['source_id']))
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, HDR); w.writeheader(); w.writerows(out)
    with open(os.path.join(PRIV, 'undated.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, HDR); w.writeheader(); w.writerows(sorted(undated, key=lambda r: (r['scope'], r['season'], r['home'], r['away'])))
    with open(os.path.join(PRIV, 'excluded.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, HDR + ['reason']); w.writeheader(); w.writerows(sorted(excluded, key=lambda r: (r['scope'], str(r['date']), r['home'], r['away'])))
    print('matches', len(out), 'undated', len(undated), 'excluded', len(excluded))

if __name__ == '__main__':
    main()
