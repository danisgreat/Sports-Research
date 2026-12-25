"""Assemble the tennis training table (private output) with receipts.

One row per completed singles match (walkovers, retirements, defaults, unfinished and non-standard formats left out
of the fit table but counted in the receipt). Sources, in priority order when the same match appears twice:

  tml        TennisMyLife live database files (stats.tennismylife.org/data/, fetched by fetch.py): ATP tour, ATP tour
             qualifying, ATP Challenger, WTA tour, 2005-2026. Research use only, kept private.
  sackmann   Jeff Sackmann / Tennis Abstract tennis_atp and tennis_wta (CC BY-NC-SA 4.0), unmodified forks
             (wawkua/tennis_atp 712be0c, VictorSquidWei/tennis_wta), copied by the 17 Dec gap fill: ATP tour,
             qualifying + Challenger, Futures/ITF; WTA tour, qualifying + WTA 125 + ITF. 2011 to 8 Jun / 6 May 2026.
  espn       ESPN site API weekly tennis scoreboards cached by the 17 Dec gap fill (real UTC match start times).
  wiki       English Wikipedia draw pages (CC BY-SA 4.0) normalised by the 17 Dec gap fill (2026 Challenger, WTA 125).
  scores24   UTR PTT Clemson rows from the 17 Dec gap fill (real dates).

Dates: rows with a real match date (ESPN, scores24, or any row matched to an ESPN copy) have date_kind = MATCH and
become known the next day; tournament-dated rows (date_kind = TOURNEY) become known 21 days after the tournament
start, as the boost spec requires. 'day' is the estimated playing day (tournament start + round offset) for
ordering only. Output: PRIVATE/table.parquet and PRIVATE/receipt.json; results/data_receipt.csv (counts) in the repo.

Usage: python3 -I data.py
"""
from __future__ import annotations

import glob
import hashlib
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
GAP = Path.home() / "sports_private_data/audit_20261217/gap_fill"
SACK = GAP / "tennis/raw"
ESPN = GAP / "tennis_r2/raw/espn"
TML = PRIVATE / "raw/tml"
WINDOW_END = "2026-12-15"

ROUND_OFFSET = {"Q1": -3, "Q2": -2, "Q3": -1, "Q4": -1, "R128": 1, "R64": 2, "R32": 2, "R16": 3, "QF": 4,
                "SF": 5, "F": 6, "RR": 3, "BR": 5, "ER": 2}
SLAM_OFFSET = {"R128": 1, "R64": 3, "R32": 5, "R16": 7, "QF": 9, "SF": 11, "F": 13}


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z ]", " ", s.lower().replace("-", " "))
    # token order differs between sources ("Zhang Shuai" / "Shuai Zhang"), so tokens are sorted
    return " ".join(sorted(s.split()))


SET_RE = re.compile(r"^(\d+)-(\d+)(?:\((\d+)\))?$")


def parse_score(score: str):
    """Return (sets list of (w,l), status). status: OK, RET, WO, DEF, BAD, MTB (match tiebreak instead of a set)."""
    s = str(score).strip()
    if not s or s == "nan":
        return [], "BAD"
    up = s.upper()
    if "W/O" in up or "WALKOVER" in up or up.startswith("W/O"):
        return [], "WO"
    if "DEF" in up:
        status = "DEF"
    elif "RET" in up or "ABD" in up or "ABN" in up or "UNFINISHED" in up or "UNK" in up or "PLAYED" in up:
        status = "RET"
    else:
        status = "OK"
    sets = []
    for tok in s.split():
        if tok.startswith("["):
            return [], "MTB"
        m = SET_RE.match(tok)
        if m:
            sets.append((int(m.group(1)), int(m.group(2))))
        elif status == "OK":
            return [], "BAD"
    return sets, status


def legal_set(w, l, final, tb_at):
    """Is (w, l) a legal completed set score (from the set winner's side, or loser's)?"""
    a, b = max(w, l), min(w, l)
    if a == 6 and b <= 4:
        return True
    if a == 7 and b in (5, 6):
        return True if (b == 5 or not final or tb_at in (6,)) else (b == 5)
    if final and tb_at == 0 and a >= 8 and a - b == 2:
        return True
    if final and tb_at == 12 and ((a >= 8 and a - b == 2 and a <= 12) or (a == 13 and b == 12)):
        return True
    return False


def final_rule(name: str, year: int, level: str) -> int:
    """Deciding-set rule from the published Slam rules: 6 = tiebreak at 6-6, 12 = at 12-12, 0 = advantage."""
    n = name.lower()
    if level not in ("G", "Q", "GQ"):
        return 6
    if "us open" in n:
        return 6
    if "australian" in n:
        return 0 if year < 2019 else 6
    if "wimbledon" in n:
        return 0 if year < 2019 else (12 if year < 2022 else 6)
    if "roland" in n or "french" in n:
        return 0 if year < 2022 else 6
    return 6


def surface_of(x):
    x = str(x).strip().capitalize()
    return x if x in ("Hard", "Clay", "Grass", "Carpet") else ""


QUALIFYING_ROUNDS = frozenset({"Q1", "Q2", "Q3", "Q4"})
QUALIFYING_LEVELS = {"G": "GQ", "T": "TQ", "CH": "CHQ", "W125": "W125Q"}


def canonical_round(value):
    """Only numbered qualifying stages are Q rounds. QF means main-draw quarterfinal."""
    code = str(value).strip().upper()
    if re.fullmatch(r"QUARTER[- ]?FINALS?", code):
        return "QF"
    if code in QUALIFYING_ROUNDS or code in ROUND_OFFSET:
        return code
    return str(value).strip()


def same_match(k, accepted, src, win, rd, sk, stt):
    """Index in `accepted` of the row that is another list's copy of row k, or -1.  Same winner, at most 16 days apart, and the same
    set scores; only if no such row exists, the nearest one where a copy is a retirement or an odd score.  (Taking the first of
    either kind gave the Basel retirement of Fritz-Fils the day of their full match in Paris a week later.)"""
    ok = [a for a in accepted if src[a] != src[k] and win[a] == win[k] and abs(rd[a] - rd[k]) <= 16]
    best = [a for a in ok if sk[a] == sk[k]] or [a for a in ok if stt[a] != "OK" or stt[k] != "OK"]
    return min(best, key=lambda a: abs(rd[a] - rd[k])) if best else -1


def level_label(tour, lvl, rnd, src_file):
    lvl = str(lvl)
    q = canonical_round(rnd) in QUALIFYING_ROUNDS
    if tour == "M":
        if src_file == "futures":
            return "ITF"
        if lvl == "C":
            return "CHQ" if q else "CH"
        if lvl == "G":
            return "GQ" if q else "G"
        if lvl in ("D",):
            return "D"
        if lvl in ("F",):
            return "F"
        if lvl == "O":
            return "O"
        return "TQ" if q else "T"
    if lvl in ("10", "15", "25", "35", "40", "50", "60", "75", "80", "100"):
        return "ITF"
    if lvl == "C":
        return "W125Q" if q else "W125"
    if lvl == "G":
        return "GQ" if q else "G"
    if lvl in ("D",):
        return "D"
    if lvl in ("F", "W"):
        return "F"
    if lvl == "O":
        return "O"
    return "TQ" if q else "T"


def read_sackmann_like(path, tour, src, file_kind):
    d = pd.read_csv(path, low_memory=False, dtype={"tourney_level": str, "winner_id": str, "loser_id": str})
    keep = ["tourney_id", "tourney_name", "surface", "tourney_level", "tourney_date", "winner_name", "loser_name",
            "score", "best_of", "round", "w_svpt", "w_1stWon", "w_2ndWon", "l_svpt", "l_1stWon", "l_2ndWon",
            "w_SvGms", "l_SvGms", "winner_rank", "loser_rank", "indoor"]
    for k in keep:
        if k not in d:
            d[k] = np.nan
    d = d[keep].copy()
    d["tour"], d["source"], d["file"], d["file_kind"] = tour, src, Path(path).name, file_kind
    return d


def load_sackmann():
    frames = []
    for p in sorted(glob.glob(str(SACK / "sackmann_atp_fork/atp_matches_*.csv"))):
        kind = "futures" if "futures" in p else ("qual_chall" if "qual_chall" in p else "main")
        frames.append(read_sackmann_like(p, "M", "sackmann", kind))
    for p in sorted(glob.glob(str(SACK / "sackmann_wta_fork/wta_matches_*.csv"))):
        kind = "qual_itf" if "qual_itf" in p else "main"
        frames.append(read_sackmann_like(p, "W", "sackmann", kind))
    return pd.concat(frames, ignore_index=True)


def load_tml():
    frames = []
    for p in sorted(glob.glob(str(TML / "*.csv"))) + sorted(glob.glob(str(TML / "atp_quali/*.csv"))):
        name = Path(p).name
        if name.startswith("."):
            continue
        if "wta" in name:
            tour, kind = "W", "main"
        elif "challenger" in name:
            tour, kind = "M", "qual_chall"
        elif "quali" in name:
            tour, kind = "M", "quali"
        else:
            tour, kind = "M", "main"
        d = read_sackmann_like(p, tour, "tml", kind)
        if kind == "quali":
            d.loc[d["round"].eq("R128"), "round"] = "Q1"  # 2 stray 'R128' rows in quali file
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def load_espn():
    rows = []
    for p in sorted(ESPN.glob("*.json")):
        try:
            blob = json.loads(p.read_text())
        except Exception:
            continue
        for ev in blob.get("events", []):
            for g in ev.get("groupings", []):
                gname = g.get("grouping", {}).get("displayName", "")
                if "Singles" not in gname:
                    continue
                # combined events (Miami, Wimbledon, ...) carry both tours in either feed
                tour = "W" if "Women" in gname else ("M" if "Men" in gname else ("M" if p.name.startswith("atp") else "W"))
                for c in g.get("competitions", []):
                    st = c.get("status", {}).get("type", {}).get("name", "")
                    comps = c.get("competitors", [])
                    if st != "STATUS_FINAL" or len(comps) != 2:
                        continue
                    win = [x for x in comps if x.get("winner")]
                    if len(win) != 1:
                        continue
                    w = win[0]
                    l = comps[0] if comps[1] is w else comps[1]
                    wl = [x.get("value") for x in w.get("linescores", [])]
                    ll = [x.get("value") for x in l.get("linescores", [])]
                    if not wl or len(wl) != len(ll) or any(v is None for v in wl + ll):
                        continue
                    score = " ".join(f"{int(a)}-{int(b)}" for a, b in zip(wl, ll))
                    rows.append({
                        "tourney_id": f"espn-{ev.get('id')}", "tourney_name": ev.get("name", ""), "surface": "",
                        "tourney_level": "", "tourney_date": ev.get("date", "")[:10].replace("-", ""),
                        "winner_name": w.get("athlete", {}).get("displayName", ""),
                        "loser_name": l.get("athlete", {}).get("displayName", ""), "score": score,
                        "best_of": c.get("format", {}).get("regulation", {}).get("periods", 3),
                        "round": c.get("round", {}).get("displayName", ""), "match_date": c.get("date", "")[:10],
                        "tour": tour, "source": "espn", "file": p.name, "file_kind": "espn", "espn_id": c.get("id"),
                    })
    d = pd.DataFrame(rows)
    d = d.drop_duplicates("espn_id")
    return d


ESPN_ROUND = {"round 1": "R1", "round of 128": "R128", "round of 64": "R64", "round of 32": "R32",
              "round of 16": "R16", "quarterfinal": "QF", "quarterfinals": "QF", "semifinal": "SF",
              "semifinals": "SF", "final": "F", "finals": "F"}


def espn_round(r):
    stage = canonical_round(r)
    if stage in QUALIFYING_ROUNDS or stage in ROUND_OFFSET:
        return stage
    r0 = str(r).lower().strip()
    if "qualifying" in r0:
        if "final" in r0:
            return "Q3"
        m = re.search(r"(\d)", r0)
        return f"Q{m.group(1)}" if m else "Q1"
    if "round robin" in r0 or "group" in r0:
        return "RR"
    if r0 in ESPN_ROUND:
        return ESPN_ROUND[r0]
    m = re.search(r"round (\d)", r0)
    return f"R{m.group(1)}" if m else "R32"


def load_gapfill_extra():
    """Wikipedia draw rows and scores24 UTR rows from the 17 Dec gap fill (normalised there)."""
    g = pd.read_csv(GAP / "combined.csv", low_memory=False)
    g = g[(g.sport == "Tennis") & g.source_id.isin(["wikipedia_draws", "scores24", "wikipedia_itf"]) & (g.fit_allowed == 1)]
    g = g[~g.endpoint.astype(str).str.contains("RET|INCOMPLETE")]
    score = g.source_ref.astype(str).str.split(" | ", regex=False).str[1].fillna("")
    page = g.source_ref.astype(str).str.split(" | ", regex=False).str[0]
    out = pd.DataFrame({
        "tourney_id": "gap-" + page.str.replace(r"#.*", "", regex=True),
        "tourney_name": page.str.replace(r".*/wiki/", "", regex=True).str.replace(r"[#].*", "", regex=True).str.replace("_", " "),
        "surface": "", "tourney_level": "", "tourney_date": g.date.str.replace("-", ""),
        "winner_name": g.home, "loser_name": g.away, "score": score, "best_of": 3, "round": g.stage,
        "tour": np.where(g.scope.str.contains("WTA|Women", regex=True), "W", "M"),
        "source": np.where(g.source_id.str.startswith("scores24"), "scores24", "wiki"),
        "file": "combined.csv", "file_kind": g.scope,
        "match_date": np.where(g.endpoint.astype(str).str.startswith("MATCH_DATE"), g.date, None),
    })
    # scores24 rows: the score string has spaces between sets already; wiki tiebreak '7-6(9)' is the loser's points.
    return out


def build():
    receipt = {"files": {}}
    for p in sorted(glob.glob(str(SACK / "*/*.csv"))) + sorted(glob.glob(str(TML / "**/*.csv"), recursive=True)):
        receipt["files"][str(Path(p).relative_to(Path.home()))] = hashlib.sha256(Path(p).read_bytes()).hexdigest()
    sk, tm, es, gx = load_sackmann(), load_tml(), load_espn(), load_gapfill_extra()
    es["round"] = es["round"].map(espn_round)
    d = pd.concat([tm, sk, es, gx], ignore_index=True)
    receipt["raw_rows"] = d.groupby("source").size().to_dict()
    d["tdate"] = pd.to_datetime(d.tourney_date.astype(str).str[:8], format="%Y%m%d", errors="coerce")
    d = d[d.tdate.notna()].copy()
    d["year"] = d.tdate.dt.year
    d = d[(d.tdate >= "2005-01-01") & (d.tdate <= WINDOW_END)].copy()
    d["round"] = d["round"].map(canonical_round)
    # Challenger qualifying in TML challenger files is not present; Sackmann qual_chall has it.
    d["level"] = [level_label(t, l, r, k) for t, l, r, k in zip(d.tour, d.tourney_level, d["round"], d.file_kind)]
    # surfaces for ESPN / wiki rows from the same tournament name in Sackmann/TML (latest year), else blank
    known_surf = (d[d.surface.notna() & d.surface.astype(str).ne("")]
                  .assign(key=lambda x: x.tourney_name.map(norm_name))
                  .sort_values("tdate").groupby(["tour", "key"]).surface.last())
    miss = d.surface.isna() | d.surface.astype(str).eq("")
    keys = list(zip(d.loc[miss, "tour"], d.loc[miss, "tourney_name"].map(norm_name)))
    d.loc[miss, "surface"] = [known_surf.get(k, "") for k in keys]
    d["surface"] = d.surface.map(surface_of)
    d["a_norm"], d["b_norm"] = d.winner_name.map(norm_name), d.loser_name.map(norm_name)
    d = d[(d.a_norm != "") & (d.b_norm != "") & (d.a_norm != d.b_norm)]
    # Level for ESPN/wiki rows: WTA 125 when the name says so or the gap scope says so; tour otherwise.
    ex = d.source.isin(["espn", "wiki", "scores24"])
    scope = d.file_kind.astype(str)
    d.loc[ex & scope.str.contains("Challenger"), "level"] = "CH"
    d.loc[ex & scope.str.contains("WTA 125"), "level"] = "W125"
    d.loc[ex & scope.str.contains("ITF"), "level"] = "ITF"
    d.loc[d.source.eq("scores24"), "level"] = "UTR"
    qual = ex & d["round"].isin(QUALIFYING_ROUNDS) & d.level.isin(QUALIFYING_LEVELS)
    d.loc[qual, "level"] = d.loc[qual, "level"].map(QUALIFYING_LEVELS)
    # Score parsing and status
    parsed = [parse_score(s) for s in d.score]
    d["sets"] = [p[0] for p in parsed]
    d["status"] = [p[1] for p in parsed]
    d["best_of"] = pd.to_numeric(d.best_of, errors="coerce").fillna(3).astype(int)
    d["tb_at"] = [final_rule(n, y, l) for n, y, l in zip(d.tourney_name.astype(str), d.year, d.level)]
    # data-driven: a deciding set like 8-6 means advantage final set at that tournament-year
    def deciding_long(sets, bo):
        return len(sets) == bo and max(sets[-1]) >= 8
    d["_long"] = [deciding_long(s, b) for s, b in zip(d.sets, d.best_of)]
    # Team and Olympic events: infer from the data per event-year; anywhere else only the row itself.
    tk = d.tour + "|" + d.tourney_name.map(norm_name) + "|" + d.year.astype(str)
    long_events = set(tk[d._long & d.level.isin(["D", "O"])])
    d.loc[(tk.isin(long_events) | d._long) & d.tb_at.eq(6), "tb_at"] = 0
    # completion and legality
    need = (d.best_of + 1) // 2
    ok = []
    for sets, st, bo, tb in zip(d.sets, d.status, d.best_of, d.tb_at):
        if st != "OK" or not sets:
            ok.append(False)
            continue
        nw = sum(a > b for a, b in sets)
        nl = sum(b > a for a, b in sets)
        good = nw == (bo + 1) // 2 and nl < nw and len(sets) == nw + nl
        good = good and all(legal_set(a, b, i == bo - 1, tb) for i, (a, b) in enumerate(sets))
        ok.append(bool(good))
    d["complete"] = ok
    d["gw"] = [sum(a for a, b in s) for s in d.sets]
    d["gl"] = [sum(b for a, b in s) for s in d.sets]
    d["nsets"] = [len(s) for s in d.sets]
    d["n_tb"] = [sum(1 for a, b in s if max(a, b) == 7 and min(a, b) == 6) for s in d.sets]
    off = [SLAM_OFFSET.get(r, ROUND_OFFSET.get(r, 2)) if l == "G" else ROUND_OFFSET.get(r, 2)
           for r, l in zip(d["round"], d.level)]
    d["day_est"] = d.tdate + pd.to_timedelta(off, unit="D")
    d["match_date"] = pd.to_datetime(d.get("match_date"), errors="coerce")
    for k in ["w_svpt", "w_1stWon", "w_2ndWon", "l_svpt", "l_1stWon", "l_2ndWon", "w_SvGms", "l_SvGms",
              "winner_rank", "loser_rank"]:
        d[k] = pd.to_numeric(d[k], errors="coerce")
    # ---------------- de-duplication across sources ----------------
    # Exact repeats inside one source (e.g. TML year file and its ongoing-tournament file) go first.
    d["sets_key"] = [";".join(f"{a}-{b}" for a, b in s) for s in d.sets]
    d = d.drop_duplicates(["source", "tour", "a_norm", "b_norm", "tdate", "round", "sets_key"])
    # Across sources a row is the same match when the pair and the winner agree, the dates are within 16 days
    # (tournament start vs real match day) and either the set scores agree or one copy is a retirement/odd score.
    prio = {"tml": 0, "sackmann": 1, "espn": 2, "wiki": 3, "scores24": 4}
    d["prio"] = d.source.map(prio)
    d["pair"] = [" | ".join(sorted((a, b))) for a, b in zip(d.a_norm, d.b_norm)]
    d["ref_date"] = d.match_date.fillna(d.tdate)
    d = d.sort_values(["tour", "pair", "prio", "ref_date"]).reset_index(drop=True)
    rd = d.ref_date.values.astype("datetime64[D]").astype(np.int64)
    tour, pair, pr = d.tour.values, d.pair.values, d.prio.values
    win, sk, stt, src = d.a_norm.values, d.sets_key.values, d.status.values, d.source.values
    mdate = d.match_date.values
    keep_mask = np.ones(len(d), bool)
    dup_of = np.full(len(d), -1)
    i = 0
    n = len(d)
    while i < n:
        j = i
        while j < n and tour[j] == tour[i] and pair[j] == pair[i]:
            j += 1
        if j - i > 1:
            accepted = []
            for k in range(i, j):
                hit = same_match(k, accepted, src, win, rd, sk, stt)
                if hit >= 0:
                    keep_mask[k] = False
                    dup_of[k] = hit
                else:
                    accepted.append(k)
        i = j
    # Second pass for name variants (Raluka/Raluca): a lower-priority row whose winner OR loser name, set scores
    # and tour agree with a kept higher-priority row of another source within 16 days is the same match.
    index = {}
    for k in np.flatnonzero(keep_mask):
        if pr[k] <= 1:
            for who in (win[k], d.b_norm.values[k]):
                index.setdefault((tour[k], sk[k], who, win[k] == who), []).append(k)
    bnorm = d.b_norm.values
    for k in np.flatnonzero(keep_mask & (pr >= 2)):
        for who, is_w in ((win[k], True), (bnorm[k], False)):
            hits = [a for a in index.get((tour[k], sk[k], who, is_w), []) if abs(rd[a] - rd[k]) <= 16]
            if len(hits) == 1:
                keep_mask[k] = False
                dup_of[k] = hits[0]
                break
    d["dup_of"] = dup_of
    dups = d[~keep_mask]
    t = d[keep_mask].copy()
    # borrow the real match date and count sources
    md = dups[dups.match_date.notna()].groupby("dup_of").match_date.first()
    t["match_date"] = t.match_date.fillna(md.reindex(t.index))
    extra_src = dups.groupby("dup_of").source.apply(lambda s: set(s))
    t["src_list"] = [("+".join(sorted({s} | extra_src.get(ix, set())))) for ix, s in zip(t.index, t.source)]
    t["n_sources"] = t.src_list.str.count(r"\+") + 1
    # a winner disagreement shows up as two kept rows of one pair within 3 days from different sources
    t = t.sort_values(["tour", "pair", "ref_date"])
    same = (t.pair.eq(t.pair.shift()) & t.tour.eq(t.tour.shift())
            & (t.ref_date - t.ref_date.shift()).dt.days.abs().le(3) & t.source.ne(t.source.shift())
            & t.a_norm.ne(t.a_norm.shift()))
    t["winner_conflict"] = same | same.shift(-1, fill_value=False)
    # ESPN-only rows: the event's level comes from its copies in TML/Sackmann; an event with none, after the
    # Sackmann women's files end (6 May 2026), is a WTA 125 (TML lists every WTA tour main draw).
    dl = dups.assign(kept_level=t.level.reindex(dups.dup_of.values).values)
    ev_level = dl[dl.source.eq("espn")].groupby("tourney_id").kept_level.agg(lambda s: s.mode().iloc[0])
    e = t.source.eq("espn")
    lv = t.loc[e, "tourney_id"].map(ev_level)
    base = lv.fillna("").str.replace("Q", "", regex=False)
    base = base.where(base.ne(""), np.where(t.loc[e, "tour"].eq("W") & (t.loc[e, "tdate"] > "2026-05-06"), "W125", "T"))
    qual = t.loc[e, "round"].isin(QUALIFYING_ROUNDS)
    base = base.replace({"G": "G", "T": "T", "W125": "W125", "CH": "CH"})
    t.loc[e, "level"] = np.where(qual, base.map(QUALIFYING_LEVELS).fillna("TQ"), base)
    t["date_kind"] = np.where(t.match_date.notna(), "MATCH", "TOURNEY")
    t["day"] = t.match_date.fillna(t.day_est)
    t["known"] = np.where(t.match_date.notna(), t.match_date + pd.Timedelta(days=1), t.tdate + pd.Timedelta(days=21))
    t["known"] = pd.to_datetime(t["known"])
    # An estimated playing day never shortens the 21-day reporting delay.
    cutoff = pd.Timestamp(WINDOW_END)
    eligible = (t.day <= cutoff) & (t.known <= cutoff)
    receipt["outside_cutoff"] = int((~eligible).sum())
    t = t.loc[eligible].copy()
    assert not (t["round"].eq("QF") & t.level.isin(QUALIFYING_LEVELS.values())).any()
    # orientation: randomised (deterministic hash) so player A is not always the winner
    h = np.array([int(hashlib.md5(f"{a}|{b}|{x}".encode()).hexdigest()[:8], 16) for a, b, x in
                  zip(t.a_norm, t.b_norm, t.tdate.astype(str))])
    flip = (h % 2) == 1
    t["pa"] = np.where(flip, t.b_norm, t.a_norm)
    t["pb"] = np.where(flip, t.a_norm, t.b_norm)
    t["name_a"] = np.where(flip, t.loser_name, t.winner_name)
    t["name_b"] = np.where(flip, t.winner_name, t.loser_name)
    t["ga"] = np.where(flip, t.gl, t.gw)
    t["gb"] = np.where(flip, t.gw, t.gl)
    t["a_won"] = (~flip).astype(int)
    for k in ["svpt", "1stWon", "2ndWon", "SvGms"]:
        t["a_" + k] = np.where(flip, t["l_" + k], t["w_" + k])
        t["b_" + k] = np.where(flip, t["w_" + k], t["l_" + k])
    t["a_rank"] = np.where(flip, t.loser_rank, t.winner_rank)
    t["b_rank"] = np.where(flip, t.winner_rank, t.loser_rank)
    t["sets_str"] = [" ".join(f"{a}-{b}" for a, b in s) for s in t.sets]
    t["mtid"] = t.tour + "|" + t.tourney_id.astype(str)
    cols = ["tour", "level", "source", "src_list", "n_sources", "winner_conflict", "file", "tourney_id", "mtid",
            "tourney_name", "surface", "tdate", "day", "known", "date_kind", "year", "round", "best_of", "tb_at",
            "status", "complete", "pa", "pb", "name_a", "name_b", "ga", "gb", "a_won", "nsets", "n_tb", "sets_str",
            "a_svpt", "a_1stWon", "a_2ndWon", "a_SvGms", "b_svpt", "b_1stWon", "b_2ndWon", "b_SvGms",
            "a_rank", "b_rank"]
    t = t[cols].sort_values(["day", "tdate", "mtid"]).reset_index(drop=True)
    t["row_id"] = np.arange(len(t))
    PRIVATE.mkdir(parents=True, exist_ok=True)
    t.to_parquet(PRIVATE / "table.parquet", index=False)
    receipt["rows_after_dedup"] = int(len(t))
    receipt["complete_rows"] = int(t.complete.sum())
    receipt["winner_conflicts"] = int(t.winner_conflict.sum())
    receipt["status_counts"] = t.status.value_counts().to_dict()
    receipt["table_sha256"] = hashlib.sha256((PRIVATE / "table.parquet").read_bytes()).hexdigest()
    (PRIVATE / "receipt.json").write_text(json.dumps(receipt, indent=1, default=str))
    c = (t.assign(window=t.tdate >= "2011-12-16")
         .groupby(["tour", "level", "year", "source"]).agg(rows=("row_id", "size"), complete=("complete", "sum"),
                                                          match_dated=("date_kind", lambda s: (s == "MATCH").sum()))
         .reset_index())
    (HERE / "results").mkdir(exist_ok=True)
    c.to_csv(HERE / "results/data_receipt.csv", index=False)
    print(json.dumps({k: v for k, v in receipt.items() if k != "files"}, indent=1, default=str))
    return t


if __name__ == "__main__":
    build()
