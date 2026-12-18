# usage: python3 -I scripts/status.py   (reads RECEIPTS.csv; prints counts per host/kind and per competition-season)
import csv, re, collections, os, json
base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = list(csv.DictReader(open(os.path.join(base, 'RECEIPTS.csv'))))
c = collections.Counter((r['host'], r['kind'], r['http']) for r in rows)
for k, v in sorted(c.items()): print(v, *k)
print('--- futbol24 match pages by competition/season')
m = collections.Counter()
for r in rows:
    if r['kind'] == 'match' and r['http'] == '200':
        g = re.search(r'/match/\d{4}/\d\d/\d\d/(national|international)/([^/]+)/([^/]+)/(\d{4}(?:-\d{4})?)/', r['url'])
        if g: m[(g.group(2) + '/' + g.group(3), g.group(4))] += 1
for k, v in sorted(m.items(), key=lambda x: (x[0][1], x[0][0]), reverse=True): print(v, *k)
print('--- AHL game centers by game-id block (1029xxx = 2026-27)')
a = collections.Counter(r['url'].split('/')[-1][:4] for r in rows if r['kind'] == 'game_center' and r['http'] == '200')
print(dict(a))
print('--- Swiss NL game pages by season prefix')
n = collections.Counter(r['url'].split('/')[-1][:4] for r in rows if r['kind'] == 'game_page' and r['http'] == '200')
print(dict(n))
