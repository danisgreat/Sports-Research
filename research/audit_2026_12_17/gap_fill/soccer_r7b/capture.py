#!/usr/bin/env python3
"""soccer_r7b capture: Common Crawl index + WARC record fetch (public web archive).

web.archive.org is unreachable from this container (connection reset) and WebFetch refuses it, so the
public Common Crawl archive (index.commoncrawl.org + data.commoncrawl.org) is used as the archive source.
Usage:
  python3 -I capture.py index           # query CC indexes for the domain patterns below, cache JSON lines
  python3 -I capture.py fetch LIST.tsv  # fetch WARC records listed (filename offset length) -> raw/commoncrawl/warc/
Manners: UA sports-research-gapfill/1.0, sequential, >=1.1 s between requests, everything cached, receipts.csv appended.

Steps actually run on 17 Dec 2026 (in this order):
  python3 -I capture.py cluster goalie365 'com,goalie365)/' <CC-MAIN-2014-10 .. CC-MAIN-2021-49>
  python3 -I capture.py cluster khmertimes5013 'com,khmertimeskh)/5013' <CC-MAIN-2023-23 .. CC-MAIN-2026-47>   (no KCC article captured)
  python3 -I capture.py cluster sikkimexpress 'com,sikkimexpress)/' <CC-MAIN-2013-20 .. CC-MAIN-2019-51>
  (summittimes lookup stopped after 2 collections with 0 lines, to save time)
  manifests (raw/commoncrawl/manifest_goalie365.tsv, manifest_sikkimexpress.tsv) = one capture per article / page, built from the
  index files with the selection rules in NOTES.md, then:  python3 -I capture.py fetch <manifest>
Other fetches (plain curl, same UA, cached under raw/):
  Flashscore team result lists + match pages with the pre-installed Playwright Chromium (headless, unmodified identity, only the
  page's own same-site requests; clicks 'Show more matches'):  node flashscore_team_results.js <team results URL> <out> 25 ;
  node flashscore_match_pages.js <out> C85yvrIR IojFNNPr xWf11pul 6Z6IVxcs  (browser time zone Asia/Phnom_Penh)
  sppthmey.com.kh/wp-json/wp/v2/posts/30823 (Visakha Pre-Season Cup 2025 announcement)
  Sikkim Express e-paper page images (farm*.staticflickr.com URLs listed in the 2015-2016 sikkimexpress.com home-page captures)
  isikkim.com/sitemap.xml ; cpl-cambodia.com/sitemap.xml + /match/796 ; wikimili.com/en/<club pages> ; soccerway team pages
Refused / unreachable (not worked around): web.archive.org (connection reset; WebFetch also refuses it), archive.org/wayback/available
  answers for khmertimeskh.com with upstream 403, archive.ph + webarchive.loc.gov (Cloudflare challenge), arquivo.pt (503 busy),
  en.wikipedia.org REST (429), sikkimexpress.com live site (500), flickr date archives (login required).
"""
import json, os, sys, time, hashlib, urllib.request, urllib.parse, gzip, datetime

UA = 'sports-research-gapfill/1.0'
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r7b/raw/commoncrawl')
REC = os.path.join(RAW, 'receipts.csv')

# (label, url pattern, first collection, last collection, optional url regex filter)
QUERIES = [
    # (label, url pattern, first collection, last collection)
    ('goalie365', 'goalie365.com/*', 'CC-MAIN-2014', 'CC-MAIN-2021-99'),
    ('sikkimexpress', 'sikkimexpress.com/*', 'CC-MAIN-2013', 'CC-MAIN-2018-99'),
    ('isikkim', 'isikkim.com/*', 'CC-MAIN-2013', 'CC-MAIN-2018-99'),
    ('summittimes', 'summittimes.com/*', 'CC-MAIN-2013', 'CC-MAIN-2018-99'),
    ('khmertimes_2023', 'www.khmertimeskh.com/5013*', 'CC-MAIN-2023-23', 'CC-MAIN-2024-99'),
]

# collections tried first (overloaded index: ~1 answer per few minutes), most promising first
ORDER = {
    'goalie365': ['CC-MAIN-2017-39', 'CC-MAIN-2018-34', 'CC-MAIN-2016-40', 'CC-MAIN-2015-48', 'CC-MAIN-2018-51',
                  'CC-MAIN-2017-04', 'CC-MAIN-2016-22', 'CC-MAIN-2015-27', 'CC-MAIN-2014-52', 'CC-MAIN-2019-04'],
    'sikkimexpress': ['CC-MAIN-2017-39', 'CC-MAIN-2016-40', 'CC-MAIN-2015-40', 'CC-MAIN-2014-42', 'CC-MAIN-2017-47',
                      'CC-MAIN-2016-50', 'CC-MAIN-2015-48', 'CC-MAIN-2014-49', 'CC-MAIN-2013-48'],
}
last = [0.0]
def get(url, headers=None, timeout=120):
    wait = 1.1 - (time.time() - last[0])
    if wait > 0: time.sleep(wait)
    h = {'User-Agent': UA}; h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(); code = r.status
    except urllib.error.HTTPError as e:
        data = e.read(); code = e.code
    except Exception as e:  # connection reset / timeout: report, do not retry aggressively
        data = repr(e).encode(); code = 0
    last[0] = time.time()
    return code, data

def receipt(url, path, code, data):
    new = not os.path.exists(REC)
    with open(REC, 'a') as f:
        if new: f.write('retrieved_utc,url,file,http,bytes,sha256\n')
        f.write('%s,"%s",%s,%s,%d,%s\n' % (datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), url, path, code, len(data), hashlib.sha256(data).hexdigest()))

def cc(url):
    """index.commoncrawl.org is overloaded (504 / empty replies): retry up to 12 times, 20 s apart."""
    for attempt in range(12):
        code, data = get(url)
        if code in (200, 404): return code, data
        time.sleep(20)
    return code, data

def do_index():
    cols = [c['id'] for c in json.load(open(os.path.join(RAW, 'collinfo.json')))]
    os.makedirs(os.path.join(RAW, 'index'), exist_ok=True)
    only = sys.argv[2:] if len(sys.argv) > 2 else None
    for label, pat, c0, c1 in QUERIES:
        if only and label not in only: continue
        order = ORDER.get(label) or sorted(cols)
        for c in order:
            if c not in cols or not (c0 <= c <= c1): continue
            base = f'https://index.commoncrawl.org/{c}-index?' + urllib.parse.urlencode({'url': pat, 'output': 'json'})
            out0 = os.path.join(RAW, 'index', f'{label}__{c}__p0.jsonl')
            npf = os.path.join(RAW, 'index', f'{label}__{c}__pages.json')
            if not os.path.exists(npf):
                code, data = cc(base + '&showNumPages=true')
                if code not in (200, 404): print('FAIL', label, c, code, flush=True); continue
                open(npf, 'wb').write(data); receipt(base + '&showNumPages=true', npf, code, data)
            try: pages = json.loads(open(npf).read() or '{}').get('pages', 0)
            except Exception: pages = 0
            for pg in range(pages):
                out = os.path.join(RAW, 'index', f'{label}__{c}__p{pg}.jsonl')
                if os.path.exists(out): continue
                code, data = cc(base + f'&page={pg}')
                if code not in (200, 404): print('FAIL', label, c, pg, code, flush=True); continue
                open(out, 'wb').write(data if code == 200 else b''); receipt(base + f'&page={pg}', out, code, data)
                print(label, c, pg, code, data.count(b'\n'), flush=True)

def do_fetch(listfile):
    os.makedirs(os.path.join(RAW, 'warc'), exist_ok=True)
    for line in open(listfile):
        fn, off, ln = line.split('\t')[:3]
        off, ln = int(off), int(ln)
        out = os.path.join(RAW, 'warc', hashlib.sha1(f'{fn}:{off}'.encode()).hexdigest()[:16] + '.warc.gz')
        if os.path.exists(out): continue
        url = 'https://data.commoncrawl.org/' + fn
        code, data = get(url, {'Range': f'bytes={off}-{off+ln-1}'})
        if code != 206: print('FAIL', fn, off, code, file=sys.stderr); continue
        open(out, 'wb').write(data); receipt(url + f'#{off}+{ln}', out, code, data)


# ---- direct lookup in Common Crawl's public cluster.idx (sorted text) + cdx-NNNNN.gz blocks on data.commoncrawl.org.
# Used because index.commoncrawl.org answered 504 / empty replies for most queries on 17 Dec 2026.
DATA = 'https://data.commoncrawl.org/'
def rng(url, a, b):
    for attempt in range(5):
        code, data = get(url, {'Range': f'bytes={a}-{b}'})
        if code == 206: return data
        time.sleep(5)
    raise RuntimeError(f'range fetch failed {url} {code}')

def size(url):
    req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r: return int(r.headers['Content-Length'])

def first_key(url, off, n=65536):
    d = rng(url, off, off + n - 1)
    if off > 0:
        i = d.find(b'\n'); d = d[i+1:]
    line = d.split(b'\n', 1)[0].decode('utf-8', 'replace')
    return line.split(' ')[0]

def cluster_lookup(coll, prefix):
    """return list of (cdxfile, offset, length) blocks that may hold urlkeys starting with prefix"""
    url = f'{DATA}cc-index/collections/{coll}/indexes/cluster.idx'
    lo, hi = 0, size(url)
    while hi - lo > 200000:           # binary search on byte offsets
        mid = (lo + hi) // 2
        if first_key(url, mid) < prefix: lo = mid
        else: hi = mid
    d = rng(url, lo, min(hi + 400000, lo + 1200000)).decode('utf-8', 'replace').split('\n')[1:-1]
    blocks, prev = [], None
    for ln in d:
        f = ln.split('\t')
        if len(f) < 4: continue
        key = f[0].split(' ')[0]
        if key < prefix: prev = f; continue
        if prev is not None and not blocks: blocks.append(prev)
        if key.startswith(prefix): blocks.append(f); continue
        if not blocks: blocks.append(prev or f)
        break
    return [(b[1], int(b[2]), int(b[3])) for b in blocks]

def do_cluster(label, prefix, colls):
    os.makedirs(os.path.join(RAW, 'index'), exist_ok=True)
    for coll in colls:
        out = os.path.join(RAW, 'index', f'{label}__{coll}.cdx')
        if os.path.exists(out): continue
        try:
            blocks = cluster_lookup(coll, prefix)
        except Exception as e:
            print('FAIL', label, coll, e, flush=True); continue
        lines = []
        for fn, off, ln in blocks:
            u = f'{DATA}cc-index/collections/{coll}/indexes/{fn}'
            raw = rng(u, off, off + ln - 1)
            txt = gzip.decompress(raw).decode('utf-8', 'replace')
            lines += [l for l in txt.split('\n') if l.startswith(prefix)]
        data = ('\n'.join(lines) + ('\n' if lines else '')).encode()
        open(out, 'wb').write(data); receipt(f'{DATA}cc-index/collections/{coll}/indexes/cluster.idx [{prefix}]', out, 200, data)
        print(label, coll, len(blocks), 'blocks', len(lines), 'lines', flush=True)

def do_select(label, outtsv):
    """pick one 200 capture per goalie365 article_id / sikkimexpress ContentID / other URL, write filename offset length url ts"""
    import glob, re
    best = {}
    for f in sorted(glob.glob(os.path.join(RAW, 'index', f'{label}__*.cdx'))):
        for ln in open(f, encoding='utf-8', errors='replace'):
            try: key, ts, js = ln.split(' ', 2); d = json.loads(js)
            except Exception: continue
            if d.get('status') != '200': continue
            u = d['url']
            m = re.search(r'article_id=(\d+)', u) or re.search(r'(?i)ContentID=(\d+)', u)
            k = m.group(1) if m else key
            # prefer captures whose URL carries a title (more informative), then the earliest
            score = (0 if ('/' in u.split('=')[-1] or 'topic=' in u) else 1, ts)
            if k not in best or score < best[k][0]:
                best[k] = (score, d['filename'], d['offset'], d['length'], u, ts)
    with open(outtsv, 'w') as o:
        for k, (sc, fn, off, ln, u, ts) in sorted(best.items()):
            o.write(f'{fn}\t{off}\t{ln}\t{u}\t{ts}\t{k}\n')
    print(len(best), 'records')

if __name__ == '__main__':
    if sys.argv[1] == 'index': do_index()
    elif sys.argv[1] == 'fetch': do_fetch(sys.argv[2])
    elif sys.argv[1] == 'select': do_select(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == 'cluster':   # cluster LABEL SURT_PREFIX COLL [COLL...]
        do_cluster(sys.argv[2], sys.argv[3], sys.argv[4:])
