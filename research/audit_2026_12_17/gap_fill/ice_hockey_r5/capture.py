#!/usr/bin/env python3
"""ice_hockey_r5 capture: every page this agent used, fetched through fetch.py (cached in raw/, receipts in
raw/receipts.csv, UA sports-research-gapfill/1.0, >= 1.1 s between requests per host, sequential).
Re-running only fetches what is not yet cached."""
import os, sys, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from fetch import fetch
# 1. Jastar Hokei Ligasy: official schedule page per season (2020-21 is the first tournament the site lists)
fetch('jas_ligasy', 'https://jas.ligasy.kz/robots.txt')
for slug in ['2-jastar-hokei-ligasy-2020-2021', '4-jastar-hokei-ligasy-2021-2022', '6-jastar-hokei-ligasy-2022-2023',
             '8-1xbet-jastar-hokei-ligasy-2023-2024', '10-1xbet-jastar-hokei-ligasy-2024-2025',
             '12-jastar-hokei-ligasy-2025-2026', '15-jastar-hokei-ligasy-2026-2027']:
    fetch('jas_ligasy', 'https://jas.ligasy.kz/ru/schedule/' + slug)
fetch('jas_ligasy', 'https://jas.ligasy.kz/ru/schedule/1')        # no tournament 1: returns the current season
fetch('pro_ligasy', 'https://pro.ligasy.kz/ru/schedule')          # tournament list starts 2020-21
# 2. Finland U20: federation results-service JSON (seasons 2014..2018 = 2013-14..2017-18; 2012/2013 return [])
B = 'https://tulospalvelu.leijonat.fi/'
for season in [2012, 2013, 2014, 2015, 2016, 2017, 2018]:
    lv = json.loads(fetch('leijonat', B + 'helpers/getlevels?season=%d' % season) or b'[]')
    ids = [x['LevelID'] for x in lv if x['LevelName'].strip().lower() == 'nuorten sm-liiga']
    for lid in ids:
        for s in json.loads(fetch('leijonat', B + 'serie/helpers/getsubseries?season=%d&levelid=%d&districtid=0' % (season, lid))):
            fetch('leijonat', B + 'helpers/getgames?dwl=0&season=%d&subSerieId=%d&teamid=0&districtid=0&gamedays=3&dog=&levelid=-1' % (season, s['subSerieId']))
# 3. Latvia 2011-12: LHF games table (regular season) and play-off tab
fetch('lhf', 'https://www.lhf.lv/robots.txt')
fetch('lhf', 'https://www.lhf.lv/lv/turniri/latvijas-virsligas-hokeja-cempionats/2011-2012/speles')
fetch('lhf', 'https://www.lhf.lv/lv/turniri/latvijas-virsligas-hokeja-cempionats/2011-2012/616/speles')
# 4. Kazakhstan: shaiba.kz daily lists (see capture_shaiba.py)
subprocess.run([sys.executable, '-I', os.path.join(HERE, 'capture_shaiba.py')], check=True)
subprocess.run([sys.executable, '-I', os.path.join(HERE, 'capture_shaiba.py'), '2011-09-01', '2011-12-15'], check=True)
subprocess.run([sys.executable, '-I', os.path.join(HERE, 'capture_shaiba.py'), '2025-10-01', '2025-10-31'], check=True)
# 5. Cross-check and evidence pages
for u in ['https://www.hockeyarchives.info/Kazakhstan2012.htm', 'https://www.hockeyarchives.info/Kazakhstan2013.htm',
          'https://www.hockeyarchives.info/Lettonie2012.htm', 'https://www.hockeyarchives.info/Finlande2012.htm']:
    fetch('hockeyarchives', u)
fetch('inform_kz', 'https://www.inform.kz/ru/kazahstanskaya-federaciya-hokkeya-predstavila-molodezhnuyu-i-zhenskuyu-hokkeynye-ligi_a3680207')
fetch('inform_kz', 'https://www.inform.kz/ru/v-kazahstane-poyavitsya-molodezhnaya-hokkeynaya-liga_a2667476')
fetch('wiki_en', 'https://en.wikipedia.org/wiki/2011%E2%80%9312_Kazakhstan_Hockey_Championship')
fetch('wiki_en', 'https://en.wikipedia.org/wiki/2012%E2%80%9313_Kazakhstan_Hockey_Championship')
print('capture done')
