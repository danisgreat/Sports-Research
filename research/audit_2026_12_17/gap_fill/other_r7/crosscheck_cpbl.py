#!/usr/bin/env python3
"""other_r7 CPBL cross-checks (read-only inputs from other_r5's private cache):
 A. W-L-T per team per season rebuilt from zxc22 rows vs ldkrsi/cpbl-opendata CPBL/standings.csv (GitHub, cached by other_r5).
 B. 2014 final scores by official game number vs wokeketm1/CPBL play-by-play logs (GitHub, cached by other_r5; final
    '比賽結束' line, team/score pairs matched order-independently by short team name).
 C. zxc22 Taiwan Series pages vs other_r5 zh.wikipedia Taiwan Series rows (date + sides + score).
Writes crosscheck.csv / conflicts.csv rows into the repo folder."""
import os, re, csv, glob, html
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r7')
R5 = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/other_r5')
OUT = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(PRIV, 'zxc22_rows.csv'))))
SHORT = {'Lamigo桃猿': 'Lamigo', '統一7-ELEVEn獅': '統一', '興農牛': '興農', '兄弟象': '兄弟', '義大犀牛': '義大', '中信兄弟': '中信'}
xc, conf = [], []
# A
st = {(r['Year'], r['Team']): (int(r['Win']), int(r['Lose']), int(r['Tie'])) for r in csv.DictReader(open(os.path.join(R5, 'raw/gh_ldkrsi/repo/CPBL/standings.csv')))}
calc = {}
for r in rows:
    h, a, hs, as_ = r['home'], r['away'], int(r['home_score']), int(r['away_score'])
    for t in (h, a): calc.setdefault((r['year'], t), [0, 0, 0])
    if hs == as_: calc[(r['year'], h)][2] += 1; calc[(r['year'], a)][2] += 1
    elif hs > as_: calc[(r['year'], h)][0] += 1; calc[(r['year'], a)][1] += 1
    else: calc[(r['year'], a)][0] += 1; calc[(r['year'], h)][1] += 1
for k, v in sorted(calc.items()):
    o = st.get(k); ok = o == tuple(v)
    xc.append(['Baseball/CPBL', k[0], 'zxc22', 'ldkrsi_standings', f'W-L-T {k[1]}', '-'.join(map(str, v)), '-'.join(map(str, o)) if o else 'MISSING', 'AGREE' if ok else 'DISAGREE'])
    if not ok: conf.append(['Baseball/CPBL', k[0], f'W-L-T {k[1]}', 'zxc22', '-'.join(map(str, v)), 'ldkrsi_standings', str(o)])
# B
byno = {r['game_no'].lstrip('0'): r for r in rows if r['year'] == '2014'}
FW = str.maketrans('０１２３４５６７８９：（）', '0123456789:()')
pat = re.compile(r'([^\s\d():，,。]+?)\s*\(?(\d+)\)?\s*:\s*\(?(\d+)\)?\s*([^\s\d():，,。]+)')
def canon(name):
    if '中信' in name: return '中信兄弟'
    for full, s in (('Lamigo桃猿', 'Lamigo'), ('Lamigo桃猿', '桃猿'), ('統一7-ELEVEn獅', '統一'), ('義大犀牛', '義大'), ('興農牛', '興農'), ('中信兄弟', '兄弟')):  # 2014 logs only: the Brothers were 中信兄弟 all 2014
        if s in name: return full
    return None
nb = [0, 0, 0]
for f in sorted(glob.glob(os.path.join(R5, 'raw/gh_wokeketm1/repo/logs/2014/例行賽*(2014org).txt'))):
    no = re.search(r'例行賽(\d+)', os.path.basename(f))[1]
    lines = [l.translate(FW).strip() for l in open(f, encoding='utf-8', errors='replace').read().splitlines() if l.strip()]
    z = byno.get(no)
    # only a score line that states the end of the game, or that is the file's last non-empty line
    cand = [l for l in lines if '比賽結束' in l and pat.search(l)]
    line = cand[-1] if cand else (lines[-1] if lines and pat.search(lines[-1]) else None)
    m = None
    if line:
        ms = list(pat.finditer(line)); m = ms[-1] if ms else None
    if not m or not z: nb[2] += 1; continue
    t1, s1, s2, t2 = canon(m[1]), int(m[2]), int(m[3]), canon(m[4])
    if not t1 or not t2 or t1 == t2: nb[2] += 1; continue
    logp = {t1: s1, t2: s2}
    zp = {z['away']: int(z['away_score']), z['home']: int(z['home_score'])}
    ok = logp == zp
    nb[0 if ok else 1] += 1
    xc.append(['Baseball/CPBL', '2014', 'zxc22', 'wokeketm1_pbp', f'game {no} {z["date"]} {z["away"]}@{z["home"]}', f'{z["away_score"]}:{z["home_score"]}', line[-60:], 'AGREE' if ok else 'DISAGREE'])
    if not ok: conf.append(['Baseball/CPBL', '2014', f'game {no} {z["date"]} {z["away"]}@{z["home"]}', 'zxc22', f'{z["away_score"]}:{z["home_score"]} (away:home)', 'wokeketm1_pbp', line[-80:]])
print('pbp agree/disagree/unparsed', nb)
# C
r5 = [r for r in csv.DictReader(open(os.path.join(R5, 'matches.csv'))) if r['scope'] == 'Baseball/CPBL']
TD = re.compile(r'<td[^>]*>(.*?)</td>', re.S | re.I)
def txt(x): return html.unescape(re.sub(r'<[^>]*>', ' ', x)).replace('\u3000', ' ').strip()
nc = [0, 0]
for n, yr in ((23, 2012), (24, 2013), (25, 2014)):
    s = open(os.path.join(PRIV, f'raw/zxc22/cpbl{n}_{yr}_TS.html'), 'rb').read().decode('big5', 'replace')
    cells = [re.sub(r'\s+', ' ', txt(c)) for c in TD.findall(s)]
    blob = ' | '.join(cells)
    for r in [x for x in r5 if x['season'] == str(yr)]:
        y, mth, d = r['date'].split('-'); ds = f'{int(y)}/{int(mth)}/{int(d)}'
        i = blob.find(ds)
        seg = blob[i:i + 200] if i >= 0 else ''
        want = f"{r['away_score']}:{r['home_score']}"
        ok = i >= 0 and r['away'] in seg and r['home'] in seg and want in seg.replace(' ', '') and seg.find(r['away']) < seg.find(r['home'])
        nc[0 if ok else 1] += 1
        xc.append(['Baseball/CPBL', str(yr), 'zhwiki_taiwan_series(other_r5)', 'zxc22_TS', f"TS {r['date']} {r['away']}@{r['home']}", want, seg[:90], 'AGREE' if ok else 'DISAGREE'])
print('TS agree/disagree', nc)
with open(os.path.join(OUT, 'crosscheck_cpbl_rows.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'source_a', 'source_b', 'item', 'value_a', 'value_b', 'result']); w.writerows(xc)
with open(os.path.join(PRIV, 'conflicts_cpbl.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['scope', 'year', 'item', 'source_a', 'value_a', 'source_b', 'value_b']); w.writerows(conf)
print('W-L-T', sum(1 for x in xc if x[3] == 'ldkrsi_standings' and x[7] == 'AGREE'), 'of', sum(1 for x in xc if x[3] == 'ldkrsi_standings'))
print('conflicts', len(conf))
