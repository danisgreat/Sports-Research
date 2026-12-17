#!/usr/bin/env python3
"""raw -> matches.csv for agent basketball_r5b. Deterministic; run with python3 -I.
Sources: cbf (cz.basketball competition pages, women's 2nd tier '1. liga [žen]'), nkl (nkl.lt schedule pages, embedded JSON).
Only games dated 2011-12-16..2026-12-15 that fall in open scope-years are written to matches.csv; the 2024-25/2025-26 (CBF)
and 2016-17/2024-25 (NKL) seasons are parsed into xcheck_rows.csv only, to compare with the earlier Flashscore pass."""
import os, re, json, csv, glob
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5b')
RAW = os.path.join(P, 'raw')
HDR = ['scope','sport','season','date','home','away','home_score','away_score','neutral','stage','endpoint','source_id','source_ref']
OPEN = {'Basketball/Czech women\'s 1. liga': set(range(2011, 2024)), 'Basketball/Lithuania NKL': set(range(2011, 2016))}
LO, HI = '2011-12-16', '2026-12-15'
UNDATED = []
HELD = []
# nkl.lt leaves team_id 882 without a name. Its regular-season record in each season equals, exactly (W, L, points for, points
# against), the Palangos „Palanga“ line of the Lithuanian Wikipedia season standings: 2013-14 10-18 2103:2313 (diff -210),
# 2014-15 13-13 2001:1983, 2015-16 15-11 2010:2043. Flashscore (earlier pass) names the same team 'BC Olimpas Palanga' in 2016-17.
TEAM_FIX = {(882, 2013): 'Palangos Palanga', (882, 2014): 'Palangos Palanga', (882, 2015): 'Palangos Palanga', (882, 2016): 'Palangos Palanga'}

def stage_cbf(ph):
    p = ph.lower()
    if 'základní' in p: return 'REG'
    if 'play-off' in p: return 'PLAYOFF'
    if 'play-out' in p: return 'PLAYOUT'
    if 'final' in p: return 'FINAL4'
    return p.upper()

def cbf():
    out = []
    for fn in sorted(glob.glob(os.path.join(RAW, 'cbf', 'y20*_s*_p*.html'))):
        y, sid, p = re.search(r'y(\d+)_s(\d+)_p(\d+)', fn).groups()
        h = open(fn, encoding='utf-8').read()
        for tr in re.findall(r'<tr>(.*?)</tr>', h, re.S):
            if '/zapas/' not in tr: continue
            tds = re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)
            if len(tds) < 10: continue
            teams = [re.sub(r'\s+', ' ', t).strip() for t in re.findall(r'<div class="[^"]*text-nowrap">(.*?)</div>', tds[3], re.S)]
            dm = re.search(r'data-sort="(\d{4})-(\d\d)-(\d\d)', tr)
            m8 = re.search(r'href="/zapas/(\d+)#tab-pane-one"[^>]*>(.*?)</a>', tds[8], re.S)
            if len(teams) != 2 or not m8: continue
            nums = re.findall(r'\d+', re.sub(r'<[^>]+>', ' ', m8.group(2)))
            if len(nums) != 2: continue
            hs, as_ = int(nums[0]), int(nums[1])
            if not dm:
                UNDATED.append({'scope': "Basketball/Czech women's 1. liga", 'season': f'{y}/{int(y)+1}', 'home': teams[0], 'away': teams[1],
                                'home_score': hs, 'away_score': as_, 'source_id': 'cbf', 'source_ref': f'cz.basketball/soutez/{sid}?p={p} | zapas={m8.group(1)} | no date on source (Bude upřesněno)'})
                continue
            phase = re.sub(r'\s+', ' ', tds[0]).strip(); rnd = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', tds[1])).strip()
            note = ' | note=possible_forfeit_score' if sorted((hs, as_)) == [0, 20] else ''
            out.append({'scope': "Basketball/Czech women's 1. liga", 'sport': 'Basketball', 'season': f'{y}/{int(y)+1}',
                        'date': '-'.join(dm.groups()), 'home': teams[0], 'away': teams[1], 'home_score': hs, 'away_score': as_,
                        'neutral': '', 'stage': stage_cbf(phase), 'endpoint': 'FINAL_INCL_OT', 'source_id': 'cbf',
                        'source_ref': f'cz.basketball/soutez/{sid}?p={p} | zapas={m8.group(1)} | phase={phase} | round={rnd} | date_basis=local_CZ{note}'})
    return out

def nkl():
    out = []
    for fn in sorted(glob.glob(os.path.join(RAW, 'nkl', 'tvarkarastis_season*.html'))):
        h = open(fn, encoding='utf-8').read()
        d = {}
        for o in re.findall(r'\{"id":\d+,"season":\d+,.*?"overview_url":"[^"]*"\}', h):
            j = json.loads(o); d[j['id']] = j
        for j in sorted(d.values(), key=lambda j: (j['date_label'], j['id'])):
            if j['is_result'] != 1 or j['home_score'] is None: continue
            st = j['stage_name']
            stage = 'REG' if j['stage_type_id'] == 1 and 'etap' not in st.lower() else ('REG2' if 'etap' in st.lower() else ('FINAL4' if 'ketvert' in st.lower() else 'PLAYOFF'))
            hs, as_ = int(j['home_score']), int(j['away_score'])
            note = ' | note=possible_forfeit_score' if sorted((hs, as_)) == [0, 20] else ''
            for side in ('home', 'away'):
                if not j[side + '_name'].strip():
                    fix = TEAM_FIX.get((j[side + '_team_id'], j['season']))
                    if fix is None:
                        HELD.append(j); break
                    j[side + '_name'] = fix
                    note += f" | {side}_name_from=lt.wikipedia NKL {j['season']}-{j['season']+1} standings (team_id {j[side + '_team_id']} blank on nkl.lt; W-L and points for/against match exactly)"
            else:
                pass
            if not j['home_name'].strip() or not j['away_name'].strip(): continue
            out.append({'scope': 'Basketball/Lithuania NKL', 'sport': 'Basketball', 'season': f"{j['season']}/{j['season']+1}",
                        'date': j['date_label'], 'home': j['home_name'].strip(), 'away': j['away_name'].strip(), 'home_score': hs,
                        'away_score': as_, 'neutral': '', 'stage': stage, 'endpoint': 'FINAL_INCL_OT', 'source_id': 'nkl',
                        'source_ref': f"nkl.lt/matches/{j['id']}/ | stage={st} | round={j['round_no']} | date_basis=local_LT | team_names_as_site_shows_now"})
    return out

def main():
    rows = cbf() + nkl()
    keep, xc = [], []
    for r in rows:
        if not (LO <= r['date'] <= HI): continue
        if int(r['date'][:4]) in OPEN[r['scope']]: keep.append(r)
        else: xc.append(r)
    keep.sort(key=lambda r: (r['scope'], r['date'], r['home'], r['away']))
    for name, data in (('matches.csv', keep), ('xcheck_rows.csv', xc)):
        with open(os.path.join(P, name), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, HDR); w.writeheader(); w.writerows(data)
    with open(os.path.join(P, 'undated.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, ['scope','season','home','away','home_score','away_score','source_id','source_ref']); w.writeheader(); w.writerows(UNDATED)
    print('matches', len(keep), 'xcheck', len(xc), 'undated', len(UNDATED))
if __name__ == '__main__': main()
