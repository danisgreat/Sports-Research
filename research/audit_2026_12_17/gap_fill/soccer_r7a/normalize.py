#!/usr/bin/env python3
"""soccer_r7a normaliser: Sporty.com (Sportradar-fed) 'Campeonato De Reserva De Primera Division C'
-> matches.csv for scope Soccer/Argentina Primera C Reserves.

Run:  python3 -I normalize.py
Reads only cached raw files under ~/sports_private_data/audit_20261217/gap_fill/soccer_r7a/raw/sporty/.
Reads ONLY time, teams, score, status. Sporty pages carry no odds fields that we read; nothing else is kept.

Rules
- An event is usable when status is Finished/Ended and the score is 'h:a' with integers. Abandoned / no-score -> dropped.
- Sporty carries two parallel feeds for the same tournament (ids sr:match:7xxxxxxx and sr:match:1111111xxxxxxx).
  Events are grouped by (UTC date, canonical home, canonical away). Same score in both feeds -> one row (both ids in
  source_ref). Different scores -> conflicts.csv, no row.
- Integrity guard: if a canonical team appears in two different fixtures on the same UTC date (any listed status except Abandoned), all fixtures involving it
  that day go to conflicts.csv (a team cannot play twice in a day) and no row is written for them.
- date = UTC date of the provider's unix start time (date_basis=UTC). All kick-offs are 12:00-19:00 UTC, i.e. the same
  calendar date in Argentina (UTC-3).
"""
import csv, glob, json, os, re, datetime, collections, sys

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r7a')
RAW = os.path.join(PRIV, 'raw', 'sporty')
REPO = os.path.dirname(os.path.abspath(__file__))
SCOPE = 'Soccer/Argentina Primera C Reserves'
WIN = (datetime.date(2011, 12, 16), datetime.date(2026, 12, 15))

# canonical club names (AFA spelling) keyed by distinctive substrings of the provider names
CANON = [
    ('lujan', 'Lujan'), ('leones', 'Leones FC'), ('claypole', 'Claypole'), ('csdc espanol', 'Deportivo Espanol'),
    ('centro espanol', 'Centro Espanol'), ('barracas', 'Sportivo Barracas'), ('cambaceres', 'Defensores de Cambaceres'),
    ('muniz', 'Muniz'), ('puerto nuevo', 'Puerto Nuevo'), ('fenix', 'Fenix'), ('porvenir', 'El Porvenir'),
    ('estrella del sur', 'Estrella del Sur'), ('canuelas', 'Canuelas'), ('berazategui', 'Berazategui'),
    ('urquiza', 'J.J. de Urquiza'), ('argentino de rosario', 'Argentino de Rosario'), ('atlas', 'Atlas'),
    ('alem', 'L.N. Alem'), ('yupanqui', 'Yupanqui'), ('lugano', 'Lugano'), ('sacachispas', 'Sacachispas'),
    ('ballester', 'Central Ballester'), ('victoriano', 'Victoriano Arenas'), ('lamadrid', 'General Lamadrid'),
    ('paraguayo', 'Deportivo Paraguayo'), ('juventud unida', 'Juventud Unida'), ('central cordoba', 'Central Cordoba (Rosario)'),
    ('ituzaingo', 'Ituzaingo'), ('camioneros', 'Camioneros'), ('liniers', 'Liniers'),
]

def fold(s):
    s = s.lower()
    for a, b in (('á','a'),('é','e'),('í','i'),('ó','o'),('ú','u'),('ñ','n'),('ü','u')):
        s = s.replace(a, b)
    return s

def canon(name):
    f = fold(name)
    hits = [c for k, c in CANON if k in f]
    if len(hits) != 1:
        raise SystemExit('unmapped/ambiguous team name: %r -> %r' % (name, hits))
    return hits[0] + ' Reserves'

def nuxt_events(path):
    t = open(path, encoding='utf-8').read()
    m = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
    d = json.loads(m.group(1))
    def res(i, depth=0):
        v = d[i]
        if depth > 3: return v
        if isinstance(v, dict): return {k: res(x, depth + 1) for k, x in v.items()}
        return v
    out = []
    for i, v in enumerate(d):
        if isinstance(v, dict) and 'eventScore' in v and 'fixtureHomeTeamName' in v:
            r = res(i)
            out.append({k: r[k] for k in ('eventId','eventScore','eventStatus','eventMatchStatus','fixtureHomeTeamName',
                                         'fixtureAwayTeamName','fixtureStartTime','fixtureTournamentName')})
    return out

def api_events(path):
    d = json.load(open(path, encoding='utf-8'))
    if '/events/tournament/sr:simple_tournament:75195/' not in d['url']:
        return []
    b = json.loads(d['body'])['data']
    return [{k: e.get(k) for k in ('eventId','eventScore','eventStatus','eventMatchStatus','fixtureHomeTeamName',
                                   'fixtureAwayTeamName','fixtureStartTime','fixtureTournamentName')} for e in b['data']]

def main():
    ev = {}
    files = []
    for f in ['league_results.html', 'league_overview.html', 'league_fixtures.html', 'match_P070.html']:
        p = os.path.join(RAW, f)
        for e in nuxt_events(p):
            ev.setdefault(e['eventId'], (e, f))
        files.append(f)
    for p in sorted(glob.glob(os.path.join(RAW, 'pw_*', 'api_*.json'))):
        for e in api_events(p):
            ev.setdefault(e['eventId'], (e, os.path.relpath(p, RAW)))
    print('unique sporty events:', len(ev))
    groups = collections.defaultdict(list)
    listed = collections.defaultdict(set)   # (date, team) -> fixtures listed that day, any status
    dropped = collections.Counter()
    for eid, (e, f) in ev.items():
        if e['fixtureTournamentName'] != 'Campeonato De Reserva De Primera Division C':
            dropped['other_tournament'] += 1; continue
        st = e['eventStatus']
        sc = e['eventScore'] or ''
        dt0 = datetime.datetime.fromtimestamp(e['fixtureStartTime'] / 1000, datetime.timezone.utc).date().isoformat()
        h0, a0 = canon(e['fixtureHomeTeamName']), canon(e['fixtureAwayTeamName'])
        if st != 'Abandoned':   # an abandoned/void listing is not a competing fixture
            listed[(dt0, h0)].add((h0, a0)); listed[(dt0, a0)].add((h0, a0))
        if st not in ('Finished', 'Ended') or not re.fullmatch(r'\d+:\d+', sc):
            dropped['status_%s_score_%s' % (st, 'none' if not sc else 'bad')] += 1; continue
        dt = datetime.datetime.fromtimestamp(e['fixtureStartTime'] / 1000, datetime.timezone.utc)
        h, a = canon(e['fixtureHomeTeamName']), canon(e['fixtureAwayTeamName'])
        groups[(dt.date().isoformat(), h, a)].append((sc, eid, f, dt.strftime('%H:%M')))
    rows, conflicts = [], []
    # same-day double-booking guard
    perday = listed
    bad = set()
    for (d, team), fx in perday.items():
        if len(fx) > 1:
            for (h, a) in fx: bad.add((d, h, a))
    for key in sorted(groups):
        d, h, a = key
        g = groups[key]
        scores = sorted(set(x[0] for x in g))
        ids = ';'.join(sorted(x[1] for x in g))
        if key in bad:
            conflicts.append([SCOPE, d, h, a, ' / '.join(x[0] for x in g), 'sporty', ids, 'team listed in two fixtures on the same day'])
            continue
        if len(scores) > 1:
            conflicts.append([SCOPE, d, h, a, ' / '.join(x[0] for x in g), 'sporty', ids, 'parallel Sporty feeds disagree on score'])
            continue
        hs, as_ = scores[0].split(':')
        feeds = 'both_feeds' if len(g) > 1 else 'one_feed'
        stage = 'FINAL' if (d, h, a) == ('2026-11-19', 'Lujan Reserves', 'Leones FC Reserves') else ''
        ref = 'sporty %s %s kickoff %sUTC date_basis=UTC %s' % (ids, feeds, g[0][3], g[0][2])
        rows.append([SCOPE, 'Soccer', '2026', d, h, a, int(hs), int(as_), '', stage, 'FT_90', 'sporty_c_res', ref])
    # checks
    seen = set()
    for r in rows:
        k = (r[0], r[3], r[4], r[5], r[11]); assert k not in seen, k; seen.add(k)
        dd = datetime.date.fromisoformat(r[3]); assert WIN[0] <= dd <= WIN[1], r
        assert r[6] >= 0 and r[7] >= 0
    os.makedirs(PRIV, exist_ok=True)
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['scope','sport','season','date','home','away','home_score','away_score','neutral','stage','endpoint','source_id','source_ref'])
        w.writerows(rows)
    with open(os.path.join(REPO, 'conflicts.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['scope','date','home','away','scores_seen','source_id','refs','issue'])
        w.writerows(conflicts)
    print('rows', len(rows), 'conflicts', len(conflicts), 'dropped', dict(dropped))
    if rows:
        print('first', rows[0][3], 'last', rows[-1][3], 'both_feeds', sum('both_feeds' in r[12] for r in rows))

if __name__ == '__main__':
    main()
