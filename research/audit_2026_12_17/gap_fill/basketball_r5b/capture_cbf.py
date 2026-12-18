#!/usr/bin/env python3
"""Capture Czech Basketball Federation (cz.basketball) women's second tier ("1. liga [žen]") pages, seasons 2011/12-2023/24.
Cached: never refetches a file already in raw/cbf. Writes receipts.csv rows (url,file,bytes,sha256,retrieved_utc,status)."""
import os, re, sys, time, hashlib, urllib.request, datetime, csv
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5b/raw/cbf')
UA = 'sports-research-gapfill/1.0'
BASE = 'https://cz.basketball'
os.makedirs(RAW, exist_ok=True)
REC = os.path.join(RAW, 'receipts.csv')
def get(url, fn):
    path = os.path.join(RAW, fn)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return open(path, encoding='utf-8').read()
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read(); st = r.status
            break
        except Exception as e:
            print('ERR', url, e, file=sys.stderr); time.sleep(10)
    else:
        return ''
    open(path, 'wb').write(b)
    new = not os.path.exists(REC)
    with open(REC, 'a', newline='') as f:
        w = csv.writer(f)
        if new: w.writerow(['url','file','bytes','sha256','retrieved_utc','status'])
        w.writerow([url, fn, len(b), hashlib.sha256(b).hexdigest(), datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'), st])
    time.sleep(3)
    return b.decode('utf-8', 'replace')

def women_first_liga(html):
    # women's section begins at the women's top league heading; the next h2 starting '1. liga' is the second tier
    heads = [(m.start(), m.group(1).strip()) for m in re.finditer(r'<h2 class="gamma">(.*?)</h2>', html, re.S)]
    wstart = None
    for pos, t in heads:
        if re.search(r'Ženská basketbalová liga|ŽBL|Ženská liga', t):
            wstart = pos; break
    if wstart is None: return None, None
    for i, (pos, t) in enumerate(heads):
        if pos > wstart and re.match(r'1\. liga', t):
            end = heads[i+1][0] if i+1 < len(heads) else len(html)
            seg = html[pos:end]
            links = re.findall(r'href="(/soutez/\d+\?p=\d+)"', seg)
            return t, links
    return None, None

if __name__ == '__main__':
    years = [int(a) for a in sys.argv[1:]] or list(range(2011, 2024))
    for y in years:
        h = get(f'{BASE}/soutez?y={y}', f'soutez_y{y}.html')
        title, links = women_first_liga(h)
        print(y, title, links)
        if not links: continue
        first = links[0]
        sid = re.search(r'/soutez/(\d+)', first).group(1)
        p0 = re.search(r'p=(\d+)', first).group(1)
        ph = get(BASE + first, f'y{y}_s{sid}_p{p0}.html')
        sel = re.search(r'<select[^>]*id="phase">(.*?)</select>', ph, re.S)
        phases = re.findall(r'value="\?p=(\d+)"[^>]*>([^<]*)', sel.group(1)) if sel else [(p0, '')]
        for l in links:
            pp = re.search(r'p=(\d+)', l).group(1)
            if pp not in [p for p, _ in phases]: phases.append((pp, 'from_list'))
        for p, name in phases:
            get(f'{BASE}/soutez/{sid}?p={p}', f'y{y}_s{sid}_p{p}.html')
            print('  phase', p, name.strip())
