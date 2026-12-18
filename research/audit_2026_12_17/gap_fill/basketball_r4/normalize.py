#!/usr/bin/env python3
"""Fourth-pass basketball normaliser: Flashscore season results pages -> matches.csv.

Run: python3 -I normalize.py
Reads only the cached raw files written by capture.py / capture_browser.js. Deterministic.
Reads from each feed record ONLY: id (AA), start time (AD), status (AB/AC), names (AE/AF), final scores (AG/AH),
period scores (BA..BJ, used to tell whether overtime was played), round (ER) and the stage header (ZA).
No odds field is read or written.
"""
import csv, datetime, glob, json, os, re, collections, hashlib, zoneinfo

# Date basis. UTC everywhere (round-4 rule) except Mexico LNBP: its evening tip-offs fall after 00:00 UTC, so the UTC
# date is the day AFTER the game and back-to-back games of one series land on the same UTC date. LNBP rows therefore
# use the America/Mexico_City calendar date; the unix start time stays in source_ref.
LOCAL_TZ = {'mexico__lnbp': 'America/Mexico_City'}

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r4')
RAW = PRIV + '/raw/flashscore'
HERE = os.path.dirname(os.path.abspath(__file__))
OPEN_CSV = '/tmp/claude-0/s/040641852826/scratchpad/OPEN_AFTER_R3.csv'
W0, W1 = '2011-12-16', '2026-12-15'
HDR = ['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral', 'stage', 'endpoint',
       'source_id', 'source_ref']

# league key -> (repository scope, expected Flashscore header "COUNTRY: League" prefixes)
LEAGUES = {
    'finland__korisliiga': ('Basketball/Finland Korisliiga', ['FINLAND: Korisliiga']),
    'finland__i-divisioona-a': ("Basketball/Finland Men's I Divisioona A", ['FINLAND: I Divisioona A']),
    'lithuania__lkl': ('Basketball/Lithuania LKL', ['LITHUANIA: LKL']),
    'lithuania__nkl': ('Basketball/Lithuania NKL', ['LITHUANIA: NKL']),
    'mexico__lnbp': ('Basketball/Mexico LNBP', ['MEXICO: LNBP']),
    'czech-republic__1-liga-women': ("Basketball/Czech women's 1. liga", ['CZECH REPUBLIC: 1. Liga Women']),
    'europe__admiralbet-aba-league': ('Basketball/ABA League', ['EUROPE: ABA League', 'EUROPE: AdmiralBet ABA League']),
    'europe__champions-league': ('Basketball/Basketball Champions League Qualification', ['EUROPE: Champions League']),
    'europe__euroleague-women': ('Basketball/EuroLeague Women', ['EUROPE: Euroleague Women']),
    'world__friendly-international-women': ("Basketball/Women's international friendly",
                                            ['WORLD: Friendly International Women']),
    'germany__bbl': ('Basketball/Germany Bundesliga', ['GERMANY: BBL']),
    'greece__basket-league': ('Basketball/Greek Basket League', ['GREECE: Basket League', 'GREECE: A1']),
    'italy__lega-a': ('Basketball/LBA Serie A', ['ITALY: Lega A']),
    'spain__acb': ('Basketball/Liga ACB', ['SPAIN: ACB']),
    'israel__super-league': ('Basketball/Israel Super League', ['ISRAEL: Super League']),
    'australia__wnbl-women': ('Basketball/WNBL', ['AUSTRALIA: WNBL Women']),
    'philippines__pba-governors-cup': ("Basketball/PBA Governors' Cup",
                                       ['PHILIPPINES: Governors Cup', "PHILIPPINES: PBA Governors' Cup"]),
}
# sides on the women's friendly page that are not senior national teams (clubs, university and second selections)
NOT_SENIOR_NATIONAL = {'Dike Napoli W', 'USK Prague W', 'Finland Univ. W', 'Lithuania Univ. W', 'New York Liberty W',
                       'Chicago Sky W', 'Minnesota Lynx W', 'Phoenix Mercury W', 'Los Angeles Sparks W', 'Indiana Fever W',
                       'Las Vegas Aces W', 'Belarus 2 W', 'Chinese Taipei Blue W', 'Chinese Taipei White W'}
# stage suffixes that are NOT the competition itself -> held out
EXCLUDE_STAGE = re.compile(r'all.?star|super ?cup|promotion|relegation - play|qualification - relegation|friendly', re.I)


def parse_feed(text):
    """Yield (stage_header, record_dict) for every match record of one feed string."""
    head = None
    for rec in text.split('¬~'):
        d = {}
        for kv in rec.split('¬'):
            if '÷' in kv:
                k, v = kv.split('÷', 1)
                d.setdefault(k.lstrip('~'), v)
        if 'ZA' in d:
            head = d['ZA']
        elif 'AA' in d:
            yield head, d


def season_games(key):
    h = open(f'{RAW}/seasons/{key}.html', encoding='utf8').read()
    i = h.find("initialFeeds['results']")
    if i < 0:
        return None, {}
    j = h.find('`', i); e = h.find('`', j + 1)
    m = re.search(r'allEventsCount:\s*(\d+)', h[e:e + 300])
    expected = int(m.group(1)) if m else None
    texts = [('html', h[j + 1:e])]
    for f in sorted(glob.glob(f'{RAW}/seasons/{key}.feed*.txt'), key=lambda p: int(re.search(r'feed(\d+)', p).group(1))):
        texts.append((os.path.basename(f), open(f, encoding='utf8').read()))
    games = {}
    for name, t in texts:
        for head, d in parse_feed(t):
            games.setdefault(d['AA'], (head, d, name))
    return expected, games


def num(x):
    return int(x) if x is not None and re.fullmatch(r'\d+', x) else None


def main():
    open_set = set()
    for r in csv.DictReader(open(OPEN_CSV, encoding='utf8')):
        if r['competition'].startswith('Basketball/') and r['status'] == 'OPEN':
            open_set.add((r['competition'], int(r['year'])))
    jobs = [l.rstrip('\n').split('\t') for l in open(f'{RAW}/jobs_names.tsv', encoding='utf8') if l.strip()]
    rows_open, rows_extra, held, skipped = [], [], [], []
    seasons = []
    headers = collections.Counter()
    seen = set()
    for key, url, label in jobs:
        if not os.path.exists(f'{RAW}/seasons/{key}.done.json') or not os.path.exists(f'{RAW}/seasons/{key}.html'):
            seasons.append(dict(key=key, label=label, status='NOT_CAPTURED', expected='', obtained='', url=url)); continue
        done = json.load(open(f'{RAW}/seasons/{key}.done.json'))
        expected, games = season_games(key)
        lk = key.rsplit('__', 1)[0]
        scope0, prefixes = LEAGUES[lk]
        season = re.search(r'(\d{4}(?:/\d{4})?)$', label).group(1).replace('/', '-')
        seasons.append(dict(key=key, label=label, status=f"http_{done['status']}" + ('' if not done['err'] else '_CLICK_ERROR'),
                            expected=expected if expected is not None else '', obtained=len(games), url=url))
        for gid, (head, d, src) in sorted(games.items()):
            headers[(lk, head)] += 1
            ac = d.get('AC'); hs, as_ = num(d.get('AG')), num(d.get('AH'))
            home, away = d.get('AE') or d.get('CX'), d.get('AF')
            ts = num(d.get('AD'))
            base = dict(key=key, id=gid, head=head, ac=ac, home=home, away=away, hs=d.get('AG'), as_=d.get('AH'))
            if ac not in ('3', '10') or hs is None or as_ is None or not home or not away or ts is None:
                skipped.append(dict(base, why='not_a_finished_game_or_missing_field')); continue
            pref = next((p for p in sorted(prefixes, key=len, reverse=True) if head == p or head.startswith(p + ' - ')), None)
            if pref is None:
                held.append(dict(base, why='header_not_expected_competition')); continue
            suffix = head[len(pref):].lstrip(' -')
            scope = scope0
            if lk == 'europe__champions-league':
                if not re.search(r'qualif', suffix, re.I):
                    held.append(dict(base, why='champions_league_main_competition_not_a_gap_scope')); continue
                if re.search(r'winners stage', suffix, re.I):
                    # January best-of-three play-ins between regular-season 2nd and 3rd placed clubs: not a qualifying round
                    held.append(dict(base, why='champions_league_play_in_labelled_qualification_winners_stage')); continue
            elif lk == 'europe__euroleague-women' and re.search(r'qualif', suffix, re.I):
                scope = 'Basketball/EuroLeague Women Qualifiers'
            elif lk == 'world__friendly-international-women' and (re.search(r'\bU\d\d\b', home) or re.search(r'\bU\d\d\b', away)):
                held.append(dict(base, why='youth_team_friendly_not_the_senior_scope')); continue
            elif lk == 'world__friendly-international-women' and (home in NOT_SENIOR_NATIONAL or away in NOT_SENIOR_NATIONAL):
                held.append(dict(base, why='club_university_or_second_team_in_friendly_not_a_senior_international')); continue
            elif EXCLUDE_STAGE.search(suffix):
                held.append(dict(base, why='stage_excluded:' + suffix)); continue
            tzname = LOCAL_TZ.get(lk, 'UTC')
            date = datetime.datetime.fromtimestamp(ts, zoneinfo.ZoneInfo(tzname)).strftime('%Y-%m-%d')
            if not (W0 <= date <= W1):
                skipped.append(dict(base, why='out_of_window ' + date)); continue
            q = [num(d.get(k)) for k in ('BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH')]
            ot = d.get('BI') not in (None, '') or d.get('BJ') not in (None, '')
            endpoint = 'FINAL_INCL_OT'
            if ac == '10' or ot:
                otf = 'ot=1'
            elif all(v is not None for v in q):
                if sum(q[0::2]) == hs and sum(q[1::2]) == as_:
                    otf = 'ot=0'
                else:
                    otf = 'ot=unknown_quarters_do_not_sum'; endpoint = 'UNKNOWN_OT'
            else:
                otf = 'ot=0_by_status_no_period_scores'
            if (hs, as_) in ((20, 0), (0, 20), (2, 0), (0, 2)) or hs == as_:
                endpoint = 'TECHNICAL_RESULT_SUSPECTED' if hs != as_ else 'TIE_AS_SOURCE_GIVES'
            stage = 'REG' if not suffix else ('PLAYOFF' if re.fullmatch(r'play.?offs?', suffix, re.I) else
                                             re.sub(r'[^A-Z0-9]+', '_', suffix.upper()).strip('_'))
            ref = (f"flashscore/{key}#{gid} | date_basis={tzname} | start_unix={ts} | header={head} | "
                   f"round={d.get('ER', '')} | {otf} | status_AC={ac}")
            row = dict(scope=scope, sport='Basketball', season=season, date=date, home=home, away=away, home_score=hs,
                       away_score=as_, neutral='', stage=stage, endpoint=endpoint, source_id='flashscore', source_ref=ref)
            k = (scope, date, home, away)
            if k in seen:
                held.append(dict(base, why='duplicate_scope_date_home_away')); continue
            seen.add(k)
            (rows_open if (scope, int(date[:4])) in open_set else rows_extra).append(row)
    srt = lambda r: (r['scope'], r['date'], r['home'], r['away'])
    for name, rows in (('all_rows_before_gate.csv', sorted(rows_open + rows_extra, key=srt)),
                       ('open_rows_before_gate.csv', sorted(rows_open, key=srt)),
                       ('extra_already_filled_years.csv', sorted(rows_extra, key=srt))):
        with open(f'{PRIV}/{name}', 'w', newline='', encoding='utf8') as f:
            w = csv.DictWriter(f, HDR); w.writeheader(); w.writerows(rows)
    for name, rows in (('held_out_of_scope.csv', held), ('skipped_records.csv', skipped)):
        with open(f'{PRIV}/{name}', 'w', newline='', encoding='utf8') as f:
            w = csv.DictWriter(f, ['key', 'id', 'head', 'ac', 'home', 'away', 'hs', 'as_', 'why']); w.writeheader(); w.writerows(rows)
    with open(f'{PRIV}/season_completeness.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, ['key', 'label', 'status', 'expected', 'obtained', 'url']); w.writeheader(); w.writerows(seasons)
    with open(f'{PRIV}/stage_headers.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f); w.writerow(['league', 'header', 'records'])
        for (lk, hd), n in sorted(headers.items(), key=lambda x: (x[0][0], str(x[0][1]))):
            w.writerow([lk, hd, n])
    print('open rows', len(rows_open), 'extra', len(rows_extra), 'held', len(held), 'skipped', len(skipped))
    bad = [s for s in seasons if s['expected'] != s['obtained'] or s['status'] != 'http_200']
    print('seasons', len(seasons), 'incomplete_or_missing', len(bad))
    for s in bad: print('  ', s['key'], s['status'], s['obtained'], '/', s['expected'])


if __name__ == '__main__':
    main()
