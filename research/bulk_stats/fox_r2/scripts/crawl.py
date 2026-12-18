"""Resumable Fox Sports crawler. Reads state/plan.tsv (tab-separated, processed top to bottom):
  sb_dates <sport> <YYYY-MM-DD> <YYYY-MM-DD> [soccer-league-slug]   current-season scoreboards by date, then their final box scores
  sb_weeks <sport> <seasonType> <w1> <w2> <last-date>                week scoreboards (NFL/college), then final box scores
  ids      <sport> <a> <b>                                           enumerate event ids a..b (dummy slug); keep only real box pages
Index of every box request: state/index.csv. Chips (score fields only): state/chips.csv. Stops for good on 403/429."""
import sys, os, re, csv, datetime, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foxget, chips as chipmod
B = foxget.BASE; ST = B + '/state'
IDX = ST + '/index.csv'; IDXF = ['sport','id','url','http','canonical','slug_date','raw_path','task','fetched_at']
CH = ST + '/chips.csv'; CHF = ['sport','page_url','page_key','id','href','slug','chip','away','away_abbr','away_score','home','home_abbr','home_score','pk_away','pk_home','status']
M = {m: i+1 for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
def slug_date(slug):
    m = re.search(r'([a-z]{3})-(\d{2})-(\d{4})$', slug)
    return f'{m.group(3)}-{M[m.group(1)]:02d}-{m.group(2)}' if m and m.group(1) in M else ''
def append(path, fields, row):
    new = not os.path.exists(path)
    with open(path, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new: w.writeheader()
        w.writerow(row)
def load_index():
    done = {}
    if os.path.exists(IDX):
        for r in csv.DictReader(open(IDX)): done[(r['sport'], r['id'])] = r
    return done
CANON = re.compile(rb'<link rel="canonical" href="https://www\.foxsports\.com(/[a-z-]+/([a-z0-9-]+)-game-boxscore-(\d+))"')
def box(sport, fid, href, task, done):
    if (sport, str(fid)) in done and done[(sport, str(fid))]['http'] in ('200', '404'): return done[(sport, str(fid))]['canonical']
    url = 'https://www.foxsports.com' + (href or f'/{sport}/a-vs-b-game-boxscore-{fid}')
    def keep(b):
        m = CANON.search(b); return bool(m and m.group(3).decode() == str(fid))
    st, body = foxget.fetch(url, sport, str(fid), keep=keep, gap=3.5)
    m = CANON.search(body) if body else None
    canon = m.group(1).decode() if m and m.group(3).decode() == str(fid) else ('' if not body else 'NOT_EVENT')
    raw = f'raw/{sport}/{fid}.html.gz' if canon and canon != 'NOT_EVENT' else ''
    row = dict(sport=sport, id=fid, url=url, http=st, canonical=canon, slug_date=slug_date(m.group(2).decode()) if raw else '',
               raw_path=raw, task=task, fetched_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))
    append(IDX, IDXF, row); done[(sport, str(fid))] = {k: str(v) for k, v in row.items()}
    return canon
def scoreboard(url, sport, key, keepchip, task):
    """Fetch one scoreboard page (skip if already receipted) and return chips that pass keepchip."""
    name = re.sub(r'[^a-zA-Z0-9]+', '_', url.split('foxsports.com/')[1])[:150]
    p = f'{B}/raw/scoreboards/{name}.html.gz'
    if os.path.exists(p): html = foxget.load_raw(os.path.relpath(p, B))
    else:
        st, b = foxget.fetch(url, 'scoreboards', name, gap=2.0)
        if st != 200: return []
        html = b.decode('utf-8', 'replace')
        for c in chipmod.chips(html):
            if not keepchip(c): continue
            r = c['rows']; a = r[0] if len(r) == 2 else {}; h = r[1] if len(r) == 2 else {}
            append(CH, CHF, dict(sport=sport, page_url=url, page_key=key, id=c['fid'], href=c['href'], slug=c['slug'], chip=c['chip'],
                                 away=a.get('name',''), away_abbr=a.get('abbr',''), away_score=a.get('score',''), home=h.get('name',''),
                                 home_abbr=h.get('abbr',''), home_score=h.get('score',''), pk_away=a.get('pk',''), pk_home=h.get('pk',''), status=c['status']))
    return [c for c in chipmod.chips(html) if keepchip(c)]
def run(plan):
    done = load_index()
    for line in open(plan):
        line = line.strip()
        if not line or line.startswith('#'): continue
        f = line.split('\t'); kind, sport = f[0], f[1]; task = '|'.join(f)
        if os.path.exists(ST + '/done_tasks.txt') and task in open(ST + '/done_tasks.txt').read().splitlines(): continue
        print(time.strftime('%H:%M:%S'), 'TASK', task, flush=True)
        if kind == 'ids':
            for fid in range(int(f[2]), int(f[3]) + 1): box(sport, fid, None, task, done)
        elif kind == 'ids_expand':
            # ids_expand <sport> <slug-prefix> <lo> <hi> <K>: lo..hi, then extend each way until K consecutive ids are not <prefix> games
            pre, lo, hi, K = f[2], int(f[3]), int(f[4]), int(f[5])
            hit = lambda c: bool(c) and c.split('/')[-1].startswith(pre + '-')
            for fid in range(lo, hi + 1): box(sport, fid, None, task, done)
            for step, start in ((-1, lo - 1), (1, hi + 1)):
                miss, fid = 0, start
                while miss < K and fid > 0:
                    miss = 0 if hit(box(sport, fid, None, task, done)) else miss + 1
                    fid += step
        elif kind == 'sb_dates':
            d0 = datetime.date.fromisoformat(f[2]); d1 = datetime.date.fromisoformat(f[3]); lg = f[4] if len(f) > 4 else ''
            todo = {}
            d = d0
            while d <= d1:
                url = f'https://www.foxsports.com/{sport}/{lg + "/" if lg else ""}scores?date={d}'
                pref = (lg + '-') if lg else ''
                kc = lambda c, d=d: c['sport'] == sport and slug_date(c['slug']) == str(d) and c['slug'].startswith(pref) and c['chip'] == 'final'
                for c in scoreboard(url, sport, str(d), kc, task): todo[c['fid']] = c['href']
                d += datetime.timedelta(days=1)
            for fid, href in sorted(todo.items()): box(sport, int(fid), href, task, done)
        elif kind == 'sb_weeks':
            stype, w1, w2, last = f[2], int(f[3]), int(f[4]), f[5]
            season = f[6] if len(f) > 6 else ''; first = f[7] if len(f) > 7 else '0000-00-00'
            todo = {}
            for w in range(w1, w2 + 1):
                url = f'https://www.foxsports.com/{sport}/scores?' + (f'season={season}&' if season else '') + f'seasonType={stype}&week={w}'
                kc = lambda c: c['sport'] == sport and c['chip'] == 'final' and first <= slug_date(c['slug']) <= last
                for c in scoreboard(url, sport, f'{season}-{stype}-{w}', kc, task): todo[c['fid']] = c['href']
            for fid, href in sorted(todo.items()): box(sport, int(fid), href, task, done)
        open(ST + '/done_tasks.txt', 'a').write(task + '\n')
    print(time.strftime('%H:%M:%S'), 'PLAN DONE', flush=True)
if __name__ == '__main__':
    try: run(sys.argv[1] if len(sys.argv) > 1 else ST + '/plan.tsv')
    except foxget.Stop as e:
        print('STOPPED FOR GOOD:', e, flush=True); open(ST + '/STOPPED', 'w').write(str(e))
