#!/usr/bin/env python3
"""raw -> matches.csv (+ private helper files). Deterministic; run with `python3 -I normalize.py`.
Reads only time, teams, scores, round and status from Flashscore feeds (no odds field is read or written)."""
import csv, glob, html, json, os, re, datetime, collections
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r4')
RAW = P + '/raw'
WIN = ('2011-12-16', '2026-12-15')
HDR = 'scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(',')
ALLY = set(range(2011, 2027))
OPEN = {  # scope -> calendar years listed OPEN for ice hockey in OPEN_AFTER_R3.csv
    'Ice Hockey/AIHL Goodall Cup': {2026},
    'Ice Hockey/Denmark Metal Ligaen': set(range(2011, 2020)),
    'Ice Hockey/Finland U20 SM-sarja': ALLY, 'Ice Hockey/Kazakhstan Pro Hokei Ligasy': ALLY,
    'Ice Hockey/Latvia Premjerliga': ALLY, 'Ice Hockey/Jastar Hokei Ligasy': ALLY,
    'Ice Hockey/HockeyAllsvenskan': {2011, 2013, 2014}, 'Ice Hockey/SHL': {2011},
}
# ---------------------------------------------------------------- Flashscore
FS_SCOPE = {  # slug prefix -> (scope, admit to matches?)  Identity evidence is in NOTES.md
    'denmark__metal-ligaen': 'Ice Hockey/Denmark Metal Ligaen',
    'finland__sm-sarja-u20': 'Ice Hockey/Finland U20 SM-sarja',
    'kazakhstan__championship': 'Ice Hockey/Kazakhstan Pro Hokei Ligasy',
    'latvia__optibet-hokeja-liga': 'Ice Hockey/Latvia Premjerliga',
    'australia__aihl': 'Ice Hockey/AIHL Goodall Cup',
    'sweden__shl': 'Ice Hockey/SHL', 'sweden__hockeyallsvenskan': 'Ice Hockey/HockeyAllsvenskan',
    'finland__liiga': 'Ice Hockey/Liiga',
}
FS_XCHECK_ONLY = {'Ice Hockey/SHL', 'Ice Hockey/HockeyAllsvenskan', 'Ice Hockey/Liiga'}  # never written to matches.csv from Flashscore
# stage-header suffix (text after "COUNTRY: League") -> stage, or None = outside the scope (skipped, counted)
def fs_stage(scope, suffix):
    s = suffix.strip(' -').lower()
    if scope == 'Ice Hockey/AIHL Goodall Cup':
        return 'PLAYOFF' if s == 'play offs' else None      # regular season is not the Goodall Cup finals
    if s == '': return 'REG'
    if s in FS_STAGE_OK: return FS_STAGE_OK[s]
    return None
FS_STAGE_OK = {'play offs': 'PLAYOFF', 'placement play offs': 'PLACEMENT',
               'championship group': 'CHAMPIONSHIP_GROUP', '2nd stage': 'SECOND_STAGE', 'losers stage': 'LOWER_GROUP',
               'winners stage': 'UPPER_GROUP', 'play out': 'PLAYOUT', 'first stage': 'FIRST_STAGE', 'second stage': 'SECOND_STAGE',
               # stages below are admitted only if every club in them also plays an unconditional stage of the same season
               # (otherwise it is a mixed promotion/relegation round with clubs of another league -> outside the scope)
               'relegation': '?RELEGATION_GROUP', 'relegation group': '?RELEGATION_GROUP', 'qualification': '?QUALIFICATION_ROUND'}
def fs_parse(text):
    out, hdr = [], None
    for rec in text.split('¬~'):
        f = dict(x.split('÷', 1) for x in rec.split('¬') if '÷' in x)
        if 'ZA' in f: hdr = f
        elif 'AA' in f: out.append((hdr, f))
    return out
def fs_page_feed(h):
    i = h.find("initialFeeds['results']")
    if i < 0: return ''
    j = h.find('`', i); k = h.find('`', j + 1)
    return h[j + 1:k]
def fs_rows():
    rows, skipped, meta_all = [], collections.Counter(), []
    for d in sorted(glob.glob(RAW + '/flashscore/*__*/')):
        slug = os.path.basename(d.rstrip('/'))
        if not os.path.exists(d + 'meta.json'): continue
        meta = json.load(open(d + 'meta.json'))
        pref = re.sub(r'-(\d{4}(-\d{4})?|CURRENT)$', '', slug)
        scope = FS_SCOPE[pref]
        h = open(d + 'page.html', encoding='utf8').read()
        m = re.search(r'allEventsCount:\s*(\d+)', h)
        ev = [(x, 'page.html') for x in fs_parse(fs_page_feed(h))]
        for f in sorted(glob.glob(d + 'feed_*.txt')):
            ev += [(x, os.path.basename(f)) for x in fs_parse(open(f, encoding='utf8').read())]
        def suf(hd):
            za = hd['ZA']; x = za.split(':', 1)[1].strip() if ':' in za else za
            return x[len(x.split(' - ')[0]):]
        core = set()
        for (hd, f), src in ev:
            st = fs_stage(scope, suf(hd))
            if st and not st.startswith('?'): core |= {f.get('AE'), f.get('AF')}
        cond_ok = collections.defaultdict(lambda: True)
        for (hd, f), src in ev:
            st = fs_stage(scope, suf(hd))
            if st and st.startswith('?') and not {f.get('AE'), f.get('AF')} <= core: cond_ok[hd['ZA']] = False
        seen = set(); n_unique = 0
        for (hd, f), src in ev:
            if f['AA'] in seen: continue
            seen.add(f['AA']); n_unique += 1
            za = hd['ZA']
            suffix = za.split(':', 1)[1].strip() if ':' in za else za
            league = suffix.split(' - ')[0]; suffix = suffix[len(league):]
            stage = fs_stage(scope, suffix)
            ac = f.get('AC')
            if stage and stage.startswith('?'):
                if not cond_ok[za]: skipped[(slug, 'STAGE_OUT_OF_SCOPE_MIXED_CLUBS: ' + za)] += 1; continue
                stage = stage[1:]
            if stage is None: skipped[(slug, 'STAGE_OUT_OF_SCOPE: ' + za)] += 1; continue
            if ac not in ('3', '10', '11'): skipped[(slug, 'STATUS_NOT_FINISHED AC=%s' % ac)] += 1; continue
            hs, as_ = f.get('AG', ''), f.get('AH', '')
            if not (hs.isdigit() and as_.isdigit()): skipped[(slug, 'NO_NUMERIC_SCORE')] += 1; continue
            hs, as_ = int(hs), int(as_)
            if ac == '3': ep = 'FINAL_REG'
            elif ac == '10': ep = 'FINAL_INCL_OT' if abs(hs - as_) == 1 else 'UNKNOWN_OT'
            else: ep = 'FINAL_INCL_SO' if abs(hs - as_) == 1 else 'UNKNOWN_OT'
            if ac == '3' and hs == as_: ep = 'UNKNOWN_OT'      # level score marked finished: meaning not asserted
            ts = int(f['AD'])
            date = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%d')
            season = slug[len(pref) + 1:]
            if season == 'CURRENT': season = 'current(' + date[:4] + ')'
            ref = 'flashscore/%s/%s#%s | date_basis=UTC unix=%d | hdr=%s' % (slug, src, f['AA'], ts, za)
            if f.get('ER'): ref += ' | round=' + f['ER']
            if scope == 'Ice Hockey/AIHL Goodall Cup': ref += ' | finals: home/away as Flashscore lists them (Wikipedia lists the sides the other way round in 11 of 19 finals games 2022-2025; scores agree)'
            if 'AT' in f and 'AU' in f and ac != '3': ref += ' | reg=%s-%s' % (f['AT'], f['AU'])
            rows.append(dict(scope=scope, sport='Ice Hockey', season=season, date=date, home=f.get('AE') or f.get('CX', ''),
                             away=f.get('AF', ''), home_score=hs, away_score=as_, neutral='', stage=stage, endpoint=ep,
                             source_id='flashscore_results', source_ref=ref))
        meta_all.append(dict(slug=slug, scope=scope, expected_allEventsCount=m.group(1) if m else '', unique_events=n_unique,
                             dom_rows=meta.get('dom_rows', ''), clicks=meta.get('clicks', ''), retrieved_utc=meta['retrieved_utc']))
    return rows, skipped, meta_all
# ---------------------------------------------------------------- stats.swehockey.se
SWE = {  # schedule id -> (scope, season, group name on site, stage, admit)
    965: ('Ice Hockey/SHL', '2011-12', 'Elitserien', 'REG', True),
    1857: ('Ice Hockey/SHL', '2011-12', 'SM-slutspel', 'PLAYOFF', False),                    # 2012: cross-check only
    966: ('Ice Hockey/HockeyAllsvenskan', '2011-12', 'HockeyAllsvenskan', 'REG', True),
    1837: ('Ice Hockey/HockeyAllsvenskan', '2011-12', 'Förkval till Kvalserien', 'PLAYOFF_ROUND', False),  # 2012: cross-check only
    3005: ('Ice Hockey/HockeyAllsvenskan', '2012-13', 'HockeyAllsvenskan', 'REG', True),
    3804: ('Ice Hockey/HockeyAllsvenskan', '2012-13', 'PlayOff-serien', 'PLAYOFF_SERIES', True),
    3906: ('Ice Hockey/HockeyAllsvenskan', '2013-14', 'HockeyAllsvenskan', 'REG', True),
    4901: ('Ice Hockey/HockeyAllsvenskan', '2013-14', 'PlayOff-serien', 'PLAYOFF_SERIES', True),
    5057: ('Ice Hockey/HockeyAllsvenskan', '2014-15', 'HockeyAllsvenskan', 'REG', True),
    5964: ('Ice Hockey/HockeyAllsvenskan', '2014-15', 'Slutspelsserien', 'PLAYOFF_SERIES', False),       # 2015: cross-check only
    5984: ('Ice Hockey/HockeyAllsvenskan', '2014-15', 'HockeyAllsvenska finalen', 'FINAL', False),       # 2015: cross-check only
}
def swe_parse(path):
    h = open(path, encoding='utf8').read()
    out, cur = [], None
    for r in h.split('<tr')[1:]:
        r = re.sub(r'<td([^>]*)/>', r'<td\1></td>', r)
        raw = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        cells = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '|', c))).strip(' |') for c in raw]
        if not cells or len(cells) > 12: continue
        m = re.search(r'(\d{4}-\d{2}-\d{2})', ' '.join(cells[:4]))
        if m: cur = m.group(1)
        g = re.search(r'/Game/Events/(\d+)', r)
        teams = [c for c in cells if re.search(r'\S - \S', c) and not re.fullmatch(r'[\d| ]+-[\d| ]+', c) and not c.startswith('(')]
        if not teams: continue
        sc = [c for c in cells if re.fullmatch(r'\d+\s*-\s*\d+', c)]
        per = [c for c in cells if re.fullmatch(r'\(.*\)', c)]
        t = teams[0].split('|')[0].strip()          # text after a tag boundary is the round label (e.g. "Final")
        label = ' '.join(x.strip() for x in teams[0].split('|')[1:] if x.strip())
        out.append(dict(date=cur, teams=t, label=label, score=sc[0] if sc else '', periods=per[0] if per else '', game=g.group(1) if g else ''))
    return out
def swe_rows():
    rows, skipped = [], collections.Counter()
    for sid, (scope, season, group, stage, admit) in sorted(SWE.items()):
        for g in swe_parse('%s/swehockey/Schedule_%d.html' % (RAW, sid)):
            if not g['score'] or g['teams'].count(' - ') != 1 or not g['date']:
                skipped[('Schedule_%d' % sid, 'NO_RESULT_OR_UNPARSED')] += 1; continue
            home, away = [x.strip() for x in g['teams'].split(' - ')]
            hs, as_ = [int(x) for x in g['score'].split('-')]
            np_ = g['periods'].count(',') + 1 if g['periods'] else 0
            if np_ == 3: ep = 'FINAL_REG'
            elif np_ == 0: ep = 'UNKNOWN_OT'
            elif stage in ('PLAYOFF', 'FINAL'): ep = 'FINAL_INCL_OT'        # sudden-death overtime periods
            elif np_ == 4: ep = 'FINAL_INCL_OT'
            else: ep = 'FINAL_INCL_SO'                                       # 4th period 0-0 then the shootout column
            if ep != 'FINAL_REG' and abs(hs - as_) != 1: ep = 'UNKNOWN_OT'
            ref = 'swehockey/Schedule_%d.html#game%s | group=%s | date_basis=site local (Sweden) | periods=%s' % (sid, g['game'], group, g['periods'])
            if g['label']: ref += ' | ' + g['label']
            rows.append(dict(scope=scope, sport='Ice Hockey', season=season, date=g['date'], home=home, away=away, home_score=hs,
                             away_score=as_, neutral='', stage=stage, endpoint=ep, source_id='swehockey_stats', source_ref=ref, _admit=admit))
    return rows, skipped
# ---------------------------------------------------------------- write
def w(path, rows, hdr=HDR):
    with open(path, 'w', newline='', encoding='utf8') as fh:
        wr = csv.DictWriter(fh, hdr, extrasaction='ignore', lineterminator='\n'); wr.writeheader(); wr.writerows(rows)
def main():
    fs, fs_skip, fs_meta = fs_rows()
    sw, sw_skip = swe_rows()
    key = lambda r: (r['scope'], r['date'], r['home'], r['away'], r['source_id'], str(r['source_ref']))
    matches, extra, xcheck, dups = [], [], [], []
    seen = set()
    for r in sorted(fs + sw, key=key):
        y = int(r['date'][:4]); inwin = WIN[0] <= r['date'] <= WIN[1]
        admit_src = r.get('_admit', r['scope'] not in FS_XCHECK_ONLY)
        if not admit_src: xcheck.append(r); continue
        if not inwin or y not in OPEN.get(r['scope'], ()): extra.append(r); continue
        k = (r['scope'], r['date'], r['home'], r['away'], r['source_id'])
        if k in seen: dups.append(r); continue
        seen.add(k); matches.append(r)
    w(P + '/matches.csv', matches)
    w(P + '/extra_not_in_open.csv', extra)             # same sources, scope-years that are not OPEN (or outside the window)
    w(P + '/crosscheck_only_rows.csv', xcheck)         # Flashscore SHL/Allsvenskan/Liiga and swehockey 2012/2015 post-season
    w(P + '/same_day_repeat_games.csv', dups)          # second game of the same pairing on one UTC date (kept out for key uniqueness)
    w(P + '/unverified.csv', [])                       # see NOTES.md: nothing routed here
    w(P + '/fs_season_completeness.csv', fs_meta, list(fs_meta[0].keys()) if fs_meta else ['slug'])
    with open(P + '/skipped.csv', 'w', newline='', encoding='utf8') as fh:
        wr = csv.writer(fh, lineterminator='\n'); wr.writerow(['file', 'reason', 'rows'])
        for (a, b), n in sorted({**fs_skip, **sw_skip}.items()): wr.writerow([a, b, n])
    print('matches', len(matches), 'extra', len(extra), 'xcheck_only', len(xcheck), 'dups', len(dups))
if __name__ == '__main__':
    main()
