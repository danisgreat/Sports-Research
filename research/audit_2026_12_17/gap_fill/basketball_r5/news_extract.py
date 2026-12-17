#!/usr/bin/env python3
"""Builds news_rows_radioalgerie.csv from cached Radio Algerie articles using hand-checked date annotations.
Only rows whose playing day is stated in the article (e.g. 'disputee mardi dernier', 'ce vendredi') are kept;
the date = that weekday counted back from the article's publication date (both printed on the page).
Scores and team order come from the article's 'Resultats' list (home team first, as the federation lists it),
or, for neutral-venue tournament games, from the sentence/programme cited in NOTE.  Run: python3 -I news_extract.py"""
import re, html, os, json, hashlib, csv
PRIV = os.path.expanduser('~/sports_private_data/audit_20261217/gap_fill/basketball_r5')
RAW = os.path.join(PRIV, 'raw')
RES = re.compile(r"([A-ZÉ][\w'’\.\- éèïÉ]{2,40}?)\s+-\s+([A-ZÉ][\w'’\.\- éèïÉ]{2,40}?)\s+(\d{2,3})\s*-\s*(\d{2,3})")
# node: (season, {date: [indices into the Resultats list] | 'all'}, excluded indices with reason, phrase)
ANN = {
 2007: ('2021-22', {'2021-12-03': [0, 2, 4, 6], '2021-12-04': [3, 5, 7]}, {}, "1st round results reported 'ce week-end' (pub Sat 04/12/2021); Friday/Saturday split from the day-by-day programme in node 1943 (pub Thu 02/12/2021); schedule-based day, no postponement reported"),
 5666: ('2021-22', {'2022-03-01': 'all'}, {}, "9e journee 'disputee mardi dernier' (pub Thu 03/03/2022)"),
 5764: ('2021-22', {'2022-03-05': 'all'}, {}, "'a pris fin ce samedi avec le deroulement de la 10e journee' (pub Sat 05/03/2022)"),
 6885: ('2021-22', {'2022-03-26': [0]}, {}, "CSC-WOB 'samedi' (pub Sun 27/03/2022)"),
 7036: ('2021-22', {'2022-03-29': 'all'}, {}, "'disputee mardi' (pub Wed 30/03/2022)"),
 7189: ('2021-22', {'2022-04-02': 'all'}, {}, "'disputee samedi soir' (pub Sun 03/04/2022)"),
 7425: ('2021-22', {'2022-04-07': 'all'}, {}, "'jeudi soir' (pub Fri 08/04/2022 16:20); node 7515 says 'vendredi soir' -> conflicts.csv"),
 7515: ('2021-22', {'2022-04-09': [5]}, {}, "OMSM-CSC 'samedi soir' (pub Sun 10/04/2022)"),
 7840: ('2021-22', {'2022-04-15': [0, 1, 3, 4], '2022-04-16': [2, 5]}, {}, "node 7809/7840: first part of round 'vendredi' (NBS-TRAD 'vendredi soir'), PSE-MCA and CSC-RCB 'samedi soir'"),
 8411: ('2021-22', {'2022-04-27': [2, 5], '2022-04-26': [0, 1, 4]}, {3: 'TEXT_SAYS_77-64_LIST_SAYS_74-66'}, "MCA-NAHD and WOB-CSC 'mercredi', others 'mardi soir' (pub Thu 28/04/2022)"),
 8758: ('2021-22', {'2022-05-06': 'all'}, {}, "'disputee vendredi' (pub Sat 07/05/2022)"),
 9113: ('2021-22', {'2022-05-12': [3]}, {}, "USMB-CSC 'jeudi' (pub Fri 13/05/2022)"),
 16409: ('2022-23', {'2022-10-25': 'ABS'}, {}, "AB Skikda-PS El Eulma (46-78) 'ce mardi' (pub Tue 25/10/2022)"),
 16914: ('2022-23', {'2022-11-05': [3]}, {}, "NBS-MCA 'ce samedi' (pub Sat 05/11/2022)"),
 18196: ('2022-23', {'2022-12-02': 'all'}, {}, "MCA-CRBDB 'ce vendredi', 'l'autre derby du jour', round ends 'ce samedi' with CRBS-USMA (pub Fri 02/12/2022)"),
 18765: ('2022-23', {'2022-12-13': 'MANUAL'}, {}, "CRBS-CRBDB 59-65 'ce mardi' (pub Tue 13/12/2022)"),
 18867: ('2022-23', {'2022-12-15': 'MANUAL'}, {}, "USMB-OMSM 87-70 'ce jeudi' (pub Thu 15/12/2022)"),
 19545: ('2022-23', {'2022-12-29': [0], '2022-12-30': [3, 4, 5, 6, 7]}, {1: 'TEXT_SAYS_106-64_LIST_SAYS_46-106'}, "round 'disputee vendredi', CRBS-NBS 'jeudi' (pub Sat 31/12/2022)"),
 19821: ('2022-23', {'2023-01-06': 'all'}, {4: 'LIST_SAYS_105-57_TEXT_SAYS_FORFEIT_00-20'}, "'jouee vendredi' (pub Sat 07/01/2023)"),
 23396: ('2022-23', {'2023-03-18': [0, 1, 2, 3, 4, 5, 6]}, {7: 'SCORE_33-04_NOT_A_GAME_RESULT'}, "18e journee 'a pris fin ce samedi' (pub Sat 18/03/2023)"),
}
MANUAL = {  # neutral-venue tournaments and single-game reports: (node, date, home, away, hs, as, season, stage, neutral, note)
 'na': [
  (18230, '2022-12-03', 'CR Béni Saf', 'USM Alger', 30, 63, '2022-23', 'REG', '', "'ce samedi' (pub Sat 03/12/2022)"),
  (18765, '2022-12-13', 'CR Béni Saf', 'CRB Dar Beida', 59, 65, '2022-23', 'REG', '', "'ce mardi' (pub Tue 13/12/2022)"),
  (18867, '2022-12-15', 'USM Blida', 'OMS Miliana', 87, 70, '2022-23', 'REG', '', "'ce jeudi' (pub Thu 15/12/2022)"),
  (16409, '2022-10-25', 'AB Skikda', 'PS El Eulma', 46, 78, '2022-23', 'REG', '', "'ce mardi' (pub Tue 25/10/2022)"),
  (10245, '2022-06-02', 'NB Staouéli', 'CSC Gué de Constantine', 58, 42, '2021-22', 'FINAL_TOURNAMENT', 1, "Tournoi des As Annaba, 'jouee jeudi' (pub Fri 03/06/2022); order as in programme"),
  (10245, '2022-06-02', 'MC Alger', 'WO Boufarik', 82, 72, '2021-22', 'FINAL_TOURNAMENT', 1, "Tournoi des As Annaba, 'jouee jeudi' (pub Fri 03/06/2022); order as in programme"),
  (10264, '2022-06-03', 'CSC Gué de Constantine', 'WO Boufarik', 69, 66, '2021-22', 'FINAL_TOURNAMENT', 1, "Tournoi des As Annaba, 'jouee ce vendredi' (pub Fri 03/06/2022 22:17); order as in programme"),
  (10264, '2022-06-03', 'NB Staouéli', 'MC Alger', 81, 74, '2021-22', 'FINAL_TOURNAMENT', 1, "Tournoi des As Annaba, 'jouee ce vendredi'; order as in programme"),
  (10288, '2022-06-04', 'WO Boufarik', 'NB Staouéli', 59, 64, '2021-22', 'FINAL_TOURNAMENT', 1, "Tournoi des As Annaba final day 'ce samedi' (pub Sat 04/06/2022); NBS won 64-59; order as in programme 'WO Boufarik - NB Staoueli'"),
  (27625, '2023-06-08', 'USM Alger', 'MC Alger', 68, 65, '2022-23', 'FINAL_TOURNAMENT', 1, "Tournoi des As Oran 'jeudi soir' (pub Fri 09/06/2023); order as reported"),
  (27625, '2023-06-08', 'WO Boufarik', 'NB Staouéli', 71, 67, '2022-23', 'FINAL_TOURNAMENT', 1, "Tournoi des As Oran 'jeudi soir' (pub Fri 09/06/2023); order as reported"),
  (27651, '2023-06-09', 'USM Alger', 'NB Staouéli', 74, 70, '2022-23', 'FINAL_TOURNAMENT', 1, "2e journee 'disputee vendredi' (pub Sat 10/06/2023); order as reported"),
  (27651, '2023-06-09', 'WO Boufarik', 'MC Alger', 73, 65, '2022-23', 'FINAL_TOURNAMENT', 1, "2e journee 'disputee vendredi' (pub Sat 10/06/2023); order as reported"),
  (27672, '2023-06-10', 'USM Alger', 'WO Boufarik', 62, 61, '2022-23', 'FINAL_TOURNAMENT', 1, "3e journee 'disputee samedi' (pub Sat 10/06/2023); order as reported"),
  (27672, '2023-06-10', 'MC Alger', 'NB Staouéli', 111, 104, '2022-23', 'FINAL_TOURNAMENT', 1, "'dans l'autre match dispute ce samedi' (pub Sat 10/06/2023); order as reported"),
 ]}
def body(n):
    u = f'https://news.radioalgerie.dz/fr/node/{n}'
    t = open(os.path.join(RAW, 'radioalgerie', hashlib.sha1(u.encode()).hexdigest() + '.html'), encoding='utf-8', errors='replace').read()
    t = re.sub(r'<script.*?</script>', '', t, flags=re.S); t = re.sub(r'<style.*?</style>', '', t, flags=re.S)
    s = html.unescape(re.sub(r'<[^>]+>', ' ', t)); s = re.sub(r'\s+', ' ', s)
    m = re.search(r'Basketball (\d\d/\d\d/\d{4} - \d\d:\d\d)', s); i = m.start() if m else 0
    return u, s[i:s.find('Radio Algérie Multimédia', i)]
out, conf = [], []
for n, (season, dmap, excl, note) in ANN.items():
    u, b = body(n)
    res = RES.findall(b)
    for date, idx in dmap.items():
        if idx in ('ABS', 'MANUAL'): continue
        for i in (range(len(res)) if idx == 'all' else idx):
            if i in excl: continue
            h, a, hs, as_ = res[i]
            out.append(dict(scope='Basketball/Algeria Super Division', season=season, date=date, home=h.strip(), away=a.strip(), home_score=int(hs), away_score=int(as_),
                            stage='PLAYOFF' if 'Play' in b[:300] else 'REG', endpoint='FINAL_INCL_OT', neutral='',
                            source_ref=f"{u} | list item {i} | date_basis=article_weekday:{note}"))
    for i, why in excl.items():
        conf.append([u, res[i], why])
for (n, date, h, a, hs, as_, season, stage, neu, note) in MANUAL['na']:
    out.append(dict(scope='Basketball/Algeria Super Division', season=season, date=date, home=h, away=a, home_score=hs, away_score=as_, stage=stage,
                    endpoint='FINAL_INCL_OT', neutral=neu, source_ref=f"https://news.radioalgerie.dz/fr/node/{n} | date_basis=article_weekday:{note}"))
with open(os.path.join(PRIV, 'news_rows_radioalgerie.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, ['scope', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'stage', 'endpoint', 'neutral', 'source_ref']); w.writeheader(); w.writerows(out)
print(len(out), 'rows;', 'internal conflicts:', conf)

# ---------------- algerie360.com (APS/press reports; WordPress public JSON of each article) ----------------
A360 = 'https://www.algerie360.com/wp-json/wp/v2/posts/{}?_fields=id,date,link,title,content'
S = 'Basketball/Algeria Super Division'
EXTRA = [  # (post id, date, home, away, hs, as, season, stage, neutral, note)
 (335291, '2015-10-31', 'WA Boufarik', 'COBB Oran', 66, 68, '2015-16', 'REG', '', "'ce samedi' (pub Sat 31/10/2015), COBBO won 'chez lui' at WAB after OT"),
 (335291, '2015-10-30', 'AB Skikda', 'NB Staouéli', 73, 75, '2015-16', 'REG', '', "'Vendredi' (pub Sat 31/10/2015), NBS won away at ABS"),
 (335291, '2015-10-31', 'OMS Miliana', 'CRB Dar Beida', 59, 76, '2015-16', 'REG', '', "'ce samedi', CRBDB won; score printed home-first (59-76)"),
 (335291, '2015-10-31', 'PS El-Eulma', 'NA Hussein-Dey', 61, 77, '2015-16', 'REG', '', "'ce samedi', NAHD won; score printed home-first (61-77)"),
 (342296, '2015-12-18', 'NB Staoueli', 'US Sétif', 72, 67, '2015-16', 'REG', '', "list 'Vendredi :' (pub Sat 19/12/2015)"),
 (342296, '2015-12-18', 'RC Constantine', 'CRB Dar Beida', 70, 92, '2015-16', 'REG', '', "list 'Vendredi :'"),
 (342296, '2015-12-18', 'O. Batna', 'IRBB Arréridj', 81, 78, '2015-16', 'REG', '', "list 'Vendredi :'"),
 (342296, '2015-12-18', 'AB Skikda', 'COBB Oran', 82, 77, '2015-16', 'REG', '', "list 'Vendredi :'"),
 (342296, '2015-12-18', 'OMS Miliana', 'GS Pétroliers', 58, 103, '2015-16', 'REG', '', "list 'Vendredi :'"),
 (342296, '2015-12-19', 'USM Blida', 'NA Hussein-Dey', 66, 71, '2015-16', 'REG', '', "'disputé samedi à Blida' (pub Sat 19/12/2015)"),
 (351370, '2016-03-04', 'GS Pétroliers', 'AB Skikda', 92, 58, '2015-16', 'REG', '', "'disputé vendredi à Hydra' (pub Fri 04/03/2016)"),
 (359961, '2016-05-21', 'GS Pétroliers', 'US Sétif', 68, 59, '2015-16', 'PLAYOFF', 1, "play-off tournament ended 'ce samedi 21 mai' at Hydra; order as reported"),
 (359961, '2016-05-21', 'CRB Dar Beida', 'IR Bordj Bou Arreridj', 83, 77, '2015-16', 'PLAYOFF', 1, "play-off tournament ended 'ce samedi 21 mai' at Hydra; order as reported"),
 (360391, '2016-05-24', 'CRB Dar Beida', 'GS Pétroliers', 65, 53, '2015-16', 'FINAL', '', "final 1st leg; post 359961 fixes 'acte 1 ... le 24 mai a la salle OMS de Dar El Beida', reported 25/05/2016"),
 (610066, '2016-12-27', 'GS Pétroliers', 'CS Gué de Constantine', 100, 60, '2016-17', 'REG', '', "'dispute mardi a Alger' (pub Wed 28/12/2016)"),
 (745889, '2019-01-05', 'NB Staouéli', 'O Batna', 81, 65, '2018-19', 'REG', '', "10e journee 'jouee samedi' (pub Sun 06/01/2019)"),
 (745889, '2019-01-05', 'GS Pétroliers', 'OS Bordj Bou Arréridj', 77, 53, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (745889, '2019-01-05', 'AB Skikda', 'USM Alger', 67, 68, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (745889, '2019-01-05', 'CRB Dar El Beida', 'NA Hussein Dey', 58, 75, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (745889, '2019-01-05', 'OMS Miliana', 'CSMBB Ouargla', 63, 41, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (745889, '2019-01-05', 'US Sétif', 'IR Bordj Bou Arréridj', 70, 74, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (745889, '2019-01-05', 'WO Boufarik', 'USM Blida', 100, 61, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (745889, '2019-01-05', 'Rouiba CB', 'PS El Eulma', 63, 74, '2018-19', 'REG', '', "10e journee 'jouee samedi'"),
 (750091, '2019-01-29', 'WO Boufarik', 'GS Pétroliers', 99, 75, '2018-19', 'REG', '', "mise a jour 'mardi' (pub Thu 31/01/2019); post 749697 announced WOB-GSP for that Tuesday"),
 (752527, '2019-02-15', 'CSMBB Ouargla', 'CRB Dar El-Beida', 57, 67, '2018-19', 'REG', '', "16e journee 'disputee vendredi' (pub Sun 17/02/2019)"),
 (752527, '2019-02-15', 'AB Skikda', 'NB Staouéli', 74, 79, '2018-19', 'REG', '', "16e journee 'disputee vendredi'"),
 (752527, '2019-02-15', 'PS El-Eulma', 'US Sétif', 74, 72, '2018-19', 'REG', '', "16e journee 'disputee vendredi'"),
 (752527, '2019-02-15', 'OMS Miliana', 'WO Boufarik', 59, 65, '2018-19', 'REG', '', "16e journee 'disputee vendredi'"),
 (752527, '2019-02-15', 'USM Alger', 'NA Hussein-Dey', 77, 62, '2018-19', 'REG', '', "16e journee 'disputee vendredi'"),
 (752527, '2019-02-15', 'OS Bordj Bou Arréridj', 'IR Bordj Bou Arréridj', 66, 49, '2018-19', 'REG', '', "16e journee 'disputee vendredi'"),
 (752527, '2019-02-15', 'O Batna', 'USM Blida', 76, 79, '2018-19', 'REG', '', "16e journee 'disputee vendredi'"),
 ('https://www.algerie360.com/basket-championnat-dalgerie-le-gs-petroliers-conserve-son-titre/', '2019-05-18', 'GS Pétroliers', 'NB Staouéli', 102, 68, '2018-19', 'FINAL', 1,
  "final 'disputee dans la nuit de samedi a dimanche' at the Coupole, Algiers (pub Sun 19/05/2019): start date Saturday"),
 (778002, '2019-11-05', 'GS Pétroliers', 'NA Hussein-Dey', 87, 77, '2019-20', 'REG', '', "mise a jour 'dispute mardi a Hydra' (pub Wed 06/11/2019)"),
]
rows2 = []
for (pid, date, h, a, hs, as_, season, stage, neu, note) in EXTRA:
    ref = A360.format(pid) if isinstance(pid, int) else pid
    rows2.append(dict(scope=S, season=season, date=date, home=h, away=a, home_score=hs, away_score=as_, stage=stage, endpoint='FINAL_INCL_OT', neutral=neu,
                      source_ref=f'{ref} | date_basis=article_weekday:{note}'))
with open(os.path.join(PRIV, 'news_rows_algerie360.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, ['scope', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'stage', 'endpoint', 'neutral', 'source_ref']); w.writeheader(); w.writerows(rows2)
print(len(rows2), 'algerie360 rows; excluded for internal conflict: 752527 Rouiba CB-GS Petroliers (list 55-82, text 85-55)')

# ---------------- China NBL press recaps (Sina / Sohu 'NBL联赛' official account), explicit dates only ----------------
C = 'Basketball/China NBL'
SINA17 = 'https://sports.sina.cn/cba/2017-06-25/detail-ifyhmtcf2874857.d.html?vt=4'
SINA19 = 'https://sports.sina.cn/cba/2019-05-19/detail-ihvhiqax9694198.d.html?vt=4'
SINA16 = 'https://sports.sina.cn/cba/china/2016-05-29/detail-ifxsqxxu4628514.d.html?vt=4'
SOHU = {1: 'https://www.sohu.com/a/234989317_461606', 14: 'https://www.sohu.com/a/240651357_461606', 16: 'https://www.sohu.com/a/241555558_461606',
        17: 'https://www.sohu.com/a/241995835_461606', 'F1': 'https://www.sohu.com/a/255333100_461606'}
CH = [
 (SINA17, '2017-06-25', '河南赊店老酒', '重庆三海兰陵', 111, 98, '2017', 'REG', "'2017年6月25日...首轮' and '河南队主场111-98击败重庆'"),
 (SINA17, '2017-06-25', '拉萨净土', '福建闪电', 112, 87, '2017', 'REG', "'2017年6月25日', '拉萨净土主场以112-87战胜福建闪电'"),
 (SINA17, '2017-06-25', '江苏国立', '广西威壮', 93, 104, '2017', 'REG', "'2017年6月25日', '江苏国立93-104主场负于广西威壮'"),
 (SINA17, '2017-06-25', '北京东方雄鹿', '贵州森航', 105, 116, '2017', 'REG', "'2017年6月25日', '北京东方雄鹿主场105-116不敌贵州森航'"),
 (SINA17, '2017-06-25', '河北翔蓝', '陕西信达', 107, 121, '2017', 'REG', "'2017年6月25日', '河北翔蓝主场107-121不敌陕西信达'"),
 (SINA17, '2017-06-25', '湖南勇胜', '东部原创', 112, 85, '2017', 'REG', "'2017年6月25日', '湖南勇胜主场112-85大胜东部原创'"),
 (SINA17, '2017-06-25', '安徽文一', '洛阳中赫', 138, 123, '2017', 'REG', "'2017年6月25日', '安徽文一主场138-123力擒洛阳中赫'"),
 (SINA16, '2016-05-27', '陕西信达', '河南赊店老酒', 109, 105, '2016', 'REG', "round 1 '5月27日至29日', '陕西信达主场109-105力擒河南'; the season opener at Shaanxi's home was on 27 May (zh.wikipedia 2016年全国男子篮球联赛: '揭幕战...5月27日在陕西信达的主场')"),
 (SINA19, '2019-05-18', '陕西信达', '重庆华熙国际', 119, 87, '2019', 'REG', "'北京时间5月18日...揭幕战...陕西信达主场119-87大胜重庆华熙国际'"),
 (SOHU['F1'], '2018-09-21', '陕西信达', '湖南金健米业', 115, 80, '2018', 'FINAL', "'北京时间9月21日消息...总决赛进入首日角逐。主场作战的...陕西信达...115-80'"),
]
for rnd, date in ((1, '2018-06-10'), (14, '2018-07-11'), (16, '2018-07-16'), (17, '2018-07-18')):
    u = SOHU[rnd]
    t = open(os.path.join(RAW, 'china_news', hashlib.sha1(u.encode()).hexdigest() + '.html'), 'rb').read().decode('utf-8', 'replace')
    t = re.sub(r'<script.*?</script>', '', t, flags=re.S); s = html.unescape(re.sub(r'<[^>]+>', ' ', t)); s = re.sub(r'\s+', ' ', s)
    for m in re.finditer(r'([\u4e00-\u9fff]{2,8})\s?(\d{2,3})-(\d{2,3})\s?([\u4e00-\u9fff]{2,8})\s+[^。]{0,40}', s):
        CH.append((u, date, m.group(1), m.group(4), int(m.group(2)), int(m.group(3)), '2018', 'REG',
                   f"dateline '北京时间{int(date[5:7])}月{int(date[8:])}日消息，2018年NBL联赛{'展开首' if rnd == 1 else '结束第' + str(rnd)}轮角逐'; game headings list the home team first (checked against the '主场/做客' wording)"))
rows3 = [dict(scope=C, season=season, date=date, home=h, away=a, home_score=hs, away_score=as_, stage=stage, endpoint='FINAL_INCL_OT', neutral='',
              source_ref=f'{u} | date_basis=article_text:{note}') for (u, date, h, a, hs, as_, season, stage, note) in CH]
with open(os.path.join(PRIV, 'news_rows_china_news.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, ['scope', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'stage', 'endpoint', 'neutral', 'source_ref']); w.writeheader(); w.writerows(rows3)
print(len(rows3), 'china press rows')

# ---------------- El Salvador LMB press reports (lapagina.com.sv / elsalvador.com WordPress JSON, diario.elmundo.sv) ----------------
E = 'Basketball/El Salvador LMB'
LP = 'https://lapagina.com.sv/wp-json/wp/v2/posts/{}?_fields=id,date,link,title,content'
ES = 'https://www.elsalvador.com/wp-json/wp/v2/posts/{}?_fields=id,date,link,title,content'
SV = [
 (LP.format(268138), '2021-11-21', 'Águila', 'El Rápido', 112, 72, 'Clausura 2021', 'PLAYOFF', "INDES release dated 'lunes 22 de noviembre de 2021': 'En la jornada de ayer'; 'los locales' = Aguila"),
 (LP.format(338871), '2022-12-02', 'Águila', 'Quezaltepeque', 94, 82, 'Clausura 2022', 'PLAYOFF', "'anoche en la Cancha Alvarez' (Aguila's court), published Sat 03/12/2022 07:30"),
 (ES.format(1056634), '2023-04-24', 'Brujos de Izalco', 'Cojute', 107, 91, 'Apertura 2023', 'REG', "'la noche del lunes', 'los locales en el estadio Salvador Mariona, de Izalco' (pub Tue 25/04/2023)"),
 (ES.format(1064297), '2023-05-27', 'Santa Tecla', 'Cojute', 96, 88, 'Apertura 2023', 'FINAL', "'96-88 anoche en el tercer juego', 'coronaron en casa' (pub Sun 28/05/2023 10:14)"),
 (ES.format(1130938), '2024-03-19', 'Lobos BKB', 'Salvadoreños BC', 61, 64, 'Apertura 2024', 'REG', "'Salvadorenos BC ... se impuso el martes por 61-64 a Lobos BKB' (pub Thu 21/03/2024); home = Lobos from the home-first score"),
 (ES.format(1141278), '2024-05-08', 'Lobos', 'Metapán', 52, 57, 'Apertura 2024', 'REG', "'la noche del miercoles vencieron por 52-57 a Lobos' (pub Thu 09/05/2024); home = Lobos from the home-first score"),
 ('https://www.elsalvador.com/h-deportes/h-otros-deportes/baloncesto-lmb-san-salvador-bc/1216613/2025/', '2025-05-02', 'Lobos', 'Metapán', 79, 87, 'Apertura 2025', 'REG',
  "'La noche del viernes' (pub Sat 03/05/2025); 'disputado en la Cancha 20-30 de Chalchuapa, Lobos ... cayo ante Metapan por 79-87'"),
 ('https://diario.elmundo.sv/deportes/metapan-aplasta-a-lobos-y-conquista-el-titulo-del-apertura-2026-de-la-liga-mayor-de-baloncesto', '2026-07-08', 'Metapán', 'Lobos', 85, 60, 'Apertura 2026', 'FINAL',
  "'al derrotar este miercoles por 85-60 a Lobos ... disputado en el Polideportivo Abel Mazariego', 'hizo valer su condicion de local' (pub Wed 08/07/2026 21:16 -06:00)"),
]
rows4 = [dict(scope=E, season=season, date=date, home=h, away=a, home_score=hs, away_score=as_, stage=stage, endpoint='FINAL_INCL_OT', neutral='',
              source_ref=f'{u} | date_basis=article_text:{note}') for (u, date, h, a, hs, as_, season, stage, note) in SV]
with open(os.path.join(PRIV, 'news_rows_elsalvador_news.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, ['scope', 'season', 'date', 'home', 'away', 'home_score', 'away_score', 'stage', 'endpoint', 'neutral', 'source_ref']); w.writeheader(); w.writerows(rows4)
print(len(rows4), 'El Salvador press rows')
