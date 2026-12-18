"""Find event-id anchors for past soccer seasons via Fox player game logs (groupId = competition, season = year).
Writes state/soccer_anchors.json: {prefix: {season: [[id, slug], ...]}}"""
import sys, os, re, json, gzip
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foxget, nuxt
ST = foxget.BASE + '/state'
LEAGUES = {  # slug prefix: (current box id, competition name in Fox game-log selections)
    'premier-league': (891179, 'English Premier League'), 'bundesliga': (912636, 'Bundesliga'), 'la-liga': (909097, 'Spanish LaLiga'),
    'serie-a': (869522, 'Italian Serie A'), 'champions-league': (1003395, 'UEFA Champions League'), 'mls': (1106106, 'MLS'), 'liga-mx': (1129260, 'Liga MX')}
def get(url, name):
    st, b = foxget.fetch(url, 'probe', name, gap=2.0)
    return nuxt.decode(nuxt.payload(b.decode('utf-8', 'replace'))) if st == 200 and b else None
def players_of(fid):
    d = get(f'https://www.foxsports.com/soccer/a-vs-b-game-boxscore-{fid}', f'soccer_box_{fid}')
    ev = d['data']['options:asyncdata:event-page']['event']; out = []
    for sec in ev['boxscore']['boxscoreSections']:
        for lu in sec.get('boxscoreSoccerLineup') or []:
            if lu.get('title') != 'STARTERS': continue
            items = lu['lineupItems']; items = sorted(items, key=lambda x: x.get('position') != 'G')
            out += [x['player']['webUrl'] for x in items[:3]]
    return out
def log(purl, params=''):
    slug = purl.split('/')[-1].replace('-player', '')
    d = get(f'https://www.foxsports.com/soccer/{slug}-player-game-log{params}', f'soccer_gl_{slug}_{re.sub(r"[^0-9a-z]+","_",params)}')
    if not d: return None, []
    p = list(d['data'].values())[0]; g = p.get('gameLogData') if isinstance(p, dict) else None
    if not g: return None, []
    groups = {i['id']: i['parameters'].get('groupId') for s in g.get('selections') or [] if s.get('id') == 'group' for i in s['items']}
    rows = [(r.get('entityLink') or {}).get('webUrl', '') for r in (g.get('table') or {}).get('rows') or []]
    ids = [(int(m.group(2)), m.group(1)) for u in rows for m in [re.match(r'/soccer/([a-z0-9-]+)-game-boxscore-(\d+)', u)] if m]
    return groups, ids
out = json.load(open(ST + '/soccer_anchors.json')) if os.path.exists(ST + '/soccer_anchors.json') else {}
for pre, (fid, gname) in LEAGUES.items():
    if pre in out and len(out[pre]) >= 5: continue
    res = out.setdefault(pre, {})
    for purl in players_of(fid):
        groups, _ = log(purl)
        if not groups: continue
        gid = next((v for k, v in groups.items() if k.lower() == gname.lower()), None) or next((v for k, v in groups.items() if gname.split()[-1].lower() in k.lower()), None)
        print(pre, purl, 'groups', list(groups)[:12], '->', gid, flush=True)
        if not gid: continue
        for season in range(2021, 2026):
            if len(res.get(str(season), [])) >= 10: continue
            _, ids = log(purl, f'?groupId={gid}&season={season}')
            ids = [x for x in ids if x[1].startswith(pre + '-')]
            res.setdefault(str(season), []); res[str(season)] = sorted(set(map(tuple, res[str(season)])) | set(ids))
            print('  ', pre, season, len(ids), ids[:1], ids[-1:], flush=True)
        json.dump(out, open(ST + '/soccer_anchors.json', 'w'))
        if all(len(res.get(str(s), [])) >= 10 for s in range(2021, 2026)): break
json.dump(out, open(ST + '/soccer_anchors.json', 'w'))
