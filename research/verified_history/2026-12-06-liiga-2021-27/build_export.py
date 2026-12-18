"""Liiga 2021-22 to 2026-27 (to 5 Dec 2026) regular season and playoffs, from research/bulk_stats/ice_hockey, as a LEARN-v1 export."""
import csv, gzip, hashlib, os, sys, collections
REPO = '/home/user/Sports-Research'; OUT = REPO + '/research/verified_history/2026-12-06-liiga-2021-27'
SRC = sys.argv[1]   # the download folder holding data/games.csv and RECEIPTS.csv
fields = open(REPO + '/research/verified_history/2026-12-01-fox-2026-27/nba/EXPORT/GAME_OBSERVATIONS.csv').readline().strip().split(',')
rec = {r['url']: r for r in csv.DictReader(open(SRC + '/RECEIPTS.csv'))}
store = {r['native_event_id'] for r in csv.DictReader(open(REPO + '/research/learning_store/EVENTS.csv'))}
games = [g for g in csv.DictReader(open(SRC + '/data/games.csv')) if g['tournament'] in ('runkosarja', 'playoffs')]
os.makedirs(OUT + '/EXPORT', exist_ok=True); os.makedirs(OUT + '/extracts', exist_ok=True)
rows, log, ext = [], collections.Counter(), collections.defaultdict(list)
for g in sorted(games, key=lambda g: (g['start_utc'], g['game_id'])):
    nid = 'LIIGA:' + g['game_id'] if len(g['game_id']) == 7 else f"LIIGA:{g['season_param']}:{g['game_id']}"   # older seasons number games from 1 each season
    if nid in store: log['already_in_store'] += 1; continue
    cats = g['period_categories'].split('|'); sc = [tuple(map(int, s.split('-'))) for s in g['period_scores'].split('|')]
    rh = sum(h for (h, a), c in zip(sc, cats) if c == 'NORMAL'); ra = sum(a for (h, a), c in zip(sc, cats) if c == 'NORMAL')
    hs, as_ = int(g['home_goals']), int(g['away_goals'])
    dec = {'REG': 'Regulation', 'OT': 'Overtime', 'SO': 'Shootout'}[g['decision']]
    ok = (rh, ra) == (hs, as_) if dec == 'Regulation' else (rh == ra and abs(hs - as_) == 1)
    if not ok: log['skipped_score_check_' + dec] += 1; continue
    url = g['source_url']; r = rec.get(url)
    if not r or r['http_status'] != '200': log['skipped_no_receipt'] += 1; continue
    ext[g['season']].append(f"{nid}\t{g['start_utc']}\t{g['away_team']} {as_} @ {g['home_team']} {hs}\t{g['decision']}\treg {ra}-{rh}\t{url}\traw sha256 {r['sha256']}")
    rows.append(dict(competition='Ice Hockey/Liiga', endpoint='FULL_GAME_INCL_OT_SO', native_event_id=nid, season=g['season'], event_at=g['start_utc'],
                     home=g['home_team'], away=g['away_team'], venue=g['venue'], status='FINAL', hs=hs, as_=as_, reg_hs=rh, reg_as=ra, decision=dec,
                     final_at=r['retrieved_at'], source_kind='WEB_RECOVERED', published_at='', retrieved_at=r['retrieved_at'], known_at=r['retrieved_at'],
                     review_status='RESEARCH_INPUT_REVIEWED', collected_by='LIIGA_API_BACKFILL', source_url=url,
                     capture_path=f"research/verified_history/2026-12-06-liiga-2021-27/extracts/liiga_{g['season']}.txt", capture_sha256=''))
    log['accepted_' + dec] += 1
for season, lines in ext.items():
    p = f'{OUT}/extracts/liiga_{season}.txt'
    open(p, 'w', newline='\n').write(f'# Liiga {season}: regular season and playoffs, score fields from liiga.fi/api/v2 game pages; each line names its raw body SHA-256\n' + '\n'.join(lines) + '\n')
    h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    for x in rows:
        if x['capture_path'].endswith(f'liiga_{season}.txt'): x['capture_sha256'] = h
with open(OUT + '/EXPORT/GAME_OBSERVATIONS.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
for t in ('AVAILABILITY', 'TARGET_EVENT', 'TEAM_GAME_STATS'):
    open(f'{OUT}/EXPORT/{t}.csv', 'w').write(open(f'{REPO}/research/verified_history/2026-12-01-fox-2026-27/nba/EXPORT/{t}.csv').read())
print(dict(log), len(rows))
