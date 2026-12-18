"""Fetch + parse ligamx.net public 'informeArbitral' match pages (official FMF/Liga MX match reports).
Only the public HTML page /cancha/informeArbitral/<idPartido> is requested (no ws/ service, no hash tokens)."""
import gzip, html, os, re, sys, time, urllib.request, urllib.error
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r5/raw/ligamx_informe')
UA = 'sports-research-gapfill/1.0'
_last = [0.0]
def fetch(pid):
    os.makedirs(RAW, exist_ok=True)
    f = os.path.join(RAW, f'{pid}.html.gz')
    if os.path.exists(f):
        return gzip.open(f, 'rt', encoding='utf-8', errors='replace').read()
    wait = 1.05 - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(f'https://ligamx.net/cancha/informeArbitral/{pid}', headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
    for attempt in range(3):
        try:
            _last[0] = time.time()
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read(); raw = gzip.decompress(raw) if r.headers.get('Content-Encoding') == 'gzip' else raw
                body = raw.decode('utf-8', errors='replace'); code = r.status
            break
        except urllib.error.HTTPError as e:
            code = e.code; body = ''
            if code in (403, 429): raise SystemExit(f'BLOCKED {code} at {pid}')
            break
        except Exception as e:
            code = -1; body = ''; time.sleep(5)
    with open(os.path.join(os.path.dirname(RAW), 'ligamx_fetch_log.csv'), 'a') as lg:
        lg.write(f'{time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},{pid},{code},{len(body)}\n')
    if code == 200 and body:
        with gzip.open(f, 'wt', encoding='utf-8') as g: g.write(body)
    return body
MESES = {m: i+1 for i, m in enumerate('enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split())}
def clean(s): return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s))).strip()
def parse(body):
    d = {}
    m = re.search(r'class="col-xs-12 titulo" id="subMail">\s*<span\s*>(.*?)</span>', body, re.S)
    d['title'] = clean(m.group(1)) if m else ''
    m = re.search(r'ico-calendario"></span>([^<]*)</div>', body)
    ds = clean(m.group(1)) if m else ''
    d['date_text'] = ds
    m2 = re.search(r'(\d{1,2}) de (\w+) de (\d{4})', ds)
    d['date'] = f'{int(m2.group(3)):04d}-{MESES.get(m2.group(2).lower(),0):02d}-{int(m2.group(1)):02d}' if m2 and m2.group(2).lower() in MESES else ''
    clubs = re.findall(r'<a class="loadershow" href="/cancha/club/(\d+)/[^"]*" title="([^"]*)">\s*<img[^>]*escudo[^>]*>\s*</a>\s*<p class="club">([^<]*)</p>', body)
    d['home_id'], d['home'] = (clubs[0][0], html.unescape(clubs[0][2]).strip()) if len(clubs) > 0 else ('', '')
    d['away_id'], d['away'] = (clubs[1][0], html.unescape(clubs[1][2]).strip()) if len(clubs) > 1 else ('', '')
    m = re.search(r'jornadaInfo"><span class="ind">([^<]*)</span><span>([^<]*)</span><span class="score">([^<]*)</span>', body)
    d['ind'], d['status'], d['score'] = (clean(m.group(1)), clean(m.group(2)), clean(m.group(3))) if m else ('', '', '')
    m = re.search(r'href="/cancha/mxm/\d+/[^/]+/([^"]+)"', body)
    d['slug'] = m.group(1) if m else ''
    d['pen'] = ' '.join(re.findall(r'[Pp]enal(?:es|ti)[^<]{0,40}\(\s*\d+\s*-\s*\d+\s*\)', body))[:80]
    return d
if __name__ == '__main__':
    for pid in sys.argv[1:]:
        b = fetch(int(pid)); p = parse(b) if b else {}
        print(pid, p.get('date'), '|', p.get('title'), '|', p.get('ind'), p.get('home'), p.get('score'), p.get('away'), '|', p.get('status'))
