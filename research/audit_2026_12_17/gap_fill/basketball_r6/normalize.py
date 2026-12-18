"""basketball_r6 normaliser: hand-checked press annotations + cached raw articles -> matches.csv (private).

Run:  python3 -I normalize.py
Inputs (repository): sv_annotations.csv (Diario Co Latino, El Salvador LMB), dz_annotations.csv (Algérie Patriotique / APS,
Algeria Super Division 2011-12), cn_annotations.csv (China NBL, if present).
Inputs (private): raw/<source>/.../<post_id>.json (WordPress JSON of each article, cached by capture.py).
Each annotation row is verified against its cached article: the score pair must occur in the article text
(either order, '-' or ' a ' / ' à ' separators), otherwise the row is rejected (written to rejected.csv).
No odds are read or stored.
"""
import csv, json, os, re, html, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r6')
HDR = ['scope','sport','season','date','home','away','home_score','away_score','neutral','stage','endpoint','source_id','source_ref']
WIN = (datetime.date(2011,12,16), datetime.date(2026,12,15))

def article_text(path, pub=None):
    if path.endswith('.html'):
        b = open(path, 'rb').read(); t = b.decode('gb18030', 'ignore')
        m = re.search(r'<div class="left_zw"[^>]*>(.*?)<div id="function_code_page"', t, re.S)
        t = html.unescape(re.sub(r'<[^>]+>', ' ', m.group(1) if m else t))
        return {'date': pub}, re.sub(r'\s+', ' ', t)
    d = json.load(open(path, encoding='utf-8'))
    t = html.unescape(re.sub(r'<[^>]+>', ' ', d['content']['rendered']))
    return d, re.sub(r'\s+', ' ', t)

def score_in(t, a, b):
    pat = r'(?<!\d)(%s\s*[-–:：∶]\s*%s|%s\s*[-–:：∶]\s*%s|%s\s*比\s*%s|%s\s*比\s*%s|%s\s+(?:a|à)\s+%s|%s\s+(?:a|à)\s+%s|\(%s-%s\)|\(%s-%s\))(?!\d)' % (a,b,b,a,a,b,b,a,a,b,b,a,a,b,b,a)
    return re.search(pat, t) is not None

def sv_season(d):
    y = d.year
    return f'Apertura {y}' if d.month <= 7 else f'Clausura {y}'

rows, rejected = [], []
specs = [
  ('sv_annotations.csv', 'Basketball/El Salvador LMB', 'colatino', os.path.join(PRIV, 'raw/svnews/colatino_posts'), 'https://www.diariocolatino.com/?p='),
  ('dz_annotations.csv', 'Basketball/Algeria Super Division', 'algeriepatriotique', os.path.join(PRIV, 'raw/dznews/ap_posts'), 'https://www.algeriepatriotique.com/?p='),
  ('cn_annotations.csv', 'Basketball/China NBL', 'chinanews', os.path.join(PRIV, 'raw/china/articles'), 'https://www.chinanews.com.cn/ article id '),
]
for fn, scope, sid, rawdir, urlp in specs:
    p = os.path.join(HERE, fn)
    if not os.path.exists(p):
        continue
    for r in csv.DictReader(open(p, encoding='utf-8')):
        dt = datetime.date.fromisoformat(r['date'])
        art = os.path.join(rawdir, r['post_id'] + ('.html' if sid == 'chinanews' else '.json'))
        ok = os.path.exists(art)
        why = '' if ok else 'raw_missing'
        if ok:
            d, t = article_text(art, r.get('pub_date'))
            if not score_in(t, r['home_score'], r['away_score']):
                # the score may be quoted in a companion article named in date_phrase/basis; search those too
                comp = re.findall(r'\b(\d{5,6})\b', r.get('date_phrase','') + ' ' + r.get('home_basis', r.get('basis','')))
                found = False
                for c in comp:
                    ap = os.path.join(rawdir, c + '.json')
                    if os.path.exists(ap) and score_in(article_text(ap)[1], r['home_score'], r['away_score']):
                        found = True
                if not found:
                    ok, why = False, 'score_not_in_article'
            pub = datetime.date.fromisoformat(d['date'][:10])
            if ok and not (0 <= (pub - dt).days <= 9):
                ok, why = False, 'date_not_within_9_days_before_publication'
        if ok and not (WIN[0] <= dt <= WIN[1]):
            ok, why = False, 'outside_window'
        if not ok:
            rejected.append({**r, 'scope': scope, 'why': why}); continue
        basis = r.get('home_basis') or r.get('basis') or ''
        neutral = r.get('neutral', '')
        if not neutral:
            neutral = '1' if basis.startswith('NEUTRAL') else '0'
        season = sv_season(dt) if sid == 'colatino' else ('2015' if sid == 'chinanews' else ('2011-12' if dt < datetime.date(2012,7,1) else ''))
        ref = f"{urlp}{r['post_id']} | date: {r['date_phrase']} | home: {basis} | date_basis=local_press_date"
        rows.append({'scope': scope, 'sport': 'Basketball', 'season': season, 'date': r['date'], 'home': r['home'], 'away': r['away'],
                     'home_score': r['home_score'], 'away_score': r['away_score'], 'neutral': neutral, 'stage': r['stage'],
                     'endpoint': 'FINAL_INCL_OT', 'source_id': sid, 'source_ref': ref})
os.makedirs(PRIV, exist_ok=True)
rows.sort(key=lambda x: (x['scope'], x['date'], x['home']))
with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, HDR); w.writeheader(); w.writerows(rows)
with open(os.path.join(PRIV, 'rejected.csv'), 'w', newline='', encoding='utf-8') as f:
    if rejected:
        w = csv.DictWriter(f, sorted({k for r in rejected for k in r})); w.writeheader(); w.writerows(rejected)
print(len(rows), 'rows;', len(rejected), 'rejected')
for r in rejected: print('REJ', r['scope'], r['date'], r['home'], r['away'], r['why'])
