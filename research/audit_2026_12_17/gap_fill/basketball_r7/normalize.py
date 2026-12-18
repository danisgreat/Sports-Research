#!/usr/bin/env python3
"""basketball_r7 normaliser: raw/pena (Finnish Basketball Federation statistics service via basket.fi REST proxy)
-> matches.csv (+ private predecessor_2011_12.csv, xcheck_2020_21.csv). Deterministic; run with python3 -I normalize.py"""
import csv, glob, json, os
from datetime import datetime, date
from zoneinfo import ZoneInfo
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r7')
SCOPE = "Basketball/Finland Men's I Divisioona A"
COMP_A = '4de55694-6a4d-557d-becd-0a22659d1a63'
W0, W1 = date(2011, 12, 16), date(2026, 12, 15)
HEL = ZoneInfo('Europe/Helsinki')
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint', 'source_id', 'source_ref']
# season list (to get names) from the cached seasons file
seasons = {}
for f in glob.glob(os.path.join(PRIV, 'raw/pena/*.json')):
    d = json.load(open(f))
    if d.get('competition_public_id') == COMP_A and 'seasons' in d:
        for s in d['seasons']:
            seasons[s['season_public_id']] = s['season_name']
main, pred, x2021 = [], [], []
for f in sorted(glob.glob(os.path.join(PRIV, 'raw/pena/*.json'))):
    d = json.load(open(f))
    if d.get('competition_public_id') != COMP_A or not d.get('games'):
        continue
    sname = seasons[d['season_public_id']]
    for g in d['games']:
        grp = g['group_name_fi'] or ''
        if 'B divisioona' in grp:          # 2012-13 file also carries the B division: separate scope
            continue
        if g['score_a'] is None or g['score_b'] is None or not g['time'] or g.get('deleted_at'):
            continue
        t = datetime.fromisoformat(g['time'].replace('Z', '+00:00'))
        dl = t.astimezone(HEL).date()
        stage = {'regular': 'REG', 'playoff': 'PLAYOFF'}.get(g['phase'], g['phase'] or '')
        ref = (f"pena/{d['season_public_id']}#{g['game_public_id']} | {g['game_canonical_id']} | time_utc={g['time']} | "
               f"date_basis=Europe/Helsinki_local | group={grp} | arena={g['arena_name_fi']}, {g['arena_city_fi']} | "
               f"ot={int(bool(g['overtime']))} | home=team_a(arena-checked)")
        row = [SCOPE, 'Basketball', sname, dl.isoformat(), g['team_a_name_fi'], g['team_b_name_fi'], g['score_a'], g['score_b'],
               '', stage, 'FINAL_INCL_OT', 'pena', ref]
        if sname == '2011-2012':
            if dl >= W0: pred.append(row)          # undivided I-divisioona: not admitted, see NOTES
        elif sname == '2020-2021':
            x2021.append(row)                       # cross-check only (already filled from Flashscore)
        elif W0 <= dl <= W1 and 2012 <= dl.year <= 2019:
            main.append(row)
        elif dl.year == 2020:
            x2021.append(row)                       # Jan-Mar 2020: year not assigned to this agent
for name, rows in [('matches.csv', main), ('predecessor_2011_12.csv', pred), ('xcheck_2020_21.csv', x2021)]:
    rows.sort(key=lambda r: (r[3], r[4], r[5]))
    with open(os.path.join(PRIV, name), 'w', newline='', encoding='utf-8') as fo:
        w = csv.writer(fo); w.writerow(HDR); w.writerows(rows)
    print(name, len(rows))

# ---------------------------------------------------------------------------------------------------------------
# Part 2: Ice Hockey/Finland U20 SM-sarja (Nuorten SM-liiga 2011-12), from UrheiluSuomi.com team schedule pages
# (otteluohjelma.asp?joukkueid=1571..1584&kausiid=168, 14 of the 16 A-nuoret teams). A game listed on two team pages
# is one game; the two listings must agree (they all do). Rows 16-31 Dec 2011 -> matches.csv (assigned scope-year);
# Jan-Mar 2012 rows -> private extra_u20_2012.csv (calendar year 2012 belongs to another agent; offered as a lead).
import hashlib, re, html as _html
HSCOPE = 'Ice Hockey/Finland U20 SM-sarja'
def _page(jid):
    u = f'https://www.urheilusuomi.com/otteluohjelma.asp?joukkueid={jid}&kausiid=168'
    return u, open(os.path.join(PRIV, 'raw/urheilusuomi', hashlib.sha1(u.encode()).hexdigest()[:16] + '.html'), encoding='utf-8', errors='replace').read()
hg = {}
for jid in range(1571, 1585):
    u, t = _page(jid)
    b = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    b = _html.unescape(re.sub('<[^>]+>', ' | ', b)); b = re.sub(r'(\s*\|\s*)+', ' | ', b); b = re.sub(r'\s+', ' ', b)
    stage = None
    for m in re.finditer(r'([A-ZÄÖ\- ]{4,}):|(\d{2})\.(\d{2})\.(\d{4})(?:, (\d{2}:\d{2}))? \| ([^|]+?) \| ([^|]+?) \| (\d+)-(\d+)( vl| ja)? \|', b):
        if m.group(1): stage = m.group(1).strip(' -'); continue
        d = f'{m.group(4)}-{m.group(3)}-{m.group(2)}'
        key = (d, m.group(6).strip(), m.group(7).strip())
        hg.setdefault(key, []).append((int(m.group(8)), int(m.group(9)), (m.group(10) or '').strip(), stage, m.group(5) or '', jid))
hm, hx = [], []
# teams whose rebuilt 48-game record equals the hockeyarchives final table exactly (crosscheck_u20.py)
TABLE_OK = {'Jokerit', 'Blues', 'JYP', 'KalPa', 'TPS'}
nm = lambda s: re.sub(r' A$', '', s)
for (d, h, a), L in sorted(hg.items()):
    assert len(set((x[0], x[1], x[2]) for x in L)) == 1, (d, h, a, L)
    hs, as_, flag, stage, tm, _ = L[0]
    endpoint = {'': 'FINAL_REG', 'ja': 'FINAL_INCL_OT', 'vl': 'FINAL_INCL_SO'}[flag]
    st = {'RUNKOSARJA': 'REG', 'PUDOTUSPELIT': 'PLAYOFF'}.get(stage, stage)
    ref = (f"urheilusuomi otteluohjelma.asp?kausiid=168&joukkueid={'+'.join(str(x[5]) for x in L)} | listed_on={len(L)}_team_pages | "
           f"time={tm or 'n/a'} | flag={flag or 'none'} | date_basis=local_as_printed | names=short club names (' A' suffix dropped)")
    row = [HSCOPE, 'Ice Hockey', '2011-2012', d, nm(h), nm(a), hs, as_, '', st, endpoint, 'urheilusuomi', ref]
    if '2011-12-16' <= d <= '2011-12-31':
        cor = [f'table_consistent({t})' for t in (nm(h), nm(a)) if t in TABLE_OK]
        if 'Kärpät' in (nm(h), nm(a)): cor.append('leijonat_2012-01-03_item5240(Kärpät 7 Dec games, last 5 won)')
        row[-1] += ' | corroboration=' + (';'.join(cor) if cor else 'none(single source)')
        hm.append(row)
    elif d.startswith('2012'): hx.append(row)
with open(os.path.join(PRIV, 'matches.csv'), 'a', newline='', encoding='utf-8') as fo:
    csv.writer(fo).writerows(hm)
with open(os.path.join(PRIV, 'extra_u20_2012.csv'), 'w', newline='', encoding='utf-8') as fo:
    w = csv.writer(fo); w.writerow(HDR); w.writerows(hx)
with open(os.path.join(PRIV, 'u20_2011_12_all_games.csv'), 'w', newline='', encoding='utf-8') as fo:
    w = csv.writer(fo); w.writerow(['date', 'home', 'away', 'home_score', 'away_score', 'flag', 'stage', 'pages'])
    for (d, h, a), L in sorted(hg.items()):
        w.writerow([d, nm(h), nm(a), L[0][0], L[0][1], L[0][2], L[0][3], len(L)])
print('u20 2011 rows', len(hm), '| extra 2012 rows', len(hx), '| all parsed', len(hg))
