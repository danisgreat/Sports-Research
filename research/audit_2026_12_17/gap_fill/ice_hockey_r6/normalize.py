#!/usr/bin/env python3
"""ice_hockey_r6 normalise: raw -> matches.csv (+ cross-checks). Deterministic. Run: python3 -I normalize.py

Admitted (matches.csv): hockeyarchives.info junior pages Finjun2012.htm (season 2011-12) and Finjun2013.htm (2012-13),
the U20 SM-liiga play-off section only (preliminary round, quarter-finals, semi-finals, bronze game, final).
Left out: promotion/relegation series (karsinta, as r4/r5 did), I-Divisioona/Mestis, B/C juniors, and the seasons
2013-14/2014-15 pages (used only to measure accuracy against the federation rows admitted by ice_hockey_r5).

Dates: hockeyarchives gives each round's game days in the heading, e.g. "Quarts de finale (2, 3, 5, 7 et 9 mars 2012)",
and lists each series' games in order; game k of a series is played on the k-th listed day unless the line carries an
explicit "[le 9 mars]" (then that date is used). source_ref says which (date_basis=round_list_pos<k> or bracket).
Scores: "a.p." = after overtime -> FINAL_INCL_OT; "t.a.b." = after shootout, winner credited one goal -> FINAL_INCL_SO.
"""
import csv, glob, html, json, os, re, collections, datetime

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r6')
RAW = os.path.join(PRIV, 'raw')
REPO = os.path.dirname(os.path.abspath(__file__))
SCOPE = 'Ice Hockey/Finland U20 SM-sarja'
WIN = ('2011-12-16', '2026-12-15')
MONTHS = {'janvier': 1, 'février': 2, 'fevrier': 2, 'mars': 3, 'avril': 4, 'mai': 5, 'septembre': 9, 'octobre': 10,
          'novembre': 11, 'décembre': 12, 'decembre': 12}
SHORT = {'Jokerit Helsinki': 'Jokerit', 'Blues Espoo': 'Blues', 'Ässät Pori': 'Ässät',
         'JYP Jyväskylä': 'JYP', 'HIFK Helsinki': 'HIFK', 'KalPa Kuopio': 'KalPa', 'HPK Hämeenlinna': 'HPK',
         'Kärpät Oulu': 'Kärpät', 'TPS Turku': 'TPS', 'Pelicans Lahti': 'Pelicans', 'Ilves Tampere': 'Ilves',
         'Tappara Tampere': 'Tappara', 'Sport Vaasa': 'Sport', 'Lukko Rauma': 'Lukko', 'SaiPa Lappeenranta': 'SaiPa',
         'Jokipojat Joensuu': 'Jokipojat', 'Kiekko-Vantaa': 'K-Vantaa', 'Blues Espoo II': 'Blues II'}
HEADER = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint',
          'source_id', 'source_ref']


def text_of(path):
    t = open(path, 'rb').read().decode('cp1252')
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S | re.I)
    t = re.sub(r'<(br|p|tr|div|h\d)[^>]*>', '\n', t, flags=re.I)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t)).replace('\xa0', ' ')
    t = re.sub(r'[ \t]+', ' ', t)
    return [l.strip() for l in t.split('\n') if l.strip()]


def parse_days(spec):
    """'2, 3, 5, 7 et 9 mars 2012' -> [date,...]; '27, 29, 30 mars et 1 er avril 2013' etc."""
    year = int(re.findall(r'(\d{4})', spec)[-1])
    spec = re.sub(r'\d{4}', '', spec).replace(' et ', ',')
    parts = [p.strip() for p in spec.split(',') if p.strip()]
    days, months = [], []
    for p in parts:
        m = re.match(r'(\d+)\s*(?:er)?\s*([^\d\s]+)?', p)
        days.append(int(m.group(1)))
        months.append(MONTHS.get(m.group(2)) if m.group(2) else None)
    for i in range(len(months) - 1, -1, -1):
        if months[i] is None:
            months[i] = months[i + 1]
    return [datetime.date(year, mo, d).isoformat() for d, mo in zip(days, months)], year


GAME = re.compile(r'^(.+?) - (.+?) (\d+)-(\d+)( a\.p\.| t\.a\.b\.)?\s*(\([0-9,\- ]*\))?\s*(\[le (\d+)\s*(?:er)?\s*(\w+)\])?\s*$')
ROUND = re.compile(r'^(Tour préliminaire|Huitièmes de finale|Quarts de finale|Demi-finales|Match pour la troisième place|Finale)\s*\((.*)\)\s*$')
STAGE = {'Tour préliminaire': 'PLAYOFF:PRELIM', 'Huitièmes de finale': 'PLAYOFF:R16', 'Quarts de finale': 'PLAYOFF:QF',
         'Demi-finales': 'PLAYOFF:SF', 'Match pour la troisième place': 'PLAYOFF:3RD', 'Finale': 'PLAYOFF:FINAL'}


def parse_ha(year):
    fn = 'Finjun%d.htm' % year
    lines = text_of(os.path.join(RAW, 'hockeyarchives', fn))
    season = '%d-%d' % (year - 1, year)
    # U20 SM-liiga play-off section: from the first round heading after the U20 standings to the play-off scorers
    start = next(i for i, l in enumerate(lines) if ROUND.match(l))
    end = next(i for i, l in enumerate(lines) if l.startswith('Meilleurs marqueurs des playoffs'))
    out, rnd, days, yr, series, prev = [], None, None, None, collections.Counter(), None
    for n, l in enumerate(lines[start:end], start):
        m = ROUND.match(l)
        if m:
            rnd = m.group(1); days, yr = parse_days(m.group(2)); series = collections.Counter(); prev = None
            continue
        g = GAME.match(l)
        if not g or rnd is None:
            continue
        h, a = g.group(1).strip(), g.group(2).strip()
        key = frozenset((h, a))
        series[key] += 1
        k = series[key]
        if g.group(7):
            date = datetime.date(yr, MONTHS[g.group(9)], int(g.group(8))).isoformat(); basis = 'bracket'
        else:
            date = days[k - 1] if k <= len(days) else ''; basis = 'round_list_pos%d' % k
        ep = {' a.p.': 'FINAL_INCL_OT', ' t.a.b.': 'FINAL_INCL_SO'}.get(g.group(5), 'FINAL_REG')
        out.append({'scope': SCOPE, 'sport': 'Ice Hockey', 'season': season, 'date': date,
                    'home': SHORT.get(h, h), 'away': SHORT.get(a, a), 'home_score': g.group(3), 'away_score': g.group(4),
                    'neutral': '', 'stage': STAGE[rnd], 'endpoint': ep, 'source_id': 'hockeyarchives',
                    'source_ref': 'hockeyarchives/%s line %d | round=%s (%s) | series_game=%d | date_basis=%s | periods=%s'
                                  % (fn, n, rnd, ', '.join(days), k, basis, (g.group(6) or '').strip('()'))})
    return out


# HPK club site (hpk.fi) posts: rows whose date AND final score are both stated in the club's own posts.
# (post giving the score, post giving the date). Cross-check only.
HPK = [
    ('2012-03-02', 'Blues', 'HPK', 2, 6, 'FINAL', 17514, 17533, 'score: "perjantaina ja lauantaina ... 2-6 ja 3-2"; date: "aloittaa playoffit vieraissa 2.3."'),
    ('2012-03-03', 'HPK', 'Blues', 3, 2, 'FINAL', 17514, 17529, 'date: "Ritari-areenassa lauantaina 3.3."'),
    ('2012-03-05', 'Blues', 'HPK', 4, 1, 'FINAL', 17512, 17514, 'post of 5.3.2012: "Tänään maanantaina ... Espoossa"; 17512: "maanantaina ... 4-1"'),
    ('2012-03-07', 'HPK', 'Blues', 3, 2, 'FINAL', 17503, 17512, 'date: "keskiviikkona 7.3. klo 19.00"'),
    ('2012-03-13', 'HPK', 'Jokerit', 1, 2, 'OT', 17496, 17499, 'score "1-2 JA"; schedule "TI 13.3. 13.30 HPK – Jokerit"'),
    ('2012-03-15', 'Jokerit', 'HPK', 1, 2, 'OT', 17480, 17499, 'score "1-2 JA"; schedule "TO 15.3. Jokerit – HPK"'),
    ('2012-03-17', 'HPK', 'Jokerit', 1, 3, 'FINAL', 17479, 17499, 'schedule "LA 17.3. 16.00 HPK – Jokerit"'),
    ('2012-03-18', 'Jokerit', 'HPK', 2, 0, 'FINAL', 17478, 17499, 'schedule "SU 18.3. Jokerit – HPK"'),
    ('2012-03-20', 'KalPa', 'HPK', 3, 5, 'FINAL', 17472, 17472, 'post of 20.3.2012 20:28: "Tiistai-iltana Kuopiossa"'),
    ('2013-03-10', 'HPK', 'JYP', 5, 2, 'FINAL', 16455, 16466, 'date: "sunnuntaina 10.3.2013 klo 16.00 Ritari-areenassa"'),
    ('2013-03-10', 'Blues', 'Tappara', 7, 0, 'FINAL', 16455, 16455, '"Muut Nuorten SM-liigan ottelut su 10.3.2013"'),
    ('2013-03-10', 'TPS', 'HIFK', 2, 3, 'FINAL', 16455, 16455, '"Muut Nuorten SM-liigan ottelut su 10.3.2013"'),
    ('2013-03-10', 'Kärpät', 'Lukko', 7, 4, 'FINAL', 16455, 16455, '"Muut Nuorten SM-liigan ottelut su 10.3.2013"'),
    ('2013-03-14', 'HPK', 'JYP', 4, 4, 'SO_HOME', 16434, 16445, '"eteni 4-4 ... voittolaukauskilpailuun", HPK won the shootout; date "torstaina 14.3.2013"'),
    ('2013-03-30', 'HPK', 'Blues', 2, 3, 'FINAL', 16368, 16382, 'schedule "la 30.3.2013 16.00 Ritari-areena HPK – Blues"'),
    ('2013-04-01', 'Blues', 'HPK', 1, 4, 'FINAL', 16360, 16382, 'schedule "ma 1.4.2013 Matinkylä Blues – HPK"'),
]


def ihw_series(path):
    t = open(path, encoding='utf-8', errors='replace').read()
    b = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    b = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', b)))
    b = b[b.find('Playoffs', b.find('Contents') + 50):b.find('Promotion/Relegation', b.find('Contents') + 50)]
    out = []
    for m in re.finditer(r'([A-Z][\w\-]+(?: [A-Z][\w\-]+)?) - ([A-Z][\w\-]+(?: [A-Z][\w\-]+)?) ((?:\d+:\d+(?: OT| SO)?,? ?)+)', b):
        scores = re.findall(r'(\d+):(\d+)( OT| SO)?', m.group(3))
        out.append((m.group(1).split()[0], m.group(2).split()[0], [(int(x), int(y), (s or '').strip()) for x, y, s in scores]))
    return out


IHW_NAME = {'Karpat': 'Kärpät', 'Assat': 'Ässät', 'Blue': 'Blues'}  # IHW 2011-12 page misspells 'Blue Espoo'
L5 = {'Blues': 'K-Espoo', 'Jokipojat': 'JoKP'}  # federation (r5) names the same clubs by their later names


def w(path, rows, header):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        wr = csv.DictWriter(f, fieldnames=header, extrasaction='ignore')
        wr.writeheader()
        for r in rows:
            wr.writerow(r)


def main():
    admitted, xonly, skipped = [], [], []
    for y in (2012, 2013):
        for r in parse_ha(y):
            (admitted if WIN[0] <= r['date'] <= WIN[1] else skipped).append(r)
    ha_xc = [r for y in (2014, 2015) for r in parse_ha(y)]
    admitted.sort(key=lambda r: (r['date'], r['home']))
    w(os.path.join(PRIV, 'matches.csv'), admitted, HEADER)
    # HPK rows (cross-check only)
    posts = {}
    for f in sorted(glob.glob(os.path.join(RAW, 'hpk', 'posts_p*.json'))):
        for x in json.load(open(f, encoding='utf-8')):
            posts[x['id']] = x
    hpk_rows = []
    for d, h, a, hs, as_, kind, ps, pd, note in HPK:
        assert ps in posts and pd in posts, (ps, pd)
        hpk_rows.append({'scope': SCOPE, 'sport': 'Ice Hockey', 'season': '2011-2012' if d < '2012-08' else '2012-2013',
                         'date': d, 'home': h, 'away': a, 'home_score': hs, 'away_score': as_, 'neutral': '',
                         'stage': 'PLAYOFF', 'endpoint': {'FINAL': 'FINAL_UNSTATED_OT', 'OT': 'FINAL_INCL_OT',
                                                          'SO_HOME': 'SO_SEPARATE'}[kind],
                         'source_id': 'hpk', 'source_ref': 'hpk.fi post %d (score) / %d (date) %s | %s' %
                         (ps, pd, posts[ps]['link'], note)})
    w(os.path.join(PRIV, 'crosscheck_only.csv'), hpk_rows + ha_xc, HEADER)
    w(os.path.join(PRIV, 'skipped.csv'), skipped, HEADER)

    xc, conf = [], []
    # 1) hpk vs hockeyarchives (exact date, same home/away, score; SO game: 4-4+SO home win == 5-4 t.a.b.)
    idx = {(r['date'], r['home'], r['away']): r for r in admitted}
    ag = dis = un = 0
    for r in hpk_rows:
        o = idx.get((r['date'], r['home'], r['away']))
        if not o:
            un += 1; continue
        hs, as_ = int(r['home_score']), int(r['away_score'])
        if r['endpoint'] == 'SO_SEPARATE':
            hs += 1
        if (hs, as_) == (int(o['home_score']), int(o['away_score'])):
            ag += 1
        else:
            dis += 1; conf.append(conf_row(r, o, 'score differs', 'hpk vs hockeyarchives'))
    xc.append({'scope': SCOPE, 'comparison': 'hpk (club posts, explicit dates) vs hockeyarchives 2012+2013 play-offs',
               'rows_new_source': len(hpk_rows), 'agree': ag, 'disagree': dis, 'unmatched': un})
    # 2) hockeyarchives 2013-14 / 2014-15 vs ice_hockey_r5 leijonat play-off rows (date within 1 day, teams, score)
    r5 = [r for r in csv.DictReader(open(os.path.expanduser(
        '~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r5/matches.csv'), encoding='utf-8'))
          if r['scope'] == SCOPE and r['stage'] == 'PLAYOFF' and r['season'] in ('2013-2014', '2014-2015')]
    ag = dis = un = exact = 0
    used = set()
    for r in ha_xc:
        d0 = datetime.date.fromisoformat(r['date'])
        cands = [(i, o) for i, o in enumerate(r5) if i not in used and o['home'] == L5.get(r['home'], r['home']) and o['away'] == L5.get(r['away'], r['away'])
                 and abs((datetime.date.fromisoformat(o['date']) - d0).days) <= 1]
        cands.sort(key=lambda io: (abs((datetime.date.fromisoformat(io[1]['date']) - d0).days),
                                   (io[1]['home_score'], io[1]['away_score']) != (r['home_score'], r['away_score'])))
        if not cands:
            un += 1; conf.append(conf_row(r, None, 'not found within 1 day in leijonat (r5)', 'hockeyarchives vs leijonat'))
            continue
        i, o = cands[0]; used.add(i)
        if (o['home_score'], o['away_score']) == (r['home_score'], r['away_score']):
            ag += 1; exact += o['date'] == r['date']
            if o['date'] != r['date']:
                conf.append(conf_row(r, o, 'date differs by 1 day (score agrees)', 'hockeyarchives vs leijonat'))
        else:
            dis += 1; conf.append(conf_row(r, o, 'score differs', 'hockeyarchives vs leijonat'))
    xc.append({'scope': SCOPE, 'comparison': 'hockeyarchives 2013-14+2014-15 play-offs vs leijonat (ice_hockey_r5 matches.csv); '
               'exact-date agreements=%d' % exact, 'rows_new_source': len(ha_xc), 'agree': ag, 'disagree': dis, 'unmatched': un})
    # 3) IHW series score lists (no dates) vs hockeyarchives, series by series
    ag = dis = 0; n = 0
    for y, s in ((2012, '2011%E2%80%9312'), (2013, '2012%E2%80%9313')):
        p = os.path.join(RAW, 'ihw', 'jra_%s.html' % s)
        if not os.path.exists(p):
            continue
        rows = [r for r in admitted if r['season'] == '%d-%d' % (y - 1, y)]
        for t1, t2, scores in ihw_series(p):
            t1, t2 = IHW_NAME.get(t1, t1), IHW_NAME.get(t2, t2)
            ser = [r for r in rows if {r['home'], r['away']} == {t1, t2}]
            mine = [(int(r['home_score']), int(r['away_score'])) if r['home'] == t1 else
                    (int(r['away_score']), int(r['home_score'])) for r in ser]
            theirs = [(a, b) for a, b, _ in scores]
            n += len(theirs)
            for k, sc in enumerate(theirs):
                if k < len(mine) and mine[k] == sc:
                    ag += 1
                else:
                    dis += 1
                    conf.append({'scope': SCOPE, 'date': ser[k]['date'] if k < len(ser) else '', 'home': t1, 'away': t2,
                                 'score': '%d-%d' % sc, 'source_id': 'ihw', 'other_date': '',
                                 'other_home': '', 'other_away': '', 'other_score': '%d-%d' % mine[k] if k < len(mine) else '',
                                 'other_source_id': 'hockeyarchives', 'kind': 'series game %d differs (IHW lists from %s view)' % (k + 1, t1),
                                 'comparison': 'ihw vs hockeyarchives'})
    xc.append({'scope': SCOPE, 'comparison': 'ihw season pages (play-off scores by series, no dates) vs hockeyarchives 2012+2013',
               'rows_new_source': n, 'agree': ag, 'disagree': dis, 'unmatched': 0})
    w(os.path.join(REPO, 'crosscheck.csv'), xc, ['scope', 'comparison', 'rows_new_source', 'agree', 'disagree', 'unmatched'])
    w(os.path.join(REPO, 'conflicts.csv'), conf, ['scope', 'date', 'home', 'away', 'score', 'source_id', 'other_date',
                                                   'other_home', 'other_away', 'other_score', 'other_source_id', 'kind', 'comparison'])
    cov = collections.defaultdict(list)
    for r in admitted:
        cov[(r['date'][:4], r['source_id'])].append(r)
    covrows = []
    for (y, s), rs in sorted(cov.items()):
        em = collections.Counter(r['endpoint'] for r in rs)
        covrows.append({'scope': SCOPE, 'year': y, 'source_id': s, 'rows': len(rs), 'first_date': min(r['date'] for r in rs),
                        'last_date': max(r['date'] for r in rs), 'endpoint_mix': ' '.join('%s=%d' % kv for kv in sorted(em.items()))})
    w(os.path.join(REPO, 'coverage.csv'), covrows, ['scope', 'year', 'source_id', 'rows', 'first_date', 'last_date', 'endpoint_mix'])
    print('admitted', len(admitted), 'skipped', len(skipped), 'hpk', len(hpk_rows), 'ha_xc', len(ha_xc))
    for r in xc:
        print(r)
    for r in covrows:
        print(r)


def conf_row(r, o, kind, comp):
    return {'scope': SCOPE, 'date': r['date'], 'home': r['home'], 'away': r['away'],
            'score': '%s-%s' % (r['home_score'], r['away_score']), 'source_id': r['source_id'],
            'other_date': o['date'] if o else '', 'other_home': o['home'] if o else '', 'other_away': o['away'] if o else '',
            'other_score': '%s-%s' % (o['home_score'], o['away_score']) if o else '',
            'other_source_id': o['source_id'] if o else 'leijonat', 'kind': kind, 'comparison': comp}


if __name__ == '__main__':
    main()
