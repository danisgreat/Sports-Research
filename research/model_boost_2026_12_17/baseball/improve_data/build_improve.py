"""Improvement round (18 Dec 2026), baseball DATA agent: clean private tables from the raw downloads.

python3 build_improve.py probables   -> improve_data/probables.parquet  (MLB, one row per games.parquet gid)
python3 build_improve.py wind        -> improve_data/weather_pregame.parquet
python3 build_improve.py opening     -> improve_data/opening_times.parquet
python3 build_improve.py asia        -> improve_data/extra_games.parquet, asia_starters.parquet
python3 build_improve.py coverage    -> results/coverage_*.csv (committed aggregates only)

Private outputs: ~/sports_private_data/model_boost_2026_12_17/baseball/improve_data/
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import zipfile
import io
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from fetch_improve import RAW, OUT, schedule_table  # noqa: E402
import features as FX  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
RES = HERE / "results"


def log(*a):
    import time
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------------------- id mapping
def chadwick_map() -> pd.DataFrame:
    fs = sorted((RAW / "chadwick").glob("people-*.csv"))
    C = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro", "key_npb", "name_first", "name_last"],
                               dtype=str, low_memory=False) for f in fs])
    return C


def mlbam_to_rs() -> dict[int, str]:
    C = chadwick_map().dropna(subset=["key_mlbam", "key_retro"])
    return {int(float(m)): "rs:" + r for m, r in zip(C.key_mlbam, C.key_retro)}


# ------------------------------------------------------------------------------------------- MLB game matching
def mlb_games() -> pd.DataFrame:
    G = pd.read_parquet(PRIV0 / "games.parquet")
    G = G[G.comp.eq("MLB")].copy()
    G["num"] = G.gid.str[-1].astype(int)
    return G


def match_statsapi(G: pd.DataFrame, S: pd.DataFrame) -> pd.DataFrame:
    """statsapi Final games -> games.parquet gid on (date, home, away, game number)."""
    sys.path.insert(0, str(HERE.parent))
    from closing import canon
    S = S[S.abstract.eq("Final") & S.gameType.isin(["R", "F", "D", "L", "W"])].copy()
    S["home"] = S.home_name.map(canon)
    S["away"] = S.away_name.map(canon)
    S["date"] = S.officialDate
    S = S.dropna(subset=["home", "away"]).drop_duplicates("gamePk")
    # doubleheader order: statsapi gameNumber 1/2; Retrosheet suffix 0 (single) or 1/2
    S["num"] = np.where(S.doubleHeader.isin(["Y", "S"]), S.gameNumber, 0)
    k = ["date", "home", "away", "num"]
    M = G[["gid", "season"] + k].merge(S[["gamePk", "gameDate", "venue_id", "dayNight", "home_prob_id", "home_prob",
                                         "away_prob_id", "away_prob", "home_score", "away_score"] + k],
                                     on=k, how="left")
    # fallback: same date/teams, game number disagrees (single game in one source) -> unique pair only
    miss = M.gamePk.isna()
    if miss.any():
        S2 = S[~S.gamePk.isin(M.gamePk.dropna())]
        cnt = S2.groupby(["date", "home", "away"]).gamePk.transform("size")
        S2 = S2[cnt.eq(1)].drop(columns=["num", "season"])
        g2 = M.loc[miss, ["gid", "season", "date", "home", "away", "num"]]
        cnt_g = g2.groupby(["date", "home", "away"]).gid.transform("size")
        g2 = g2[cnt_g.eq(1)].merge(S2, on=["date", "home", "away"], how="inner")
        M = pd.concat([M[~M.gid.isin(g2.gid)], g2], ignore_index=True)
    return M


def feed0_table() -> pd.DataFrame:
    rows = []
    for f in sorted((RAW / "statsapi_feed0").glob("feed0_*.jsonl")):
        for line in f.read_text().splitlines():
            try:
                j = json.loads(line)
            except Exception:
                continue
            gd = j.get("gameData", {})
            pp = gd.get("probablePitchers", {}) or {}
            w = gd.get("weather", {}) or {}
            rows.append({"gamePk": j["gamePk"], "feed_ts": j.get("metaData", {}).get("timeStamp"),
                         "feed_state": (gd.get("status") or {}).get("detailedState"),
                         "first_pitch_utc": (gd.get("datetime") or {}).get("dateTime"),
                         "feed_home_prob_id": (pp.get("home") or {}).get("id"),
                         "feed_away_prob_id": (pp.get("away") or {}).get("id"),
                         "feed_home_prob": (pp.get("home") or {}).get("fullName"),
                         "feed_away_prob": (pp.get("away") or {}).get("fullName"),
                         "feed_condition": w.get("condition"), "feed_temp": w.get("temp"), "feed_wind": w.get("wind")})
    F = pd.DataFrame(rows).drop_duplicates("gamePk", keep="last")
    if len(F):
        ts = pd.to_datetime(F.feed_ts, format="%Y%m%d_%H%M%S", utc=True, errors="coerce")
        fp = pd.to_datetime(F.first_pitch_utc, utc=True, errors="coerce")
        F["feed_ts_utc"] = ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        F["feed_lead_h"] = (fp - ts).dt.total_seconds() / 3600
    return F


def probables() -> pd.DataFrame:
    G = mlb_games()
    S = schedule_table()
    M = match_statsapi(G, S)
    rs = mlbam_to_rs()
    F = feed0_table()
    M = M.merge(F, on="gamePk", how="left") if len(F) else M
    for side in ("home", "away"):
        M[f"{side}_sched_sp"] = M[f"{side}_prob_id"].map(lambda x: rs.get(int(x)) if pd.notna(x) else None)
        if f"feed_{side}_prob_id" in M:
            M[f"{side}_feed_sp"] = M[f"feed_{side}_prob_id"].map(lambda x: rs.get(int(x)) if pd.notna(x) else None)
        else:
            M[f"{side}_feed_sp"] = None
    A = G[["gid", "home_sp", "away_sp"]].rename(columns={"home_sp": "home_actual_sp", "away_sp": "away_actual_sp"})
    M = M.merge(A, on="gid", how="left")
    keep = ["gid", "season", "date", "home", "away", "num", "gamePk", "gameDate", "venue_id", "dayNight",
            "home_actual_sp", "away_actual_sp",
            "home_prob_id", "away_prob_id", "home_prob", "away_prob", "home_sched_sp", "away_sched_sp",
            "feed_ts_utc", "feed_lead_h", "feed_state", "feed_home_prob_id", "feed_away_prob_id",
            "feed_home_prob", "feed_away_prob", "home_feed_sp", "away_feed_sp",
            "feed_condition", "feed_temp", "feed_wind"]
    for c in keep:
        if c not in M:
            M[c] = None
    M = M[keep].sort_values(["date", "gid"]).reset_index(drop=True)
    M.to_parquet(OUT / "probables.parquet", index=False)
    log("probables", len(M), "matched gamePk", int(M.gamePk.notna().sum()), "feed rows", int(M.feed_ts_utc.notna().sum()))
    return M

def probables_clean() -> pd.DataFrame:
    """One row per MLB games.parquet gid: the pre-game probable starter and where it came from.
    pre_sp_source: 'feed0'    statsapi first feed state (timestamped, game day)
                   'schedule' statsapi schedule probable (no timestamp; may be back-filled after the game)
                   'actual'   neither known -> the actual starter (flagged, as before)"""
    M = probables()
    out = pd.DataFrame({"gid": M.gid, "season": M.season, "date": M.date})
    for side in ("home", "away"):
        f, sch, act = M[f"{side}_feed_sp"], M[f"{side}_sched_sp"], M[f"{side}_actual_sp"]
        out[f"{side}_pre_sp"] = f.where(f.notna(), sch.where(sch.notna(), act))
        out[f"{side}_sp_changed"] = out[f"{side}_pre_sp"].notna() & act.notna() & (out[f"{side}_pre_sp"] != act)
        # a probable whose MLBAM id has no Retrosheet id (debut not yet in the register) -> keep the MLBAM id
        fid, sid = M[f"feed_{side}_prob_id"], M[f"{side}_prob_id"]
        miss = out[f"{side}_pre_sp"].isna()
        rawid = fid.where(fid.notna(), sid)
        out.loc[miss & rawid.notna(), f"{side}_pre_sp"] = "mlbam:" + rawid[miss & rawid.notna()].astype("Int64").astype(str)
    src = np.where(M.home_feed_sp.notna() & M.away_feed_sp.notna(), "feed0",
                   np.where(M.home_sched_sp.notna() & M.away_sched_sp.notna(), "schedule", "actual"))
    out["pre_sp_source"] = src
    out["pre_sp_ts_utc"] = np.where(src == "feed0", M.feed_ts_utc, None)
    out["pre_sp_lead_h"] = np.where(src == "feed0", M.feed_lead_h, np.nan)
    out["home_actual_sp"], out["away_actual_sp"] = M.home_actual_sp, M.away_actual_sp
    out["gamePk"] = M.gamePk
    out.to_parquet(OUT / "probables_clean.parquet", index=False)
    log("probables_clean", out.pre_sp_source.value_counts().to_dict(),
        "changed home/away", int(out.home_sp_changed.sum()), int(out.away_sp_changed.sum()))
    return out



# ------------------------------------------------------------------------------------------- KBO 2021-2022 (eng site)
KBO_PNG = {"LG": "LG Twins", "SK": "SSG Landers", "SSG": "SSG Landers", "NC": "NC Dinos", "KT": "KT Wiz",
           "HT": "KIA Tigers", "OB": "Doosan Bears", "HH": "Hanwha Eagles", "WO": "Kiwoom Heroes",
           "LT": "Lotte Giants", "SS": "Samsung Lions"}


def _cells(tr: str) -> list[str]:
    return [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]


def parse_kbo_day(html: str, date: str) -> list[dict]:
    m = re.search(r'txtSearchDate"[^>]*value="(\d{4})\.(\d{2})\.(\d{2})', html) or \
        re.search(r'value="(\d{4})\.(\d{2})\.(\d{2})\([A-Z]{3}\)"', html)
    shown = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None
    if shown != date:
        return []
    out = []
    blocks = html.split('<div class="scoreboard_time">')[1:]
    for k, b in enumerate(blocks):
        pngs = re.findall(r"/ebl/([a-z]+)/\d{4}/ebl_h31_([A-Z]+)\.png", b)
        state = re.search(r'lblGameState_\d+">([^<]*)<', b)
        sc_a = re.search(r'lblAwayTeamScore_\d+">([^<]*)<', b)
        sc_h = re.search(r'lblHomeTeamScore_\d+">([^<]*)<', b)
        loc = re.search(r'class="local_time">([^<]*)<', b)
        if len(pngs) < 2 or not state:
            continue
        rows = re.findall(r"<tr>\s*<th scope=\"row\">(.*?)</th>(.*?)</tr>", b, re.S)
        line = {}
        if len(rows) >= 2:
            ca, ch = _cells(rows[0][1]), _cells(rows[1][1])
            line = {"a_inn": ca[:15], "h_inn": ch[:15], "a_rheb": ca[15:19], "h_rheb": ch[15:19]}
        out.append({"date": date, "k": k, "kind": pngs[0][0], "away_code": pngs[0][1], "home_code": pngs[1][1],
                    "state": state.group(1).strip(), "as_": sc_a.group(1).strip() if sc_a else None,
                    "hs": sc_h.group(1).strip() if sc_h else None, "local": loc.group(1).strip() if loc else None,
                    **line})
    return out


def _innings(a_inn, h_inn):
    """Line score -> (reg_a, reg_h, innings, a_bat, h_bat). 'X'/'-' = not batted."""
    def val(x):
        return int(x) if re.fullmatch(r"\d+", x or "") else None
    av, hv = [val(x) for x in a_inn], [val(x) for x in h_inn]
    a_bat = sum(v is not None for v in av)
    h_bat = sum(v is not None for v in hv)
    reg_a = sum(v for v in av[:9] if v is not None)
    reg_h = sum(v for v in hv[:9] if v is not None)
    return reg_a, reg_h, max(a_bat, h_bat), min(a_bat, 9), min(h_bat, 9)


def kbo_games() -> pd.DataFrame:
    rows = []
    for f in sorted((RAW / "kbo_eng").glob("sb_*.html.gz")):
        date = f.name[3:13]
        rows += parse_kbo_day(gzip.decompress(f.read_bytes()).decode("utf-8", "ignore"), date)
    K = pd.DataFrame(rows)
    K = K[K.state.eq("FINAL")].copy()
    K["home"] = K.home_code.map(KBO_PNG)
    K["away"] = K.away_code.map(KBO_PNG)
    K["hs"] = pd.to_numeric(K.hs, errors="coerce")
    K["as_"] = pd.to_numeric(K.as_, errors="coerce")
    inn = [_innings(a, h) if isinstance(a, list) else (np.nan,) * 5 for a, h in zip(K.a_inn, K.h_inn)]
    K[["reg_a", "reg_h", "innings", "a_bat", "h_bat"]] = pd.DataFrame(inn, index=K.index)
    K["season"] = K.date.str[:4].astype(int)
    # The site's image path says "regular" for exhibition, regular and post-season games alike. Exhibition games
    # (March) and All-Star games are dropped. Post-season = on/after the first post-season date (2021-10-31 first-place
    # tie-break, then wild card; 2022-10-13 wild card); checked: every club has <= 144 games before it.
    # The site shows no runs for two whole days (2022-05-22, 2022-09-01: 10 games, hits but no runs): left out.
    K = K[K.kind.eq("regular") & (K.date.str[5:] >= "04-01")].sort_values(["date", "k"]).copy()
    po_start = K.season.map({2020: "2020-11-01", 2021: "2021-10-31", 2022: "2022-10-13", 2023: "2023-10-16"})
    K["stage"] = np.where(K.date >= po_start, "PO", "REG")
    K["venue"] = K.local.str.replace(r"\s*\d{1,2}:\d{2}$", "", regex=True)
    K["num"] = K.groupby(["date", "home", "away"]).cumcount()
    K["gid"] = "kboeng:" + K.date.str.replace("-", "") + K.away_code + K.home_code + K.num.astype(str)
    return K


# ------------------------------------------------------------------------------------------- CPBL 2020-2025 (cache)
FS_CACHE = Path.home() / "sports_private_data/audit_20261217/gap_fill/other_r4/raw/flashscore"
FS_CPBL = {"Rakuten Monkeys": "Rakuten Monkeys", "Uni Lions": "Uni-President Lions", "CTBC Brothers": "CTBC Brothers",
           "Fubon Guardians": "Fubon Guardians", "Wei Chuan Dragons": "Wei Chuan Dragons", "TSG Hawks": "TSG Hawks",
           "Eda Rhinos": "Fubon Guardians", "Lamigo Monkeys": "Rakuten Monkeys"}


def _fs_records(text: str):
    stage = None
    for rec in text.split("~"):
        kv = {}
        for part in rec.split("¬"):
            if "÷" in part:
                k, v = part.split("÷", 1)
                kv.setdefault(k, v)
        if "ZA" in kv:
            stage = kv["ZA"]
        elif "AA" in kv:
            kv["_stage"] = stage
            yield kv


def cpbl_games(seasons=range(2015, 2026)) -> pd.DataFrame:
    from datetime import datetime, timezone
    rows = []
    for y in seasons:
        d = FS_CACHE / f"taiwan__cpbl-{y}"
        if not d.exists():
            continue
        texts = []
        page = (d / "page.html").read_text(errors="ignore")
        m = re.search(r"initialFeeds\['results'\]\s*=\s*\{\s*data:\s*`(.*?)`", page, re.S)
        if m:
            texts.append(m.group(1))
        texts += [f.read_text(errors="ignore") for f in sorted(d.glob("feed_*.txt"))]
        for t in texts:
            for kv in _fs_records(t):
                rows.append({"fs_id": kv["AA"], "start_utc": datetime.fromtimestamp(int(kv["AD"]), timezone.utc),
                             "status": kv.get("AB"), "status2": kv.get("AC"), "home_fs": kv.get("AE"),
                             "away_fs": kv.get("AF"), "hs": kv.get("AG"), "as_": kv.get("AH"),
                             "stage_hdr": kv.get("_stage"), "note": kv.get("AM"), "fs_season": y,
                             "h_inn": [kv.get(k) for k in ("BA", "BC", "BE", "BG", "BI", "BK", "BM", "BO", "BQ")],
                             "a_inn": [kv.get(k) for k in ("BB", "BD", "BF", "BH", "BJ", "BL", "BN", "BP", "BR")]})
    C = pd.DataFrame(rows).drop_duplicates("fs_id")
    C = C[C.status.eq("3")].copy()
    C["date"] = C.start_utc.dt.strftime("%Y-%m-%d")  # Taiwan games start 05-12 UTC: UTC date = local date
    C["season"] = C.fs_season
    C["home"] = C.home_fs.map(FS_CPBL)
    C["away"] = C.away_fs.map(FS_CPBL)
    C["hs"] = pd.to_numeric(C.hs, errors="coerce")
    C["as_"] = pd.to_numeric(C.as_, errors="coerce")

    def reg(v):
        x = [int(a) for a in v if a not in (None, "", "X", "-") and re.fullmatch(r"\d+", str(a))]
        return sum(x) if len(x) >= 8 else np.nan
    C["reg_h"] = C.h_inn.map(reg)
    C["reg_a"] = C.a_inn.map(reg)
    st = C.stage_hdr.fillna("")
    C["stage"] = np.where(st.str.contains("stage", case=False) & ~st.str.contains("Play", case=False), "REG",
                          np.where(st.str.contains("Play", case=False), "PLAYOFF", "OTHER"))
    C["gid"] = "fscpbl:" + C.fs_id
    return C


def to_games(D: pd.DataFrame, comp: str, source: str) -> pd.DataFrame:
    out = pd.DataFrame({"comp": comp, "season": D.season.astype(int), "date": D.date, "home": D.home, "away": D.away,
                        "hs": D.hs.astype(int), "as_": D.as_.astype(int),
                        "reg_h": D.get("reg_h", np.nan), "reg_a": D.get("reg_a", np.nan), "sched_inn": 9,
                        "innings": D.get("innings", np.nan), "h_bat": D.get("h_bat", np.nan),
                        "a_bat": D.get("a_bat", np.nan), "home_sp": "", "away_sp": "", "park": "t:" + D.home,
                        "stage": D.stage, "source": source, "gid": D.gid, "neutral": False})
    return out.reset_index(drop=True)


def asia() -> None:
    G = pd.read_parquet(PRIV0 / "games.parquet")
    # ---- KBO: parse, cross-check on the seasons already held (2023 play-by-play rows), keep 2021-2022
    K = kbo_games().dropna(subset=["home", "away", "hs", "as_"])
    held = G[G.comp.eq("KBO")][["date", "home", "away", "hs", "as_"]]
    chk = K[K.season.eq(2023)].merge(held, on=["date", "home", "away"], how="left", suffixes=("", "_held"))
    n_chk = int(chk.hs_held.notna().sum())
    agree = int(((chk.hs == chk.hs_held) & (chk.as_ == chk.as__held)).sum())
    log("KBO 2023 cross-check vs naver_pbp_hf:", n_chk, "matched,", agree, "agree; unmatched", int(chk.hs_held.isna().sum()))
    K2 = K[K.season.isin([2021, 2022])]
    # ---- CPBL: parse cache 2015-2025, cross-check 2015-2019 against the gap-fill rows (same source -> parser check)
    # and 2020 Taiwan Series against the Wikipedia rows; keep 2020-2025
    C = cpbl_games().dropna(subset=["home", "away", "hs", "as_"])
    heldc = G[G.comp.eq("CPBL")][["date", "home", "away", "hs", "as_", "source"]]
    # doubleheaders (two games, same date and clubs) cannot be paired on date and clubs: compared as sorted pairs
    C["_k"] = C.sort_values("start_utc").groupby(["date", "home", "away"]).cumcount()
    heldc = heldc.assign(_dh=heldc.groupby(["date", "home", "away"]).hs.transform("size"))
    cdh = C.groupby(["date", "home", "away"]).hs.transform("size")
    chk2 = C[cdh.eq(1)].merge(heldc[heldc._dh.eq(1)], on=["date", "home", "away"], how="inner", suffixes=("", "_held"))
    agree2 = int(((chk2.hs == chk2.hs_held) & (chk2.as_ == chk2.as__held)).sum())
    log("CPBL cross-check vs held rows:", len(chk2), "matched,", agree2, "agree;", chk2.source.value_counts().to_dict())
    C2 = C[C.season.between(2020, 2025) & C.stage.isin(["REG", "PLAYOFF"])]
    E = pd.concat([to_games(K2, "KBO", "kbo_eng_scoreboard"),
                   to_games(C2, "CPBL", "flashscore_cache_owner_override")], ignore_index=True)
    E = E[~E.gid.isin(G.gid)]
    E.to_parquet(OUT / "extra_games.parquet", index=False)
    log("extra games", E.groupby(["comp", "season"]).size().to_dict())
    pd.DataFrame([{"check": "KBO 2023 eng scoreboard vs held play-by-play rows", "compared": n_chk, "agree": agree},
                  {"check": "CPBL flashscore-cache parse vs held rows (2015-2019 flashscore, 2020 wikipedia)",
                   "compared": len(chk2), "agree": agree2}]).to_csv(OUT / "asia_crosscheck.csv", index=False)


# ------------------------------------------------------------------------------------------- NPB starters (npb.jp)
def _cells_th(tr):
    return [re.sub(r"<[^>]+>", "", c).replace("&nbsp;", "").strip()
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]


def _outs(whole, frac):
    w = int(whole) if re.fullmatch(r"\d+", whole or "") else 0
    f = (frac or "").replace(" ", "")
    return 3 * w + (1 if f in (".1", "1/3") else 2 if f in (".2", "2/3") else 0)


def parse_npb_bis(html: str) -> list[list[dict]] | None:
    """2012-2025 /bis/ game pages: two pitcher tables (visitor first, then home). Columns: name, IP, .frac, BF, H,
    BB, HBP, K, ER. HR allowed comes from the 本塁打 line '( 4回1点 松本 )'."""
    tabs = re.findall(r'<table border="0" cellpadding="1" cellspacing="2" class="gmtbltop">(.*?)</table>', html, re.S)
    # four tables: visitor batting, home batting, visitor pitching, home pitching (headers are split by <br>)
    if len(tabs) != 4:
        return None
    ptabs = tabs[2:]
    hr_line = re.sub(r"<[^>]+>", " ", html[html.find("本塁打"):html.find("本塁打") + 3000]) if "本塁打" in html else ""
    hr_by = re.findall(r"［(.)］[^（(［]*?\d+号\s*[（(]\s*\d+回\d+点\s*([^）)\s]+)\s*[）)]", hr_line)
    out = []
    for t in ptabs:
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)[1:]:
            c = _cells_th(tr)
            if len(c) < 10 or not c[1]:
                continue
            rows.append({"name": c[1], "outs": _outs(c[2], c[3]), "bf": c[4], "h": c[5], "bb": c[6], "hbp": c[7],
                         "k": c[8], "er": c[9], "r": None})
        out.append(rows)
    for side_rows in out:
        for r in side_rows:
            r["hr"] = 0
    # HR: the batter's team mark is given; the pitcher is on the other team -> count by name in the other table
    for _team, pname in hr_by:
        for side_rows in out:
            for r in side_rows:
                if r["name"] == pname:
                    r["hr"] += 1
    return out


def parse_npb_scores(html: str) -> list[list[dict]] | None:
    """2026 /scores/.../box.html: tablefix_t_p (visitor) and tablefix_b_p (home)."""
    out = []
    for tid in ("tablefix_t_p", "tablefix_b_p"):
        i = html.find(f'id="{tid}"')
        if i < 0:
            return None
        j = html.find("チーム計", i)
        t = html[i:j if j > 0 else i + 20000]
        def _ip(m):
            ic = _cells_th(m.group(1))
            return "<td>IP:" + "|".join((ic + ["", ""])[:2]) + "</td>"
        t = re.sub(r'<td>\s*<table class="table_inning">(.*?)</table>\s*</td>', _ip, t, flags=re.S)
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            c = _cells_th(tr)
            if len(c) < 14 or c[1] in ("投手", "") or not c[4].startswith("IP:"):
                continue
            whole, frac = c[4][3:].split("|")
            rows.append({"name": c[1], "outs": _outs(whole, frac), "bf": c[3], "h": c[5], "hr": c[6], "bb": c[7],
                         "hbp": c[8], "k": c[9], "r": c[12], "er": c[13]})
        out.append(rows)
    return out


def npb_starters() -> pd.DataFrame:
    import hashlib
    from fetch_improve import npb_url
    G = pd.read_parquet(PRIV0 / "games.parquet")
    G = G[G.comp.eq("NPB")]
    rows, lines = [], []
    for gid, season, home, away in zip(G.gid, G.season, G.home, G.away):
        p = RAW / "npb_box" / (hashlib.sha1(gid.encode()).hexdigest()[:16] + ".html.gz")
        if not p.exists():
            continue
        html = gzip.decompress(p.read_bytes()).decode("utf-8", "ignore")
        url = npb_url(gid, season) or ""
        T = parse_npb_scores(html) if "/scores/" in url else parse_npb_bis(html)
        if not T or not T[0] or not T[1]:
            continue
        sp = {}
        for side, team, tab in (("away", away, T[0]), ("home", home, T[1])):
            st = tab[0]
            key = f"npb:{team}:{st['name']}"
            sp[side] = key
            lines.append({"gid": gid, "side": side, "sp": key, **{k: st.get(k) for k in
                          ("outs", "bf", "r", "er", "h", "bb", "k", "hr", "hbp")}})
        rows.append({"gid": gid, "comp": "NPB", "home_sp": sp["home"], "away_sp": sp["away"],
                     "sp_basis": "actual starter, npb.jp official game page (first pitcher listed)"})
    S = pd.DataFrame(rows)
    L = pd.DataFrame(lines)
    # 2026 pages (/scores/) spell some names longer than the /bis/ pages of 2012-2025 (e.g. 松本健 vs 松本). Map a
    # 2026 key to the unique same-team /bis/ key whose name is a prefix of it (or vice versa); else keep it.
    se = G.set_index("gid").season
    L["season"] = L.gid.map(se)
    old_keys = set(L.loc[L.season.lt(2026), "sp"])
    by_team: dict = {}
    for k in old_keys:
        _, team, name = k.split(":", 2)
        by_team.setdefault(team, set()).add(name)
    remap = {}
    for k in set(L.loc[L.season.eq(2026), "sp"]) - old_keys:
        _, team, name = k.split(":", 2)
        cand = [n for n in by_team.get(team, ()) if n.startswith(name) or name.startswith(n)]
        if len(cand) == 1:
            remap[k] = f"npb:{team}:{cand[0]}"
    L["sp"] = L.sp.replace(remap)
    S["home_sp"] = S.home_sp.replace(remap)
    S["away_sp"] = S.away_sp.replace(remap)
    L = L.drop(columns="season")
    for c in ("outs", "bf", "r", "er", "h", "bb", "k", "hr", "hbp"):
        L[c] = pd.to_numeric(L[c], errors="coerce")
    return S, L


def asia_sp() -> None:
    S, L = npb_starters()
    S.to_parquet(OUT / "asia_starters.parquet", index=False)
    L.to_parquet(OUT / "asia_starter_lines.parquet", index=False)
    G = pd.read_parquet(PRIV0 / "games.parquet", columns=["gid", "comp", "season"])
    cov = S.merge(G, on=["gid", "comp"]).groupby(["comp", "season"]).size()
    log("asia starters", len(S), cov.to_dict())
    log(L.describe().round(2).to_string())


def coverage() -> None:
    """Committed aggregates only (no per-game rows, no prices)."""
    RES.mkdir(exist_ok=True)
    G = pd.read_parquet(PRIV0 / "games.parquet", columns=["gid", "comp", "season"])
    E = pd.read_parquet(OUT / "extra_games.parquet")
    e = E.groupby(["comp", "season", "stage", "source"]).size().rename("games").reset_index()
    e.to_csv(RES / "coverage_extra_games.csv", index=False)
    pd.read_csv(OUT / "asia_crosscheck.csv").to_csv(RES / "asia_crosscheck.csv", index=False)
    if (OUT / "asia_starters.parquet").exists():
        S = pd.read_parquet(OUT / "asia_starters.parquet")
        n = G[G.comp.isin(["NPB"])].groupby(["comp", "season"]).size().rename("games")
        k = S.merge(G, on=["gid", "comp"]).groupby(["comp", "season"]).size().rename("with_starters")
        c = pd.concat([n, k], axis=1).fillna(0).astype(int).reset_index()
        c["share"] = (c.with_starters / c.games).round(3)
        c.to_csv(RES / "coverage_asia_starters.csv", index=False)
    if (OUT / "weather_pregame.parquet").exists():
        W = pd.read_parquet(OUT / "weather_pregame.parquet")
        w = W.groupby("season").agg(games=("gid", "size"), dayahead_forecast=("wind_out_fc_d1", lambda x: int(x.notna().sum())),
                                    gameday_reading=("temp_gd", lambda x: int(x.notna().sum()))).reset_index()
        w.to_csv(RES / "coverage_weather.csv", index=False)
    P = pd.read_parquet(OUT / "probables_clean.parquet")
    p = P[P.season.ge(2008)].groupby(["season", "pre_sp_source"]).size().unstack(fill_value=0).reset_index()
    p.to_csv(RES / "coverage_probables.csv", index=False)
    log("coverage written")


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
