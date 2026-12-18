"""Results for leagues missing from the boost table: Japan B.LEAGUE (B1 / B.PREMIER, and B2 / B.ONE) and Korea KBL.

    python leagues.py kbl          # api.kbl.or.kr month lists, 2012-13 .. 2026-27 (about 130 requests)
    python leagues.py bleague      # www.bleague.jp schedule pages: one page per month (game days) + one per game day
    python leagues.py tables       # parse raw -> private tables bleague_results.parquet / kbl_results.parquet
    python leagues.py refresh      # daily: new KBL / B.LEAGUE top-tier results, tables, params/league_ratings.json

Sources (public, no login; at most 1 request per second per host; a 403/429 stops the run):
  * KBL: the public JSON the official site (www.kbl.or.kr) itself calls, api.kbl.or.kr/match/list?fromDate&toDate&
    tcodeList=all, with the same static headers the site's own script sends for anonymous visitors (Channel: WEB,
    TeamCode: XX).  No token.  robots.txt: none served (the SPA answers every path).
  * B.LEAGUE: www.bleague.jp/schedule/?tab=<1 B1|2 B2>&year=<season>&mon=<MM>&day=<DD>&event=<2 league|3 playoffs>
    &fb=2 (results).  robots.txt disallows only named SEO bots.  Team names are the site's Japanese short names,
    mapped to English here (JP_EN; unknown names keep the Japanese short name and are counted in the coverage file).
Raw HTML/JSON are private (receipts with sha256 in improve_data/receipts.csv).  Results only, no prices.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import requests

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball/improve_data"
RAW = PRIV / "raw"
UA = "Mozilla/5.0 (research; basketball model evaluation)"
S = requests.Session()
S.headers["User-Agent"] = UA
_last = {}

JP_EN = {
    "北海道": "Levanga Hokkaido", "仙台": "Sendai 89ers", "秋田": "Akita Northern Happinets", "茨城": "Ibaraki Robots",
    "宇都宮": "Utsunomiya Brex", "栃木": "Utsunomiya Brex", "群馬": "Gunma Crane Thunders", "A千葉": "Altiri Chiba",
    "千葉": "Chiba Jets", "千葉J": "Chiba Jets", "A東京": "Alvark Tokyo", "SR渋谷": "Tokyo Sunrockers",
    "東京SR": "Tokyo Sunrockers", "渋谷": "Tokyo Sunrockers", "川崎": "Kawasaki Brave Thunders",
    "横浜": "Yokohama B-Corsairs", "横浜BC": "Yokohama B-Corsairs", "新潟": "Niigata Albirex BB",
    "富山": "Toyama Grouses", "信州": "Shinshu Brave Warriors", "三遠": "San-en NeoPhoenix", "三河": "SeaHorses Mikawa",
    "名古屋D": "Nagoya Diamond Dolphins", "FE名古屋": "Fighting Eagles Nagoya", "滋賀": "Shiga Lakes",
    "京都": "Kyoto Hannaryz", "大阪": "Osaka Evessa", "島根": "Shimane Susanoo Magic", "広島": "Hiroshima Dragonflies",
    "佐賀": "Saga Ballooners", "長崎": "Nagasaki Velca", "琉球": "Ryukyu Golden Kings", "神戸": "Kobe Storks",
    "西宮": "Kobe Storks", "福岡": "Rizing Zephyr Fukuoka", "越谷": "Koshigaya Alphas", "熊本": "Kumamoto Volters",
    "山形": "Passlab Yamagata Wyverns", "青森": "Aomori Wat's", "福島": "Fukushima Firebonds", "岩手": "Iwate Big Bulls",
    "奈良": "Bambitious Nara", "愛媛": "Ehime Orange Vikings", "香川": "Kagawa Five Arrows",
    "金沢": "Kanazawa Samuraiz", "東京Z": "Earthfriends Tokyo Z", "八王子": "Hachioji Bee Trains",
    "岐阜": "Gifu Swoops", "静岡": "Belteks Shizuoka", "福井": "Fukui Blowinds", "鹿児島": "Kagoshima Rebnise",
    "岡山": "Tryhoop Okayama", "横浜EX": "Yokohama Excellence", "山口": "Yamaguchi Patriots",
    "徳島": "Tokushima Gambarous", "立川": "Tachikawa Dice", "さいたま": "Saitama Broncos", "埼玉": "Saitama Broncos",
    "東京U": "Tokyo United", "アイシン": "SeaHorses Mikawa", "トヨタ東京": "Alvark Tokyo", "鹿島": "Ibaraki Robots",
    "大分": "Ehime Orange Vikings", "東京八王子": "Hachioji Bee Trains", "京都H": "Kyoto Hannaryz",
    "東京EX": "Yokohama Excellence",   # Tokyo Excellence moved to Yokohama in 2020
}
KBL_EN = {  # franchise team code -> the current name the owner's requests use (lineage kept for rating carry-over)
    "06": "Suwon KT Sonicboom",                 # Busan KT until 2021
    "10": "Ulsan Hyundai Mobis Phoebus",
    "16": "Wonju DB Promy",                     # Wonju Dongbu until 2017
    "35": "Seoul Samsung Thunders", "50": "Changwon LG Sakers", "55": "Seoul SK Knights",
    "60": "Busan KCC Egis",                     # Jeonju KCC until 2023
    "64": "Daegu KOGAS Pegasus", "65": "Daegu KOGAS Pegasus",   # Incheon Electroland -> KOGAS (2021 takeover)
    "70": "Anyang Jung Kwan Jang Red Boosters",  # Anyang KGC until 2023
    "30": "Goyang Sono Skygunners", "73": "Goyang Sono Skygunners", "66": "Goyang Sono Skygunners",
    # Goyang Orion (to 2022) -> Day One/Carrot Jumpers (2022-23) -> Sono (2023-): the same Goyang roster
}
KBL_STAGE = {"R": "REG", "PO": "PO", "CP": "FINAL", "CU": "CUP", "EG": "CUP"}


def polite(host):
    w = _last.get(host, 0) + 1.05 - time.time()
    if w > 0:
        time.sleep(w)
    _last[host] = time.time()


def receipt(url, data, status):
    with open(PRIV / "receipts.csv", "a") as f:
        f.write(f"{url},{len(data) if data else 0},{hashlib.sha256(data).hexdigest() if data else ''},{status},"
                f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")


def get(url, host, headers=None):
    polite(host)
    for k in range(3):
        try:
            r = S.get(url, timeout=40, headers=headers or {})
            if r.status_code in (403, 429):
                receipt(url, b"", r.status_code)
                raise SystemExit(f"{r.status_code} from {host}; stopping (never get round a refusal)")
            receipt(url, r.content, r.status_code)
            return r
        except requests.RequestException:
            time.sleep(5 * (k + 1))
    return None


# ------------------------------------------------------------------------------------------------ KBL
def kbl():
    d = RAW / "kbl"
    d.mkdir(parents=True, exist_ok=True)
    hdr = {"Channel": "WEB", "TeamCode": "XX", "X-Requested-With": "XMLHttpRequest",
           "Origin": "https://www.kbl.or.kr", "Referer": "https://www.kbl.or.kr/"}
    today = date.today()
    for y in range(2012, 2027):
        for m in (9, 10, 11, 12, 1, 2, 3, 4, 5, 6):
            yy = y if m >= 7 else y + 1
            if date(yy, m, 1) > today:
                continue
            f = d / f"kbl_{yy}{m:02d}.json"
            cur = (yy, m) == (today.year, today.month) or (yy, m) == ((today.year, today.month - 1) if today.month > 1
                                                                      else (today.year - 1, 12))
            if f.exists() and not cur:
                continue
            last = {1: 31, 2: 29 if yy % 4 == 0 else 28, 3: 31, 4: 30, 5: 31, 6: 30, 9: 30, 10: 31, 11: 30, 12: 31}[m]
            url = (f"https://api.kbl.or.kr/match/list?fromDate={yy}{m:02d}01&toDate={yy}{m:02d}{last:02d}"
                   f"&tcodeList=all")
            r = get(url, "kbl", hdr)
            if r is not None and r.status_code == 200:
                f.write_bytes(r.content)
            print(f.name, r.status_code if r is not None else None, flush=True)


def kbl_table():
    import pandas as pd
    rows = []
    for f in sorted((RAW / "kbl").glob("kbl_*.json")):
        x = json.loads(f.read_text())
        for g in (x if isinstance(x, list) else (x.get("object") or [])):
            rows.append(g)
    d = pd.DataFrame(rows).drop_duplicates("gmkey")
    d = d.loc[d.isEnded.eq(1) & d.scoreH.notna() & d.scoreA.notna()]
    out = pd.DataFrame({
        "date": pd.to_datetime(d.gameDate, format="%Y%m%d").dt.strftime("%Y-%m-%d"),
        "competition": "Basketball/KBL", "home": d.tcodeH.map(KBL_EN).fillna(d.tnameFH),
        "away": d.tcodeA.map(KBL_EN).fillna(d.tnameFA), "home_score": d.scoreH.astype(int),
        "away_score": d.scoreA.astype(int), "neutral": d.seasonCategory.isin(["CU", "EG"]).astype(int),
        "stage": d.seasonCategory.map(KBL_STAGE),
        "season_name": d.seasonName1, "season_grade": d.seasonGrade, "tcode_home": d.tcodeH, "tcode_away": d.tcodeA,
        "home_name_ko": d.tnameFH, "away_name_ko": d.tnameFA, "venue": d.stadiumnameEn,
        "tipoff_local": d.gameStart, "game_id": "kbl:" + d.gmkey + ":" + d.gameDate})
    out = out.loc[out.season_grade.eq(1) & out.stage.notna() & out.tcode_home.isin(list(KBL_EN))
                  & out.tcode_away.isin(list(KBL_EN))].sort_values(["date", "game_id"]).reset_index(drop=True)
    out.to_parquet(PRIV / "tables/kbl_results.parquet", index=False)
    print("kbl", out.shape, out.date.min(), out.date.max(), out.stage.value_counts().to_dict(), flush=True)
    return out


# ------------------------------------------------------------------------------------------------ B.LEAGUE
GAME_RX = re.compile(r'<li class="list-item" id="(\d+)">(.*?)</li>', re.S)


def bl_parse(html):
    out = []
    for gid, body in GAME_RX.findall(html):
        h = re.search(r'team home">.*?team-name">([^<]*)<', body, re.S)
        a = re.search(r'team away"><span class="team-name">([^<]*)<', body, re.S)
        hs = re.search(r'home-score[^>]*><span>(\d+)<', body)
        as_ = re.search(r'away-score[^>]*><span>(\d+)<', body)
        arena = re.search(r'info-arena[^>]*>\s*<span[^>]*>([^<]*)</span>\s*<span[^>]*>([^<]*)</span>', body)
        state = re.search(r'info-scorestate[^>]*>\s*<span>(?:<!--[^>]*-->)?([^<]*)<', body)
        out.append({"gid": gid, "home_jp": h.group(1).strip() if h else None, "away_jp": a.group(1).strip() if a else None,
                    "hs": int(hs.group(1)) if hs else None, "as": int(as_.group(1)) if as_ else None,
                    "round": arena.group(1).strip() if arena else None,
                    "arena": arena.group(2).strip() if arena else None,
                    "state": state.group(1).strip() if state else None})
    return out


def bleague(tabs=(1, 2)):
    d = RAW / "bleague"
    d.mkdir(parents=True, exist_ok=True)
    today = date.today()
    for tab in tabs:
        for y in range(2016, 2027):
            for ev in (2, 3):
                for m in (9, 10, 11, 12, 1, 2, 3, 4, 5, 6):
                    yy = y if m >= 7 else y + 1
                    if date(yy, m, 1) > today or (ev == 3 and m not in (4, 5, 6)):
                        continue
                    base = f"https://www.bleague.jp/schedule/?tab={tab}&year={y}&event={ev}&club=&ha=&fb=2"
                    fm = d / f"m_t{tab}_{y}_e{ev}_{m:02d}.html"
                    recent = 0 <= (today.year * 12 + today.month) - (yy * 12 + m) <= 1   # this or last month: re-list
                    if not fm.exists() or recent:
                        r = get(base + f"&mon={m:02d}", "bleague")
                        if r is None or r.status_code != 200:
                            continue
                        fm.write_bytes(r.content)
                    html = fm.read_text(encoding="utf8", errors="replace")
                    # the date slider of the requested month: <span class="month">MM/</span> ... data-day
                    days = sorted(set(re.findall(rf'data-day="(\d\d)"><span class="month font-blg">{m:02d}/', html)))
                    for dd in days:
                        if date(yy, m, int(dd)) >= today:
                            continue
                        fd = d / f"d_t{tab}_{y}_e{ev}_{yy}-{m:02d}-{dd}.html"
                        if fd.exists():
                            continue
                        r = get(base + f"&mon={m:02d}&day={dd}", "bleague")
                        if r is not None and r.status_code == 200:
                            fd.write_bytes(r.content)
                    print(f"tab {tab} {y} ev {ev} {yy}-{m:02d}: {len(days)} days", flush=True)


def bleague_table():
    import pandas as pd
    rows = []
    for f in sorted((RAW / "bleague").glob("d_t*_*.html")):
        m = re.match(r"d_t(\d)_(\d{4})_e(\d)_(\d{4}-\d\d-\d\d)\.html", f.name)
        tab, y, ev, day = m.groups()
        for g in bl_parse(f.read_text(encoding="utf8", errors="replace")):
            rows.append({**g, "tab": int(tab), "season": int(y), "event": int(ev), "date": day})
    # a play-off game also shows on the league (event 2) page of its day: keep the event-3 (play-off) copy
    d = pd.DataFrame(rows).sort_values("event", ascending=False).drop_duplicates("gid")
    d = d.loc[d.hs.notna() & d["as"].notna() & d.state.fillna("").str.upper().str.contains("FINAL")]
    tier = {1: "B1", 2: "B2"}
    comp = []
    for r in d.itertuples(index=False):
        if r.tab == 1:
            comp.append("Basketball/Japan B.LEAGUE PREMIER" if r.season >= 2026 else "Basketball/Japan B.LEAGUE B1")
        else:
            comp.append("Basketball/Japan B.LEAGUE ONE" if r.season >= 2026 else "Basketball/Japan B.LEAGUE B2")
    out = pd.DataFrame({"date": d.date, "competition": comp, "home": d.home_jp.map(JP_EN).fillna(d.home_jp),
                        "away": d.away_jp.map(JP_EN).fillna(d.away_jp), "home_score": d.hs.astype(int),
                        "away_score": d["as"].astype(int), "neutral": 0,
                        "stage": d.event.map({2: "REG", 3: "PO"}), "season": d.season, "tier": d.tab.map(tier),
                        "home_jp": d.home_jp, "away_jp": d.away_jp, "arena": d.arena, "round": d["round"],
                        "game_id": "bleague:" + d.gid.astype(str)})
    out = out.sort_values(["date", "game_id"]).reset_index(drop=True)
    unk = sorted(set(out.loc[out.home.eq(out.home_jp), "home_jp"]) | set(out.loc[out.away.eq(out.away_jp), "away_jp"]))
    # the championship final (round 'ファイナル', not semi/quarter) is played at a neutral arena (Yoyogi, Yokohama Arena)
    fin = out["round"].fillna("").str.contains("ファイナル") & ~out["round"].fillna("").str.contains("セミ|クォーター")
    out.loc[fin & out.stage.eq("PO"), "neutral"] = 1
    # all-star / rising-stars / U18 / club-friendly rows carry names outside the club map: dropped
    n0 = len(out)
    nonclub = r"ALL-STAR|RISING|U18|B\.BLACK|B\.WHITE|SELECTED|KYUSHU UNITED|KGC"
    out = out.loc[~out.home_jp.str.contains(nonclub) & ~out.away_jp.str.contains(nonclub)].reset_index(drop=True)
    print(f"bleague: dropped {n0 - len(out)} non-club rows", flush=True)
    out.to_parquet(PRIV / "tables/bleague_results.parquet", index=False)
    print("bleague", out.shape, out.date.min(), out.date.max(), out.competition.value_counts().to_dict(),
          "unmapped:", unk, flush=True)
    return out


if __name__ == "__main__":
    (PRIV / "tables").mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1:2]
    if cmd == ["kbl"]:
        kbl()
    elif cmd == ["bleague"]:
        bleague()
    elif cmd == ["tables"]:
        kbl_table()
        bleague_table()
    elif cmd == ["refresh"]:
        # daily: new KBL months and B.LEAGUE (top tier) game days, tables, then the committed ratings
        kbl()
        bleague(tabs=(1,))
        kbl_table()
        bleague_table()
        import league_ratings
        league_ratings.export()
