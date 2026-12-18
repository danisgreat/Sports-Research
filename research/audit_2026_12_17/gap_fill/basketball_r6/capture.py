"""basketball_r6 capture script (re-runnable, cached). Plain UA 'sports-research-gapfill/1.0', sequential, >= 1 s between requests
per host, every response cached under ~/sports_private_data/audit_20261217/gap_fill/basketball_r6/raw/<source>/ (never re-fetched).

Usage:
  python3 -I capture.py wpsearch <base_url> <outdir> <after_iso> <before_iso> <term> [<term>...]   # WordPress public JSON search
  python3 -I capture.py wpfetch  <base_url> <hits.tsv> <outdir>                                    # WordPress post JSON by id
  python3 -I capture.py cnscroll <outdir> <YYYY-MM-DD> <YYYY-MM-DD>                                # chinanews.com.cn daily scroll index
  python3 -I capture.py get <outfile> <url>                                                       # single cached page (probes)

What was run (17 Dec 2026):
  scores24.live   basketball country/league/standings pages (Finland l-1-division-7, China l-china-national-basketball-league,
                  El Salvador l-lmb / l-el-salvador-liga-mayor / l-salvador-liga-mayor-basketball-115, Algeria
                  l-algerian-national-first-division): server-rendered season lists only (no rows used; seasons start 2021+).
  statshub.sportradar.com  Finland '1 Division' tournament 35416 page (season list not exposed; no rows used).
  webws.365scores.com      competitions list, El Salvador Liga Mayor standings seasons 1-3, women's friendlies Dec 2011 (no rows used).
  www.diariocolatino.com   wpsearch 2015-01-01..2020-01-01 terms: 'Liga Mayor de Baloncesto','LMB baloncesto','baloncesto Santa Tecla',
                           'baloncesto Metapán','baloncesto Halcones','baloncesto Atlético Platense'; and 2017-2020 'baloncesto','LMB';
                           wpfetch of the LMB candidates (raw/svnews/colatino_posts/).
  lapagina.com.sv, ultimahora.sv  wpsearch 2017-2020 (lapagina late-2019 final reports fetched; no admissible day+home).
  www.algeriepatriotique.com  wpsearch 2011-12-01..2013-01-01 'basket','basket-ball' and 2019-12..2020-12 'basket';
                           wpfetch of the 2012 league reports (raw/dznews/ap_posts/).
  www.chinanews.com.cn     daily scroll index 2015-04-20..2015-09-30, titles matching NBL (raw/china/chinanews_scroll/).
  fi.wikipedia.org         raw wikitext of 'Koripallon I-divisioona' and the season pages 2011-12..2015-16 (raw/fiwiki/).
Refused or blocked, not worked around: web.archive.org and index.commoncrawl.org (TLS reset), archive.ph (tunnel closed),
basketball.realgm.com (Cloudflare 403), eurobasket.com / proballers.com / aiscore / goaloo / sportytrader (403),
arquivo.pt (503 busy), nba.titan007.com (no answer), FBAA Genius hosted pages (empty, referrer-checked).
"""
import sys, os, json, time, hashlib, urllib.request, urllib.parse, datetime, re, csv
UA = {'User-Agent': 'sports-research-gapfill/1.0'}
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r6/raw')
RECEIPTS = os.path.join(PRIV, 'receipts.csv')

def fetch(url, fn, pause=1.05):
    if os.path.exists(fn):
        return open(fn, 'rb').read()
    os.makedirs(os.path.dirname(fn) or '.', exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
    open(fn, 'wb').write(data)
    with open(RECEIPTS, 'a', newline='') as f:
        csv.writer(f).writerow([datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), url, fn, len(data), hashlib.sha256(data).hexdigest()])
    time.sleep(pause)
    return data

def wpsearch(base, outdir, after, before, terms):
    seen = {}
    for t in terms:
        for page in range(1, 30):
            q = urllib.parse.urlencode({'search': t, 'after': after, 'before': before, 'per_page': 100, 'page': page, '_fields': 'id,date,link,title'})
            url = base + '/wp-json/wp/v2/posts?' + q
            fn = os.path.join(outdir, 'search_' + hashlib.md5(url.encode()).hexdigest()[:12] + '.json')
            try:
                arr = json.loads(fetch(url, fn))
            except Exception:
                break
            if not isinstance(arr, list) or not arr:
                break
            for a in arr:
                seen[a['id']] = (a['date'], a['link'], a['title']['rendered'])
            if len(arr) < 100:
                break
    for i, (d, l, t) in sorted(seen.items(), key=lambda x: x[1][0]):
        print(i, d, l, t, sep='\t')

def wpfetch(base, tsv, outdir):
    for line in open(tsv, encoding='utf-8'):
        pid = line.split('\t')[0]
        fetch(f'{base}/wp-json/wp/v2/posts/{pid}?_fields=id,date,link,title,content', os.path.join(outdir, pid + '.json'))

def cnscroll(outdir, d0, d1):
    d, end = datetime.date.fromisoformat(d0), datetime.date.fromisoformat(d1)
    while d <= end:
        url = f'https://www.chinanews.com.cn/scroll-news/{d.year}/{d.strftime("%m%d")}/news.shtml'
        try:
            t = fetch(url, os.path.join(outdir, f'scroll_{d}.html')).decode('gbk', 'ignore')
        except Exception as e:
            print('ERR', d, e, file=sys.stderr); t = ''
        for m in re.finditer(r'<a href="([^"]+)"[^>]*>([^<]*)</a>', t):
            if re.search(r'NBL|全国男篮联赛|男子篮球联赛|男篮联赛', m.group(2)):
                print(d, m.group(1), m.group(2), sep='\t', flush=True)
        d += datetime.timedelta(days=1)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'wpsearch': wpsearch(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:])
    elif cmd == 'wpfetch': wpfetch(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'cnscroll': cnscroll(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'get': fetch(sys.argv[3], sys.argv[2])
