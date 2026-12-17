#!/usr/bin/env python3
"""raw Flashscore season pages (page.html embedded feed + feed_NN.txt blocks the page fetched) -> matches.csv etc.
Deterministic; run with python3 -I normalize.py. Reads ONLY: AA id, AD unix start, AE/AF names, AG/AH final score,
AT/AU score after regulation, AB/AC status, ER round, AM info note, RPA/RPB penalty shoot-out, ZA stage header.
No odds field is read. home_score/away_score = score after regulation (AT/AU), endpoint FT_90; where the match went
to extra time/penalties the site's final figures are kept in source_ref (final=, pens=)."""
import csv, datetime, glob, json, os, re, collections
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r4'); S = P + '/raw/flashscore/seasons'
HERE = os.path.dirname(os.path.abspath(__file__))
SCOPES = [  # slug prefix, scope, stage filter (regex on ZA header that must match, None = all; Mexico: reserve-team play-offs excluded)
 ('china__league-one', 'Soccer/China League One', None), ('france__ligue-3', 'Soccer/France Ligue 3', None),
 ('lithuania__i-lyga', 'Soccer/Lithuania I Lyga', None), ('bosnia-and-herzegovina__prva-liga-rs', 'Soccer/Prva Liga Republike Srpske', None),
 ('uzbekistan__pro-liga', 'Soccer/Uzbekistan Pro Liga', None), ('mexico__liga-premier-serie-a', 'Soccer/Mexico Liga Premier Serie A', r'^(?!.*Reserves)'),
 ('china__fa-cup', 'Soccer/China FA Cup', None), ('china__super-league', 'Soccer/Chinese Super League', None),
 ('kazakhstan__premier-league', 'Soccer/Kazakhstan Premier League', None), ('uganda__premier-league', 'Soccer/Uganda Premier League', None),
 ('bhutan__premier-league', 'Soccer/Bhutan Premier League', None), ('armenia__armenian-cup', 'Soccer/Armenian Cup', None),
 ('czech-republic__mol-cup', 'Soccer/Czech MOL Cup', None), ('denmark__betano-pokalen', 'Soccer/Denmark DBU Pokalen', None),
 ('israel__state-cup', 'Soccer/Israel State Cup', None), ('slovakia__slovak-cup', 'Soccer/Slovakia Slovnaft Cup', None),
 ('world__club-friendly', "Soccer/Men's club friendly", None), ('north-central-america__leagues-cup', 'Soccer/Leagues Cup', None),
 ('europe__uefa-champions-league-women', "Soccer/UEFA Women's Champions League Qualifying", r'Qualification'),
 ('europe__uefa-europa-cup-women', "Soccer/UEFA Women's Europa Cup", None),
]
W0, W1 = '2011-12-16', '2026-12-15'
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint', 'source_id', 'source_ref']
def parse(d):
    stage = None; out = []
    for rec in d.split('¬~'):
        kv = dict(f.split('÷', 1) for f in rec.lstrip('~').split('¬') if '÷' in f)
        if 'ZA' in kv: stage = kv['ZA']
        if 'AA' in kv: kv['_stage'] = stage; out.append(kv)
    return out
def load(dirn):
    h = open(dirn + '/page.html', encoding='utf8').read()
    m = re.search(r"initialFeeds\['results'\]\s*=\s*\{\s*data:\s*`([^`]*)`,\s*allEventsCount:\s*(\d+)", h)
    ev = parse(m.group(1)); exp = int(m.group(2))
    for f in sorted(glob.glob(dirn + '/feed_*.txt')): ev += parse(open(f, encoding='utf8').read())
    seen = {}; 
    for e in ev: seen.setdefault(e['AA'], e)
    return list(seen.values()), exp
def main():
    rows = []; excl = []; comp = []; stages = collections.Counter()
    for d in sorted(glob.glob(S + '/*')):
        slug = os.path.basename(d)
        if not os.path.exists(d + '/meta.json'): continue
        sc = next((x for x in SCOPES if slug.startswith(x[0])), None)
        ev, exp = load(d)
        comp.append([slug, sc[1] if sc else 'NOT_MAPPED', exp, len(ev), 'COMPLETE' if exp == len(ev) else 'PARTIAL'])
        if not sc: continue
        season = slug[len(sc[0]):].lstrip('-').replace('CURRENT_', '')
        for e in ev:
            stg = e['_stage'] or ''
            stages[(sc[1], stg)] += 1
            date = datetime.datetime.fromtimestamp(int(e['AD']), datetime.timezone.utc).strftime('%Y-%m-%d')
            ref = 'flashscore/seasons/%s#%s | date_basis=UTC | %s | %s' % (slug, e['AA'], stg, e.get('ER', ''))
            base = [sc[1], 'Soccer', season, date, e.get('AE', ''), e.get('AF', ''), e.get('AT', ''), e.get('AU', ''),
                    '1' if 'Neutral' in e.get('AM', '') else '', '', 'FT_90', 'flashscore_results', ref]
            def out(reason): excl.append(base + [reason, e.get('AC', ''), e.get('AG', ''), e.get('AH', '')])
            if sc[2] and not re.search(sc[2], stg): out('STAGE_NOT_IN_SCOPE'); continue
            if not (W0 <= date <= W1): out('OUT_OF_WINDOW'); continue
            ac = e.get('AC'); 
            if e.get('AB') != '3' or ac not in ('3', '10', '11'): out('STATUS_NOT_PLAYED_RESULT(AC=%s: awarded/walkover/abandoned/unknown)' % ac); continue
            if not (e.get('AE') and e.get('AF') and e.get('AT', '').isdigit() and e.get('AU', '').isdigit() and e.get('AG', '').isdigit() and e.get('AH', '').isdigit()):
                out('MISSING_FIELD'); continue
            if ac == '3' and (e['AT'], e['AU']) != (e['AG'], e['AH']): out('REGULATION_SCORE_INCONSISTENT'); continue
            if ac == '10': base[12] += ' | AET final=%s-%s' % (e['AG'], e['AH'])
            if ac == '11': base[12] += ' | PENS site_final=%s-%s (shoot-out winner shown +1) pens=%s-%s' % (e['AG'], e['AH'], e.get('RPA', '?'), e.get('RPB', '?'))
            sfx = stg.split(' - ', 1)[1] if ' - ' in stg else ''
            er = e.get('ER', '')
            base[9] = (sfx + ('/' if sfx and er else '') + er) or 'REG'
            rows.append(base)
    rows.sort(key=lambda r: (r[0], r[3], r[4], r[5]))
    # duplicates (same scope/date/home/away): keep first, others to excluded
    seen = set(); keep = []
    for r in rows:
        k = (r[0], r[3], r[4], r[5])
        if k in seen: excl.append(r + ['DUPLICATE_KEY', '', '', '']); continue
        seen.add(k); keep.append(r)
    def w(fn, hdr, data):
        with open(fn, 'w', newline='', encoding='utf8') as fh:
            x = csv.writer(fh, lineterminator='\n'); x.writerow(hdr); x.writerows(data)
    w(P + '/all_rows.csv', HDR, keep)                      # every parsed in-window row; admit.py splits matches/unverified
    w(P + '/excluded.csv', HDR + ['reason', 'AC', 'AG', 'AH'], excl)
    w(P + '/season_completeness.csv', ['slug', 'scope', 'allEventsCount', 'unique_events_read', 'verdict'], comp)
    w(P + '/stage_names.csv', ['scope', 'stage_header', 'events'], [[a, b, n] for (a, b), n in sorted(stages.items())])
    print(len(keep), 'rows', len(excl), 'excluded', collections.Counter(c[4] for c in comp))
if __name__ == '__main__':
    main()
