"""12 Dec 2026: NFL fields present in the decoded Fox box pages (state/ext/nfl/<id>.json.gz) but not in data/nfl/*.csv.
Writes two NEW side tables (existing tables are not touched, build.py nfl is not re-run):
  data/nfl/top_performers.csv      header 'TOP PERFORMERS' block: 4 players per game as listed (name, player url/uri, subtitle text such as 'TEN . #2 QB')
  data/nfl/game_header_extra.csv   header fields: gameNotes (e.g. WILD CARD), both header team blocks (long name, stacked names, record, score, isLoser flag, uris), header status/time
Skipped on purpose: images / alt text of images, tvStation, countdown fields and liveStartTime (two scheduled games dated after 9 Dec 2026, which are dropped).
Values as recorded; nothing is computed. Rows of games dated after 2026-12-09 are dropped. Source URL and fetch time come from state/index.csv.
Run: python3 -I scripts/extra_nfl.py"""
import os, csv, gzip, json
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ST = B + '/state'; OUT = B + '/data/nfl'
CUTOFF = '2026-12-09'
games = {r['game_id']: r for r in csv.DictReader(open(OUT + '/games.csv', newline=''))}
idx = {r['id']: r for r in csv.DictReader(open(ST + '/index.csv', newline='')) if r['sport'] == 'nfl' and r['raw_path']}
tp_rows, hd_rows, late = [], [], 0
for gid, g in games.items():
    if g['date'] > CUTOFF: late += 1; continue
    p = f"{ST}/ext/nfl/{gid}.json.gz"
    if not os.path.exists(p): continue
    e = json.loads(gzip.decompress(open(p, 'rb').read()))
    if '_error' in e: continue
    ix = idx.get(gid, {})
    prov = dict(source_url=g['source_url'], raw_path=ix.get('raw_path', ''), fetched_at=ix.get('fetched_at', ''))
    base = dict(competition=g['competition'], season=g['season'], game_id=gid, date=g['date'])
    for i, it in enumerate(((e.get('topPerformers') or {}).get('topPerformers') or {}).get('items') or [], 1):
        el = it.get('entityLink') or {}
        tp_rows.append(dict(base, position_in_list=i, player=it.get('title', ''), player_link_title=el.get('title', ''), player_url=el.get('webUrl', ''),
                            player_uri=el.get('contentUri', ''), subtitle=it.get('subtitle', ''), **prov))
    h = e.get('header') or {}
    r = dict(base, game_notes=h.get('gameNotes', ''), header_event_status=h.get('eventStatus', ''), header_event_time=h.get('eventTime', ''),
             header_content_uri=h.get('contentUri', ''))
    for side in ('left', 'right'):
        t = h.get(side + 'Team') or {}; el = t.get('entityLink') or {}
        r.update({f'{side}_team_name': t.get('name', ''), f'{side}_team_long_name': t.get('longName', ''), f'{side}_stacked_top': t.get('stackedNameTop', ''),
                  f'{side}_stacked_bottom': t.get('stackedNameBottom', ''), f'{side}_record': t.get('record', ''), f'{side}_score': t.get('score', ''),
                  f'{side}_is_loser': t.get('isLoser', ''), f'{side}_team_title': el.get('title', ''), f'{side}_team_web_url': el.get('webUrl', ''),
                  f'{side}_team_uri': t.get('contentUri', '')})
    r.update(prov)
    hd_rows.append(r)


def W(name, rows):
    f = open(f'{OUT}/{name}', 'w', newline='', encoding='utf-8')
    w = csv.DictWriter(f, fieldnames=list(rows[0]), extrasaction='ignore'); w.writeheader()
    w.writerows({k: (str(v).upper() if isinstance(v, bool) else v) for k, v in x.items()} for x in rows); f.close()
    print(name, len(rows), 'rows,', os.path.getsize(f'{OUT}/{name}'), 'bytes')


W('top_performers.csv', tp_rows)
W('game_header_extra.csv', hd_rows)
print('games dated after', CUTOFF, 'skipped:', late)
