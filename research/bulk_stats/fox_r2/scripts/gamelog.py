"""Fetch a player's Fox game log for a season and list (id, slug) of games. Usage: gamelog.py sport player-slug season..."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import foxget, nuxt
def gamelog(sport, player, season):
    url = f'https://www.foxsports.com/{sport}/{player}-player-game-log?season={season}'
    st, b = foxget.fetch(url, 'gamelog', f'{sport}_{player}_{season}')
    if st != 200 or not b: return st, []
    d = nuxt.decode(nuxt.payload(b.decode('utf-8','replace')))
    out = []
    def walk(o, dep=0):
        if dep > 40: return
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('settings','runtimeConfig','standardLayouts'): continue
                if k == 'webUrl' and isinstance(v, str):
                    m = re.match(rf'/{sport}/([a-z0-9-]+)-game-boxscore-(\d+)', v)
                    if m: out.append((int(m.group(2)), m.group(1)))
                walk(v, dep+1)
        elif isinstance(o, list):
            for x in o: walk(x, dep+1)
    walk(d)
    return st, sorted(set(out))
if __name__ == '__main__':
    sport, player = sys.argv[1], sys.argv[2]
    for s in sys.argv[3:]:
        st, g = gamelog(sport, player, s)
        print(sport, player, s, st, len(g))
        if g:
            for x in g[:2] + g[-6:]: print('   ', x)
        json.dump(g, open(os.path.dirname(os.path.abspath(__file__)) + f'/../state/gl_{sport}_{player}_{s}.json', 'w'))
