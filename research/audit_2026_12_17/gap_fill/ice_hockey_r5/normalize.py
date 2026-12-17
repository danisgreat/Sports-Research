#!/usr/bin/env python3
"""ice_hockey_r5 normaliser: cached raw pages -> matches.csv (+ side files). Deterministic; run with python3 -I.
Sources: jas_ligasy (official Jastar Hokei Ligasy site), leijonat (Finnish federation results service JSON),
lhf (Latvian federation site, 2011-12 season games table), shaiba (shaiba.kz daily game lists, Kazakhstan)."""
import os, re, csv, json, html, hashlib, glob, datetime, collections

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r5')
RAW = os.path.join(PRIV, 'raw')
LO, HI = '2011-12-16', '2026-12-15'
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint', 'source_id', 'source_ref']
OPEN = {  # scope -> years this agent was asked to fill
    'Ice Hockey/Jastar Hokei Ligasy': set(range(2011, 2027)),
    'Ice Hockey/Finland U20 SM-sarja': set(range(2011, 2017)),
    'Ice Hockey/Kazakhstan Pro Hokei Ligasy': {2011, 2012},
    'Ice Hockey/Latvia Premjerliga': {2011},
}

def h16(s): return hashlib.sha1(s.encode()).hexdigest()[:16]
def raw(src, url, data=None):
    p = os.path.join(RAW, src, h16(url + ('' if data is None else '#POST#' + data)) + '.html')
    return open(p, 'rb').read() if os.path.exists(p) else None
def txt(s): return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s))).strip()

rows, side = [], collections.defaultdict(list)
def add(r, bucket='matches'):
    if bucket == 'matches' and int(r[3][:4]) not in OPEN[r[0]]:
        bucket = 'extra_not_in_open'   # same source, scope-year not on this agent's open list
    (rows if bucket == 'matches' else side[bucket]).append(r)

# ---------------- Jastar Hokei Ligasy (jas.ligasy.kz) ----------------
JAS = ['2-jastar-hokei-ligasy-2020-2021', '4-jastar-hokei-ligasy-2021-2022', '6-jastar-hokei-ligasy-2022-2023',
       '8-1xbet-jastar-hokei-ligasy-2023-2024', '10-1xbet-jastar-hokei-ligasy-2024-2025',
       '12-jastar-hokei-ligasy-2025-2026', '15-jastar-hokei-ligasy-2026-2027']
for slug in JAS:
    url = 'https://jas.ligasy.kz/ru/schedule/' + slug
    s = raw('jas_ligasy', url).decode('utf-8')
    season = slug[-9:]
    tb = s[s.find('table-matches'):]
    for tr in re.findall(r'<tr>(.*?)</tr>', tb, re.S):
        tds = re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)
        if len(tds) < 6: continue
        no = txt(tds[0]); dcell = txt(tds[1]); home = txt(tds[3]); away = txt(tds[4]); sc = txt(tds[5])
        m = re.match(r'(\d+)\.(\d+)\.(\d{4})\s+(\d+:\d+)?\s*(.*)', dcell)
        date = '%s-%02d-%02d' % (m.group(3), int(m.group(2)), int(m.group(1)))
        stage_lbl = m.group(5).strip()
        g = re.search(r'href="(/ru/game/[^"]+)"', tds[5])
        ref = 'jas_ligasy/%s.html#%s | no=%s | game=%s' % (h16(url), slug, no, g.group(1) if g else '')
        ms = re.match(r'(\d+):(\d+)\s*(.*)$', sc)
        base = ['Ice Hockey/Jastar Hokei Ligasy', 'Ice Hockey', season, date, home, away]
        if not ms:
            if date <= HI: side['skipped'].append(base + ['', '', '', stage_lbl, 'NO_SCORE:' + sc, 'jas_ligasy', ref])
            continue
        suf = ms.group(3).strip()
        ep = {'': 'FINAL_REG', 'ОТ': 'FINAL_INCL_OT', 'Б': 'FINAL_INCL_SO'}.get(suf)
        r = base + [ms.group(1), ms.group(2), '', 'PLAYOFF:' + stage_lbl if stage_lbl else 'REG', ep or suf, 'jas_ligasy', ref]
        if ep is None:   # ТЕХ. = technical (forfeit) result, not a played game
            side['skipped'].append(r[:10] + ['FORFEIT_TECH_RESULT'] + r[11:]); continue
        if not (LO <= date <= HI): side['outside_window'].append(r); continue
        add(r)

# ---------------- Finland U20 (tulospalvelu.leijonat.fi JSON) ----------------
LB = 'https://tulospalvelu.leijonat.fi/'
for season in [2014, 2015, 2016, 2017, 2018]:
    lv = json.loads(raw('leijonat', LB + 'helpers/getlevels?season=%d' % season))
    lid = [x['LevelID'] for x in lv if x['LevelName'].strip().lower() == 'nuorten sm-liiga'][0]
    subs = json.loads(raw('leijonat', LB + 'serie/helpers/getsubseries?season=%d&levelid=%d&districtid=0' % (season, lid)))
    for sub in subs:
        u = LB + 'helpers/getgames?dwl=0&season=%d&subSerieId=%d&teamid=0&districtid=0&gamedays=3&dog=&levelid=-1' % (season, sub['subSerieId'])
        for g in json.loads(raw('leijonat', u))[0]['Games']:
            name = sub['subSerieName']
            stage = 'PLAYOFF' if 'playoff' in name.lower() else ('QUALIFICATION' if 'karsinta' in name.lower() else 'REG')
            H, A = g['HomeGoals'], g['AwayGoals']
            pg = (g.get('PeriodSummary') or {}).get('PeriodGoals') or {}
            ph, pa = sum(pg.get('Home') or []), sum(pg.get('Away') or [])
            ep = {1: 'FINAL_REG', 2: 'FINAL_INCL_OT', 3: 'FINAL_INCL_SO'}.get(g['FinishedType'], 'UNKNOWN_OT')
            ref = 'leijonat/%s.html#GameID=%s | sub=%s/%s | gsub=%s | periods=%d-%d | status=%s' % (
                h16(u), g['GameID'], sub['subSerieId'], name, g['SubSerieName'], ph, pa, g['GameStatus'])
            r = ['Ice Hockey/Finland U20 SM-sarja', 'Ice Hockey', '%d-%d' % (season - 1, season), g['GameDateDB'],
                 g['HomeTeamAbbrv'], g['AwayTeamAbbrv'], str(H), str(A), '', stage, ep, 'leijonat', ref]
            if g['GameStatus'] != 2 or g.get('DeniedResults'): side['skipped'].append(r); continue
            if stage == 'QUALIFICATION': side['skipped'].append(r[:10] + ['QUALIFICATION_WITH_MESTIS_CLUBS'] + r[11:]); continue
            if season == 2018: side['crosscheck_only'].append(r); continue
            if g['FinishedType'] == 1 and {H, A} == {5, 0} and (ph, pa) != (H, A):
                # 5-0 official result whose period goals say otherwise: an awarded (forfeit) result, not the on-ice score
                side['awarded'].append(r[:10] + ['AWARDED_5_0'] + r[11:]); continue
            if not (LO <= r[3] <= HI): side['outside_window'].append(r); continue
            add(r)

# ---------------- Latvia 2011-12 (lhf.lv) ----------------
LU = 'https://www.lhf.lv/lv/turniri/latvijas-virsligas-hokeja-cempionats/2011-2012/speles'
s = raw('lhf', LU).decode('utf-8')
for tr in re.findall(r'<tr>(.*?)</tr>', s, re.S):
    tds = re.findall(r'<td([^>]*)>(.*?)</td>', tr, re.S)
    if len(tds) < 9: continue
    t = [txt(x[1]) for x in tds]
    no, home, away, venue, d, tm, sc = t[0], t[2], t[3], t[4], t[5], t[6], t[8]
    note = ''
    for side_i, nm in ((2, home), (3, away)):
        if not nm:   # name blank at source; that club's home rink is Jelgava and its season record equals
            note += ' | %s_name_blank_at_source;identified_as_Zemgale_Jelgava_by_home_rink_and_hockeyarchives_standings' % ('home' if side_i == 2 else 'away')
    home = home or 'Zemgale Jelgava'; away = away or 'Zemgale Jelgava'
    dd, mm, yy = d.split('.')
    date = '%s-%s-%s' % (yy, mm, dd)
    link = re.search(r'href="([^"]*/speles/[^"]*)"', tr)
    ref = 'lhf/%s.html#%s | %s | venue=%s%s' % (h16(LU), no, link.group(1) if link else '', venue, note)
    ms = re.match(r'(\d+):(\d+)\s*(\S*)$', sc)
    base = ['Ice Hockey/Latvia Premjerliga', 'Ice Hockey', '2011-2012', date, home, away]
    if not ms: side['skipped'].append(base + ['', '', '', 'REG', 'NO_SCORE:' + sc, 'lhf', ref]); continue
    ep = {'': 'FINAL_REG', 'PSM': 'FINAL_INCL_SO', 'PL': 'FINAL_INCL_OT'}.get(ms.group(3), 'UNKNOWN_OT')
    r = base + [ms.group(1), ms.group(2), '', 'REG', ep, 'lhf', ref]
    if not ('2011-08-01' <= date <= '2012-06-30'):   # e.g. game #144 shown as 0:0 on 17.12.2026: placeholder, not a result
        side['skipped'].append(r[:10] + ['DATE_OUTSIDE_SEASON_AT_SOURCE'] + r[11:]); continue
    if date <= '2011-12-31': add(r) if date >= LO else side['outside_window'].append(r)
    else: side['extra_not_in_open'].append(r)

# ---------------- Kazakhstan (shaiba.kz daily lists) ----------------
SU = 'https://shaiba.kz/proligasy/ajax_get_games_by_date'
seen = set()
def shaiba_days():
    for a, b in (('2011-09-01', '2013-12-31'), ('2025-10-01', '2025-10-31')):
        d0 = datetime.date.fromisoformat(a)
        while d0 <= datetime.date.fromisoformat(b):
            yield d0.isoformat(); d0 += datetime.timedelta(1)
for d in shaiba_days():
    b = raw('shaiba', SU, 'date=' + d)
    if b is None: continue
    j = json.loads(b)
    if j.get('current_day_ymd') != d: side['skipped'].append(['', '', '', d, '', '', '', '', '', '', 'DATE_ECHO_MISMATCH', 'shaiba', '']); continue
    for it in re.findall(r'<div class="match__item clearfix">(.*?)</a>\s*</div>\s*<div class="match__team">(.*?)</div>\s*</div>\s*</div>', j.get('games', ''), re.S):
        left, right = it
        hn = re.search(r'match__team-name">([^<]*)', left); hc = re.search(r'match__team-city">([^<]*)', left)
        an = re.search(r'match__team-name">([^<]*)', right); ac = re.search(r'match__team-city">([^<]*)', right)
        href = re.search(r'href="([^"]*)"', left); st = re.search(r'match__status">([^<]*)', left)
        sc = re.search(r'match__score">([^<]*)', left); lg = re.search(r'match__league">([^<]*)', left)
        st = txt(st.group(1)) if st else ''; sc = txt(sc.group(1)) if sc else ''; lg = txt(lg.group(1)) if lg else ''
        home = txt(hn.group(1)) + (' (%s)' % txt(hc.group(1)) if hc and txt(hc.group(1)) else '')
        away = txt(an.group(1)) + (' (%s)' % txt(ac.group(1)) if ac and txt(ac.group(1)) else '')
        mid = href.group(1) if href else ''
        um = re.search(r'/(\d\d)-(\d\d)-(\d{4})$', mid)
        udate = '%s-%s-%s' % (um.group(3), um.group(2), um.group(1)) if um else ''
        key = mid or (d, home, away)
        if key in seen: continue
        seen.add(key)
        ref = 'shaiba/%s.html#date=%s | %s | status=%s | league=%s' % (h16(SU + '#POST#date=' + d), d, mid, st, lg)
        ms = re.match(r'(\d+)\s*-\s*(\d+)\s*(.*)$', sc)
        season = '%d-%d' % ((int(d[:4]), int(d[:4]) + 1) if int(d[5:7]) >= 7 else (int(d[:4]) - 1, int(d[:4])))
        base = ['Ice Hockey/Kazakhstan Pro Hokei Ligasy', 'Ice Hockey', season, d, home, away]
        youth = lg.startswith('Молод') or 'Jastar' in lg
        if youth: base[0] = 'Ice Hockey/Jastar Hokei Ligasy'
        if lg != 'Чемпионат Казахстана' and not youth:
            side['skipped'].append(base + ['', '', '', '', 'OTHER_COMPETITION:' + lg, 'shaiba', ref]); continue
        if not ms or not st.startswith('завершён'):
            side['skipped'].append(base + ['', '', '', '', 'NOT_FINISHED_OR_NO_SCORE:%s/%s' % (st, sc), 'shaiba', ref]); continue
        if udate and udate != d: ref += ' | url_date=' + udate
        tail = (st[len('завершён'):] + ' ' + ms.group(3)).strip().upper()
        ep = 'FINAL_REG' if tail == '' else ('FINAL_INCL_SO' if 'Б' in tail else ('FINAL_INCL_OT' if 'ОТ' in tail or 'OT' in tail else 'UNKNOWN_OT:' + tail))
        r = base + [ms.group(1), ms.group(2), '', '', ep, 'shaiba', ref]
        y = int(d[:4])
        if youth: side['crosscheck_only'].append(r)   # only used to cross-check jas_ligasy rows
        elif d < LO: side['outside_window'].append(r)
        elif y in OPEN['Ice Hockey/Kazakhstan Pro Hokei Ligasy'] and LO <= d <= HI: add(r)
        elif d >= '2013-09-01': side['crosscheck_only'].append(r)
        else: side['extra_not_in_open'].append(r)

# ---- shaiba post-pass: drop games of other leagues that the site labels "Чемпионат Казахстана" (e.g. Saryarka's
# VHL play-off games v Molot-Prikamye, March 2013): a club must have >= 10 labelled games in that season.
# Also drop shootout games whose shown score is level (shootout winner not credited, so the final is unknown).
def is_kz(r): return r[11] == 'shaiba' and r[0] == 'Ice Hockey/Kazakhstan Pro Hokei Ligasy'
cnt = collections.Counter()
for rr in [rows] + list(side.values()):
    for r in rr:
        if is_kz(r) and r[6] != '': cnt[(r[2], r[4])] += 1; cnt[(r[2], r[5])] += 1
def keep_kz(r):
    if cnt[(r[2], r[4])] < 10 or cnt[(r[2], r[5])] < 10:
        side['skipped'].append(r[:10] + ['OTHER_LEAGUE_GAME_LABELLED_AS_KZ_CHAMPIONSHIP'] + r[11:]); return False
    if r[6] == r[7]:
        side['skipped'].append(r[:10] + ['LEVEL_SCORE_SHOWN_AFTER_SHOOTOUT'] + r[11:]); return False
    return True
rows = [r for r in rows if not is_kz(r) or keep_kz(r)]
for k in ['extra_not_in_open', 'outside_window', 'crosscheck_only']:
    side[k] = [r for r in side[k] if not is_kz(r) or keep_kz(r)]

# ---------------- write ----------------
def keyf(r): return (r[0], r[3], r[4], r[5], r[11])
rows.sort(key=lambda r: (r[0], r[3], r[4], r[5]))
dups = [k for k, c in collections.Counter(map(keyf, rows)).items() if c > 1]
if dups:
    seen2 = set(); keep = []
    for r in rows:
        k = keyf(r)
        if k in seen2: side['same_day_repeat_games'].append(r); continue
        seen2.add(k); keep.append(r)
    rows = keep
def w(name, rr):
    with open(os.path.join(PRIV, name), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f); cw.writerow(HDR); cw.writerows(sorted(rr, key=lambda r: tuple(r[:6])))
w('matches.csv', rows)
for k in ['skipped', 'outside_window', 'crosscheck_only', 'awarded', 'extra_not_in_open', 'same_day_repeat_games']:
    w(k + '.csv', side.get(k, []))
w('unverified.csv', [])
print('matches', len(rows), {k: len(v) for k, v in side.items()})
