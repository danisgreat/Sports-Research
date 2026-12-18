"""Writes sources.csv for basketball_r6 from the private raw cache. Run: python3 -I make_sources.py"""
import csv, os, hashlib, datetime, glob
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r6/raw')
def info(p):
    b = open(p, 'rb').read()
    return len(b), hashlib.sha256(b).hexdigest(), datetime.datetime.fromtimestamp(os.path.getmtime(p), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
used = {}
for fn, sub in (('sv_annotations.csv', 'svnews/colatino_posts'), ('dz_annotations.csv', 'dznews/ap_posts'), ('cn_annotations.csv', 'china/articles')):
    for r in csv.DictReader(open(os.path.join(HERE, fn), encoding='utf-8')):
        ext = '.html' if 'china' in sub else '.json'
        used.setdefault(sub, set()).add(r['post_id'] + ext)
        for tok in (r.get('date_phrase', '') + ' ' + r.get('home_basis', r.get('basis', ''))).split():
            t = tok.strip('(),;:\'"')
            if t.isdigit() and len(t) in (5, 6, 7) and os.path.exists(os.path.join(RAW, sub, t + ext)):
                used[sub].add(t + ext)
rows = []
META = {
 'svnews/colatino_posts': ('colatino', 'Diario Co Latino (El Salvador daily)', 'https://www.diariocolatino.com/wp-json/wp/v2/posts/<id>', 'TERMS_OF_SITE', 'secondary', 'public WordPress JSON; match reports on the Liga Mayor de Baloncesto 2015-2018; rows hand-annotated in sv_annotations.csv'),
 'dznews/ap_posts': ('algeriepatriotique', 'Algérie Patriotique (relays APS dispatches)', 'https://www.algeriepatriotique.com/wp-json/wp/v2/posts/<id>', 'TERMS_OF_SITE', 'secondary', 'public WordPress JSON; Super-Division 2011-12 round results lists (home side first) and programmes; rows in dz_annotations.csv'),
 'china/articles': ('chinanews', 'China News Service (chinanews.com.cn)', 'https://www.chinanews.com.cn/ty/2015/<mm-dd>/<id>.shtml', 'TERMS_OF_SITE', 'secondary', 'NBL 2015 match reports found via the daily scroll index; rows in cn_annotations.csv'),
}
for sub, files in sorted(used.items()):
    sid, prov, url, lic, st, note = META[sub]
    for f in sorted(files):
        p = os.path.join(RAW, sub, f)
        n, h, t = info(p)
        rows.append([sid, prov, url.replace('<id>', f.split('.')[0]), '', f'raw/{sub}/{f}', n, h, t, lic, st, note])
PROBES = [
 ('scores24_probe', 'scores24.live', 'scores24/*standings*.html', 'TERMS_OF_SITE', 'secondary', 'robots_overridden_by_owner_2026-12-17; season lists only (Finland 1 Division from 24/25, China NBL from 2025, El Salvador LMB 2021-2024, Algeria none); no rows used; odds never read'),
 ('statshub_probe', 'statshub.sportradar.com', 'statshub/*.html', 'TERMS_OF_SITE', 'secondary', 'Finland 1 Division tournament 35416; season list not server-rendered; no rows used'),
 ('s365_probe', 'webws.365scores.com', 's365/*.json', 'TERMS_OF_SITE', 'secondary', 'competition list; El Salvador Liga Mayor seasons start ~2023; women friendlies none in Dec 2011; no rows used'),
 ('fiwiki', 'fi.wikipedia.org', 'fiwiki/*.wiki', 'CC BY-SA 4.0', 'secondary', 'evidence for the I-divisioona A/B split from 2012-13; no rows'),
 ('enwiki_lmb', 'en.wikipedia.org', 'enwiki/LMB.wiki', 'CC BY-SA 4.0', 'secondary', 'LMB titles list used for the finals consistency check; no rows'),
 ('lapagina_probe', 'lapagina.com.sv', 'svnews/lapagina_posts/*.json', 'TERMS_OF_SITE', 'secondary', 'LMB 2019 semifinal/final reports: no explicit game day (or no home side); no rows'),
 ('chinanews_scroll', 'chinanews.com.cn', 'china/chinanews_scroll/scroll_2015-0[7-9]-*.html', 'TERMS_OF_SITE', 'secondary', 'daily scroll index used to find NBL 2015 reports (all days 2015-04-20..2015-10-10 cached; 2015-07-03 answered 404)'),
 ('scoutbasketball_probe', 'scoutbasketball.com', 'scoutbb/*.html', 'TERMS_OF_SITE', 'secondary', "'Finland Division A (2nd div)' seasons 2007-08 onward list rosters only, 'No games recorded'; no rows"),
 ('bbstat_probe', 'bbstat.kapsi.fi', 'bbstat/*.html', 'NONE_STATED', 'secondary', 'Finnish regional lower divisions only (no I-divisioona A); no rows'),
]
for sid, prov, pat, lic, st, note in PROBES:
    fs = sorted(glob.glob(os.path.join(RAW, pat)))
    tot = sum(os.path.getsize(f) for f in fs)
    rows.append([sid, prov, prov, '', f'raw/{pat} ({len(fs)} files)', tot, '', '', lic, st, note])
with open(os.path.join(HERE, 'sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence', 'source_type', 'notes']); w.writerows(rows)
print(len(rows), 'source rows')
