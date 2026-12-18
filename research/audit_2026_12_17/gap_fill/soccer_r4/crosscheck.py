#!/usr/bin/env python3
"""Measure Flashscore rows against rows other passes already hold for the same scope (python3 -I crosscheck.py).
Reference = ~/sports_private_data/.../combined.csv (admitted rows, any source except ours) plus the held ESPN rows
(soccer_*/held_rules_unknown.csv). A pair = same scope, date within 1 day, both sides matching by name.
Name matching never looks at the score: (1) normalised-name similarity; (2) aliases learnt per scope from fixtures where
one side matches strongly and the date fits (>=2 votes, >=70% consistent). Score comparison: the reference score must equal
our regulation score, or (for extra-time/penalty matches) the site's final or after-extra-time score.
Then admit: scope goes to matches.csv if compared>=30 and agree>=98.5%, or if compared<30 (no usable reference) and the
source-wide agreement is >=98.5% (flagged SOURCE_LEVEL in crosscheck.csv); otherwise to unverified.csv."""
import csv, os, re, glob, unicodedata, datetime, collections, difflib
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill'); ME = P + '/soccer_r4'
HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set('fc fk sc cf ac afc cd ca club de the sk nk as if bk ff us fs sv tsv vfb vfl ss sd ud rc cs sp ec se cr ks kf sfc jk'.split())
def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\(.*?\)', ' ', s); s = re.sub(r'[^a-z0-9 ]', ' ', s)
    t = [x for x in s.split() if x not in STOP]
    return ' '.join(t) or s.strip()
def sim(a, b):
    if a == b: return 1.0
    A, B = set(a.split()), set(b.split())
    if A and B and (A <= B or B <= A): return 0.9
    return difflib.SequenceMatcher(None, a, b).ratio()
def d(s): return datetime.date.fromisoformat(s)
def main():
    mine = list(csv.DictReader(open(ME + '/all_rows.csv', encoding='utf8')))
    scopes = {r['scope'] for r in mine}
    ref = collections.defaultdict(list)
    for f in [P + '/combined.csv'] + sorted(glob.glob(P + '/soccer_*/held_rules_unknown.csv')):
        held = 'held' in f
        for r in csv.DictReader(open(f, encoding='utf8')):
            if r['scope'] in scopes and r['source_id'] != 'flashscore_results' and r['home_score'].isdigit() and r['away_score'].isdigit() \
               and 'AWARD' not in r['endpoint'] and re.match(r'\d{4}-\d\d-\d\d$', r['date']):
                r['_src'] = r['source_id'] + ('(held)' if held else ''); r['_d'] = d(r['date']); r['_h'] = norm(r['home']); r['_a'] = norm(r['away'])
                ref[(r['scope'], r['_src'])].append(r)
    out = []; conf = []; summ = []; yearsum = collections.Counter()
    for sc, src in sorted(ref) + [(x, 'NONE') for x in sorted(scopes - {k[0] for k in ref})]:
        M = [r for r in mine if r['scope'] == sc]
        for r in M: r['_d'] = d(r['date']); r['_h'] = norm(r['home']); r['_a'] = norm(r['away'])
        byday = collections.defaultdict(list)
        for r in ref.get((sc, src), []): byday[r['_d']].append(r)
        def cands(r):
            for k in (0, -1, 1):
                for x in byday.get(r['_d'] + datetime.timedelta(days=k), []): yield x
        # alias learning (no score used)
        votes = collections.defaultdict(collections.Counter)
        for r in M:
            for x in cands(r):
                for a, b, c, e in ((r['_h'], x['_h'], r['_a'], x['_a']), (r['_a'], x['_a'], r['_h'], x['_h'])):
                    if sim(a, b) >= 0.85 and sim(c, e) < 0.85: votes[c][e] += 1
        alias = {}
        for c, v in votes.items():
            e, n = v.most_common(1)[0]
            if n >= 2 and n / sum(v.values()) >= 0.7: alias[c] = e
        def s2(a, b): return max(sim(a, b), 0.86 if alias.get(a) == b else 0)
        cnt = collections.Counter(); used = set()
        for r in M:
            best = None; amb = False
            for x in cands(r):
                if id(x) in used: continue
                q = min(s2(r['_h'], x['_h']), s2(r['_a'], x['_a'])); rev = False
                q2 = min(s2(r['_h'], x['_a']), s2(r['_a'], x['_h']))
                if q >= 0.72 and q2 >= 0.72 and abs(q - q2) < 0.15: amb = True
                if q2 > q: q, rev = q2, True
                if q >= 0.72 and (best is None or q > best[0]): best = (q, x, rev)
            if not best: cnt['NO_COUNTERPART'] += 1; continue
            q, x, rev = best; used.add(id(x))
            if amb: cnt['AMBIGUOUS_NAMES_NOT_COMPARED'] += 1; continue
            hs, as_ = int(r['home_score']), int(r['away_score'])
            alts = {(hs, as_)}
            m = re.search(r'AET final=(\d+)-(\d+)', r['source_ref'])
            if m: alts.add((int(m.group(1)), int(m.group(2))))
            m = re.search(r'PENS site_final=(\d+)-(\d+)', r['source_ref'])
            if m:
                a, b = int(m.group(1)), int(m.group(2)); alts.add((a, b)); alts.add((a - 1, b) if a > b else (a, b - 1))
            rs = (int(x['home_score']), int(x['away_score']))
            if rev: rs = rs[::-1]
            v = 'AGREE' if rs in alts else 'SCORE_DIFFERS'
            if v == 'AGREE' and rev: v = 'AGREE_SIDES_REVERSED'
            cnt[v] += 1; yearsum[(sc, r['date'][:4], x['_src'], 'AGREE' if v.startswith('AGREE') else v)] += 1
            if v == 'SCORE_DIFFERS':
                conf.append([sc, r['date'], r['home'], r['away'], '%d-%d' % (hs, as_), 'flashscore_results', x['date'], x['home'], x['away'],
                             '%s-%s' % (x['home_score'], x['away_score']), x['_src'], x['endpoint'], 'not settled (no third source consulted)', r['source_ref'].split(' | ')[0]])
        comp = cnt['AGREE'] + cnt['AGREE_SIDES_REVERSED'] + cnt['SCORE_DIFFERS']
        summ.append([sc, len(M), len(ref.get((sc, src), [])), src, cnt['AGREE'], cnt['AGREE_SIDES_REVERSED'], cnt['SCORE_DIFFERS'],
                     cnt['NO_COUNTERPART'], comp, round((cnt['AGREE'] + cnt['AGREE_SIDES_REVERSED']) / comp, 4) if comp else ''])
    tot_c = sum(s[8] for s in summ); tot_a = sum(s[4] + s[5] for s in summ); overall = tot_a / tot_c
    admit = {}
    for sc in scopes:
        big = [s for s in summ if s[0] == sc and s[8] >= 30]
        if big:
            ok = any(s[9] >= 0.985 for s in big)
            rule = 'SCOPE_LEVEL: >=1 reference source with compared>=30 and agree>=0.985' if ok else 'SCOPE_LEVEL FAILED: no reference source reaches 0.985 on >=30 games'
        else: ok, rule = overall >= 0.985, 'SOURCE_LEVEL (scope has <30 comparable games; source-wide agreement %.4f on %d games)' % (overall, tot_c)
        admit[sc] = ok
        for s in summ:
            if s[0] == sc: s += [int(ok), rule]
    def w(fn, hdr, data):
        with open(fn, 'w', newline='', encoding='utf8') as fh:
            x = csv.writer(fh, lineterminator='\n'); x.writerow(hdr); x.writerows(data)
    w(HERE + '/crosscheck.csv', ['scope', 'flashscore_rows', 'reference_rows', 'reference_source', 'AGREE', 'AGREE_SIDES_REVERSED', 'SCORE_DIFFERS',
                                 'NO_COUNTERPART', 'compared', 'agree_rate', 'admitted', 'rule'], summ + [['ALL', len(mine), '', '', tot_a, '', tot_c - tot_a, '', tot_c, round(overall, 4), '', '']])
    w(HERE + '/crosscheck_by_year.csv', ['scope', 'year', 'reference_source', 'verdict', 'games'], [list(k) + [n] for k, n in sorted(yearsum.items())])
    w(HERE + '/conflicts.csv', ['scope', 'date', 'home', 'away', 'score', 'source_id', 'other_date', 'other_home', 'other_away', 'other_score', 'other_source',
                                'other_endpoint', 'resolution', 'ref'], conf)
    hdr = list(mine[0].keys())[:13]
    w(ME + '/matches.csv', hdr, [[r[k] for k in hdr] for r in mine if admit[r['scope']]])
    w(ME + '/unverified.csv', hdr, [[r[k] for k in hdr] for r in mine if not admit[r['scope']]])
    cov = collections.defaultdict(list)
    for r in mine:
        if admit[r['scope']]: cov[(r['scope'], r['date'][:4])].append(r['date'])
    w(HERE + '/coverage.csv', ['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'],
      [[a, b, 'flashscore_results', len(v), min(v), max(v), 'FT_90:%d' % len(v)] for (a, b), v in sorted(cov.items())])
    for s in summ: print(s[0], s[3], '| rows', s[1], '| ref', s[2], '| agree', s[4] + s[5], '| differ', s[6], '| nocp', s[7], '| rate', s[9], '| admit', s[10])
    print('overall', tot_a, tot_c, round(overall, 4))
if __name__ == '__main__':
    main()
