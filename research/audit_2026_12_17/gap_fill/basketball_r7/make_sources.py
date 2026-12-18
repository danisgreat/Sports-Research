#!/usr/bin/env python3
"""Build sources.csv from raw/receipts.csv (bytes and a combined sha256 per source over the sorted per-file sha256s)."""
import csv, hashlib, os, collections
P = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r7/')
rec = list(csv.DictReader(open(P + 'raw/receipts.csv')))
META = {
 'pena': ('Finnish Basketball Federation (Koripalloliitto) statistics service, via basket.fi public REST proxy',
          'https://basket.fi/wp-json/basket/v1/pena-api/api/v1/competitions/{comp}/seasons[/{season_public_id}/games|standings]',
          'TERMS_OF_SITE', 'original',
          'Official federation results (Genius Sports/FIBA Organizer history, picked_source=genius for 2001-02..2023-24). Same calls the site\'s own Tulokset widget makes; no key or token. robots.txt (Yoast) allows all for *. Admitted rows: I divisioona A 2012-2019.'),
 'bfi_wp': ('basket.fi WordPress REST (federation news, category 11 Miesten I divisioona A)',
            'https://basket.fi/wp-json/wp/v2/posts?categories=11&after=2011-12-01&before=2020-07-01', 'TERMS_OF_SITE', 'original',
            'Cross-check only (score mentions in federation match reports). No rows admitted.'),
 'urheilusuomi': ('UrheiluSuomi.com (Finnish local sports news network) team schedule pages and Dec 2011 articles',
                  'https://www.urheilusuomi.com/otteluohjelma.asp?joukkueid=1571..1584&kausiid=168 ; artikkeli.asp?id=12700..12930',
                  'NONE_STATED', 'secondary',
                  'robots.txt allows these paths. 14 of 16 Nuorten SM-liiga 2011-12 A-nuoret teams have a full schedule+results page (SaiPa A and Sport A have none found). Admitted rows: U20 SM-sarja 16-18 Dec 2011.'),
 'arquivo': ('arquivo.pt (Portuguese web archive) capture of leijonat.fi item 5240 (3 Jan 2012)',
             'https://arquivo.pt/wayback/20241102011901id_/https://www.leijonat.fi/index.php/sarjat/nuorten-sm-liiga/kausi-2011-12/item/5240-nuorten-sm-joulukuun-pelaajat-oulusta',
             'NONE_STATED', 'archive',
             'Corroboration only (Kärpät A December 2011: 7 games, last 5 won, next game Wed 4 Jan in Kuopio). Earlier 503 answers are in receipts; the page was fetched once successfully. CDX listings for basket.fi and leijonat.fi saved in raw/arquivo/.'),
}
out = []
for s, L in collections.OrderedDict((k, [x for x in rec if x['source_id'] == k]) for k in META).items():
    ok = [x for x in L if x['status'] == '200']
    h = hashlib.sha256(''.join(sorted(x['sha256'] for x in ok)).encode()).hexdigest() if ok else ''
    m = META[s]
    out.append([s, m[0], m[1], 'n/a', f'raw/{s}/ ({len(ok)} files)', sum(int(x['bytes']) for x in ok), h,
                max(x['retrieved_utc'] for x in L) if L else '2026-12-17T19:58:00Z', m[2], m[3], m[4]])
with open('sources.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['source_id', 'provider', 'repo_or_url', 'commit_or_tag', 'file', 'bytes', 'sha256', 'retrieved_utc', 'licence', 'source_type', 'notes']); w.writerows(out)
print(len(out))
