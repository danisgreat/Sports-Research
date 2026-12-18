#!/usr/bin/env python3
"""Checks + cross-checks. Run with `python3 -I verify.py` after normalize.py. Writes crosscheck.csv, conflicts.csv, coverage.csv."""
import csv, os, re, unicodedata, datetime, collections, sys
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r4')
COMB = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/combined.csv')
HERE = os.path.dirname(os.path.abspath(__file__))
def rd(p): return list(csv.DictReader(open(p, encoding='utf8')))
ALIAS = {  # explicit club aliases between sources (canonical key on the right)
    'espoo': 'blues', 'hameenlinna': 'hpk', 'ifk helsinki': 'hifk', 'tps turku': 'tps', 'vaasan sport': 'sport',
    'bofors karlskoga': 'karlskoga', 'bik karlskoga': 'karlskoga', 'canberra brave': 'cbr brave', 'newcastle north stars': 'newcastle',
    'newcastle northstars': 'newcastle', 'adelaide adrenaline': 'adelaide', 'perth thunder': 'perth', 'hv71': 'hv 71', 'skelleftea aik': 'skelleftea',
    'vasteras': 'vasteras', 'vik vasteras': 'vasteras', 'tingsryd': 'tingsryd', 'tingsryds': 'tingsryd', 'farjestads': 'farjestad',
    'leksands': 'leksand', 'djurgardens': 'djurgarden', 'linkopings': 'linkoping', 'malmo redhawks': 'malmo', 'vaxjo lakers': 'vaxjo',
    'modo hockey': 'modo', 'sundsvall hockey': 'sundsvall', 'asploven': 'asploven', 'troja/ljungby': 'troja/ljungby', 'vita hasten': 'vita hasten',
}
DROP = {'if', 'ik', 'hc', 'hk', 'bk', 'is', 'sk', 'aif', 'vik', 'hf'}
def canon(n):
    s = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
    s = ' '.join(t for t in re.split(r'\s+', s) if t and t not in DROP) or s
    return ALIAS.get(s, s)
def d(s): return datetime.date.fromisoformat(s)
def compare(name, A, B, a_label, b_label, conflicts):
    """every A row is looked up in B: same clubs (home/away) and date within 1 day."""
    idx = collections.defaultdict(list)
    for r in B: idx[(canon(r['home']), canon(r['away']))].append(r)
    agree = disagree = unmatched = swapped = 0; used = set()
    for a in A:
        k = (canon(a['home']), canon(a['away']))
        c = [b for b in idx.get(k, []) if abs((d(b['date']) - d(a['date'])).days) <= 1 and id(b) not in used]
        if not c:
            c2 = [b for b in idx.get((k[1], k[0]), []) if abs((d(b['date']) - d(a['date'])).days) <= 1 and id(b) not in used]
            if c2:
                swapped += 1; used.add(id(c2[0]))
                conflicts.append([name, 'HOME_AWAY_SWAPPED', a['date'], a['home'], a['away'], '%s-%s' % (a['home_score'], a['away_score']), a_label,
                                  c2[0]['date'], c2[0]['home'], c2[0]['away'], '%s-%s' % (c2[0]['home_score'], c2[0]['away_score']), b_label])
            else: unmatched += 1
            continue
        same = [b for b in c if (str(b['home_score']), str(b['away_score'])) == (str(a['home_score']), str(a['away_score']))]
        b = (same or c)[0]; used.add(id(b))
        if same: agree += 1
        else:
            disagree += 1
            conflicts.append([name, 'SCORE_DIFFERS', a['date'], a['home'], a['away'], '%s-%s' % (a['home_score'], a['away_score']), a_label,
                              b['date'], b['home'], b['away'], '%s-%s' % (b['home_score'], b['away_score']), b_label])
    comp = agree + disagree + swapped
    return [name, a_label, b_label, len(A), len(B), comp, agree, disagree, swapped, unmatched, len(B) - len(used), '%.2f' % (100.0 * agree / comp) if comp else '']
def main():
    m = rd(P + '/matches.csv'); x = rd(P + '/crosscheck_only_rows.csv'); e = rd(P + '/extra_not_in_open.csv')
    allr = m + x + e
    comb = [r for r in rd(COMB) if r['sport'] == 'Ice Hockey']
    # ---- required checks
    keys = collections.Counter((r['scope'], r['date'], r['home'], r['away'], r['source_id']) for r in m)
    assert max(keys.values()) == 1, 'duplicate key'
    assert all('2011-12-16' <= r['date'] <= '2026-12-15' for r in m), 'date outside window'
    assert all(r['home_score'].isdigit() and r['away_score'].isdigit() for r in m), 'score'
    assert all(r['home'] and r['away'] and r['home'] != r['away'] for r in m), 'teams'
    print('checks ok: %d rows, no duplicate key, all in window, scores numeric' % len(m))
    # ---- cross-checks
    conflicts, out = [], []
    def sel(rows, scope, src, lo='0000', hi='9999', stage=None, seasons=None):
        return [r for r in rows if r['scope'] == scope and r['source_id'] == src and lo <= r['date'] <= hi
                and (stage is None or (r['stage'] in stage)) and (seasons is None or r['season'] in seasons)]
    L = 'Ice Hockey/Liiga'; S = 'Ice Hockey/SHL'; H = 'Ice Hockey/HockeyAllsvenskan'; A = 'Ice Hockey/AIHL Goodall Cup'
    for seas, lo, hi in (('2014-2015', '2014-08-01', '2015-05-31'), ('2017-2018', '2017-08-01', '2018-05-31')):
        out.append(compare('Liiga %s (Flashscore vs liiga.fi official API, earlier pass)' % seas, sel(allr, L, 'flashscore_results', seasons=[seas]),
                           sel(comb, L, 'liiga_api_v2', lo, hi), 'flashscore_results', 'liiga_api_v2', conflicts))
    out.append(compare('AIHL finals 2022-2025 (Flashscore vs Wikipedia, earlier pass)', sel(allr, A, 'flashscore_results', '2022', '2025-12-31'),
                       sel(comb, A, 'wikipedia_en', '2022', '2025-12-31'), 'flashscore_results', 'wikipedia_en', conflicts))
    out.append(compare('SHL 2011-12 regular season (Flashscore vs stats.swehockey.se)', sel(allr, S, 'flashscore_results', stage=['REG']),
                       sel(allr, S, 'swehockey_stats', stage=['REG']), 'flashscore_results', 'swehockey_stats', conflicts))
    out.append(compare('SHL 2012 playoffs (Flashscore vs stats.swehockey.se)', sel(allr, S, 'flashscore_results', stage=['PLAYOFF']),
                       sel(allr, S, 'swehockey_stats', stage=['PLAYOFF']), 'flashscore_results', 'swehockey_stats', conflicts))
    out.append(compare('SHL 2012 playoffs (stats.swehockey.se vs Wikipedia, earlier pass)', sel(allr, S, 'swehockey_stats', stage=['PLAYOFF']),
                       sel(comb, S, 'wikipedia_en', '2012', '2012-12-31'), 'swehockey_stats', 'wikipedia_en', conflicts))
    for seas, fss in (('2011-12', '2011-2012'), ('2012-13', '2012-2013'), ('2013-14', '2013-2014'), ('2014-15', '2014-2015')):
        out.append(compare('HockeyAllsvenskan %s regular season (stats.swehockey.se vs Flashscore)' % seas, sel(allr, H, 'swehockey_stats', stage=['REG'], seasons=[seas]),
                           sel(allr, H, 'flashscore_results', stage=['REG'], seasons=[fss]), 'swehockey_stats', 'flashscore_results', conflicts))
    out.append(compare('HockeyAllsvenskan post-season 2012-2015 (stats.swehockey.se vs Flashscore "Play Offs")',
                       [r for r in sel(allr, H, 'swehockey_stats') if r['stage'] != 'REG'],
                       [r for r in sel(allr, H, 'flashscore_results') if r['stage'] != 'REG'], 'swehockey_stats', 'flashscore_results', conflicts))
    out.append(compare('HockeyAllsvenskan post-season 2012 and 2015 (stats.swehockey.se vs Wikipedia, earlier pass)',
                       [r for r in sel(allr, H, 'swehockey_stats') if r['stage'] != 'REG' and r['date'][:4] in ('2012', '2015')],
                       [r for r in sel(comb, H, 'wikipedia_en') if r['date'][:4] in ('2012', '2015')], 'swehockey_stats', 'wikipedia_en', conflicts))
    with open(HERE + '/crosscheck.csv', 'w', newline='', encoding='utf8') as fh:
        wr = csv.writer(fh, lineterminator='\n')
        wr.writerow('comparison,source_a,source_b,rows_a,rows_b,compared,agree,score_differs,home_away_swapped,a_not_found_in_b,b_not_matched,agree_pct'.split(','))
        wr.writerows(out)
    for r in rd(P + '/same_day_repeat_games.csv'):
        conflicts.append(['same pairing twice on one UTC date (second row kept in private same_day_repeat_games.csv, not in matches.csv)', 'SAME_DAY_REPEAT',
                          r['date'], r['home'], r['away'], '%s-%s' % (r['home_score'], r['away_score']), r['source_id'], '', '', '', '', ''])
    with open(HERE + '/conflicts.csv', 'w', newline='', encoding='utf8') as fh:
        wr = csv.writer(fh, lineterminator='\n')
        wr.writerow('comparison,kind,date_a,home_a,away_a,score_a,source_a,date_b,home_b,away_b,score_b,source_b'.split(','))
        wr.writerows(conflicts)
    for o in out: print(o)
    # ---- coverage
    cov = collections.defaultdict(list)
    for r in m: cov[(r['scope'], r['date'][:4], r['source_id'])].append(r)
    with open(HERE + '/coverage.csv', 'w', newline='', encoding='utf8') as fh:
        wr = csv.writer(fh, lineterminator='\n'); wr.writerow('scope,year,source_id,rows,first_date,last_date,endpoint_mix'.split(','))
        for k in sorted(cov):
            rs = cov[k]; mix = collections.Counter(r['endpoint'] for r in rs)
            wr.writerow(list(k) + [len(rs), min(r['date'] for r in rs), max(r['date'] for r in rs), ' '.join('%s=%d' % kv for kv in sorted(mix.items()))])
if __name__ == '__main__':
    main()
