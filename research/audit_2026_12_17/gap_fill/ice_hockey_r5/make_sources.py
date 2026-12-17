#!/usr/bin/env python3
"""Summarise raw/receipts.csv into sources.csv (one line per source_id, aggregated bytes; per-file hashes stay in receipts)."""
import os, csv, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r5/raw')
META = {
 'jas_ligasy': ('Jastar Hokei Ligasy (official league site, Kazakhstan Hockey Federation)', 'https://jas.ligasy.kz/ru/schedule/<tournament>', 'TERMS_OF_SITE', 'original', 'season schedule pages, one per season 2020-21..2026-27; robots allows (Disallow /admin only)'),
 'leijonat': ('Finnish Ice Hockey Association results service', 'https://tulospalvelu.leijonat.fi/helpers/getgames?season=..&subSerieId=..', 'TERMS_OF_SITE', 'original', 'public JSON the site itself calls (no key); seasons 2013-14..2017-18; robots.txt not served (404)'),
 'lhf': ('Latvian Ice Hockey Federation', 'https://www.lhf.lv/lv/turniri/latvijas-virsligas-hokeja-cempionats/2011-2012/speles', 'TERMS_OF_SITE (republication must link lhf.lv)', 'original', 'games table of the 2011-12 Virsliga regular season; one club name blank at source'),
 'shaiba': ('Shaiba.kz (Kazakh hockey news/results site)', 'https://shaiba.kz/proligasy/ajax_get_games_by_date (POST date=YYYY-MM-DD)', 'TERMS_OF_SITE', 'secondary', 'the same POST the site matches page makes, with the standard X-Requested-With header jQuery sends (without it the route answers 404); no key or token; robots does not disallow it'),
 'hockeyarchives': ('hockeyarchives.info (season summaries)', 'https://www.hockeyarchives.info/Kazakhstan2012.htm etc.', 'NONE_STATED', 'secondary', 'cross-check only (standings and playoff lists); no rows admitted'),
 'wiki_en': ('English Wikipedia', 'https://en.wikipedia.org/wiki/2011-12_Kazakhstan_Hockey_Championship', 'CC BY-SA 4.0', 'secondary', 'evidence only (standings, no dated games)'),
 'wiki_ru': ('Russian Wikipedia', 'ru.wikipedia.org season page 2011/2012', 'CC BY-SA 4.0', 'secondary', 'evidence only (no dated games); ru.wikipedia API answered 429 rate-limit, not retried'),
 'inform_kz': ('Kazinform news agency', 'https://www.inform.kz/ru/...a3680207 and ...a2667476', 'TERMS_OF_SITE', 'secondary', 'evidence for when Jastar Hokei Ligasy started (Aug 2020 naming; Jun 2014 plan for a youth league)'),
 'pro_ligasy': ('Pro Hokei Ligasy official site', 'https://pro.ligasy.kz/ru/schedule', 'TERMS_OF_SITE', 'original', 'evidence only: tournament list starts 2020-21, so no 2011-12 data'),
 'icehockey_kz': ('Kazakhstan Hockey Federation', 'https://www.icehockey.kz/calendar/', 'TERMS_OF_SITE', 'original', 'evidence only: calendar holds children/youth tournaments of the current season, nothing for 2011-12'),
 'r_hockey': ('r-hockey.ru', 'https://r-hockey.ru/', 'TERMS_OF_SITE', 'secondary', 'probe only: amateur tournaments, nothing used'),
 'leijonat_fi': ('leijonat.fi', 'https://www.leijonat.fi/', 'TERMS_OF_SITE', 'original', 'news archive answers 403 - stopped'),
 'sportexpress': ('sport-express.ru', 'https://www.sport-express.ru/hockey/L/', 'TERMS_OF_SITE', 'secondary', 'answers 403 - stopped'),
 'shaiba_probe': ('Shaiba.kz', 'same endpoint', 'TERMS_OF_SITE', 'secondary', 'probe of 7 dates 2014-2020 to see whether youth games are listed (they are not before 2020)'),
 'tilastopalvelu': ('tilastopalvelu.fi', 'http://www.tilastopalvelu.fi/', '', '', 'no response (host dead)'),
}
agg = collections.OrderedDict()
for r in csv.DictReader(open(os.path.join(RAW, 'receipts.csv'))):
    a = agg.setdefault(r['source_id'], {'n': 0, 'ok': 0, 'bytes': 0, 'h': hashlib.sha256(), 'first': r['retrieved_utc'], 'last': r['retrieved_utc'], 'codes': collections.Counter()})
    a['n'] += 1; a['codes'][r['status']] += 1; a['last'] = r['retrieved_utc']
    if r['status'] == '200': a['ok'] += 1; a['bytes'] += int(r['bytes']); a['h'].update(r['sha256'].encode())
with open(os.path.join(HERE, 'sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence', 'source_type', 'notes'])
    for sid, a in agg.items():
        m = META.get(sid, (sid, '', '', '', ''))
        w.writerow([sid, m[0], m[1], '', 'raw/%s/ (%d files cached; per-file sha256 in raw/receipts.csv)' % (sid, a['ok']), a['bytes'],
                    'sha256-of-file-hashes:' + a['h'].hexdigest(), '%s..%s' % (a['first'], a['last']), m[2], m[3],
                    m[4] + ' | http status counts: ' + ' '.join('%s=%d' % kv for kv in sorted(a['codes'].items()))])
print('ok')
