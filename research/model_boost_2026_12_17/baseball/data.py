"""Assemble the baseball training table (private output) with receipts.

Output (private, ~/sports_private_data/model_boost_2026_12_17/baseball/):
  games.parquet   one row per completed game: comp, season, date, home, away, hs, as_, reg_h, reg_a, sched_inn,
                  innings, home_sp, away_sp (pitcher keys, '' if unknown), park, stage, source, gid
  starters.parquet  starter lines where the source has them (MLB Retrosheet, KBO play-by-play): gid, side, sp,
                  outs, bf, r, er, h, bb, k, hr
  sources.csv     rows by competition, season and source (the receipt summary; raw receipts sit next to raw files)

Competition sources (one source per competition-season):
  MLB          Retrosheet season CSVs 2006-2026 (gameinfo/teamstats/pitching). Starters = actual starters
               (probable pitchers are announced the day before; actual starter differs in a few % of games).
  Triple-A IL / PCL, Mexican League, winter leagues, WBC/international: MLB statsapi schedule with probablePitcher.
  NPB          npb.jp official calendars (gap-fill npb_official 2012-2020, fresh 2021-2026). No starters.
  KBO          gap-fill dentearl_kbo 2012-2020; Naver-derived play-by-play (HF slothman3878/kbo_playbyplay,
               CC-BY-4.0) 2023-2026 with starters. 2021-2022 not available from an allowed source.
  CPBL         gap-fill rows (flashscore 2015-2019, lokcyi 2026, small others). No starters.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
RAW = PRIVATE / "raw"
GAP = Path.home() / "sports_private_data/audit_20261217/gap_fill/combined.csv"

NPB_ABBR = {
    "巨": "Yomiuri Giants", "中": "Chunichi Dragons", "ヤ": "Tokyo Yakult Swallows", "デ": "Yokohama DeNA BayStars",
    "神": "Hanshin Tigers", "広": "Hiroshima Toyo Carp", "西": "Saitama Seibu Lions",
    "日": "Hokkaido Nippon-Ham Fighters", "オ": "ORIX Buffaloes", "ロ": "Chiba Lotte Marines",
    "ソ": "Fukuoka SoftBank Hawks", "楽": "Tohoku Rakuten Golden Eagles",
}
KBO_CODE = {
    "LG": "LG Twins", "SK": "SSG Landers", "NC": "NC Dinos", "KT": "KT Wiz", "HT": "KIA Tigers",
    "OB": "Doosan Bears", "HH": "Hanwha Eagles", "WO": "Kiwoom Heroes", "LT": "Lotte Giants", "SS": "Samsung Lions",
}
CPBL_NAME = {
    "中信兄弟": "CTBC Brothers", "CTBC Brothers": "CTBC Brothers",
    "樂天桃猿": "Rakuten Monkeys", "Lamigo桃猿": "Rakuten Monkeys", "Rakuten Monkeys": "Rakuten Monkeys",
    "Lamigo Monkeys": "Rakuten Monkeys",
    "統一7-ELEVEn獅": "Uni-President Lions", "Uni Lions": "Uni-President Lions", "Uni-President Lions": "Uni-President Lions",
    "富邦悍將": "Fubon Guardians", "Fubon Guardians": "Fubon Guardians", "義大犀牛": "Fubon Guardians",
    "Eda Rhinos": "Fubon Guardians", "EDA Rhinos": "Fubon Guardians",
    "味全龍": "Wei Chuan Dragons", "Wei Chuan Dragons": "Wei Chuan Dragons",
    "台鋼雄鷹": "TSG Hawks", "TSG Hawks": "TSG Hawks",
}
RS_TEAM = {
    "ANA": "Los Angeles Angels", "ARI": "Arizona Diamondbacks", "ATL": "Atlanta Braves", "BAL": "Baltimore Orioles",
    "BOS": "Boston Red Sox", "CHA": "Chicago White Sox", "CHN": "Chicago Cubs", "CIN": "Cincinnati Reds",
    "CLE": "Cleveland Guardians", "COL": "Colorado Rockies", "DET": "Detroit Tigers", "FLO": "Miami Marlins",
    "MIA": "Miami Marlins", "HOU": "Houston Astros", "KCA": "Kansas City Royals", "LAN": "Los Angeles Dodgers",
    "MIL": "Milwaukee Brewers", "MIN": "Minnesota Twins", "NYA": "New York Yankees", "NYN": "New York Mets",
    "OAK": "Athletics", "ATH": "Athletics", "PHI": "Philadelphia Phillies", "PIT": "Pittsburgh Pirates",
    "SDN": "San Diego Padres", "SEA": "Seattle Mariners", "SFN": "San Francisco Giants", "SLN": "St. Louis Cardinals",
    "TBA": "Tampa Bay Rays", "TEX": "Texas Rangers", "TOR": "Toronto Blue Jays", "WAS": "Washington Nationals",
    "MON": "Washington Nationals",
}
WINTER_ALIAS = {"Liga de Beisbol Profesional de Puerto Rico": "Liga de Beisbol Profesional Roberto Clemente"}
STAGE_RS = {"regular": "REG", "wildcard": "PO", "divisionseries": "PO", "lcs": "PO", "worldseries": "PO"}


def retrosheet():
    games, starters = [], []
    for z in sorted((RAW / "retrosheet").glob("*csvs.zip")):
        y = z.name[:4]
        with zipfile.ZipFile(z) as f:
            gi = pd.read_csv(io.BytesIO(f.read(f"{y}gameinfo.csv")), low_memory=False)
            ts = pd.read_csv(io.BytesIO(f.read(f"{y}teamstats.csv")), low_memory=False)
            pi = pd.read_csv(io.BytesIO(f.read(f"{y}pitching.csv")), low_memory=False)
        gi = gi.loc[gi.gametype.isin(STAGE_RS)].copy()
        inn = [c for c in ts.columns if re.fullmatch(r"inn\d+", c)]
        ts = ts.loc[ts.stattype.eq("value")] if "stattype" in ts else ts
        ts = ts.drop_duplicates(["gid", "vishome"])
        line = ts.set_index(["gid", "vishome"])
        for side in ("h", "v"):
            sub = line.xs(side, level="vishome")
            gi[side + "_sp"] = gi.gid.map(sub["start_f1"])
            vals = sub[inn].apply(pd.to_numeric, errors="coerce")
            gi[side + "_played"] = gi.gid.map(vals.notna().sum(axis=1))
            gi[side + "_inn"] = gi.gid.map(pd.Series(list(vals.to_numpy()), index=vals.index))
        sched = gi.innings.fillna(9).astype(int).to_numpy()
        gi["reg_h"] = [np.nansum(a[:k]) if isinstance(a, np.ndarray) else np.nan for a, k in zip(gi.h_inn, sched)]
        gi["reg_a"] = [np.nansum(a[:k]) if isinstance(a, np.ndarray) else np.nan for a, k in zip(gi.v_inn, sched)]
        gi["innings_played"] = gi[["h_played", "v_played"]].max(axis=1)
        out = pd.DataFrame({
            "comp": "MLB", "season": gi.season.astype(int),
            "date": pd.to_datetime(gi.date.astype(str)).dt.strftime("%Y-%m-%d"),
            "home": gi.hometeam.map(RS_TEAM), "away": gi.visteam.map(RS_TEAM), "hs": gi.hruns, "as_": gi.vruns,
            "reg_h": gi.reg_h, "reg_a": gi.reg_a, "sched_inn": sched, "innings": gi.innings_played,
            "h_bat": np.minimum(gi.h_played, sched), "a_bat": np.minimum(gi.v_played, sched),
            "home_sp": "rs:" + gi.h_sp.fillna("").astype(str), "away_sp": "rs:" + gi.v_sp.fillna("").astype(str),
            "park": "rs:" + gi.site.astype(str), "stage": gi.gametype.map(STAGE_RS),
            "source": "retrosheet", "gid": "rs:" + gi.gid, "start_time": gi.starttime.astype(str),
            "number": gi.number,
        })
        games.append(out)
        p = pi.loc[pi.p_gs.eq(1) & pi.gid.isin(gi.gid)]
        starters.append(pd.DataFrame({
            "gid": "rs:" + p.gid, "side": np.where(p.vishome.eq("h"), "home", "away"), "sp": "rs:" + p.id,
            "outs": p.p_ipouts, "bf": p.p_bfp, "r": p.p_r, "er": p.p_er, "h": p.p_h,
            "bb": p.p_w + p.p_hbp.fillna(0), "k": p.p_k, "hr": p.p_hr,
        }))
    return pd.concat(games, ignore_index=True), pd.concat(starters, ignore_index=True)


def comp_of(sport, league_name, league_id, gtype):
    if sport == 1:
        return "MLB"
    if sport == 11:
        if "Mexic" in league_name:
            return "Mexico LMB"
        if "Pacific" in league_name or "West" in league_name:
            return "Triple-A Pacific Coast League"
        if "International" in league_name or "East" in league_name:
            return "Triple-A International League"
        return None
    if sport == 23:
        return "Mexico LMB" if league_id == 125 else None
    if sport == 51:
        return "World Baseball Classic" if "Classic" in league_name else None
    if sport == 17:
        return WINTER_ALIAS.get(league_name, league_name) or None
    return None


def statsapi(sports=(11, 17, 23, 51)):
    rows = []
    for f in sorted((RAW / "statsapi").glob("sched_*_*_*.json")):
        sport = int(f.name.split("_")[1])
        if sport not in sports:
            continue
        d = json.loads(f.read_text())
        for day in d.get("dates", []):
            for g in day["games"]:
                st = g["status"]
                if st.get("abstractGameState") != "Final" or st.get("codedGameState") not in ("F", "O"):
                    continue
                h, a = g["teams"]["home"], g["teams"]["away"]
                if "score" not in h or "score" not in a:
                    continue
                lg = h["team"].get("league", {})
                comp = comp_of(sport, lg.get("name", ""), lg.get("id"), g.get("gameType"))
                if comp is None:
                    continue
                ls = g.get("linescore", {})
                sched = int(ls.get("scheduledInnings", 9) or 9)
                inns = ls.get("innings", [])
                rh = sum((i.get("home", {}).get("runs") or 0) for i in inns[:sched]) if inns else np.nan
                ra = sum((i.get("away", {}).get("runs") or 0) for i in inns[:sched]) if inns else np.nan
                rows.append({
                    "comp": comp, "season": int(str(g["season"])[:4]), "date": g["officialDate"],
                    "home": h["team"].get("name", str(h["team"].get("id"))), "away": a["team"].get("name", str(a["team"].get("id"))), "hs": h["score"], "as_": a["score"],
                    "reg_h": rh, "reg_a": ra, "sched_inn": sched, "innings": len(inns) if inns else np.nan,
                    "h_bat": sum("runs" in i.get("home", {}) for i in inns[:sched]) if inns else np.nan,
                    "a_bat": sum("runs" in i.get("away", {}) for i in inns[:sched]) if inns else np.nan,
                    "home_sp": "mlbam:" + str(h.get("probablePitcher", {}).get("id", "")) if h.get("probablePitcher") else "",
                    "away_sp": "mlbam:" + str(a.get("probablePitcher", {}).get("id", "")) if a.get("probablePitcher") else "",
                    "park": "v:" + str(g.get("venue", {}).get("id", "")),
                    "stage": "REG" if g.get("gameType") == "R" else "PO",
                    "source": f"statsapi_{sport}", "gid": f"mlbam:{g['gamePk']}", "start_time": g.get("gameDate", ""),
                    "number": g.get("gameNumber", 1), "neutral_flag": g.get("isTie", False),
                })
    d = pd.DataFrame(rows).drop_duplicates("gid")
    return d


def npb_fresh():
    rows = []
    pat = re.compile(r'href="/bis/(\d{4})/games/s(\d{8})(\d+)\.html">\s*(\S)\s*(\d+)\s*-\s*(\d+)\s*(\S)\s*<')
    for f in sorted((RAW / "npb").glob("cal_*.html")):
        t = f.read_text(encoding="utf8", errors="replace")
        for y, ymd, num, hh, hs, as_, aa in pat.findall(t):
            if hh not in NPB_ABBR or aa not in NPB_ABBR:
                continue
            rows.append({
                "comp": "NPB", "season": int(y), "date": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}",
                "home": NPB_ABBR[hh], "away": NPB_ABBR[aa], "hs": int(hs), "as_": int(as_),
                "sched_inn": 9, "stage": "REG", "source": "npb_official", "gid": f"npb:{ymd}{num}",
                "home_sp": "", "away_sp": "", "park": "t:" + NPB_ABBR[hh],
            })
    jp = {"巨人": "Yomiuri Giants", "中日": "Chunichi Dragons", "ヤクルト": "Tokyo Yakult Swallows",
          "DeNA": "Yokohama DeNA BayStars", "阪神": "Hanshin Tigers", "広島": "Hiroshima Toyo Carp",
          "西武": "Saitama Seibu Lions", "日本ハム": "Hokkaido Nippon-Ham Fighters", "オリックス": "ORIX Buffaloes",
          "ロッテ": "Chiba Lotte Marines", "ソフトバンク": "Fukuoka SoftBank Hawks", "楽天": "Tohoku Rakuten Golden Eagles"}
    pat2 = re.compile(r'<div class="team1">([^<]+)</div>\s*<a href="/scores/(\d{4})/(\d{4})/([^/"]+)/">\s*'
                      r'<div class="score1">(\d+)</div>\s*<div class="state">[^<]*</div>\s*<div class="score2">(\d+)</div>'
                      r'\s*</a>\s*<div class="team2">([^<]+)</div>')
    for f in sorted((RAW / "npb").glob("sched_*.html")):
        t = f.read_text(encoding="utf8", errors="replace")
        for h, y, md, slug, hs, as_, a in pat2.findall(t):
            h, a = h.strip(), a.strip()
            if h not in jp or a not in jp:
                continue
            rows.append({
                "comp": "NPB", "season": int(y), "date": f"{y}-{md[:2]}-{md[2:]}", "home": jp[h], "away": jp[a],
                "hs": int(hs), "as_": int(as_), "sched_inn": 9, "stage": "REG", "source": "npb_official",
                "gid": f"npb:{y}{md}{slug}", "home_sp": "", "away_sp": "", "park": "t:" + jp[h],
            })
    return pd.DataFrame(rows).drop_duplicates("gid")


def kbo_fresh():
    games, starters = [], []
    for f in sorted((RAW / "kbo").glob("kbo_pbp_*.parquet")):
        d = pd.read_parquet(f)
        d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"])
        last = d.groupby("game_pk").tail(1).set_index("game_pk")
        for side, half in (("home", "top"), ("away", "bot")):  # home pitcher pitches in the top half
            sub = d.loc[d.inning_topbot.eq(half)]
            first = sub.groupby("game_pk").pitcher.first()
            pa = sub.drop_duplicates(["game_pk", "at_bat_number"], keep="last")
            pa = pa.loc[pa.pitcher.eq(pa.game_pk.map(first))]
            ev = pa.events.fillna("")
            agg = pa.assign(
                outs=(pa.post_outs - pa.outs_when_up).clip(lower=0),
                k=ev.str.startswith("strikeout"), bb=ev.isin(["walk", "intent_walk", "hit_by_pitch"]),
                hr=ev.eq("home_run"), h=ev.isin(["single", "double", "triple", "home_run"]),
            ).groupby("game_pk").agg(outs=("outs", "sum"), bf=("at_bat_number", "size"), r=("runs_scored", "sum"),
                                     k=("k", "sum"), bb=("bb", "sum"), hr=("hr", "sum"), h=("h", "sum"))
            starters.append(pd.DataFrame({
                "gid": "kbo:" + agg.index, "side": side, "sp": "kbo:" + agg.index.map(first).astype(str),
                "outs": agg.outs.to_numpy(), "bf": agg.bf.to_numpy(), "r": agg.r.to_numpy(), "er": np.nan,
                "h": agg.h.to_numpy(), "bb": agg.bb.to_numpy(), "k": agg.k.to_numpy(), "hr": agg.hr.to_numpy(),
            }))
            last["sp_" + side] = first
        inn = d.groupby("game_pk").inning.max()
        reg = d.loc[d.inning <= 9]
        h_bat = reg.loc[reg.inning_topbot.eq("bot")].groupby("game_pk").inning.nunique()
        a_bat = reg.loc[reg.inning_topbot.eq("top")].groupby("game_pk").inning.nunique()
        regl = reg.groupby("game_pk").tail(1).set_index("game_pk")
        games.append(pd.DataFrame({
            "comp": "KBO", "season": pd.to_datetime(last.game_date).dt.year, "date": last.game_date.astype(str),
            "home": last.home_team.map(KBO_CODE), "away": last.away_team.map(KBO_CODE),
            "hs": last.post_home_score, "as_": last.post_away_score, "sched_inn": 9, "innings": inn,
            "reg_h": regl.post_home_score.reindex(last.index), "reg_a": regl.post_away_score.reindex(last.index),
            "h_bat": h_bat.reindex(last.index), "a_bat": a_bat.reindex(last.index),
            "home_sp": "kbo:" + last.sp_home.astype(str), "away_sp": "kbo:" + last.sp_away.astype(str),
            "park": "t:" + last.home_team.map(KBO_CODE), "stage": "REG", "source": "naver_pbp_hf",
            "gid": "kbo:" + last.index,
        }))
    return pd.concat(games, ignore_index=True), pd.concat(starters, ignore_index=True)


def gapfill():
    g = pd.read_csv(GAP, low_memory=False)
    g = g.loc[g.sport.eq("Baseball") & g.fit_allowed.eq(1)]
    keep = {
        "Baseball/NPB": ("npb_official",), "Baseball/KBO": ("dentearl_kbo",),
        "Baseball/CPBL": ("flashscore", "lokcyi_cpbl", "derek_cpbl", "wikipedia_en", "zhwiki_taiwan_series"),
    }
    out = []
    for scope, srcs in keep.items():
        s = g.loc[g.scope.eq(scope) & g.source_id.isin(srcs)].copy()
        # one source per competition-year: take the source with most rows that year
        best = s.groupby(["year", "source_id"]).size().reset_index().sort_values(0).drop_duplicates("year", keep="last")
        s = s.merge(best[["year", "source_id"]], on=["year", "source_id"])
        comp = scope.split("/")[1]
        if comp == "CPBL":
            s["home"], s["away"] = s.home.map(CPBL_NAME), s.away.map(CPBL_NAME)
            s = s.dropna(subset=["home", "away"])
        out.append(pd.DataFrame({
            "comp": comp, "season": s.season.astype(int), "date": s.date, "home": s.home, "away": s.away,
            "hs": s.home_score, "as_": s.away_score, "sched_inn": 9, "stage": s.stage.fillna("REG").replace({"": "REG"}),
            "source": "gapfill:" + s.source_id, "gid": "gf:" + s.source_id + ":" + s.source_ref.astype(str).str[:60] + ":" + s.date,
            "home_sp": "", "away_sp": "", "park": "t:" + s.home, "neutral": s.neutral.fillna(0).astype(str).eq("1"),
        }))
    return pd.concat(out, ignore_index=True)


def build():
    rs, rs_st = retrosheet()
    sa = statsapi()
    npb = npb_fresh()
    kbo, kbo_st = kbo_fresh()
    gf = gapfill()
    # NPB: gap fill through 2020, fresh calendars from 2021; KBO: gap fill through 2020, play-by-play from 2023.
    gf = gf.loc[~(gf.comp.eq("NPB") & gf.season.ge(2021)) & ~(gf.comp.eq("KBO") & gf.season.ge(2023))]
    d = pd.concat([rs, sa, npb, kbo, gf], ignore_index=True)
    d["neutral"] = d.get("neutral", False)
    d["neutral"] = d.neutral.fillna(False).astype(bool)
    d.loc[d.comp.eq("World Baseball Classic"), "neutral"] = True
    d = d.dropna(subset=["hs", "as_", "home", "away", "date"])
    d = d.loc[(d.date >= "2006-01-01") & (d.date <= "2026-12-15")]
    d["hs"], d["as_"] = d.hs.astype(int), d.as_.astype(int)
    for c in ("home_sp", "away_sp"):
        d[c] = d[c].fillna("").replace({"rs:": "", "rs:nan": "", "kbo:nan": ""})
    d["sched_inn"] = d.sched_inn.fillna(9).astype(int)
    d = d.drop_duplicates("gid").sort_values(["date", "comp", "gid"]).reset_index(drop=True)
    st = pd.concat([rs_st, kbo_st], ignore_index=True)
    st = st.loc[st.gid.isin(d.gid)]
    PRIVATE.mkdir(parents=True, exist_ok=True)
    keep = ["comp", "season", "date", "home", "away", "hs", "as_", "reg_h", "reg_a", "sched_inn", "innings", "h_bat", "a_bat",
            "home_sp", "away_sp", "park", "stage", "source", "gid", "neutral"]
    d[keep].to_parquet(PRIVATE / "games.parquet", index=False)
    st.to_parquet(PRIVATE / "starters.parquet", index=False)
    summ = d.groupby(["comp", "season", "source"]).agg(
        games=("gid", "size"), first=("date", "min"), last=("date", "max"),
        with_starters=("home_sp", lambda s: int((s != "").sum()))).reset_index()
    summ.to_csv(PRIVATE / "sources.csv", index=False)
    return d, st, summ


if __name__ == "__main__":
    d, st, summ = build()
    print(len(d), len(st))
    print(summ.groupby("comp").agg(games=("games", "sum"), first=("first", "min"), last=("last", "max"),
                                   sp=("with_starters", "sum")).to_string())


def pitcher_names():
    """Pitcher key -> display name (Retrosheet allplayers, statsapi probablePitcher, KBO play-by-play)."""
    names = {}
    for z in sorted((RAW / "retrosheet").glob("*csvs.zip")):
        y = z.name[:4]
        with zipfile.ZipFile(z) as f:
            ap = pd.read_csv(io.BytesIO(f.read(f"{y}allplayers.csv")), low_memory=False)
        for i, fi, la in ap[["id", "first", "last"]].itertuples(index=False):
            names["rs:" + str(i)] = f"{fi} {la}"
    for f in sorted((RAW / "statsapi").glob("sched_*_*_*.json")):
        for day in json.loads(f.read_text()).get("dates", []):
            for g in day["games"]:
                for s in ("home", "away"):
                    pp = g["teams"][s].get("probablePitcher")
                    if pp and pp.get("fullName"):
                        names["mlbam:" + str(pp["id"])] = pp["fullName"]
    for f in sorted((RAW / "kbo").glob("kbo_pbp_*.parquet")):
        k = pd.read_parquet(f, columns=["pitcher", "pitcher_name"]).drop_duplicates()
        for i, n in k.itertuples(index=False):
            names["kbo:" + str(i)] = n
    s = pd.Series(names, name="name")
    s.index.name = "sp"
    s.reset_index().to_parquet(PRIVATE / "pitcher_names.parquet", index=False)
    return s
