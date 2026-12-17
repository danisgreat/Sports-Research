"""soccer_r5 capture (re-runnable; every response is cached under ~/sports_private_data/audit_20261217/gap_fill/soccer_r5/raw/,
nothing is fetched twice). Plain User-Agent 'sports-research-gapfill/1.0', sequential, >= 1 s between requests per host.
Steps
 1. Israel U19 Elite Division: capture_sport5.py (sport5.co.il public AJAX fragments the league page itself calls).
    one.co.il /api/league/721 and /api/league/721/all-rounds (current season only; used as cross-check).
 2. Mexico Liga Premier de Ascenso (Serie A predecessor) 2011-2016: ligamx_lib.fetch(id) for official match reports
    https://ligamx.net/cancha/informeArbitral/<id>. Id lists: (a) every report id cited in the en.wikipedia
    '20xx-yy Liga Premier de Ascenso season' pages (liguilla boxes), (b) an id-space survey (step 250, then step 50,
    40000-81000), (c) contiguous id ranges / neighbourhood expansion around regular-season LPA hits (see NOTES.md).
    The ws/ JSON service behind the site needs a hash token embedded in the page script, so it is NOT used.
 3. Evidence pages: rsssf.org bhutan2011/2012/champ, mex2012-2017; en.wikipedia 2011 Bhutan A-Division, Drukpol FC,
    Yeedzin FC, Bhutan Super League, Liga Premier de Mexico and the six LPA season pages (HTML + action=raw wikitext).
Usage: python3 -I capture.py [ranges...]   e.g.  python3 -I capture.py 47900:49260:1
"""
import os, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r5/raw')
UA = 'sports-research-gapfill/1.0'
PAGES = {
 'rsssf/bhutan2011.html': 'https://www.rsssf.org/tablesb/bhutan2011.html',
 'rsssf/bhutan2012.html': 'https://www.rsssf.org/tablesb/bhutan2012.html',
 'rsssf/bhutanchamp.html': 'https://www.rsssf.org/tablesb/bhutanchamp.html',
 'wiki_en/Bhutan_2011_A-Division.html': 'https://en.wikipedia.org/wiki/2011_Bhutan_A-Division',
 'wiki_en/Drukpol_FC.html': 'https://en.wikipedia.org/wiki/Drukpol_FC',
 'wiki_en/Yeedzin_FC.html': 'https://en.wikipedia.org/wiki/Yeedzin_FC',
 'wiki_en/Bhutan_Super_League.html': 'https://en.wikipedia.org/wiki/Bhutan_Super_League',
 'wiki_en/Liga_Premier_de_Mexico.html': 'https://en.wikipedia.org/wiki/Liga_Premier_de_M%C3%A9xico',
 'one_api/league721.json': 'https://www.one.co.il/api/league/721',
 'one_api/league721_allrounds.json': 'https://www.one.co.il/api/league/721/all-rounds',
}
for y in range(2012, 2018): PAGES[f'rsssf/mex{y}.html'] = f'https://www.rsssf.org/tablesm/mex{y}.html'
for s in ['2011–12', '2012–13', '2013–14', '2014–15', '2015–16', '2016–17']:
    q = urllib.parse.quote(f'{s}_Liga_Premier_de_Ascenso_season')
    PAGES[f'wiki_en_raw/LPA_{s}.wiki'] = f'https://en.wikipedia.org/w/index.php?title={q}&action=raw'
def get(rel, url):
    f = os.path.join(RAW, rel); os.makedirs(os.path.dirname(f), exist_ok=True)
    if os.path.exists(f) and os.path.getsize(f) > 0: return
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r: open(f, 'wb').write(r.read())
if __name__ == '__main__':
    import urllib.parse
    for rel, url in PAGES.items(): get(rel, url)
    subprocess.run([sys.executable, '-I', os.path.join(HERE, 'capture_sport5.py')], check=True)
    sys.path.insert(0, HERE); import ligamx_lib as L, csv
    ids = [int(r['id']) for r in csv.DictReader(open(os.path.join(HERE, 'ligamx_lpa_ids.csv')))]
    for a in sys.argv[1:]:
        lo, hi, st = map(int, a.split(':')); ids += list(range(lo, hi, st))
    for pid in sorted(set(ids)): L.fetch(pid)
