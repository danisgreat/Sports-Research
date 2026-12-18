#!/usr/bin/env python3
"""Writes sources.csv from the raw cache (aggregate bytes and a sha256 over the sorted per-file sha256 list). Run: python3 -I make_sources.py"""
import os, hashlib, csv, glob
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5/raw')
HERE = os.path.dirname(os.path.abspath(__file__))
META = {
 'cba_datahub': ('Chinese Basketball Association (cba.net.cn datahub JSON)', 'https://www.cba.net.cn/datahub/cbamatch/games/matchschedules?competitionId=58&seasonId=<id>&phaseId=<id>&roundId=&teamId=', 'TERMS_OF_SITE', 'original',
                 'Official federation site; seasons 2020..2026-27 listed by its own season menu; plain unsigned GETs the page itself makes; no robots.txt (404 page). Status 4/3/1-ended = finished.'),
 'genius_fabb': ('Algerian Basketball Federation (FABB) stats hosted by Genius Sports', 'https://hosted.dcd.shared.geniussports.com/FABB/en/competition/{41620,49813}/schedule?...&roundNumber=-1', 'TERMS_OF_SITE', 'original',
                 'Official FABB schedule/results for 2025-26 and 2026-27 only (competition menu lists nothing older). Plain HTML; the headless browser is refused (CloudFront 403) and was not used.'),
 'wikipedia_en': ('English Wikipedia', 'https://en.wikipedia.org/wiki/<season>_Algerian_Basketball_Championship (+ LMB / Liga Superior pages for evidence)', 'CC BY-SA 4.0', 'secondary',
                  'Algerian season pages 2011-12..2014-15, 2017-18, 2023-24..2026-27 (2015-16, 2016-17, 2018-19..2022-23 do not exist: 404). Matrix cells give day+month; year from the season.'),
 'wikipedia_zh': ('Chinese Wikipedia', 'https://zh.wikipedia.org/wiki/<year>年全国男子篮球联赛', 'CC BY-SA 4.0', 'secondary',
                  'NBL season pages exist for 2011-2016 only; game tables in 2011-2014; 2015-2016 pages hold only playoff brackets (series scores).'),
 'radioalgerie': ('Radio Algerienne / APS (news.radioalgerie.dz)', 'https://news.radioalgerie.dz/fr/blog/tags/super-division (7 listing pages, 74 articles)', 'TERMS_OF_SITE', 'secondary',
                  'Matchday reports Dec 2021-Jun 2024 and Jun 2026. Only rows whose playing day is stated are kept (see news_extract.py).'),
 'algerie360': ('Algerie360 (APS reports), WordPress public JSON', 'https://www.algerie360.com/wp-json/wp/v2/posts/<id>', 'TERMS_OF_SITE', 'secondary', 'Selected matchday reports 2015-2019.'),
 'china_news': ('Sina Sports / Sohu (NBL official account recaps)', 'sports.sina.cn, sports.sina.com.cn, sports.sohu.com, www.sohu.com/a/*_461606', 'TERMS_OF_SITE', 'secondary',
                'Round recaps with explicit dates for 2016-2019.'),
 'elsalvador_news': ('Salvadoran press: lapagina.com.sv, elsalvador.com (WordPress JSON), diario.elmundo.sv', 'see source_ref', 'TERMS_OF_SITE', 'secondary',
                     'Single-game reports 2021-2026 with explicit day and home side.'),
 'latinbasket': ('Latinbasket (Eurobasket network)', 'https://www.latinbasket.com/El-Salvador/games-schedule.aspx?...', 'TERMS_OF_SITE', 'NOT_USED',
                 'Schedule text (dates/teams) is deliberately font-obfuscated (class "enc"); box scores need a subscription. Treated as a technical barrier: nothing decoded, no rows.'),
 'cba_net': ('cba.net.cn NBL pages', 'https://www.cba.net.cn/nblsy/index.jhtml?...', 'TERMS_OF_SITE', 'NOT_USED', 'Page shells only (data comes from cba_datahub).'),
 'thesports': ('the-sports.org', 'https://www.the-sports.org/', 'TERMS_OF_SITE', 'NOT_USED', 'Probed: no Algerian/Salvadoran/Chinese NBL league pages found.'),
}
rows = []
for sid, (prov, url, lic, typ, notes) in META.items():
    files = sorted(glob.glob(os.path.join(RAW, sid, '*')))
    hs = [hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in files]
    tot = sum(os.path.getsize(f) for f in files)
    rows.append([sid, prov, url, 'n/a (web pages, retrieved 2026-12-17)', f'raw/{sid}/ ({len(files)} files)', tot,
                 hashlib.sha256('\n'.join(hs).encode()).hexdigest(), '2026-12-17', lic, typ, notes])
with open(os.path.join(HERE, 'sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence', 'source_type', 'notes']); w.writerows(rows)
print(len(rows))
