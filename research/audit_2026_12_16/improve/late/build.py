import csv
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd

D = Path(__file__).resolve().parent
H = D.parents[1] / "actual"
M = Path.home() / "sports_private_data/audit_20261216/gaps/models"


def read(p):
    with p.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


if not (D / "targets.txt").exists():
    (D / "targets.txt").write_text(
        "".join(
            r["card"] + "\n"
            for r in read(H / "history_coverage.csv")
            if "P-351" <= r["card"] <= "P-716" and r["reason"] == "NO_UNIQUE_MODEL_JOIN"
        )
    )
ks = (D / "targets.txt").read_text().split()
cards = {
    int(r["card"][2:]): r for r in read(H / "history/lines.csv") if r["card"] in ks
}
games = defaultdict(list)
for file in M.glob("*_observations.parquet"):
    lane = file.name.split("_observations")[0]
    if lane == "corners":
        continue
    for r in pd.read_parquet(
        file,
        columns=["group", "a", "b", "date", "game_id", "competition"],
        filters=[("date", ">=", "2026-09-01")],
    ).to_dict("records"):
        games[lane].append(dict(lane=lane, **r))
# Manually reviewed model identity candidates. Key is card number, date and both clubs.
choices = """
351 0908 Dodgers Reds
354 0909 Hanshin Hiroshima
380 0911 Wests Canberra
381 0911 Fukuoka Chiba
382 0911 Orix Saitama
383 0911 Hiroshima Yokohama
386 0911 Rabbitohs Knights
387 0911 京都 柏
388 0911 Fremantle Geelong
390 0911 Brewers Reds
391 0911 Twins Guardians
392 0911 Cardinals White
393 0911 Athletics Mariners
394 0912 Parramatta Cowboys
396 0912 Brisbane Adelaide
397 0912 Sharks Cowboys
403 0912 Detroit Colorado
404 0912 Athletics Mariners
405 0913 Hanshin Chunichi
408 0913 Coventry Brighton
409 0913 Lille Troyes
410 0913 Leipzig Hamburger
416 0913 Yankees Mets
417 0914 Hanshin Chunichi
420 0914 Cubs Braves
421 0914 Twins Yankees
423 0914 Rockies Padres
431 0915 England Lanka
445 0916 Barbados Jamaica
456 0917 Betis Getafe
465 0918 TOR IND
468 0918 GSV PDX
471 0919 Melbourne Adelaide
472 0919 Delaware Coastal
473 0919 Nottingham Coventry
475 0919 ATL CHI
477 0920 Sydney Cairns
482 0920 Jamaica Antigua
484 0921 NYL ATL
487 0921 PHX DAL
492 0922 Dodgers Padres
501 0923 Orioles Toronto -1
504 0923 NYL ATL
508 0924 Phoenix Melbourne
516 0923 Yokohama Chunichi
517 0923 Cairns Tasmania
527 1001 Hapoel Madrid
530 1001 Braves Phillies
531 1001 LVA IND
532 1001 Tasmania Melbourne
543 1007 Hanshin Hiroshima
548 1007 부산 대구
553 1008 神戸 千葉J
554 1008 長崎 信州
565 1010 Phoenix Melbourne
574 1011 京都 三河
576 1011 東京SR 仙台
590 1014 Indies India
594 1015 서울 창원
609 1017 Australia Zealand
610 1017 A千葉 広島
615 1018 FE名古屋 岡山
619 1018 町田 福岡
622 1018 Zimbabwe India
639 1109 Hercog Lepchenko
641 1110 울산 고양
642 1110 TOR COL
643 1110 Kansas Creighton
645 1111 秋田 茨城
646 1111 広島 仙台
649 1109 Svrčina Virtanen
651 1109 Shevchenko Tirante
653 1113 원주 수원
654 1113 川崎 佐賀
656 1109 Altmaier Piros
657 1109 Tabilo Tirante
658 1113 Rutgers Bryant
659 1113 IND NYK
660 1113 Diego Chicago
661 1114 Hobart Brisbane
662 1114 Adelaide Perth
663 1109 Forejtek Marvin
671 1114 Clemson Georgia
672 1114 Vanderbilt Alabama
674 1114 CLE DAL
676 1114 MEM BKN
677 1114 MIN CHI
680 1115 新潟 岐阜
681 1115 창원 수원
682 1115 부산 대구
684 1115 Australia Zealand
686 1117 MIN POR
688 1118 千葉J 秋田
696 1120 Renegades Adelaide
699 1120 CLE IND
700 1121 TOR CBJ
703 1122 Stars Renegades
705 1125 Brisbane Renegades
706 1125 TBL CAR
709 1127 Australia England
711 1127 NYK MIA
"""


def day(s):
    return f"2026-{s[:2]}-{s[2:]}"


def lane(r):
    return (
        r["competition"]
        .split("/")[0]
        .lower()
        .replace(" ", "_")
        .replace("australian_football", "afl")
    )


def add(n, g, basis):
    src = cards[n]["source"]
    schedule = {
        357: (3, 861),
        496: (5, 3653),
        499: (5, 5884),
        505: (5, 6831),
        520: (6, 533),
        521: (6, 757),
        522: (6, 969),
        523: (6, 6759),
        533: (6, 7916),
        535: (6, 8061),
        537: (6, 8208),
        540: (6, 10485),
        591: (7, 11670),
        592: (7, 11893),
        596: (7, 12555),
        597: (7, 12619),
    }
    if n in schedule:
        file_num, line = schedule[n]
        src = f"PREDICTION_LOG_COMBINED_{file_num}.md:{line}"
    if n == 620:
        src = "PREDICTION_LOG_COMBINED_8.md#P-620"
    if n == 366:
        src = "3fbf0c98:archive/mini_logs/PREDICTION_MINI_RUNNING_LOG_P358_UPDATED_P371.md#P-366"
    out[n] = dict(
        card=f"P-{n}",
        source=src,
        basis=basis,
        **{k: g[k] for k in ["lane", "group", "a", "b", "date", "game_id"]},
    )


out = {}
for row in choices.strip().splitlines():
    key, d, x, y, *suffix = row.split()
    n = int(key)
    r = cards[n]
    ln = "soccer_ft" if n in [387, 619] else lane(r)
    opts = [
        g
        for g in games[ln]
        if g["date"] == day(d)
        and x in g["a"]
        and y in g["b"]
        and (not suffix or g["game_id"].endswith(suffix[0]))
    ]
    if len(opts) != 1:
        print("check", n, opts)
        continue
    g = opts[0]
    b = "Reviewed schedule and teams"
    if ln == "tennis":
        b = (
            "Tournament draw and opponents; parquet week anchor only; scheduled "
            + r["date"]
        )
    if ln == "cricket":
        b = "Scheduled sides and series match; parquet innings order only"
    if n == 501:
        b = "Doubleheader game 1"
    if g["group"] != r["competition"]:
        print(n, g["group"], r["competition"])
    add(n, g, b)


def write(name, rows):
    with (D / name).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=list(rows[0])
            if name == "status.csv"
            else [
                "card",
                "lane",
                "group",
                "a",
                "b",
                "date",
                "game_id",
                "source",
                "basis",
            ],
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(rows)


# Review venue-local schedules in original cards. No substitutions across competitions.
extra = """
357 0909 Dublin Guardians|Belfast Wolves
366 0910 Rotterdam Dockers|Glasgow Cosmic
496 0923 Iiro Vasa|Wojciech Marek
499 0923 Flammes Carolo Basket (W)|KP Brno (W)
505 0923 Salvadoreños BC|Cojute
520 0927 Lotte Giants|Hanwha Eagles
521 0927 Río Breogán|Asisa Joventut
522 0927 La Laguna Tenerife|Casademont Zaragoza
523 0930 Oriente Petrolero|The Strongest
533 1003 LG Twins|Kia Tigers
535 1004 Panathinaikos AKTOR|Vikos Falcons
537 1004 Kyrgyzstan|Lebanon
540 1007 Adrian Mannarino|Nikoloz Basilashvili
591 1014 Šiauliai|U-BT Cluj-Napoca
592 1014 Casademont Zaragoza Women|Basket Landes Women
596 1015 Arlan Kokshetau|HC Saryarka
597 1015 Alytaus Patriotai|Šakių Vytis-VDU
620 1018 South Africa|Australia
352 0909 Namibia|South Africa
355 0909 Sydney FC|Melbourne Victory
359 0910 Jordan|Chinese Taipei
360 0910 South Korea|Saudi Arabia
365 0910 CTBC Brothers|Uni-Lions
368 0910 Al Jazira|Al Nasr
369 0910 Dubai United|Shabab Al Ahli
370 0910 Jamaica Empress Women|Trinbago Knight Riders Women
377 0910 Xelajú MC|Cobán Imperial
378 0911 Philippines|Bahrain
379 0911 Namibia|South Africa
395 0912 Belfast Wolves|Rotterdam Dockers
400 0912 Trinbago Knight Riders Women|Guyana Amazon Warriors Women
401 0912 IFK Göteborg|Halmstads BK
406 0913 Edinburgh Castle Rockers|Amsterdam Flames
407 0913 Club Brugge|Royal Antwerp FC
418 0914 Drukpa FC|Royal Thimphu College FC
419 0914 Djurgårdens IF|GAIS
428 0915 Edinburgh Castle Rockers|Rotterdam Dockers
429 0915 Afghanistan|India
432 0916 Hanwha Eagles|KT Wiz
433 0916 NC Dinos|LG Twins
434 0916 Doosan Bears|Samsung Lions
435 0916 Lotte Giants|SSG Landers
452 0917 Afghanistan|India
454 0917 Vejle Boldklub|Brøndby IF
457 0918 Zimbabwe|Australia
460 0918 Fubon Guardians|Rakuten Monkeys
462 0918 Zhejiang FC|Wuhan Three Towns
466 0918 Racing Club|Sarmiento
478 0920 Djurgårdens IF|IF Elfsborg
479 0920 Edinburgh Castle Rockers|Belfast Wolves
480 0920 Viborg FF|FC Nordsjælland
356 0909 Samsung Lions|KT Wiz
362 0910 SSG Landers|Hanwha Eagles
384 0911 Samsung Lions|Kiwoom Heroes
385 0911 Lotte Giants|KT Wiz
493 0923 Doosan Bears|Kia Tigers
507 0924 KT Wiz|NC Dinos
512 0925 NC Dinos|Hanwha Eagles
524 1001 Kia Tigers|KT Wiz
526 1001 Samsung Lions|Hanwha Eagles
528 1002 Cleveland Monsters|Grand Rapids Griffins
544 1007 LG Twins|Doosan Bears
545 1007 Kiwoom Heroes|Hanwha Eagles
546 1007 KT Wiz|Samsung Lions
547 1007 SSG Landers|NC Dinos
557 1009 NC Dinos|Kia Tigers
558 1009 Lotte Giants|LG Twins
559 1009 SSG Landers|Samsung Lions
564 1010 Hanwha Eagles|NC Dinos
572 1011 Samsung Lions|KT Wiz
573 1011 Kia Tigers|Lotte Giants
578 1011 Houston Rockets|Dallas Mavericks
583 1012 Samsung Lions|KT Wiz
588 1013 Los Angeles Lakers|Golden State Warriors
600 1015 Houston Rockets|Oklahoma City Thunder
606 1016 Memphis Grizzlies|Charlotte Hornets
608 1016 Golden State Warriors|Portland Trail Blazers
628 1021 Toronto Marlies|Hamilton Hammers
635 1016 Phoenix Suns|Utah Jazz
"""


def extra_row(n, d, a, b):
    r = cards[n]
    add(
        n,
        {
            "lane": lane(r),
            "group": r["competition"],
            "a": a,
            "b": b,
            "date": d,
            "game_id": "",
        },
        "Original schedule; identity only",
    )


for line in extra.strip().splitlines():
    k, ds, sides = line.split(" ", 2)
    extra_row(int(k), day(ds), *sides.split("|"))
for n, r in cards.items():
    if n in out:
        continue
    if n >= 639:
        d = {689: "2026-11-18", 712: "2026-11-28"}.get(n, r["date"])
        extra_row(n, d, r["home"], r["away"])
    elif 546 <= n <= 637 and n not in (620, 634):
        t = r["title"].split(" · ")[-1] if n == 597 else r["title"]
        m = re.search(r"2026-\d\d-\d\d", t)
        if not m:
            continue
        sides = re.split(r" — | · | - source event date | ·", t[: m.start()])
        s = next((v for v in sides if re.search(" (?:vs|v|@) ", v)), None)
        if not s:
            continue
        x, y = re.split(" (?:vs|v|@) ", s)
        if " @ " in s:
            x, y = y, x
        extra_row(n, m[0], x.strip(), y.strip())
write("joins.csv", [out[n] for n in sorted(out)])
forecast = []
for n, g in sorted(out.items()):
    f = g.copy()
    if n in (482, 590, 622, 651, 656, 662, 696, 705):
        f["a"], f["b"] = g["b"], g["a"]
    if g["lane"] == "tennis" and g["game_id"]:
        f["date"] = cards[n]["date"]
    f["basis"] = "Original home/away or listed order and scheduled date; identity only"
    forecast.append(f)
write("forecast_order.csv", forecast)
statuses = []
for n, r in cards.items():
    reason = {
        634: "Conflicting ALCS date and game number",
        372: "Unused",
        490: "Unused",
        389: "No forecast",
        415: "No forecast",
        424: "No forecast",
        364: "Day 2 in progress",
    }.get(n, "Schedule or event order needs further evidence")
    if n in out:
        reason = "MODEL_KEY" if out[n]["game_id"] else "SCHEDULE_ONLY"
    statuses.append(
        {
            "card": r["card"],
            "competition": r["competition"],
            "status": reason,
            "source": r["source"],
        }
    )
write("status.csv", statuses)
print(len(out))
