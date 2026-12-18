#!/usr/bin/env python3
"""soccer_r6 capture: re-runnable downloader for the raw files this pass used (cached; nothing fetched twice).

Run: python3 -I capture.py   -> ~/sports_private_data/audit_20261217/gap_fill/soccer_r6/raw/<source>/..., raw/receipts.csv
Manners: plain UA sports-research-gapfill/1.0, sequential, >= 1.2 s between requests (3 s for en.wikipedia).
A 403/429/challenge answer is recorded and that host is not retried.
"""
import csv, hashlib, os, time, urllib.request, datetime

RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r6/raw')
UA = 'sports-research-gapfill/1.0'
NENOW = 'https://nenow.in/wp-json/wp/v2/posts?'
FILES = [
    # Sikkim: Northeast Now (WordPress JSON API; archive starts 16 Nov 2017)
    (NENOW + 'search=sikkim&per_page=100&page=1&after=2018-07-15T00:00:00&before=2018-09-05T00:00:00&_fields=id,date,link,title,content', 'nenow/wp_sikkim_2018JulAug_p1.json'),
    (NENOW + 'search=sikkim&per_page=100&page=2&after=2018-07-15T00:00:00&before=2018-09-05T00:00:00&_fields=id,date,link,title,content', 'nenow/wp_sikkim_2018JulAug_p2.json'),
    (NENOW + 'search=sikkim%20football&per_page=100&before=2018-01-01T00:00:00&_fields=id,date,link,title', 'nenow/wp_sikkim_football_2017.json'),
    (NENOW + 'per_page=3&order=asc&orderby=date&_fields=id,date,link', 'nenow/wp_oldest.json'),
    ('https://en.wikipedia.org/api/rest_v1/page/html/2018_Sikkim_Premier_Division_League', 'enwiki/2018_Sikkim_Premier_Division_League.html'),
    ('https://wikimili.com/en/Sikkim_Football_League', 'wikimirror/wikimili_Sikkim_Football_League.html'),
    ('https://wikimili.com/en/Sikkim_Premier_League', 'wikimirror/wikimili_Sikkim_Premier_League.html'),
    ('https://theawayend.co/wp-json/wp/v2/posts?search=sikkim&per_page=100&_fields=id,date,link,title', 'theawayend/wp_search_sikkim.json'),
    # Argentina Primera C reserves (AFA "Tercera Division de Primera C") - existence evidence only
    ('https://assets1.afa.com.ar/torneo/Lea/2025/Marzo/Boletin-Especial-6657---Reglamento-de-Tercera-Division-de-Primera-C-2025.pdf', 'afa/reglamento_tercera_primeraC_2025.pdf'),
    ('https://www.afa.com.ar/upload/torneo/Placas%20categor%C3%ADas/2024/aBRIL/Bolet%C3%ADn%20Especial%206470%20-%20Reglamento%20del%20Campeonato%20de%20Tercera%20Divisi%C3%B3n%20de%20Primera%20%E2%80%9CC%E2%80%9D%20-%20Temporada%202024.pdf', 'afa/reglamento_tercera_primeraC_2024.pdf'),
    ('https://www.afa.com.ar/upload/torneo/Placas%20categor%C3%ADas/2022/Enero/6047%20x%20Reglamento%20Primera%20C%202022.pdf', 'afa/reglamento_primeraC_2022.pdf'),
    ('https://www.afa.com.ar/upload/mcith/NewFolder/6229%20_%20Reglamento%20Primera%20C%202023.pdf', 'afa/reglamento_primeraC_2023.pdf'),
    ('https://assets1.afa.com.ar/2026/Lau/Boletin-Especial-6825---Reglamento-del-Campeonato-de-Primera-Division-C-2026.pdf', 'afa/reglamento_primeraC_2026.pdf'),
    ('https://www.afa.com.ar/upload/reglamento/5131%20REGLAMENTO%201ra.Div.C2016.pdf', 'afa/reglamento_primeraC_2016.pdf'),
    ('https://www.afa.com.ar/upload/reglamento/Reglamento_PrimeraC_2015.pdf', 'afa/reglamento_primeraC_2015.pdf'),
    ('https://www.afa.com.ar/upload/Reglamento-Primera-Division-C-2025.pdf', 'afa/reglamento_primeraC_2025.pdf'),
    # KCC Pre-Season Cup - searches (no rows)
    ('https://www.aseanfootball.org/v3/wp-json/wp/v2/posts?search=cambodia%20pre-season&per_page=100&_fields=id,date,link,title,content', 'aseanfootball/wp_cambodia_preseason.json'),
] + [(f'https://www.rsssf.org/tablesc/cambod{y}.html', f'rsssf/cambod{y}.html') for y in (2022, 2024, 2025, 2026, 2027)]


def main():
    rec = os.path.join(RAW, 'receipts.csv')
    new = not os.path.exists(rec)
    with open(rec, 'a', newline='') as rf:
        w = csv.writer(rf)
        if new:
            w.writerow(['url', 'file', 'status', 'bytes', 'sha256', 'retrieved_utc'])
        for url, rel in FILES:
            path = os.path.join(RAW, rel)
            if os.path.exists(path) and os.path.getsize(path) > 0:
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            time.sleep(3 if 'wikipedia' in url else 1.2)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                    data, status = r.read(), r.status
            except urllib.error.HTTPError as e:
                data, status = b'', e.code
            if status == 200:
                open(path, 'wb').write(data)
            w.writerow([url, rel, status, len(data), hashlib.sha256(data).hexdigest(),
                        datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')])


if __name__ == '__main__':
    main()
