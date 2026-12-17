#!/usr/bin/env python3
"""soccer_r5b capture: re-runnable downloader for every raw file normalize.py uses.

Run:  python3 -I capture.py         (skips files already cached; writes raw/receipts.csv)
Writes to ~/sports_private_data/audit_20261217/gap_fill/soccer_r5b/raw/<source>/...
Manners: plain User-Agent sports-research-gapfill/1.0, sequential, >= 1.2 s between requests,
every response cached, nothing fetched twice. A 403/429/challenge answer is recorded and the host
is not retried (see NOTES.md for the hosts that refused during the original run).
"""
import csv, hashlib, os, time, urllib.request, urllib.parse, datetime

RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r5b/raw')
UA = 'sports-research-gapfill/1.0'

FILES = [
    # Coupang Play Series
    ('https://ko.wikipedia.org/api/rest_v1/page/html/' + urllib.parse.quote('쿠팡플레이_시리즈'), 'kowiki/coupang_play_series.html'),
] + [
    (f'https://site.api.espn.com/apis/site/v2/sports/soccer/club.friendly/scoreboard?dates={d}&limit=300',
     f'espn/club.friendly_{d}.json') for d in ['20240731', '20240803', '20250730', '20250803', '20260805', '20260809']
] + [
    ('https://www.newsis.com/view/NISX20260805_0003738108', 'news/newsis_NISX20260805_0003738108.html'),
    ('https://v.daum.net/v/20250730220150937', 'news/daum_20250730220150937.html'),
    # Sikkim S-League
    ('https://theawayend.co/sikkim-premier-division-league/', 'theawayend/sikkim-premier-division-league.html'),
    ('https://theawayend.co/wp-json/wp/v2/posts?search=sikkim%20premier%20division&per_page=20&_fields=id,date,link,title,content',
     'theawayend/wpjson_sikkim2019_posts.json'),
    ('https://www.rsssf.org/tablesi/india-sikkimchamp.html', 'rsssf/india-sikkimchamp.html'),
    ('https://www.indiatodayne.in/sport/story/sikkim-premier-division-league-begins-today-at-paljor-stadium-602167-2023-06-21',
     'news/indiatodayne_spdl2023_begins.html'),
] + [
    (f'https://sikkimexpress.com/news-details/{s}', f'sikkimexpress/{s}.html') for s in [
        'sikkim-police-lifts-sikkim-premier-division-league-2023',
        'a-division-s-league-aakraman-brotherhood-share-points',
        'sikkim-police-are-champions-of-sfa-a-division-s-league-2024',
        'sikkim-premier-league-to-kick-off-on-aug-31',
        'a-division-s-league-2026-sikkim-police-defeats-sang-mustang',
        'a-division-s-league-2026-wins-for-gangtok-himalayan-sc-and-sikkim-aakraman',
        'a-division-s-league-2026-sikkim-aakraman-overcomes-red-panda',
        'a-division-s-league-2026-wins-for-sikkim-brotherhood-fc-and-dzongri-fc',
    ]
] + [
    # sikkimnow blog (Blogger public JSON feed), 2012-06..2015 full posts, 150 per page
    (f'https://sikkimnow.blogspot.com/feeds/posts/default?max-results=150&start-index={i}&alt=json'
     f'&published-min=2011-12-01T00:00:00%2B05:30&orderby=published', f'sikkimnow/full/full_{i}.json')
    for i in range(1, 6000, 150)
] + [
    # KCC Pre-Season Cup (Phnom Penh Thmey, WordPress JSON API)
    ('https://sppthmey.com.kh/wp-json/wp/v2/posts?search=KCC&per_page=100&_fields=id,date,link,title,content',
     'sppthmey/wpjson_search_KCC.json'),
    ('https://sppthmey.com.kh/wp-json/wp/v2/posts?after=2026-08-29T02:00:00&before=2026-09-03T00:00:00&per_page=100&_fields=id,date,link,title,content',
     'sppthmey/wpjson_after_20260829.json'),
]


def main():
    os.makedirs(RAW, exist_ok=True)
    rec_path = os.path.join(RAW, 'receipts.csv')
    new = not os.path.exists(rec_path)
    with open(rec_path, 'a', newline='') as rf:
        w = csv.writer(rf)
        if new:
            w.writerow(['url', 'file', 'status', 'bytes', 'sha256', 'retrieved_utc'])
        for url, rel in FILES:
            dest = os.path.join(RAW, rel)
            if os.path.exists(dest) and os.path.getsize(dest) > 0:
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data, status = r.read(), r.status
            except Exception as e:  # record and move on; never retry a refusal
                w.writerow([url, rel, f'ERROR {e}', 0, '', datetime.datetime.utcnow().isoformat()])
                time.sleep(1.2)
                continue
            open(dest, 'wb').write(data)
            w.writerow([url, rel, status, len(data), hashlib.sha256(data).hexdigest(),
                        datetime.datetime.utcnow().isoformat()])
            time.sleep(1.2)


if __name__ == '__main__':
    main()
