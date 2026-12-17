#!/usr/bin/env python3
"""other_r7 normalize: zxc22.idv.tw CPBL 2012-2014 season game lists -> rows for matches.csv.
Run: python3 -I normalize.py   (writes ~/sports_private_data/audit_20261217/gap_fill/other_r7/zxc22_rows.csv;
build_matches() in this file merges all sources into matches.csv)
Table row: 編號(game no) | 日期 | 地點(venue) | 客隊(visitor) | 主隊(home) | 比數 visitor:home | 比賽時間 | 人數 | 備註.
Odds: none on these pages."""
import os, re, csv, html
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r7')
RAW = os.path.join(PRIV, 'raw', 'zxc22')
TD = re.compile(r'<td[^>]*>(.*?)</td>', re.S | re.I)
def txt(x): return html.unescape(re.sub(r'<br\s*/?>', ' / ', re.sub(r'(?i)<(?!br)[^>]*>', '', x), flags=re.I)).replace('\u3000', ' ').strip()
def parse_allgame(n, yr):
    s = open(os.path.join(RAW, f'cpbl{n}_allgame_pgsz300.html'), 'rb').read().decode('big5', 'replace')
    rows = []
    for tr in re.split(r'<tr[^>]*>', s, flags=re.I):
        c = [txt(x) for x in TD.findall(tr)]
        if len(c) >= 9 and re.fullmatch(r'\d{3}', c[0]) and re.match(r'\d{4}/\d+/\d+', c[1]):
            m = re.match(r'(\d{4})/(\d+)/(\d+)', c[1]); d = f'{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}'
            sc = re.fullmatch(r'(\d+):(\d+)', c[5].replace(' ', ''))
            rows.append(dict(year=yr, game_no=c[0], date=d, venue=c[2], away=c[3], home=c[4],
                             away_score=sc[1] if sc else '', home_score=sc[2] if sc else '', score_raw=c[5],
                             playtime=c[6], attendance=c[7], note=c[8]))
    return rows
def main():
    out = []
    for n, yr in ((23, 2012), (24, 2013), (25, 2014)):
        r = parse_allgame(n, yr); print(yr, len(r)); out += r
    with open(os.path.join(PRIV, 'zxc22_rows.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)

# ---------------- Genius Sports hosted stats (FESABAL / ESBF): LMB Apertura 2019 (24306) and Clausura 2019 (25789)
GRAW = os.path.join(PRIV, 'raw', 'genius_esbf')
MES = {'ene': 1, 'feb': 2, 'mar': 3, 'abr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'ago': 8, 'sep': 9, 'sept': 9, 'oct': 10, 'nov': 11, 'dic': 12}
GFILES = [('ap_reg_all.html', '24306', 'LMB APERTURA 2019', 'REG'), ('ap_po_fin_all.html', '24306', 'LMB APERTURA 2019', 'PLAYOFF'),
          ('cl_reg_all.html', '25789', 'LIGA MAYOR DE BALONCESTO CLAUSURA 2019', 'REG'), ('cl_po_fin_all.html', '25789', 'LIGA MAYOR DE BALONCESTO CLAUSURA 2019', 'PLAYOFF')]
def parse_genius():
    out = []
    for fn, comp, season, stage in GFILES:
        s = open(os.path.join(GRAW, fn), encoding='utf-8', errors='replace').read()
        parts = re.split(r'<div class="match-wrap ', s)[1:]
        for b in parts:
            status = b.split('"')[0].strip()
            fid = re.search(r'id\s*=\s*"extfix_(\d+)"', b)
            dt = re.search(r'Fecha / Hora: </h6><span>(\d+) ([a-z]+)\.? (\d{4}) (\d\d:\d\d)</span>', b)
            ven = re.search(r'class="venuename">([^<]*)<', b)
            home = re.search(r'class="home-team".*?team-name-full">([^<]*)<', b, re.S)
            away = re.search(r'class="away-team".*?team-name-full">([^<]*)<', b, re.S)
            hs = re.search(r'homescore">\s*<div class="fake-cell">\s*(\d*)\s*<', b)
            as_ = re.search(r'awayscore">\s*<div class="fake-cell">\s*(\d*)\s*<', b)
            mid = re.search(r'/match/(\d+)/boxscore', b)
            d = f'{int(dt[3]):04d}-{MES[dt[2]]:02d}-{int(dt[1]):02d}' if dt else ''
            out.append(dict(file=fn, comp=comp, season=season, stage=stage, status=status, extfix=fid[1] if fid else '',
                            match_id=mid[1] if mid else '', date=d, time=dt[4] if dt else '', venue=html.unescape(ven[1]) if ven else '',
                            home=html.unescape(home[1]).strip() if home else '', away=html.unescape(away[1]).strip() if away else '',
                            home_score=hs[1] if hs else '', away_score=as_[1] if as_ else ''))
    return out


# ---------------- build matches.csv / undated.csv / excluded.csv / coverage.csv
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint', 'source_id', 'source_ref']
OUTREPO = os.path.dirname(os.path.abspath(__file__))
def press_text(source_id, file):
    if source_id == 'afriquebasket':
        import json
        fn, slug = file.split('#')
        d = json.load(open(os.path.join(PRIV, 'raw', 'afriquebasket', fn)))
        for e in d['feed']['entry']:
            link = [l['href'] for l in e['link'] if l['rel'] == 'alternate'][0]
            if slug in link: return html.unescape(re.sub(r'<[^>]+>', ' ', e['content']['$t'])), link
        raise SystemExit('post not found ' + slug)
    p = os.path.join(PRIV, 'raw', source_id, file.replace('.txt', '.html'))
    s = open(p, encoding='utf-8', errors='replace').read()
    m = re.search(r'/news/fr/article/\d{8}/\d+\.html', file)
    return html.unescape(re.sub(r'<[^>]+>', ' ', s)), 'https://radioalgerie.dz/news/fr/article/' + file[2:10] + '/' + file[11:17] + '.html'
def build():
    rows, rejected = [], []
    # CPBL (zxc22)
    for n, yr in ((23, 2012), (24, 2013), (25, 2014)):
        for r in parse_allgame(n, yr):
            note = r['note'].replace('\n', ' ')
            rows.append(['Baseball/CPBL', 'Baseball', str(yr), r['date'], r['home'], r['away'], r['home_score'], r['away_score'], '', 'REG',
                         'FINAL_INCL_EXTRA', 'zxc22',
                         f"zxc22.idv.tw cpbl{n}/allgame.asp (POST PgSz=300) | game_no={r['game_no']} | venue={r['venue']} | score_raw={r['score_raw']} (away:home) | attendance={r['attendance']} | note={note[:160]} | file=raw/zxc22/cpbl{n}_allgame_pgsz300.html | date_basis=local(Taiwan)"])
    # Algerian press
    for a in csv.DictReader(open(os.path.join(OUTREPO, 'dz_annotations.csv'), encoding='utf-8')):
        t, url = press_text(a['source_id'], a['file'])
        tt = re.sub(r'\s+', ' ', t)
        pair_ok = re.search(rf"\b{a['home_score']}\s*(?:[-–]|à)\s*{a['away_score']}\b", tt) or re.search(rf"\b{a['away_score']}\s*(?:[-–]|à)\s*{a['home_score']}\b", tt)
        import datetime as _d
        lag = (_d.date.fromisoformat(a['published']) - _d.date.fromisoformat(a['date'])).days
        if not pair_ok or not (0 <= lag <= 4):
            rejected.append([a['source_id'], a['file'], a['home'], a['away'], 'score pair not in text' if not pair_ok else f'lag {lag}']); continue
        season = '2011-12' if a['date'] < '2012-07-01' else '2019-20'
        rows.append(['Basketball/Algeria Super Division', 'Basketball', season, a['date'], a['home'], a['away'], a['home_score'], a['away_score'], '0',
                     a['stage'], 'FINAL_INCL_OT', a['source_id'],
                     f"{url} | published {a['published']} | day phrase: {a['day_phrase']} | home side = first-named in the results list | date_basis=local"])
    # El Salvador (Genius / FESABAL)
    for g in parse_genius():
        if g['status'] != 'STATUS_COMPLETE' or not (g['home_score'] and g['away_score'] and g['date']):
            rejected.append(['genius_esbf', g['file'], g['home'], g['away'], 'not complete']); continue
        neutral = '1' if ('GIM. NAC.' in g['venue'] and g['home'] != 'SAN SALVADOR BC') else ''
        rows.append(['Basketball/El Salvador LMB', 'Basketball', g['season'], g['date'], g['home'], g['away'], g['home_score'], g['away_score'], neutral,
                     g['stage'], 'FINAL_INCL_OT', 'genius_esbf',
                     f"https://hosted.dcd.shared.geniussports.com/ESBF/es/competition/{g['comp']}/match/{g['match_id']}/boxscore | extfix={g['extfix']} | tipoff={g['date']} {g['time']} local | venue={g['venue']} | status=Final | file=raw/genius_esbf/{g['file']} | date_basis=local(El Salvador)"])
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(HDR); w.writerows(rows)
    with open(os.path.join(PRIV, 'rejected.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['source_id', 'file', 'home', 'away', 'reason']); w.writerows(rejected)
    # coverage
    cov = {}
    for r in rows:
        k = (r[0], r[3][:4], r[11]); c = cov.setdefault(k, [0, r[3], r[3], {}])
        c[0] += 1; c[1] = min(c[1], r[3]); c[2] = max(c[2], r[3]); c[3][r[10]] = c[3].get(r[10], 0) + 1
    with open(os.path.join(OUTREPO, 'coverage.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
        for k, c in sorted(cov.items()): w.writerow([k[0], k[1], k[2], c[0], c[1], c[2], ';'.join(f'{a}:{b}' for a, b in c[3].items())])
    print('rows', len(rows), 'rejected', len(rejected)); [print(k, c[:3]) for k, c in sorted(cov.items())]
if __name__ == '__main__':
    main(); build()
