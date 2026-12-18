#!/usr/bin/env python3
"""soccer_r6 normaliser: raw -> matches.csv (deterministic). Run: python3 -I normalize.py

Only Northeast Now (nenow) 2018 Sikkim league reports yield rows. Each row is a manual extract
whose quotes must be found verbatim in the cached post; the match date is derived by the
GUARDED_WEEKDAY rule: the report names the weekday; it is admitted only if that weekday is the
post's own (IST) date or the day before, and the date is that day.
"""
import csv, datetime, html, json, os, re

PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r6')
RAW = os.path.join(PRIV, 'raw')
SCOPE = 'Soccer/Sikkim SFA A Division S-League'
WD = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']

EXTRACTS = [  # (post id, weekday, home, away, hs, as, quote_score, quote_competition)
    (45963, 'saturday', 'United Sikkim FC', 'Sikkim Himalayan SC', 3, 2,
     'United Sikkim FC after two goals down to defeat Sikkim Himalayan SC 3-2',
     'crucial Sikkim Premier League match at Paljor Stadium in Gangtok on Saturday'),
    (47000, 'friday', 'United Sikkim FC', 'State Sports Academy', 6, 0,
     'the United Sikkim FC has thrashed the State Sports Academy 6-0',
     'In its last crucial match in the ongoing SFA Premier Division Sikkim-League 2018 on Friday'),
]


def load_posts():
    posts = {}
    for f in sorted(os.listdir(os.path.join(RAW, 'nenow'))):
        if not re.fullmatch(r'wp_sikkim_2018JulAug_p\d+\.json', f):
            continue
        try:
            d = json.load(open(os.path.join(RAW, 'nenow', f)))
        except Exception:
            continue
        if isinstance(d, list):
            for p in d:
                if 'content' in p:
                    posts.setdefault(p['id'], (f, p))
    return posts


def main():
    posts = load_posts()
    rows = []
    for pid, wd, h, a, hs, as_, q1, q2 in EXTRACTS:
        f, p = posts[pid]
        text = re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', '', p['content']['rendered'])))
        assert q1 in text and q2 in text, (pid, 'quote not found')
        pdate = datetime.date.fromisoformat(p['date'][:10])
        cand = [pdate, pdate - datetime.timedelta(days=1)]
        hit = [d for d in cand if WD[d.weekday()] == wd]
        assert len(hit) == 1, (pid, 'weekday guard failed')
        d = hit[0]
        rows.append([SCOPE, 'Soccer', '2018', d.isoformat(), h, a, hs, as_, '', 'REG', 'FT_90', 'nenow',
                     f"nenow:{f}#post{pid} {p['link']} | quote='{q1}' | date_basis=GUARDED_WEEKDAY "
                     f"('{wd}' in text; post published {p['date']} IST) | venue Paljor Stadium (home/away = source order)"])
    rows.sort(key=lambda r: (r[3], r[4]))
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['scope', 'sport', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'neutral',
                    'stage', 'endpoint', 'source_id', 'source_ref'])
        w.writerows(rows)
    # checks
    keys = [(r[0], r[3], r[4], r[5], r[11]) for r in rows]
    assert len(keys) == len(set(keys)), 'duplicate rows'
    for r in rows:
        assert '2011-12-16' <= r[3] <= '2026-12-15', r
        assert int(r[6]) >= 0 and int(r[7]) >= 0, r
    print(len(rows), 'rows written; checks passed')


if __name__ == '__main__':
    main()
