"""Assemble the cricket training tables for the 17 December 2026 model boost (research only).

Source: Cricsheet all_json.zip (https://cricsheet.org/downloads/all_json.zip, Open Data Commons Attribution
License). The copy lives in the private raw/ folder as cricsheet_all_json_YYYY_MM_DD.zip; archive() takes the newest one.
Ball-by-ball JSON gives every innings' over-by-over runs and wickets, so the TEAM_TOTAL (20 / 50 overs or all out)
and PERIOD (end of over 6, ODI over 5 and 10) settlements are computed directly from the deliveries.

    python research/model_boost_2026_12_17/cricket/data.py [workers] [output folder] [--overwrite]

Outputs (private, ~/sports_private_data/model_boost_2026_12_17/cricket/):
    innings.parquet   one row per (match, innings 1 or 2) of T20 / IT20 / ODI / ODM / Hundred matches
    players.parquet   one row per (match, player): batting runs/balls/outs and bowling balls/runs/wickets
    receipts.json     source, file hash, row counts by competition and year
No bookmaker prices are read or written anywhere.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

PRIVATE = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
ZIP_NAME = re.compile(r"cricsheet_all_json_\d{4}_\d{2}_\d{2}\.zip")
TYPES = {"T20", "IT20", "ODI", "ODM"}
K_T20 = (4, 5, 6, 8, 10, 12, 15)                 # period checkpoints modelled (end of over k)
K_ODI = (5, 10, 15, 20, 25, 30, 35, 40)
BOWLER_WICKETS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}

# Club event names -> one competition key (renamed sponsors are one competition).
CLUB = [
    (r"indian premier league", "IPL"), (r"^women's premier league", "WPL"),
    (r"^big bash league", "BBL"), (r"women's big bash", "WBBL"),
    (r"pakistan super league", "PSL"), (r"women's caribbean premier", "WCPL"),   # before the men's: its name contains the men's
    (r"caribbean premier league", "CPL"), (r"international league t20", "ILT20"), (r"^sa20", "SA20"),
    (r"hundred men", "Hundred Men"), (r"hundred women", "Hundred Women"),
    (r"blast women", "Blast Women"), (r"(vitality|natwest)? ?t20 blast|vitality blast", "T20 Blast"),
    (r"major league cricket", "MLC"), (r"bangladesh premier league", "BPL"), (r"lanka premier league", "LPL"),
    (r"women's super smash", "Super Smash Women"), (r"super smash", "Super Smash"),
    (r"(csa t20 challenge|ram slam|miway t20|csa pro20|momentum.*t20)", "CSA T20 Challenge"),
    (r"syed mushtaq ali", "SMAT"), (r"charlotte edwards", "Charlotte Edwards Cup"),
    (r"women's cricket super league", "KSL"), (r"nepal premier league", "NPL"),
    (r"mzansi super league", "MSL"), (r"global t20 canada", "GT20 Canada"),
    (r"royal london one-day|^one-day cup$|metro bank one day", "Eng One-Day Cup"),
    (r"marsh cup|one-day cup \(australia\)|marsh one-day|jlt one-day", "Aus One-Day Cup"),
    (r"rachael heyhoe flint", "RHF Trophy"),
]


def archive(raw=None) -> Path:
    """The newest dated Cricsheet archive in the raw folder; a clear error if there is none."""
    raw = Path(raw) if raw else PRIVATE / "raw"
    found = sorted(p for p in raw.glob("*.zip") if ZIP_NAME.fullmatch(p.name) and p.stat().st_size > 0) if raw.is_dir() else []
    if not found:
        raise FileNotFoundError(f"No Cricsheet archive in {raw}. Expected a file named cricsheet_all_json_YYYY_MM_DD.zip: save "
                                "https://cricsheet.org/downloads/all_json.zip there under the day it was fetched, then run this again.")
    return found[-1]


def competition(info: dict) -> str:
    mt, g, tt = info.get("match_type"), info.get("gender"), info.get("team_type")
    sex = "Men's" if g == "male" else "Women's"
    if info.get("balls_per_over", 6) == 5:
        name = info.get("event", {}).get("name", "")
        return "Hundred Women" if "omen" in name else "Hundred Men"
    if tt == "international":
        # Cricsheet marks most full-member T20 internationals "T20" and some "IT20"; both are T20Is here.
        if mt in ("IT20", "T20"):
            return f"{sex} T20I"
        if mt == "ODI":
            return f"{sex} ODI"
        return f"{sex} ODM intl-other"
    name = info.get("event", {}).get("name", "") or "?"
    low = name.lower()
    for pat, key in CLUB:
        if re.search(pat, low):
            return key
    return ("T20 " if mt == "T20" else "ODM ") + name


def fmt_of(info: dict) -> str:
    if info.get("balls_per_over", 6) == 5:
        return "HUN"
    return "T20" if info.get("match_type") in ("T20", "IT20") else "ODI"


def parse_one(blob: bytes, mid: str):
    d = json.loads(blob)
    info = d["info"]
    if info.get("match_type") not in TYPES:
        return None
    fmt = fmt_of(info)
    sched = int(info.get("overs") or (20 if fmt != "ODI" else 50))
    bpo = int(info.get("balls_per_over", 6))
    teams = info.get("teams", [])
    if len(teams) != 2:
        return None
    toss = info.get("toss", {})
    out = info.get("outcome", {})
    venue = info.get("venue", "")
    rows, prow, order = [], {}, {}
    pp_overs = {"T20": 6, "HUN": 5, "ODI": 10}[fmt]
    inns = [i for i in d.get("innings", []) if not i.get("super_over")]
    nmax = 60 if fmt == "ODI" else 20
    for k, inn in enumerate(inns[:2], start=1):
        bat = inn.get("team")
        bowl = teams[1] if bat == teams[0] else teams[0]
        cr = np.zeros(nmax + 1, int)   # runs scored in over index i (0-based)
        cw = np.zeros(nmax + 1, int)
        legal = wk = runs = 0
        last_over = -1
        for ov in inn.get("overs", []):
            o = int(ov["over"])
            last_over = max(last_over, o)
            for b in ov.get("deliveries", []):
                r = b["runs"]["total"]
                runs += r
                if o <= nmax:
                    cr[min(o, nmax)] += r
                ex = b.get("extras", {})
                is_legal = not ("wides" in ex or "noballs" in ex)
                legal += is_legal
                bt, bw = b["batter"], b["bowler"]
                for who in (bt, b.get("non_striker")):
                    if who and (bat, who) not in order:
                        order[(bat, who)] = len([1 for key in order if key[0] == bat]) + 1
                pb = prow.setdefault((bat, bt), [0] * 11)
                pb[0] += b["runs"]["batter"]
                pb[1] += "wides" not in ex
                pw = prow.setdefault((bowl, bw), [0] * 11)
                pw[3] += is_legal
                conceded = b["runs"]["batter"] + ex.get("wides", 0) + ex.get("noballs", 0)
                pw[4] += conceded
                if o < pp_overs:   # early overs (T20 1-6, Hundred first 25 balls, ODI 1-10)
                    pb[6] += b["runs"]["batter"]
                    pb[7] += "wides" not in ex
                    pw[8] += is_legal
                    pw[9] += conceded
                for w in b.get("wickets", []):
                    wk += 1
                    if o <= nmax:
                        cw[min(o, nmax)] += 1
                    po = w.get("player_out")
                    if po:
                        prow.setdefault((bat, po), [0] * 11)[2] += 1
                    if w.get("kind") in BOWLER_WICKETS:
                        pw[5] += 1
        tgt = inn.get("target", {})
        cum_r = np.cumsum(cr)[:nmax]
        cum_w = np.cumsum(cw)[:nmax]
        rows.append(dict(
            match_id=mid, date=info["dates"][0], fmt=fmt, match_type=info.get("match_type"), gender=info.get("gender"),
            team_type=info.get("team_type"), event=info.get("event", {}).get("name", ""), comp=competition(info),
            season=str(info.get("season", "")), venue=venue, city=info.get("city", ""), inns=k, bat=bat, bowl=bowl,
            toss_winner=toss.get("winner", ""), toss_decision=toss.get("decision", ""), sched_overs=sched, bpo=bpo,
            total=runs, wkts=wk, legal_balls=legal, last_over=last_over,
            target_runs=tgt.get("runs", np.nan), target_overs=tgt.get("overs", np.nan),
            winner=out.get("winner", ""), result=out.get("result", ""), method=out.get("method", ""),
            n_players=len(info.get("players", {}).get(bat, [])) or 11,
            cum_runs=cum_r.tolist(), cum_wkts=cum_w.tolist(),
            xi_bat=info.get("players", {}).get(bat, []), xi_bowl=info.get("players", {}).get(bowl, []),
        ))
    reg = info.get("registry", {}).get("people", {})
    players = [dict(match_id=mid, date=info["dates"][0], team=t, player=reg.get(p, p), name=p,
                    bat_runs=v[0], bat_balls=v[1], bat_outs=v[2], bowl_balls=v[3], bowl_runs=v[4], bowl_wkts=v[5],
                    pp_bat_runs=v[6], pp_bat_balls=v[7], pp_bowl_balls=v[8], pp_bowl_runs=v[9],
                    bat_pos=order.get((t, p), 0))
               for (t, p), v in prow.items()]
    for r in rows:
        r["xi_bat"] = [reg.get(p, p) for p in r["xi_bat"]]
        r["xi_bowl"] = [reg.get(p, p) for p in r["xi_bowl"]]
    return rows, players


def _chunk(args):
    path, names = args
    z = zipfile.ZipFile(path)
    rows, players = [], []
    for n in names:
        r = parse_one(z.read(n), n[:-5])
        if r:
            rows += r[0]
            players += r[1]
    return rows, players


def settle(df: pd.DataFrame) -> pd.DataFrame:
    """Settlement columns: full innings validity, period scores, all-out flags."""
    alloc = np.where(df.fmt.eq("ODI"), 50, 20)
    bpo = df.bpo.to_numpy()
    full_balls = alloc * bpo
    wk_limit = np.minimum(df.n_players.to_numpy() - 1, 10)
    allout = df.wkts.to_numpy() >= wk_limit
    reduced_sched = df.sched_overs.to_numpy() < alloc
    tgt_ov = df.target_overs.to_numpy(float)
    df["allout"] = allout
    df["full_alloc"] = df.legal_balls.to_numpy() >= full_balls
    # Innings 1 is settled if it batted out the scheduled allocation or was all out, and the match was not
    # reduced (a reduced second-innings target means the first innings may have been cut short too).
    ok1 = (df.inns.eq(1).to_numpy() & ~reduced_sched & (df.full_alloc.to_numpy() | allout)
           & ~(np.isfinite(tgt_ov) & (tgt_ov < alloc)))
    df["valid_total"] = ok1
    df["y_total"] = df.total
    for k in sorted(set(K_T20) | set(K_ODI)):
        balls_k = k * bpo
        vals = np.array([c[k - 1] if len(c) >= k else np.nan for c in df.cum_runs], float)
        reached = df.legal_balls.to_numpy() >= balls_k
        # Early all out: the period settles at the final score.
        y = np.where(reached, vals, np.where(allout, df.total.to_numpy(), np.nan))
        df[f"y_o{k}"] = y
        df[f"w_o{k}"] = np.array([c[k - 1] if len(c) >= k else np.nan for c in df.cum_wkts], float)
        df[f"valid_o{k}"] = np.isfinite(y) & ~reduced_sched & ~(np.isfinite(tgt_ov) & (tgt_ov < k))
    return df


def build(workers: int = 2, zip_path=None, out=None, overwrite=False):
    """Parse the archive (default: the newest one) into innings.parquet and players.parquet in `out` (default: the private store).

    Existing tables are kept unless overwrite is set: the 17 Dec studies are tied to the row order of the stored ones."""
    path, out = Path(zip_path) if zip_path else archive(), Path(out) if out else PRIVATE
    if (out / "innings.parquet").exists() and not overwrite:
        raise FileExistsError(f"{out / 'innings.parquet'} already exists. Give another output folder, or --overwrite to replace it.")
    z = zipfile.ZipFile(path)
    names = sorted(n for n in z.namelist() if n.endswith(".json"))
    parts = [(str(path), names[i::workers * 8]) for i in range(workers * 8)]
    rows, players = [], []
    with ProcessPoolExecutor(workers) as ex:
        for r, p in ex.map(_chunk, parts):
            rows += r
            players += p
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df.date)
    df = settle(df).sort_values(["date", "match_id", "inns"]).reset_index(drop=True)
    pl = pd.DataFrame(players)
    pl["date"] = pd.to_datetime(pl.date)
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "innings.parquet")
    pl.to_parquet(out / "players.parquet")
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    i1 = df[df.inns.eq(1) & df.valid_total]
    rec = {
        "source": "https://cricsheet.org/downloads/all_json.zip (Open Data Commons Attribution License)",
        "archive": path.name, "sha256": h, "json_files": len(names),
        "innings_rows": int(len(df)), "player_rows": int(len(pl)),
        "valid_first_innings": int(len(i1)),
        "by_comp_year": {f"{c}|{y}": int(n) for (c, y), n in
                         Counter(zip(i1.comp, i1.date.dt.year)).items() if n >= 1},
    }
    (out / "receipts.json").write_text(json.dumps(rec, indent=1, sort_keys=True))
    return df, pl


def data_rows(out=Path(__file__).resolve().parent / "results" / "data_rows.csv", src=None):
    """Settled first innings (TEAM_TOTAL) and early-overs rows (both innings) by competition and year."""
    df = pd.read_parquet(Path(src or PRIVATE) / "innings.parquet")
    df["year"] = df.date.dt.year
    yp = np.select([df.fmt.eq("ODI"), df.fmt.eq("HUN")], [df.valid_o10, df.valid_o5], df.valid_o6).astype(bool)
    a = df[df.inns.eq(1) & df.valid_total].groupby(["comp", "year"]).size().rename("first_innings_totals")
    b = df[yp].groupby(["comp", "year"]).size().rename("early_overs_rows")
    t = pd.concat([a, b], axis=1).fillna(0).astype(int).reset_index()
    out.parent.mkdir(exist_ok=True)
    t.to_csv(out, index=False)
    return t


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--overwrite"]
    df, pl = build(int(args[0]) if args else 2, out=args[1] if len(args) > 1 else None, overwrite="--overwrite" in sys.argv)
    data_rows(*((Path(args[1]) / "data_rows.csv", args[1]) if len(args) > 1 else ()))
    print(len(df), len(pl), df[df.inns.eq(1)].valid_total.sum())
