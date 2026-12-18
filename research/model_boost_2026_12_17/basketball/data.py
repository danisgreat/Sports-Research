"""Assemble the basketball training table for the 17 December 2026 model boost.

Sources (cached raw in ~/sports_private_data/model_boost_2026_12_17/basketball/raw, receipts in tables/receipts.csv):
  * sportsdataverse-data GitHub release assets (ESPN-derived): NBA, NCAA men, WNBA schedules and team boxes.
  * ESPN site API scoreboards by month: NBL Australia (owner override of robots).
  * api-live.euroleague.net v2 games: EuroLeague (E) and EuroCup (U).
  * Gap-fill rows ~/sports_private_data/audit_20261217/gap_fill/combined.csv (fit_allowed=1) for every other
    competition, and for competition-years not covered above (one source per competition-year).
Output: tables/games.parquet, one row per game: date, competition, home, away, hs, as_, neutral, stage, source.
No bookmaker prices are read or written.  Window kept: 2002-10-01 .. 2026-12-15 (older = warm-up).
Run:  python data.py [--offline]
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
RAW = PRIV / "raw"
TAB = PRIV / "tables"
GAP = Path.home() / "sports_private_data/audit_20261217/gap_fill/combined.csv"
END = "2026-12-15"  # last date whose games are admitted (known 16 Dec)
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
RECEIPTS: list[dict] = []
_last = {}


def get(url: str, path: Path, offline=False, binary=False):
    """Fetch with cache, <=1 request/second/host, receipt with sha256."""
    if path.exists() and path.stat().st_size > 0:
        b = path.read_bytes()
        RECEIPTS.append({"url": url, "path": str(path.relative_to(RAW)), "sha256": hashlib.sha256(b).hexdigest(),
                         "bytes": len(b), "status": "cached"})
        return b
    if offline:
        return None
    import requests
    host = url.split("/")[2]
    wait = 1.05 - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=60, headers={"User-Agent": "research-client/1.0"})
            _last[host] = time.time()
            break
        except Exception as e:  # network hiccup
            time.sleep(3)
            r = None
    if r is None or r.status_code != 200:
        RECEIPTS.append({"url": url, "path": "", "sha256": "", "bytes": 0,
                         "status": f"http {getattr(r, 'status_code', 'error')}"})
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    RECEIPTS.append({"url": url, "path": str(path.relative_to(RAW)), "sha256": hashlib.sha256(r.content).hexdigest(),
                     "bytes": len(r.content), "status": "fetched " + datetime.now(timezone.utc).isoformat()})
    return r.content


# ---------------------------------------------------------------- sportsdataverse (NBA, NCAA men, WNBA)
SDV_LEAGUES = {
    "Basketball/NBA": ("espn_nba_schedules/nba_schedule_{y}", "espn_nba_team_boxscores/team_box_{y}", range(2003, 2028)),
    "Basketball/NCAA Division I Men": ("espn_mens_college_basketball_schedules/mbb_schedule_{y}",
                                       "espn_mens_college_basketball_team_boxscores/team_box_{y}", range(2003, 2028)),
    "Basketball/WNBA": ("espn_wnba_schedules/wnba_schedule_{y}", "espn_wnba_team_boxscores/team_box_{y}", range(2003, 2027)),
}


def sdv(offline=False):
    rows, boxes = [], []
    for comp, (sched, box, years) in SDV_LEAGUES.items():
        for y in years:
            f = RAW / "sdv" / (sched.format(y=y).replace("/", "__") + ".parquet")
            if get(SDV + sched.format(y=y) + ".parquet", f, offline) is None:
                continue
            d = pd.read_parquet(f)
            d = d.loc[d.status_type_name.eq("STATUS_FINAL")]
            st = d.season_type.astype(int)
            stage = np.select([st.eq(1), st.eq(3), st.eq(5)], ["PRESEASON", "PLAYOFF", "PLAYIN"], "REG")
            notes = d.get("notes_headline", pd.Series("", index=d.index)).fillna("").astype(str)
            out = pd.DataFrame({
                "date": pd.to_datetime(d.game_date).dt.strftime("%Y-%m-%d"),
                "competition": comp, "home": d.home_display_name.astype(str), "away": d.away_display_name.astype(str),
                "home_id": d.home_id.astype(str), "away_id": d.away_id.astype(str),
                "hs": pd.to_numeric(d.home_score, errors="coerce"), "as_": pd.to_numeric(d.away_score, errors="coerce"),
                "neutral": d.neutral_site.fillna(False).astype(bool).astype(int), "stage": stage,
                "periods": pd.to_numeric(d.status_period, errors="coerce"),
                "reg_periods": pd.to_numeric(d.get("format_regulation_periods", 4), errors="coerce"),
                "game_id": "espn:" + d.game_id.astype(str), "source": "sdv:" + sched.format(y=y), "note": notes})
            if comp == "Basketball/NBA":
                out.loc[notes.str.contains("Cup", case=False) & out.stage.eq("REG"), "stage"] = "NBA_CUP"
                # Preseason is its own competition label (different effort / rosters).
                out.loc[out.stage.eq("PRESEASON"), "competition"] = "Basketball/NBA Preseason"
            if comp == "Basketball/NCAA Division I Men":
                out.loc[out.stage.eq("PLAYOFF"), "neutral"] = 1
            rows.append(out)
            fb = RAW / "sdv" / (box.format(y=y).replace("/", "__") + ".parquet")
            if get(SDV + box.format(y=y) + ".parquet", fb, offline) is None:
                continue
            b = pd.read_parquet(fb)
            keep = {"game_id": "game_id", "team_id": "team_id"}
            cols = ["field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers",
                    "total_turnovers", "three_point_field_goals_attempted", "field_goals_made",
                    "three_point_field_goals_made", "free_throws_made"]
            have = [c for c in cols if c in b]
            b = b[["game_id", "team_id", *have]].copy()
            b["game_id"] = "espn:" + b.game_id.astype(str)
            b["team_id"] = b.team_id.astype(str)
            boxes.append(b)
    return pd.concat(rows, ignore_index=True), pd.concat(boxes, ignore_index=True)


# ---------------------------------------------------------------- ESPN NBL Australia by month
def espn_months(slug, comp, years, offline=False):
    rows = []
    for y in years:
        for m in range(1, 13):
            if (y, m) > (2026, 12):
                break
            url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/{slug}/scoreboard?dates={y}{m:02d}&limit=1000"
            b = get(url, RAW / "espn" / slug / f"{y}{m:02d}.json", offline)
            if b is None:
                continue
            for e in json.loads(b).get("events", []):
                if e["status"]["type"]["name"] != "STATUS_FINAL":
                    continue
                c = e["competitions"][0]
                t = {x["homeAway"]: x for x in c["competitors"]}
                if "home" not in t or "away" not in t:
                    continue
                stype = (e.get("season", {}) or {}).get("type", 2)
                rows.append({"date": pd.Timestamp(e["date"]).tz_convert("Australia/Sydney").strftime("%Y-%m-%d"),
                             "competition": comp, "home": t["home"]["team"]["displayName"],
                             "away": t["away"]["team"]["displayName"],
                             "home_id": str(t["home"]["team"]["id"]), "away_id": str(t["away"]["team"]["id"]),
                             "hs": float(t["home"]["score"]), "as_": float(t["away"]["score"]),
                             "neutral": int(bool(c.get("neutralSite"))), "stage": "PLAYOFF" if stype == 3 else "REG",
                             "periods": e["status"].get("period"), "reg_periods": 4,
                             "game_id": "espn:" + str(e["id"]), "source": "espn:" + slug, "note": ""})
    return pd.DataFrame(rows).drop_duplicates("game_id")


# ---------------------------------------------------------------- EuroLeague / EuroCup official API
def euroleague(offline=False):
    rows = []
    for code, comp in (("E", "Basketball/EuroLeague"), ("U", "Basketball/EuroCup")):
        for y in range(2007, 2027):
            url = f"https://api-live.euroleague.net/v2/competitions/{code}/seasons/{code}{y}/games"
            b = get(url, RAW / "euroleague" / f"{code}{y}.json", offline)
            if b is None:
                continue
            for g in json.loads(b).get("data", []):
                if not g.get("played"):
                    continue
                ph = (g.get("phaseType") or {}).get("code", "")
                rows.append({"date": str(g.get("date") or g.get("localDate"))[:10], "competition": comp,
                             "home": g["local"]["club"]["name"], "away": g["road"]["club"]["name"],
                             "home_id": g["local"]["club"].get("code", ""), "away_id": g["road"]["club"].get("code", ""),
                             "hs": float(g["local"]["score"]), "as_": float(g["road"]["score"]),
                             "neutral": int(bool(g.get("isNeutralVenue")) or ph == "FF"),
                             "stage": {"RS": "REG", "TS": "TOP16", "PO": "PLAYOFF", "FF": "FINAL4"}.get(ph, ph or "REG"),
                             "periods": np.nan, "reg_periods": 4, "game_id": f"el:{g['identifier']}",
                             "source": "euroleague-api", "note": ""})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- gap-fill rows
def gapfill(covered: set[tuple[str, int]]):
    d = pd.read_csv(GAP, low_memory=False)
    d = d.loc[d.sport.eq("Basketball") & d.fit_allowed.eq(1) & d.endpoint.eq("FINAL_INCL_OT")]
    d = d.dropna(subset=["home_score", "away_score", "date"])
    # NBA Cup group/knockout games are already NBA rows in the ESPN-derived schedules (stage NBA_CUP).
    d = d.loc[~d.scope.isin(["Basketball/NBA Cup"])]
    comp = d.scope.astype(str)
    yr = pd.to_datetime(d.date, errors="coerce")
    season = np.where(yr.dt.month >= 7, yr.dt.year, yr.dt.year - 1)
    # One source per competition-year: drop a gap-fill row if a primary source already covers that season.
    keep = [(c, int(s)) not in covered for c, s in zip(comp, season)]
    d, comp = d.loc[keep], comp.loc[keep]
    neutral = d.neutral.astype(str).str.upper().isin(["1", "Y", "TRUE", "1.0"]).astype(int)
    return pd.DataFrame({"date": pd.to_datetime(d.date).dt.strftime("%Y-%m-%d"), "competition": comp,
                         "home": d.home.astype(str), "away": d.away.astype(str), "home_id": "", "away_id": "",
                         "hs": d.home_score.astype(float), "as_": d.away_score.astype(float), "neutral": neutral,
                         "stage": d.stage.fillna("REG").astype(str), "periods": np.nan, "reg_periods": 4,
                         "game_id": "gap:" + d.source_id.astype(str) + ":" + d.index.astype(str),
                         "source": "gap_fill:" + d.source_id.astype(str), "note": ""})


def season_of(dates: pd.Series, comp: pd.Series) -> np.ndarray:
    t = pd.to_datetime(dates)
    summer = comp.isin(["Basketball/WNBA"]) | comp.str.contains("Korisliiga|LNBP|El Salvador|Algeria|China NBL|PBA",
                                                                 regex=True)
    return np.where(summer, t.dt.year, np.where(t.dt.month >= 7, t.dt.year, t.dt.year - 1))


def build(offline=False):
    TAB.mkdir(parents=True, exist_ok=True)
    a, box = sdv(offline)
    print("sdv", len(a), flush=True)
    n = espn_months("nbl", "Basketball/NBL", range(2011, 2027), offline)
    print("nbl", len(n), flush=True)
    e = euroleague(offline)
    print("euroleague", len(e), flush=True)
    prim = pd.concat([a, n, e], ignore_index=True)
    prim["season"] = season_of(prim.date, prim.competition)
    covered = set(zip(prim.competition, prim.season.astype(int)))
    g = gapfill(covered)
    g["season"] = season_of(g.date, g.competition)
    print("gap", len(g), flush=True)
    d = pd.concat([prim, g], ignore_index=True)
    d = d.dropna(subset=["hs", "as_"])
    d = d.loc[(d.hs > 0) & (d.as_ > 0) & (d.hs + d.as_ >= 60) & (d.hs != d.as_)]  # basketball incl OT has no ties
    d = d.loc[(d.date >= "2002-10-01") & (d.date <= END)]
    d = d.drop_duplicates(["competition", "date", "home", "away"])
    d = d.sort_values(["date", "competition", "game_id"]).reset_index(drop=True)
    d.to_parquet(TAB / "games.parquet", index=False)
    box.to_parquet(TAB / "team_box.parquet", index=False)
    rc = pd.DataFrame(RECEIPTS)
    rc.to_csv(TAB / "receipts.csv", index=False)
    summ = d.assign(year=d.date.str[:4]).groupby(["competition", "source"]).agg(
        games=("date", "size"), first=("date", "min"), last=("date", "max")).reset_index()
    return d, summ, rc


if __name__ == "__main__":
    d, summ, rc = build("--offline" in sys.argv)
    pd.set_option("display.width", 220, "display.max_rows", 400)
    print(summ.groupby("competition").agg(games=("games", "sum"), first=("first", "min"), last=("last", "max"))
          .sort_values("games", ascending=False).to_string())
    print(rc.status.str[:7].value_counts())
