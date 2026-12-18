#!/usr/bin/env python3
"""Second cross-check: pena rows (2012-2019) against the federation's own news posts (basket.fi WordPress, category
'Miesten I divisioona A'). A game is CONFIRMED when a post published 0-3 days after it names both teams and prints its
score (either order). A game is a CONFLICT candidate when such a post names both teams and is about that game day but
prints no matching score - those are listed for manual reading, not counted as disagreement automatically."""
import csv, json, glob, re, html, unicodedata, os
from datetime import date, timedelta
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r7/')
posts = []
for f in glob.glob(P + 'raw/bfi_wp/*.json'): posts += json.load(open(f))
def ascii_(s):
    s = re.sub('[\u2012\u2013\u2014\u2212]', '-', s)
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
PP = [(date.fromisoformat(p['date'][:10]), ascii_(html.unescape(re.sub('<[^>]+>', ' ', p['title']['rendered'] + ' ' + p['content']['rendered']))), p['link']) for p in posts]
SY = {'Säynätsalon Riento': ['riento'], 'Järvenpään Koripalloseura': ['jarvenpa', 'jks'], 'Tampereen Pyrintö II': ['pyrin'],
      'Tampereen Pyrintö': ['pyrin'], 'Pyrintö Akatemia': ['pyrin'], 'Oulun NMKY': ['oulu', 'onmky'], 'Porvoon Tarmo': ['tarmo'],
      'Forssan Koripojat': ['fokopo', 'forssa'], 'UU-Korihait': ['korihai'], 'HoNsU Basket': ['honsu'], 'Torpan Pojat': ['topo', 'torpan'],
      'Jyväskylä Basketball Academy': ['jba'], 'Helsingin NMKY': ['hnmky'], 'Lahti Basketball': ['lahti'], 'Espoo United': ['united'],
      'Korikouvot': ['korikouvo', 'kouvot'], 'Kristika Turku': ['kristika'], 'LoKoKo Bisons': ['bisons', 'lokoko'], 'HBA-Märsky': ['hba', 'marsky'],
      'Helsinki Seagulls': ['seagulls'], 'BC Nokia': ['nokia'], 'Keravan Energia Team': ['kerava', 'energia'], 'Espoo Basket Team': ['ebt', 'espoo basket'],
      'BC Jyväskylä': ['bc jyvaskyla', 'bcj'], 'Ura Basket': ['ura '], 'Namika Lappeenranta': ['namika', 'lappeenran'], 'Tapiolan Honka': ['honka', 'hongan'],
      'Jyväskylän Weikot': ['weikot'], 'Äänekosken Huima': ['huima'], 'KaU Koris': ['kau'], 'Turun NMKY': ['tnmky', 'turun nmky'], 'Raiders Basket': ['raiders'], 'Munkkiniemen Kisapojat': ['kisapojat', 'mkp'], 'Oulu Basketball': ['oulu']}
m = list(csv.DictReader(open(P + 'matches.csv')))
out = []
for r in m:
    d = date.fromisoformat(r['date']); a, b = int(r['home_score']), int(r['away_score'])
    status = None; ref = ''
    for pd, t, link in PP:
        if not (d <= pd <= d + timedelta(days=3)): continue
        if not any(k in t for k in SY[r['home']]) or not any(k in t for k in SY[r['away']]): continue
        if re.search(r'(?<!\d)%d\s*-\s*%d(?!\d)' % (a, b), t) or re.search(r'(?<!\d)%d\s*-\s*%d(?!\d)' % (b, a), t):
            status, ref = 'CONFIRMED', link; break
        if status is None: status, ref = 'MENTION_NO_SCORE', link
    if status: out.append([r['date'], r['home'], r['away'], a, b, status, ref])
with open(P + 'xcheck_bfi_posts.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['date', 'home', 'away', 'home_score', 'away_score', 'status', 'post_link']); w.writerows(out)
from collections import Counter
print(Counter(o[5] for o in out)); print(Counter((o[0][:4], o[5]) for o in out))
