"""soccer_r5 normaliser: raw -> matches.csv (deterministic). Run: python3 -I normalize.py
Sources:
  sport5      Israel U19 Elite Division (Ligat Ha'Al Noar), sport5.co.il AJAX HTML popups (all rounds, all teams per stage).
              Score cell is written guest:host (Hebrew order) - verified 144/144 against one.co.il explicit home/away scores.
  ligamx      Mexico Liga Premier de Ascenso (third tier, renamed Liga Premier Serie A in June 2017), official FMF/Liga MX
              match reports ligamx.net/cancha/informeArbitral/<id>; ids classified in ligamx_lpa_ids.csv (see NOTES.md).
"""
import csv, gzip, html, json, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/soccer_r5')
RAW = os.path.join(PRIV, 'raw')
LO, HI = '2011-12-16', '2026-12-15'
HE_EN = {"בית''ר טוברוק": 'Beitar Tubruk', "בית''ר ירושלים": 'Beitar Jerusalem', 'בני יהודה': 'Bnei Yehuda', 'בני סכנין': 'Bnei Sakhnin',
  'הפועל אשקלון': 'Hapoel Ashkelon', 'הפועל באר שבע': "Hapoel Be'er Sheva", 'הפועל חדרה': 'Hapoel Hadera', 'הפועל קונפינו חדרה': 'Hapoel Hadera',
  'הפועל חיפה': 'Hapoel Haifa', 'הפועל ירושלים': 'Hapoel Jerusalem', 'הפועל ירושלים סמי מלכה': 'Hapoel Jerusalem', 'הפועל כפר סבא': 'Hapoel Kfar Saba',
  'הפועל נוף הגליל': 'Hapoel Nof HaGalil', 'הפועל ניר רמת השרון': 'Hapoel Ramat HaSharon', 'הפועל רמת השרון': 'Hapoel Ramat HaSharon',
  'הפועל עכו': 'Hapoel Acre', 'הפועל פתח תקווה': 'Hapoel Petah Tikva', 'הפועל קרית שמונה': 'Hapoel Kiryat Shmona',
  'הפועל ראשון לציון': 'Hapoel Rishon LeZion', "הפועל ראשל''צ": 'Hapoel Rishon LeZion', 'הפועל רמת גן': 'Hapoel Ramat Gan',
  'הפועל רעננה': "Hapoel Ra'anana", 'הפועל תל אביב': 'Hapoel Tel Aviv', 'מ.ס. אשדוד': 'MS Ashdod', "מכבי ''רימקס'' נתניה": 'Maccabi Netanya',
  'מכבי נתניה': 'Maccabi Netanya', 'מכבי הרצליה': 'Maccabi Herzliya', 'מכבי חיפה': 'Maccabi Haifa', 'מכבי פתח תקווה': 'Maccabi Petah Tikva',
  'מכבי תל אביב': 'Maccabi Tel Aviv', 'סקציה נס ציונה': 'Sektzia Ness Ziona', 'עירוני נשר': 'Ironi Nesher'}
S5_SEASONS = {'4894':'2026-27','4858':'2025-26','4790':'2024-25','4740':'2023-24','4697':'2022-23','4650':'2021-22','4592':'2020-21','4552':'2019-20',
  '3519':'2018-19','2479':'2017-18','1451':'2016-17','422':'2015-16','384':'2014-15','351':'2013-14','299':'2012-13','257':'2011-12'}
def sport5_games(path):
    t = open(path, encoding='utf-8', errors='replace').read()
    i_future = t.find('rptCycleGames_')  # future-games repeater (unplayed), if present
    out = []
    for m in re.finditer(r'id="([A-Za-z]*)_rpt(\w*?)CycleGames_ancHostTeam_(\d+)">([^<]*)</a>\s*-\s*<a id="[^"]*ancGuestTeam_\d+">([^<]*)</a></td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>', t):
        out.append(dict(rep=m.group(2), idx=m.group(3), host=html.unescape(m.group(4)).strip(), guest=html.unescape(m.group(5)).strip(),
                        score=m.group(6).strip(), date=m.group(7).strip()))
    return out
def israel():
    rows = []
    stages = json.load(open(os.path.join(RAW, 'sport5', 'stages.json')))
    for sid, lsl in stages.items():
        seen = set()
        for ls in lsl:
            for g in sport5_games(os.path.join(RAW, 'sport5', f'popup_{ls}_0_0.html')):
                if g['rep'] != 'Played': continue
                sm = re.fullmatch(r'(\d+):(\d+)', g['score'])
                dm = re.fullmatch(r'(\d\d)\.(\d\d)\.(\d\d)', g['date'])
                if not sm or not dm: continue
                date = f'20{dm.group(3)}-{dm.group(2)}-{dm.group(1)}'
                k = (date, g['host'], g['guest'])
                if k in seen: continue
                seen.add(k)
                if not (LO <= date <= HI): continue
                hs, as_ = int(sm.group(2)), int(sm.group(1))   # cell is guest:host
                rows.append(['Soccer/Israel U19 Elite Division', 'Soccer', S5_SEASONS[sid], date, HE_EN[g['host']] + ' U19', HE_EN[g['guest']] + ' U19',
                             hs, as_, 0, 'LEAGUE', 'FT_90', 'sport5',
                             f'sport5 season={sid} LSnum={ls} row={g["idx"]} | host={g["host"]} guest={g["guest"]} cell={g["score"]} (guest:host)'])
    return rows
def ligamx():
    sys.path.insert(0, HERE)
    import ligamx_lib as L
    rows = []
    ids = list(csv.DictReader(open(os.path.join(HERE, 'ligamx_lpa_ids.csv'))))
    for r in ids:
        f = os.path.join(RAW, 'ligamx_informe', f'{r["id"]}.html.gz')
        p = L.parse(gzip.open(f, 'rt', encoding='utf-8', errors='replace').read())
        sm = re.fullmatch(r'(\d+)\s*-\s*(\d+)', p['score'])
        if not sm or p['status'] not in ('Marcador Oficial', 'Marcador Final'): continue
        if not (LO <= p['date'] <= '2016-12-31'): continue   # this agent's Mexico rows are 2011-2016 (2017+ filled by earlier passes)
        ind = p['ind']; liguilla = 'Liguilla' in p['title']
        stage = ('PLAYOFF_' + ind) if liguilla else 'REG'
        endpoint = 'UNKNOWN_ET' if (liguilla and re.match(r'F[A-Z]?-?V|FV', ind)) else 'FT_90'   # final second legs may include extra time
        m = re.search(r'(Apertura|Clausura) / Temporada (\d{4}-\d{4})', p['title'])
        season = f'{m.group(2)} {m.group(1)}' if m else p['title']
        rows.append(['Soccer/Mexico Liga Premier Serie A', 'Soccer', season, p['date'], p['home'], p['away'], int(sm.group(1)), int(sm.group(2)),
                     0, stage, endpoint, 'ligamx', f'informeArbitral/{r["id"]} | {p["title"]} | {ind} | {p["status"]} | club_ids={p["home_id"]}-{p["away_id"]}'])
    return rows
if __name__ == '__main__':
    rows = israel() + ligamx()
    rows.sort(key=lambda r: (r[0], r[3], r[4], r[5]))
    with open(os.path.join(PRIV, 'matches.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow('scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref'.split(','))
        w.writerows(rows)
    print(collections.Counter((r[0], r[3][:4]) for r in rows))
