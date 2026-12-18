#!/usr/bin/env python3
"""Measure Flashscore rows against rows earlier passes already hold, then write matches.csv / unverified.csv.

Run after normalize.py: python3 -I crosscheck.py
A. dated check: admitted rows of the same scope in gap_fill/combined.csv (date within 1 day + both teams + score).
B. undated check: the third pass's private undated.csv (Wikipedia results grids: season + home + away + score).
Team names differ between sources. A name pairing is learnt only from games that coincide on date(+-1)/season AND
exact score, needs at least 2 such games and a 60% share; the agreement figure is then measured on every game whose
two teams are paired, located by TEAMS (not by score), so a wrong score shows up as a disagreement.
Gate: a competition whose compared rows agree < 98.5% (on >= 30 compared games) goes to unverified.csv.
"""
import csv, os, re, unicodedata, collections, datetime

GF = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill')
PRIV = GF + '/basketball_r4'
HERE = os.path.dirname(os.path.abspath(__file__))
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint',
       'source_id', 'source_ref']


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def day(s):
    return datetime.date.fromisoformat(s).toordinal()


def learn(votes):
    """votes: Counter((other_name, fs_name)) -> dict other_name -> fs_name"""
    tot = collections.Counter(); best = {}
    for (o, f), n in votes.items():
        tot[o] += n
        if n > best.get(o, (None, 0))[1]:
            best[o] = (f, n)
    return {o: f for o, (f, n) in best.items() if n >= 2 and n / tot[o] >= 0.6}


def main():
    fs = list(csv.DictReader(open(PRIV + '/all_rows_before_gate.csv', encoding='utf8')))
    fs_by_scope = collections.defaultdict(list)
    for r in fs:
        fs_by_scope[r['scope']].append(r)
    span = collections.defaultdict(list)   # scope -> [(min_day, max_day)] per captured season key
    tmp = collections.defaultdict(list)
    for r in fs:
        tmp[(r['scope'], r['source_ref'].split('#')[0])].append(day(r['date']))
    for (sc, k), ds in tmp.items():
        span[sc].append((min(ds), max(ds)))
    out, conflicts = [], []

    # ---------- A. dated ----------
    other = collections.defaultdict(list)
    for r in csv.DictReader(open(GF + '/combined.csv', encoding='utf8')):
        if r['sport'] == 'Basketball' and r['scope'] in fs_by_scope and r['source_id'] != 'flashscore':
            other[(r['scope'], r['source_id'])].append(r)
    for (scope, sid), orows in sorted(other.items()):
        F = fs_by_scope[scope]
        byday = collections.defaultdict(list)
        for r in F:
            byday[day(r['date'])].append(r)
        votes = collections.Counter()
        for o in orows:
            d0 = day(o['date'])
            for dd in (d0 - 1, d0, d0 + 1):
                for f in byday.get(dd, []):
                    if (f['home_score'], f['away_score']) == (o['home_score'], o['away_score']):
                        votes[(norm(o['home']), norm(f['home']))] += 1; votes[(norm(o['away']), norm(f['away']))] += 1
                    elif (f['home_score'], f['away_score']) == (o['away_score'], o['home_score']):
                        votes[(norm(o['home']), norm(f['away']))] += 1; votes[(norm(o['away']), norm(f['home']))] += 1
        alias = learn(votes)
        c = collections.Counter()
        for o in orows:
            d0 = day(o['date'])
            if not any(a - 1 <= d0 <= b + 1 for a, b in span[scope]):
                c['season_not_captured'] += 1; continue
            oh, oa = alias.get(norm(o['home'])), alias.get(norm(o['away']))
            if not oh or not oa:
                c['unpaired_name'] += 1; continue
            cands = [f for dd in (d0 - 1, d0, d0 + 1) for f in byday.get(dd, [])
                     if {norm(f['home']), norm(f['away'])} == {oh, oa}]
            if not cands:
                c['not_found_in_flashscore'] += 1
                conflicts.append([scope, o['date'], o['home'], o['away'], '', sid, f"{o['home_score']}-{o['away_score']}",
                                  o['source_ref'][:120], 'game in earlier source not found in Flashscore within 1 day'])
                continue
            ok = False; swapped = False
            for f in cands:
                if norm(f['home']) == oh and (f['home_score'], f['away_score']) == (o['home_score'], o['away_score']):
                    ok = True
                elif norm(f['home']) == oa and (f['home_score'], f['away_score']) == (o['away_score'], o['home_score']):
                    ok = True; swapped = True
            c['compared'] += 1
            if ok:
                c['agree'] += 1
                if swapped: c['home_away_swapped'] += 1
                if all(f['date'] != o['date'] for f in cands): c['date_off_by_one'] += 1
            else:
                c['disagree'] += 1; f = cands[0]
                conflicts.append([scope, f['date'], f['home'], f['away'], f"{f['home_score']}-{f['away_score']}", sid,
                                  f"{o['home']} {o['home_score']}-{o['away_score']} {o['away']} ({o['date']})",
                                  o['source_ref'][:120], 'score differs; no third source, no winner picked'])
        out.append([scope, sid, 'dated', len(orows), c['compared'], c['agree'], c['disagree'], c['home_away_swapped'],
                    c['date_off_by_one'], c['not_found_in_flashscore'], c['unpaired_name'], c['season_not_captured']])

    # ---------- B. undated grids ----------
    und = collections.defaultdict(list)
    p = GF + '/basketball_r3/undated.csv'
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding='utf8')):
            if r['scope'] in fs_by_scope:
                und[r['scope']].append(r)
    def skey(s):  # '2014-15' / '2014-2015' / '2014' -> '2014'
        return s[:4]
    for scope, orows in sorted(und.items()):
        F = fs_by_scope[scope]
        pba = 'PBA' in scope
        fseas = collections.defaultdict(list)
        for r in F:
            fseas[skey(r['season'])].append(r)
        votes = collections.Counter()
        for o in orows:
            for f in fseas.get(skey(o['season']), []):
                if (f['home_score'], f['away_score']) == (o['home_score'], o['away_score']):
                    votes[(norm(o['home']), norm(f['home']))] += 1; votes[(norm(o['away']), norm(f['away']))] += 1
                elif pba and (f['home_score'], f['away_score']) == (o['away_score'], o['home_score']):
                    votes[(norm(o['home']), norm(f['away']))] += 1; votes[(norm(o['away']), norm(f['home']))] += 1
        alias = learn(votes)
        c = collections.Counter()
        for o in orows:
            fl = fseas.get(skey(o['season']))
            if not fl:
                c['season_not_captured'] += 1; continue
            oh, oa = alias.get(norm(o['home'])), alias.get(norm(o['away']))
            if not oh or not oa:
                c['unpaired_name'] += 1; continue
            cands = [f for f in fl if (norm(f['home']), norm(f['away'])) == (oh, oa)]
            sw = [f for f in fl if (norm(f['home']), norm(f['away'])) == (oa, oh)]
            ok = any((f['home_score'], f['away_score']) == (o['home_score'], o['away_score']) for f in cands)
            oksw = any((f['home_score'], f['away_score']) == (o['away_score'], o['home_score']) for f in sw)
            if not cands and not (pba and sw):
                if oksw:
                    c['compared'] += 1; c['agree'] += 1; c['home_away_swapped'] += 1
                else:
                    c['not_found_in_flashscore'] += 1
                continue
            c['compared'] += 1
            if ok or (pba and oksw):
                c['agree'] += 1
            elif oksw:
                c['agree'] += 1; c['home_away_swapped'] += 1
            else:
                c['disagree'] += 1; f = (cands or sw)[0]
                conflicts.append([scope, f['date'], f['home'], f['away'],
                                  ' / '.join(f"{x['home_score']}-{x['away_score']}" for x in cands or sw), 'wikipedia_raw_undated_grid',
                                  f"{o['home']} {o['home_score']}-{o['away_score']} {o['away']} (season {o['season']})",
                                  o['source_ref'][:120], 'grid score differs from every Flashscore game of this pairing; no winner picked'])
        out.append([scope, 'wikipedia_raw(undated grid)', 'season+teams', len(orows), c['compared'], c['agree'], c['disagree'],
                    c['home_away_swapped'], '', c['not_found_in_flashscore'], c['unpaired_name'], c['season_not_captured']])


    # ---------- C. two-leg aggregate tables (Champions League qualifying rounds) ----------
    # The third pass cached the Wikipedia season pages (wikitext). Their qualifying-round sections list each tie as
    # {{TwoLegResult|team1|cc|agg|team2|cc|leg1|leg2}} with both leg scores but no dates. No new request is made.
    import glob, urllib.parse
    scope = 'Basketball/Basketball Champions League Qualification'
    ties = []
    for p in sorted(glob.glob(GF + '/basketball_r3/raw/wikipedia_raw/*Basketball_Champions_League.wiki')):
        title = urllib.parse.unquote(os.path.basename(p))[:-5]
        y = title[:4]; sec = ''
        for line in open(p, encoding='utf8'):
            m = re.match(r'\s*(=+)\s*(.*?)\s*=+\s*$', line)
            if m:
                if len(m.group(1)) == 2: sec = m.group(2)
                continue
            if 'TwoLegResult' in line and re.search(r'qualif', sec, re.I):
                txt = re.sub(r"'{2,}|\{\{|\}\}", '', line)
                txt = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', txt)
                f = [x.strip() for x in txt.split('|')]
                if len(f) < 8: continue
                legs = []
                for x in f[6:8]:
                    mm = re.match(r'(\d+)\s*[–-]\s*(\d+)', x)
                    if mm: legs.append((mm.group(1), mm.group(2)))
                if legs: ties.append((y, f[1], f[4], legs, title))
    F = fs_by_scope.get(scope, [])
    fseas = collections.defaultdict(list)
    for r in F: fseas[r['season'][:4]].append(r)
    votes = collections.Counter()
    for y, t1, t2, legs, title in ties:
        for a, b in legs:
            for f in fseas.get(y, []):
                if (f['home_score'], f['away_score']) == (a, b):
                    votes[(norm(t1), norm(f['home']))] += 1; votes[(norm(t2), norm(f['away']))] += 1
                elif (f['home_score'], f['away_score']) == (b, a):
                    votes[(norm(t1), norm(f['away']))] += 1; votes[(norm(t2), norm(f['home']))] += 1
    alias = learn(votes)
    c = collections.Counter(); nleg = 0
    for y, t1, t2, legs, title in ties:
        a1, a2 = alias.get(norm(t1)), alias.get(norm(t2))
        for a, b in legs:
            nleg += 1
            if y not in fseas: c['season_not_captured'] += 1; continue
            if not a1 or not a2: c['unpaired_name'] += 1; continue
            games = [f for f in fseas[y] if {norm(f['home']), norm(f['away'])} == {a1, a2}]
            if not games: c['not_found_in_flashscore'] += 1; continue
            c['compared'] += 1
            if any(((f['home_score'], f['away_score']) == (a, b) and norm(f['home']) == a1) or
                   ((f['home_score'], f['away_score']) == (b, a) and norm(f['home']) == a2) for f in games):
                c['agree'] += 1
            else:
                c['disagree'] += 1; f = games[0]
                conflicts.append([scope, f['date'], f['home'], f['away'],
                                  ' / '.join(f"{x['home_score']}-{x['away_score']}" for x in games), 'wikipedia_raw_two_leg_table',
                                  f"{t1} {a}-{b} {t2} (season {y})", title, 'leg score differs from every Flashscore game of this tie; no winner picked'])
    out.append([scope, 'wikipedia_raw(two-leg table)', 'season+teams', nleg, c['compared'], c['agree'], c['disagree'], '', '',
                c['not_found_in_flashscore'], c['unpaired_name'], c['season_not_captured']])

    with open(HERE + '/crosscheck.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f)
        w.writerow(['scope', 'compared_against', 'basis', 'other_rows', 'compared', 'agree', 'disagree', 'home_away_swapped',
                    'date_off_by_one_day', 'not_found_in_flashscore', 'unpaired_name', 'season_not_captured', 'agreement_pct'])
        for r in out:
            w.writerow(r + [f"{100 * r[5] / r[4]:.2f}" if r[4] else ''])
    with open(HERE + '/conflicts.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f)
        w.writerow(['scope', 'date', 'home', 'away', 'flashscore_score', 'other_source', 'other_value', 'other_ref', 'note'])
        w.writerows(conflicts)

    # ---------- gate ----------
    tot = collections.defaultdict(lambda: [0, 0])
    for r in out:
        tot[r[0]][0] += r[4]; tot[r[0]][1] += r[5]
    allc = sum(v[0] for v in tot.values()); alla = sum(v[1] for v in tot.values())
    failed = {s for s, (cmp_, ag) in tot.items() if cmp_ >= 30 and ag / cmp_ < 0.985}
    rows = list(csv.DictReader(open(PRIV + '/open_rows_before_gate.csv', encoding='utf8')))
    good = [r for r in rows if r['scope'] not in failed]; bad = [r for r in rows if r['scope'] in failed]
    for name, rr in (('matches.csv', good), ('unverified.csv', bad)):
        with open(f'{PRIV}/{name}', 'w', newline='', encoding='utf8') as f:
            w = csv.DictWriter(f, HDR); w.writeheader(); w.writerows(rr)
    with open(PRIV + '/gate_summary.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f); w.writerow(['scope', 'compared', 'agree', 'pct', 'gate'])
        for s in sorted(fs_by_scope):
            cmp_, ag = tot[s]
            w.writerow([s, cmp_, ag, f'{100 * ag / cmp_:.2f}' if cmp_ else '',
                        'FAILED_TO_UNVERIFIED' if s in failed else ('PASSED' if cmp_ >= 30 else
                        ('NO_COMPARATOR_SOURCE_LEVEL_ONLY' if cmp_ == 0 else 'FEWER_THAN_30_COMPARED'))])
    print('source-level compared', allc, 'agree', alla, f'{100 * alla / max(allc, 1):.2f}%')
    print('failed scopes', failed, 'matches', len(good), 'unverified', len(bad))


if __name__ == '__main__':
    main()
