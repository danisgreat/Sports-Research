"""Turn raw Fox box pages into compact sporting JSON (state/ext/<sport>/<id>.json.gz).
Only the `event` subtree is kept; server settings, ads, betting/odds/prediction keys, images and styling are dropped BY KEY NAME."""
import sys, os, re, json, gzip, csv, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fox_nuxt as nuxt
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ST = B + '/fox_ufl_state'
BET = re.compile(r'odds|spread|moneyline|over.?under|(^|[a-z])bet|wager|winprob|win_prob|probability|insight|predict|pick|fantasy|total|line|sponsor|ppv|promo|ad(s|vert)', re.I)
BET_OK = re.compile(r'^(linescore|lineupItems|lineupColumns|boxscoreSoccerLineup|eventHeadline|headline|startingLineup|lineups?)$', re.I)
DROP = re.compile(r'^(fairPlay|strikeAds|playerModals|trackingData|svg|modalPlay|metadata|layout|analytics\w*|image(Url|Type)?|alternate\w*|logo\w*|sportLogo\w*|backgroundImage|social\w*|shareText|importance|isTba|contentType|emphasized|isCutoff|selected|isFaded|pinColumn|sortable|weight|priority|index|color|leftColor|rightColor|altUrl|url|type|isPrimary|favorite\w*|link|tooltip|hasPossession|layoutPath|clips|foxClips|uri|socialStartTime|socialStopTime|eventDataUrl|template|leagueUri)$', re.I)
LINK = re.compile(r'(entityLink|EntityLink|player)$')
def clean(o, depth=0):
    if depth > 40: return None
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if BET.search(k) and not BET_OK.match(k): continue
            if DROP.match(k): continue
            if LINK.search(k) and isinstance(v, dict):
                out[k] = {x: v.get(x) for x in ('title', 'webUrl', 'contentUri') if v.get(x) is not None}; continue
            c = clean(v, depth + 1)
            if c in (None, '', [], {}): continue
            out[k] = c
        return out
    if isinstance(o, list): return [clean(x, depth + 1) for x in o]
    return o
def extract_html(html):
    d = nuxt.decode(nuxt.payload(html))
    p = d['data'].get('options:asyncdata:event-page') if isinstance(d.get('data'), dict) else None
    if not p or not isinstance(p.get('event'), dict): return None
    ev = p['event']
    meta = (ev.get('metadata') or {}).get('parameters') or {}
    out = clean({k: v for k, v in ev.items()})
    out['_meta'] = {'eventTitle': meta.get('eventTitle'), 'canonicalUrl': meta.get('canonicalUrl'), 'eventDate': meta.get('eventDate'),
                    'league': p.get('league'), 'isFinal': p.get('isFinal'), 'eventStatus': p.get('eventStatus')}
    return out
def run_once():
    n = 0
    if not os.path.exists(ST + '/index.csv'): return 0
    for r in csv.DictReader(open(ST + '/index.csv')):
        if not r['raw_path']: continue
        o = f"{ST}/ext/{r['sport']}/{r['id']}.json.gz"
        if os.path.exists(o): continue
        os.makedirs(os.path.dirname(o), exist_ok=True)
        try:
            html = gzip.decompress(open(B + '/' + r['raw_path'], 'rb').read()).decode('utf-8', 'replace')
            e = extract_html(html)
        except Exception as ex:
            e = {'_error': type(ex).__name__ + ': ' + str(ex)[:200]}
        if e is None: e = {'_error': 'no event payload'}
        open(o, 'wb').write(gzip.compress(json.dumps(e, separators=(',', ':')).encode()))
        n += 1
    return n
if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'test':
        h = open(sys.argv[2], encoding='utf-8').read() if not sys.argv[2].endswith('.gz') else gzip.decompress(open(sys.argv[2], 'rb').read()).decode()
        json.dump(extract_html(h), open(sys.argv[3], 'w'), indent=1)
    elif len(sys.argv) > 1 and sys.argv[1] == 'loop':
        while True:
            n = run_once(); print(time.strftime('%H:%M:%S'), 'extracted', n, flush=True)
            if os.path.exists(ST + '/STOP_EXTRACT'): break
            time.sleep(120)
    else: print('extracted', run_once())
