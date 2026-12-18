"""Build tidy CSVs under data/<sport>/ from state/ext/*.json.gz (decoded Fox box pages)."""
import sys, os, re, json, gzip, csv, collections, datetime
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ST = B + '/state'
COMP = {'mlb': 'MLB', 'nba': 'NBA', 'nhl': 'NHL', 'nfl': 'NFL', 'wnba': 'WNBA', 'college-football': 'NCAA FBS', 'ufl': 'UFL', 'college-basketball': 'NCAA Men\'s Basketball', 'soccer': 'Soccer'}
LEFT_IS_HOME = {'soccer'}
SOCCER_PREFIX = [('premier-league', 'Premier League'), ('bundesliga', 'Bundesliga'), ('la-liga', 'La Liga'), ('serie-a', 'Serie A'),
                 ('uefa-champions-league', 'UEFA Champions League'), ('champions-league', 'UEFA Champions League'), ('mls', 'MLS'), ('liga-mx', 'Liga MX')]
def season_of(sport, date):
    if not date: return ''
    y, m = int(date[:4]), int(date[5:7])
    if sport in ('nba', 'nhl', 'college-basketball'): s = y if m >= 8 else y - 1; return f'{s}-{str(s+1)[2:]}'
    if sport in ('nfl', 'college-football'): return str(y if m >= 3 else y - 1)
    if sport == 'soccer': s = y if m >= 7 else y - 1; return f'{s}-{str(s+1)[2:]}'   # MLS / calendar leagues fixed later
    return str(y)
def game_type(sport, slug):
    s = slug
    if re.search(r'all-star|rising-stars|celebrity|skills|slam-dunk|three-point-contest', s): return 'exhibition'
    if re.search(r'preseason|pre-season|hall-of-fame', s): return 'preseason'
    if re.search(r'play-in', s): return 'play-in'
    if re.search(r'in-season-tournament|nba-cup|emirates', s):
        return 'in-season-tournament-group' if 'group-play' in s else 'in-season-tournament-knockout'
    if re.search(r'playoffs|finals|wild-card|divisional|conference-championship|super-bowl|stanley-cup|stanly-cup|round-\d|semifinal|quarterfinal|first-round|second-round|bowl', s): return 'postseason'
    return 'regular'
def W(path, fields, rows, gz=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if gz:  # 12 Dec 2026: NBA tables over 3 MB are written gzipped (<= 36 MB per file; parts _part01, _part02 ... if larger); the plain .csv of the same name is removed
        import io
        for old in (path, path + '.gz'):
            if os.path.exists(old): os.remove(old)
        for old in [x for x in os.listdir(os.path.dirname(path)) if x.startswith(os.path.basename(path) + '_part')]: os.remove(os.path.join(os.path.dirname(path), old))
        part, f, raw, w, rows_in_part = 0, None, None, None, 0
        def opn():
            nonlocal part, f, raw, w, rows_in_part
            part += 1; rows_in_part = 0
            raw = open(f'{path}.gz.tmp{part}', 'wb'); f = io.TextIOWrapper(gzip.GzipFile(fileobj=raw, mode='wb', compresslevel=6), encoding='utf-8', newline='')
            w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader()
        def cls():
            f.flush(); f.detach().close(); raw.close()
        opn()
        for r in rows:
            w.writerow(r); rows_in_part += 1
            if rows_in_part % 20000 == 0:
                f.flush()
                if raw.tell() > 36_000_000: cls(); opn()
        cls()
        if part == 1: os.replace(f'{path}.gz.tmp1', path + '.gz')
        else:
            for i in range(1, part + 1): os.replace(f'{path}.gz.tmp{i}', f'{path}_part{i:02d}.csv.gz')
        return
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
CUTOFF_BASKET = '2026-12-09'
BASKET = ('nba', 'wnba', 'college-basketball')   # 12 Dec 2026 extras (game_notes, event_headline, play ids / running scores, gzip) apply to these only
def txt(c): return c.get('text') if isinstance(c, dict) else None
def build(sport):
    idx = [r for r in csv.DictReader(open(ST + '/index.csv')) if r['sport'] == sport and r['raw_path']]
    games, team, line, players = [], [], [], collections.defaultdict(list)
    offs, events, keyp, lineups, errs = [], [], [], [], []
    seen = set(); late = 0
    for r in idx:
        p = f"{ST}/ext/{sport}/{r['id']}.json.gz"
        if not os.path.exists(p) or r['id'] in seen: continue
        if sport in BASKET and r['slug_date'] > CUTOFF_BASKET: late += 1; continue   # 12 Dec 2026: nothing dated after 9 Dec 2026 (basketball tables)
        seen.add(r['id'])
        e = json.loads(gzip.decompress(open(p, 'rb').read()))
        if '_error' in e: errs.append((r['id'], e['_error'])); continue
        h = e.get('header') or {}; L = h.get('leftTeam') or {}; R = h.get('rightTeam') or {}
        canon = r['canonical']; slug = re.sub(r'-game-boxscore-\d+$', '', canon.split('/')[-1]); date = r['slug_date']
        url = 'https://www.foxsports.com' + canon
        comp = COMP.get(sport, sport)
        if sport == 'soccer':
            comp = next((n for pre, n in SOCCER_PREFIX if slug.startswith(pre + '-')), 'OTHER:' + slug.split('-vs-')[0])
        season = season_of(sport, date)
        if comp in ('MLS',) or sport in ('wnba', 'ufl'): season = date[:4]
        lh = R if sport not in LEFT_IS_HOME else L; la = L if sport not in LEFT_IS_HOME else R
        home_side = 'right' if sport not in LEFT_IS_HOME else 'left'
        side_of = lambda s: ('home' if s == home_side else 'away')
        base = dict(competition=comp, season=season, game_id=r['id'], source_url=url)
        g = dict(base, date=date, game_type=game_type(sport, slug), slug=slug, event_time_utc=h.get('eventTime', ''), event_status=h.get('eventStatus', ''),
                 is_final=(e.get('_meta') or {}).get('isFinal'),
                 away_team=(la.get('entityLink') or {}).get('title', ''), away_abbr=la.get('name', ''), away_record=la.get('record', ''), away_score=la.get('score', ''),
                 home_team=(lh.get('entityLink') or {}).get('title', ''), home_abbr=lh.get('name', ''), home_record=lh.get('record', ''), home_score=lh.get('score', ''),
                 away_team_uri=la.get('contentUri', ''), home_team_uri=lh.get('contentUri', ''),
                 venue=h.get('venueName', ''), venue_location=h.get('venueLocation', ''), attendance='', duration='',
                 game_notes=h.get('gameNotes', '') if sport in BASKET else '',
                 event_headline=e.get('eventHeadline', '') if sport in BASKET else '')
        names = {'left': (L.get('entityLink') or {}).get('title', ''), 'right': (R.get('entityLink') or {}).get('title', '')}
        abbr = {'left': L.get('name', ''), 'right': R.get('name', '')}
        # line score (rows: left team first)
        ls = e.get('linescore') or {}
        hdr = [txt(c) for c in ((ls.get('headers') or [{}])[0].get('columns') or [])]
        for i, row in enumerate(ls.get('rows') or []):
            side = 'left' if i == 0 else 'right'
            vals = [txt(c) for c in row.get('columns') or []]
            for j, v in enumerate(vals[1:], 1):
                if j < len(hdr): line.append(dict(base, team=names[side], side=side_of(side), kind='score', period=hdr[j], value=v))
        # boxscore
        for sec in ((e.get('boxscore') or {}).get('boxscoreSections') or []):
            for m in sec.get('boxscoreMatchup') or []:
                for row in m.get('rows') or []:
                    for side in ('left', 'right'):
                        team.append(dict(base, team=names[side], side=side_of(side), group=m.get('title', ''), stat=row.get('title', ''),
                                         value=row.get(side + 'Stat', ''), sub_value=row.get(side + 'SubStat', '')))
            if 'boxscoreMatchup' in sec: continue
            tname = sec.get('title', ''); turi = sec.get('contentUri', '')
            side = 'left' if turi and turi == L.get('contentUri') else ('right' if turi and turi == R.get('contentUri') else '')
            if not side: side = 'left' if tname.upper() in names['left'].upper() else 'right'
            for it in sec.get('boxscoreItems') or []:
                t = it.get('boxscoreTable') or {}
                hcols = [txt(c) or '' for c in ((t.get('headers') or [{}])[0].get('columns') or [])]
                if not hcols: continue
                table = hcols[0]
                for row in t.get('rows') or []:
                    cols = row.get('columns') or []; vals = [txt(c) for c in cols]
                    first = cols[0] if cols else {}
                    link = row.get('entityLink') or {}
                    if not link.get('webUrl') or vals[0] in ('TOTALS', None):
                        if table.upper() in ('SHOTS ON GOAL',):
                            for j, v in enumerate(vals[1:], 1): line.append(dict(base, team=names[side], side=side_of(side), kind='shots', period=hcols[j], value=v))
                            continue
                        lab = 'TOTALS' if vals[0] == 'TOTALS' else ('PCT' if vals[0] is None else 'TEAM')
                        for j, v in enumerate(vals[1:], 1):
                            if v not in (None, '') and j < len(hcols):
                                team.append(dict(base, team=names[side], side=side_of(side), group=f'{table} {lab}', stat=hcols[j], value=v, sub_value=''))
                        continue
                    pr = dict(base, date=date, team=names[side], team_abbr=abbr[side], side=side_of(side), table=table, player=vals[0], position=first.get('superscript', ''),
                              player_url=link.get('webUrl', ''), player_uri=link.get('contentUri', ''))
                    for j, v in enumerate(vals[1:], 1):
                        if j < len(hcols): pr[hcols[j]] = v
                    players[table].append(pr)
            for lu in sec.get('boxscoreSoccerLineup') or []:
                for x in lu.get('lineupItems') or []:
                    pl = x.get('player') or {}
                    lineups.append(dict(base, date=date, team=names[side], side=side_of(side), role=lu.get('title', ''), position=x.get('position', ''),
                                        player=x.get('name', ''), player_url=pl.get('webUrl', ''), player_uri=pl.get('contentUri', ''), number='', formation='',
                                        events='; '.join(f"{i.get('imageAltText','')} {i.get('text','')}".strip() for i in x.get('info') or [])))
        # soccer formations: shirt numbers and formation
        for tm in ((e.get('soccerFormations') or {}).get('teams') or []):
            num = {}
            for col in tm.get('lineupColumns') or []:
                for pl in col.get('players') or []: num[(pl.get('entityLink') or {}).get('webUrl')] = pl.get('number', '')
            for pl in ((tm.get('substitutions') or {}).get('lineupItems') or []): num[(pl.get('player') or {}).get('webUrl')] = pl.get('number', '')
            tu = (tm.get('entityLink') or {}).get('contentUri', '')
            tside = 'left' if tu and tu == L.get('contentUri') else ('right' if tu and tu == R.get('contentUri') else '')
            for x in lineups:
                if x['game_id'] != r['id']: continue
                if x['player_url'] in num and not x['number']: x['number'] = num[x['player_url']]
                if tside and x['side'] == side_of(tside): x['formation'] = tm.get('description', '')
        # NFL-style team stats and officials/info
        gs = e.get('gameStats') or {}
        for it in gs.get('items') or []:
            for side in ('left', 'right'):
                team.append(dict(base, team=names[side], side=side_of(side), group='GAME STATS', stat=it.get('title', ''), value=(it.get(side + 'ItemDetails') or {}).get('title', ''), sub_value=''))
        est = e.get('eventStatsTab') or {}
        for blk in est.get('eventStatsList') or []:
            for row in blk.get('rows') or []:
                for side in ('left', 'right'):
                    team.append(dict(base, team=names[side], side=side_of(side), group=blk.get('title', ''), stat=row.get('title', ''), value=row.get(side + 'Stat', ''), sub_value=row.get(side + 'SubStat', '')))
        for blk in est.get('eventDetails') or []:
            for d in blk.get('details') or []:
                k = (d.get('title') or '').strip().rstrip(':').strip()
                if blk.get('title', '').upper().startswith('OFFIC'): offs.append(dict(base, role=k, name=d.get('text', '')))
                elif k.lower() == 'attendance': g['attendance'] = d.get('text', '')
                elif k.lower().startswith('game duration'): g['duration'] = d.get('text', '')
                elif k.lower() == 'venue' and not g['venue']: g['venue'] = d.get('text', '')
        games.append(g)
        # play-by-play
        seq = 0
        for sec in ((e.get('pbp') or {}).get('sections') or []):
            for grp in sec.get('groups') or []:
                drive = grp.get('title', '') if sport in ('nfl', 'college-football', 'ufl') else ''
                period = sec.get('title', '') if drive else grp.get('title', '')
                sc = grp.get('scores') or []
                for pl in grp.get('plays') or []:
                    seq += 1
                    events.append(dict(base, seq=seq, period=pl.get('periodOfPlay') or period, clock=pl.get('timeOfPlay', ''), drive=drive, drive_summary=grp.get('subtitle', '') if drive else '',
                                       team=(pl.get('entityLink') or {}).get('title', '') if not drive else (grp.get('entityLink') or {}).get('title', ''),
                                       play_title=pl.get('title', ''), description=pl.get('playDescription', ''),
                                       away_scored=pl.get(('right' if home_side == 'left' else 'left') + 'TeamScoreChange', ''), home_scored=pl.get(home_side + 'TeamScoreChange', ''),
                                       play_id=pl.get('id', '') if sport in BASKET else '',
                                       away_score_at_play=pl.get(('right' if home_side == 'left' else 'left') + 'TeamScore', '') if sport in BASKET else '',
                                       home_score_at_play=pl.get(home_side + 'TeamScore', '') if sport in BASKET else '',
                                       drive_end_score=' / '.join(f"{s.get('title')} {s.get('score')}" for s in sc) if drive else ''))
        for k in ((e.get('keyPlays') or {}).get('keyPlaysList') or []):
            keyp.append(dict(base, title=k.get('title', ''), description=k.get('description', ''), timestamp=k.get('timestamp', ''), left_score=k.get('leftScore', ''), right_score=k.get('rightScore', ''),
                             team=(k.get('entityLink') or {}).get('title', '')))
    out = f"{B}/data/{'baseball' if sport == 'mlb' else sport}"
    BASEF = ['competition', 'season', 'game_id']
    W(f'{out}/games.csv', BASEF + ['date', 'game_type', 'slug', 'event_time_utc', 'event_status', 'is_final', 'away_team', 'away_abbr', 'away_record', 'away_score', 'home_team', 'home_abbr', 'home_record', 'home_score', 'away_team_uri', 'home_team_uri', 'venue', 'venue_location', 'attendance', 'duration', 'source_url'] + (['game_notes', 'event_headline'] if sport in BASKET else []), games)
    W(f'{out}/team_game_stats.csv', BASEF + ['team', 'side', 'group', 'stat', 'value', 'sub_value', 'source_url'], team, gz=sport in BASKET)
    W(f'{out}/linescores.csv', BASEF + ['team', 'side', 'kind', 'period', 'value', 'source_url'], line)
    pf = BASEF + ['date', 'team', 'team_abbr', 'side', 'table', 'player', 'position', 'player_url', 'player_uri']
    if sport in ('nba', 'wnba', 'college-basketball'):
        merged = collections.OrderedDict()
        for t, rows in players.items():
            for x in rows:
                k = (x['game_id'], x['side'], x['player_url'] or x['player'])
                m = merged.setdefault(k, {kk: x[kk] for kk in pf})
                if t in ('STARTERS', 'BENCH'): m['starter'] = 'Y' if t == 'STARTERS' else 'N'; m['table'] = 'box'
                for kk, v in x.items():
                    if kk not in pf: m[kk] = v
                m['position'] = m.get('position') or x['position']
        cols = []
        for m in merged.values():
            for kk in m:
                if kk not in cols and kk not in pf: cols.append(kk)
        W(f'{out}/player_game_stats.csv', pf + cols, list(merged.values()), gz=sport in BASKET)
    else:
        for t, rows in players.items():
            cols = []
            for x in rows:
                for kk in x:
                    if kk not in cols and kk not in pf: cols.append(kk)
            W(f"{out}/player_game_stats_{re.sub(r'[^a-z0-9]+', '_', t.lower()).strip('_')}.csv", pf + cols, rows)
    if offs: W(f'{out}/officials.csv', BASEF + ['role', 'name', 'source_url'], offs)
    W(f'{out}/events.csv', BASEF + ['seq', 'period', 'clock', 'drive', 'drive_summary', 'team', 'play_title', 'description', 'away_scored', 'home_scored', 'drive_end_score', 'source_url'] + (['play_id', 'away_score_at_play', 'home_score_at_play'] if sport in BASKET else []), events, gz=sport in BASKET)
    W(f'{out}/key_plays.csv', BASEF + ['title', 'description', 'timestamp', 'left_score', 'right_score', 'team', 'source_url'], keyp)
    if lineups: W(f'{out}/lineups.csv', BASEF + ['date', 'team', 'side', 'role', 'position', 'number', 'player', 'player_url', 'player_uri', 'formation', 'events', 'source_url'], lineups)
    if late: print(sport, 'pages dated after', CUTOFF_BASKET, 'skipped:', late)
    print(sport, 'games', len(games), 'errors', len(errs), 'team rows', len(team), 'player tables', {k: len(v) for k, v in players.items()}, 'events', len(events), 'lineups', len(lineups), 'officials', len(offs))
    return games
if __name__ == '__main__':
    for s in sys.argv[1:]: build(s)
