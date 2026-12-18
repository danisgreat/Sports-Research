"""Private line tables from the improvement round's raw odds (DATA agent, 18 Dec 2026).

    python lines_tables.py ncaa      # raw/espn_core_odds_ncaa.jsonl.gz -> tables/ncaa_lines.parquet
    python lines_tables.py nbl       # raw/betexplorer_nbl.jsonl        -> tables/nbl_lines.parquet
    python lines_tables.py all

ncaa_lines (one row per game, the market round's mk_games column names so the model agent can stack it under
mk_games.parquet): game_id, date, home, away, source "ESPNcore", provider (the pre-game book used), spread_home, total
(closing-type), spread_open, total_open (only 2023-24 on; 2021-22 and 2022-23 hold each book's last pre-tip line only),
decimal prices dec_home_spread, dec_away_spread, dec_over, dec_under (+ _open) and ml_dec_home/away, price flags
spread_price_assumed / total_price_assumed (True when the book gave no price: -110 both sides assumed downstream),
plus a cross-book consensus: cons_spread_home / cons_total (median of the books' closing-type lines), n_books.
In-play books ('Live Odds') are dropped: their 'current' line is in-game.

nbl_lines: one row per finished NBL match on betexplorer: date (match start, UTC as shown), home, away, scores,
book, the handicap ladder's main line (the pair of prices closest to even) as spread_home with decimal prices,
the total's main line with over/under prices, 1X2-free home/away prices ('ha'), and the price timestamps (betexplorer
'created', when the price shown was set = the last change before the start: closing-type).
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
PRIV = PRIV0 / "improve_data"
RAW = PRIV / "raw"
NCAA = "Basketball/NCAA Division I Men"
# pre-game books in order of preference (ids as ESPN core odds gives them)
BOOK_PREF = ["100", "40", "58", "47", "31", "45", "52", "43", "41", "36", "48", "50", "25", "53", "38"]


def _f(x):
    try:
        v = float(str(x).replace("+", "")) if x not in (None, "") else np.nan
    except ValueError:
        v = np.nan
    return v


def _am_to_dec(a):
    a = _f(a)
    if not np.isfinite(a) or a == 0:
        return np.nan
    return 1 + (a / 100 if a > 0 else 100 / -a)


def _dec(node):
    """{'value'/'decimal': 1.909, 'american': '-110'} -> decimal price, or nan"""
    if not isinstance(node, dict):
        return np.nan
    for k in ("decimal", "value"):
        if node.get(k) not in (None, ""):
            v = _f(node[k])
            if np.isfinite(v) and v > 1:
                return v
    return _am_to_dec(node.get("american"))


def _line(node):
    """pointSpread / total node -> the line (american / alternateDisplayValue carry the line there)"""
    if not isinstance(node, dict):
        return np.nan
    for k in ("american", "alternateDisplayValue"):
        v = node.get(k)
        if v not in (None, ""):
            v = _f(str(v).lstrip("ou"))
            if np.isfinite(v):
                return v
    return np.nan


def parse_item(it):
    """one book's odds object -> dict of open/close lines and prices (home spread sign: negative = home favoured)"""
    h, a = it.get("homeTeamOdds") or {}, it.get("awayTeamOdds") or {}
    r = {"provider_id": str((it.get("provider") or {}).get("id")), "provider": (it.get("provider") or {}).get("name")}
    for when in ("open", "close", "current"):
        hs = _line((h.get(when) or {}).get("pointSpread"))
        as_ = _line((a.get(when) or {}).get("pointSpread"))
        if not np.isfinite(hs) and np.isfinite(as_):
            hs = -as_
        r[f"spread_{when}"] = hs
        r[f"dec_home_spread_{when}"] = _dec((h.get(when) or {}).get("spread"))
        r[f"dec_away_spread_{when}"] = _dec((a.get(when) or {}).get("spread"))
        r[f"ml_dec_home_{when}"] = _dec((h.get(when) or {}).get("moneyLine"))
        r[f"ml_dec_away_{when}"] = _dec((a.get(when) or {}).get("moneyLine"))
        t = it.get(when) or {}
        r[f"total_{when}"] = _line(t.get("total"))
        r[f"dec_over_{when}"] = _dec(t.get("over"))
        r[f"dec_under_{when}"] = _dec(t.get("under"))
    # the top-level fields are the book's current line (pre-2023 seasons carry nothing else)
    if not np.isfinite(r["spread_current"]):
        r["spread_current"] = _f(it.get("spread"))
    if not np.isfinite(r["total_current"]):
        r["total_current"] = _f(it.get("overUnder"))
    if not np.isfinite(r["dec_over_current"]):
        r["dec_over_current"] = _am_to_dec(it.get("overOdds"))
        r["dec_under_current"] = _am_to_dec(it.get("underOdds"))
    if not np.isfinite(r["dec_home_spread_current"]):
        r["dec_home_spread_current"] = _am_to_dec(h.get("spreadOdds"))
        r["dec_away_spread_current"] = _am_to_dec(a.get("spreadOdds"))
    if not np.isfinite(r["ml_dec_home_current"]):
        r["ml_dec_home_current"] = _am_to_dec(h.get("moneyLine"))
        r["ml_dec_away_current"] = _am_to_dec(a.get("moneyLine"))
    return r


def read_ncaa_raw():
    f = RAW / "espn_core_odds_ncaa.jsonl.gz"
    recs = {}
    with gzip.open(f, "rt") as fh:
        try:
            for line in fh:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                recs[r["event"]] = r
        except (EOFError, gzip.BadGzipFile):
            pass
    return recs


def ncaa():
    recs = read_ncaa_raw()
    g = pd.read_parquet(PRIV0 / "tables/oot_ext.parquet", columns=["game_id", "date", "competition", "home", "away"])
    g = g.loc[g.competition.eq(NCAA)].drop_duplicates("game_id").set_index("game_id")
    rows, nbooks_seen = [], {}
    for ev, r in recs.items():
        gid = "espn:" + ev
        items = ((r.get("body") or {}).get("items") or []) if r.get("status") == 200 else []
        books = [parse_item(it) for it in items if "live" not in str((it.get("provider") or {}).get("name")).lower()]
        for b in books:
            nbooks_seen[b["provider"]] = nbooks_seen.get(b["provider"], 0) + 1
        row = {"game_id": gid, "fetched_utc": r.get("fetched_utc"), "n_books": 0}
        if books:
            # closing-type line per book: 'close' if given, else the book's last ('current') line
            for b in books:
                b["spread_ct"] = b["spread_close"] if np.isfinite(b["spread_close"]) else b["spread_current"]
                b["total_ct"] = b["total_close"] if np.isfinite(b["total_close"]) else b["total_current"]
                b["close_from"] = "close" if np.isfinite(b["spread_close"]) or np.isfinite(b["total_close"]) else "current"
            # 1001 accuscore / 1002 teamrankings / 1003 numberfire are projection sites and 1004 the site consensus,
            # not books: used only when no book is there
            real = [b for b in books if not (b["provider_id"].startswith("100") and len(b["provider_id"]) == 4)]
            pool = real or books
            sp = [b["spread_ct"] for b in pool if np.isfinite(b["spread_ct"])]
            tt = [b["total_ct"] for b in pool if np.isfinite(b["total_ct"]) and b["total_ct"] > 50]
            row.update(n_books=len(pool), cons_spread_home=float(np.median(sp)) if sp else np.nan,
                       cons_total=float(np.median(tt)) if tt else np.nan)
            pref = {k: i for i, k in enumerate(BOOK_PREF)}
            pool = sorted(pool, key=lambda b: (not (np.isfinite(b["spread_ct"]) and np.isfinite(b["total_ct"])),
                                               pref.get(b["provider_id"], 99)))
            b = pool[0]
            cf = b["close_from"]
            pfx = "close" if cf == "close" else "current"
            row.update(provider=b["provider"], provider_id=b["provider_id"], close_from=cf,
                       spread_home=b["spread_ct"], total=b["total_ct"] if b["total_ct"] > 50 else np.nan,
                       dec_home_spread=b[f"dec_home_spread_{pfx}"], dec_away_spread=b[f"dec_away_spread_{pfx}"],
                       dec_over=b[f"dec_over_{pfx}"], dec_under=b[f"dec_under_{pfx}"],
                       ml_dec_home=b[f"ml_dec_home_{pfx}"], ml_dec_away=b[f"ml_dec_away_{pfx}"],
                       spread_open=b["spread_open"], total_open=b["total_open"] if b["total_open"] > 50 else np.nan,
                       dec_home_spread_open=b["dec_home_spread_open"], dec_away_spread_open=b["dec_away_spread_open"],
                       dec_over_open=b["dec_over_open"], dec_under_open=b["dec_under_open"])
            # a closing price missing on the chosen side -> assumed -110 downstream
            row["spread_price_assumed"] = not (np.isfinite(row["dec_home_spread"]) and np.isfinite(row["dec_away_spread"]))
            row["total_price_assumed"] = not (np.isfinite(row["dec_over"]) and np.isfinite(row["dec_under"]))
        rows.append(row)
    d = pd.DataFrame(rows)
    d = d.merge(g[["date", "home", "away"]], left_on="game_id", right_index=True, how="left")
    d["source"] = "ESPNcore"
    d["season"] = pd.to_datetime(d.date).dt.year + (pd.to_datetime(d.date).dt.month >= 8)
    # sanity: the line's sign is home-based; a total outside 90..220 or a spread beyond 60 is dropped
    bad_t = ~d.total.between(90, 220)
    d.loc[bad_t, ["total", "dec_over", "dec_under"]] = np.nan
    d.loc[d.spread_home.abs() > 60, ["spread_home", "dec_home_spread", "dec_away_spread"]] = np.nan
    d.loc[~d.total_open.between(90, 220), ["total_open", "dec_over_open", "dec_under_open"]] = np.nan
    d = d.sort_values(["date", "game_id"]).reset_index(drop=True)
    (PRIV / "tables").mkdir(parents=True, exist_ok=True)
    d.to_parquet(PRIV / "tables/ncaa_lines.parquet", index=False)
    cov = d.groupby("season").agg(games_fetched=("game_id", "size"),
                                  with_close_spread=("spread_home", lambda x: int(x.notna().sum())),
                                  with_close_total=("total", lambda x: int(x.notna().sum())),
                                  with_open_spread=("spread_open", lambda x: int(x.notna().sum())),
                                  with_open_total=("total_open", lambda x: int(x.notna().sum())),
                                  real_close_prices=("total_price_assumed", lambda x: int(x.eq(False).sum())),
                                  median_books=("n_books", "median"))
    print(cov.to_string(), flush=True)
    print("books seen:", sorted(nbooks_seen.items(), key=lambda kv: -kv[1])[:20], flush=True)
    return d, cov


# ------------------------------------------------------------------------------------------------ NBL
def _main_pair(rows):
    """ladder rows [{'line','odds':[a,b]}] -> the row whose two prices are closest to each other"""
    best = None
    for r in rows:
        try:
            o = [float(x) for x in r["odds"][:2]]
            ln = float(str(r["line"]).replace("+", "")) if r.get("line") not in (None, "") else np.nan
        except (ValueError, TypeError):
            continue
        if len(o) < 2 or not np.isfinite(ln):
            continue
        k = abs(1 / o[0] - 1 / o[1])
        if best is None or k < best[0]:
            best = (k, ln, o[0], o[1], r.get("book"), (r.get("created") or [None])[0])
    return best


def nbl():
    f = RAW / "betexplorer_nbl.jsonl"
    rows = []
    for line in f.open():
        if not line.strip():
            continue
        r = json.loads(line)
        if not r.get("finished") or not r.get("score") or len(r.get("teams") or []) < 2:
            continue
        try:
            hs, as_ = (int(x) for x in r["score"].split(":")[:2])
        except ValueError:
            continue
        dt = [int(x) for x in (r.get("dt") or "").split(",") if x.strip().isdigit()]
        date = f"{dt[2]:04d}-{dt[1]:02d}-{dt[0]:02d}" if len(dt) >= 3 else None
        ah, ou = _main_pair(r.get("ah") or []), _main_pair(r.get("ou") or [])
        ha = (r.get("ha") or [None])[0]
        rows.append({"mid": r["mid"], "season": r["season"], "date": date, "home": r["teams"][0], "away": r["teams"][1],
                     "home_score": hs, "away_score": as_,
                     "book": (ah or ou or (None,) * 6)[4] if (ah or ou) else (ha or {}).get("book"),
                     "spread_home": ah[1] if ah else np.nan, "dec_home_spread": ah[2] if ah else np.nan,
                     "dec_away_spread": ah[3] if ah else np.nan, "spread_set": ah[5] if ah else None,
                     "total": ou[1] if ou else np.nan, "dec_over": ou[2] if ou else np.nan,
                     "dec_under": ou[3] if ou else np.nan, "total_set": ou[5] if ou else None,
                     "ml_dec_home": float(ha["odds"][0]) if ha and len(ha.get("odds", [])) >= 2 else np.nan,
                     "ml_dec_away": float(ha["odds"][1]) if ha and len(ha.get("odds", [])) >= 2 else np.nan,
                     "n_ah_lines": len(r.get("ah") or []), "n_ou_lines": len(r.get("ou") or []),
                     "source": "betexplorer", "game_id": "bex:" + r["mid"]})
    d = pd.DataFrame(rows).sort_values(["date", "mid"]).reset_index(drop=True)
    # join to the boost table's NBL games (date within 1 day - betexplorer shows the UTC/CET day - and both names)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import features as F
    g = pd.read_parquet(PRIV0 / "tables/oot_ext.parquet", columns=["game_id", "date", "competition", "home", "away",
                                                                    "hs", "as_"])
    g = g.loc[g.competition.eq("Basketball/NBL")]
    teams = sorted(set(g.home) | set(g.away))
    d["home_boost"] = [F.team_match(x, teams) for x in d.home]
    d["away_boost"] = [F.team_match(x, teams) for x in d.away]
    gid = []
    for r in d.itertuples(index=False):
        c = g.loc[g.home.eq(r.home_boost) & g.away.eq(r.away_boost)
                  & (pd.to_datetime(g.date) - pd.Timestamp(r.date)).abs().le(pd.Timedelta(days=1))]
        gid.append(c.game_id.iloc[0] if len(c) == 1 else None)
    d["boost_game_id"] = gid
    d.to_parquet(PRIV / "tables/nbl_lines.parquet", index=False)
    print("nbl joined to boost games:", int(d.boost_game_id.notna().sum()), "of", len(d),
          "unresolved names:", sorted(set(d.loc[d.home_boost.isna(), "home"]) | set(d.loc[d.away_boost.isna(), "away"])))
    print("nbl", d.shape, d.date.min() if len(d) else None, d.date.max() if len(d) else None,
          "with spread", int(d.spread_home.notna().sum()), "with total", int(d.total.notna().sum()), flush=True)
    return d


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("ncaa", "all"):
        ncaa()
    if what in ("nbl", "all"):
        nbl()
