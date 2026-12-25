"""Build the improved tennis table (private) from the committed table plus this round's sources, with receipts.

Inputs (private, ~/sports_private_data/model_boost_2026_12_17/tennis/):
  table.parquet                      committed training table (../data.py), 914,737 rows
  raw/tml/*.csv                      TennisMyLife files (indoor flag, minutes) already fetched by ../fetch.py
  audit gap-fill Sackmann forks      minutes for tour-level rows
  improve_data/raw/flashscore/       Flashscore tournament results pages (fetch_flashscore*.py)
  improve_data/raw/tennisdb/         TennisDB season match lists (fetch_tennisdb.py): exact dates for ATP/WTA tour rows
Outputs (private, improve_data/):
  fs_rows.parquet        every parsed Flashscore row
  row_extras.parquet     row_id -> indoor, indoor_basis, minutes, exact_day, exact_src for the committed rows
  table_improved.parquet committed rows (+ extras) + new rows (new_row=True, src_new='flashscore'); new row_ids >= 10^7
  events.parquet         one row per event (mtid): tour, level, name, surface, indoor, basis, first/last day, rows
Committed (this folder, small): results/coverage_*.csv, results/crosscheck_*.csv, results/indoor_by_name.csv

Rules:
  * a Flashscore row is the same match as a committed row when tour and the unordered player pair agree and the dates
    are within 16 days (committed tournament date or match date vs Flashscore match day); the committed row is kept
    (it gets the exact match date) and the pair is used for the cross-check (winner and set scores);
  * new rows: Flashscore rows that match no committed row; date_kind MATCH, known = day + 1, like ESPN rows;
  * players: the Flashscore name slug normalised like data.py (sorted ascii tokens); if that key is unknown, a unique
    surname + first-initial match among players of the same tour active since 2024 is used (basis recorded);
  * deciding sets played as a 10-point match tiebreak (Flashscore shows them as 1-0) are status MTB (left out of fits).
Usage: OMP_NUM_THREADS=1 python3 -I build_table.py
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
sys.path.insert(0, str(TENNIS))
sys.path.insert(0, str(HERE))
import data as D  # noqa: E402
from fs_parse import parse_results_page  # noqa: E402
from td_parse import parse_page  # noqa: E402

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
IMP = PRIVATE / "improve_data"
SACK = Path.home() / "sports_private_data/audit_20261217/gap_fill/tennis/raw"
RES = HERE / "results"
NEW_ID0 = 10_000_000

FS_ROUND = {"1/64-finals": "R128", "1/32-finals": "R64", "1/16-finals": "R32", "1/8-finals": "R16",
            "Quarter-finals": "QF", "Semi-finals": "SF", "Final": "F"}
FS_STATUS = {"3": "OK", "8": "RET", "9": "WO", "10": "DEF"}


def slug_norm(slug):
    return D.norm_name(str(slug).replace("-", " ")) if slug else ""


def fs_round(lbl):
    lbl = str(lbl or "")
    if "ualif" in lbl:
        m = re.search(r"(\d)", lbl)
        return f"Q{m.group(1)}" if m else "Q1"
    return FS_ROUND.get(lbl, "R32")


# ------------------------------------------------------------------------------------------------ Flashscore rows
def flashscore_rows():
    rows = []
    for f in sorted(glob.glob(str(IMP / "raw/flashscore/*/*.html.gz"))):
        cat = Path(f).parent.name
        slug = Path(f).name[:-8]
        r = parse_results_page(gzip.decompress(Path(f).read_bytes()).decode("utf-8", "replace"))
        for x in r:
            x["cat"], x["slug"], x["file"] = cat, slug, str(Path(f).relative_to(IMP))
        rows += r
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    d = d[d.status_code.isin(FS_STATUS) & d.winner_side.isin(["1", "2"])].copy()
    d = d.drop_duplicates("event_id")
    d["day"] = pd.to_datetime(d.start_utc.str[:10])
    d["tour"] = np.where(d.cat.str.contains("women"), "W", "M")
    return d.reset_index(drop=True)


def to_schema(fs: pd.DataFrame) -> pd.DataFrame:
    """Flashscore rows -> the committed table's columns (before player-key mapping)."""
    out = []
    for x in fs.itertuples():
        hs = [tuple(map(int, s.split("-"))) for s in x.score.split()] if x.score else []
        w_home = x.winner_side == "1"
        sets = [(a, b) if w_home else (b, a) for a, b in hs]
        status = FS_STATUS[x.status_code]
        best_of, tb_at = 3, 6
        if status == "OK" and len(sets) == 3 and max(sets[-1]) <= 1:
            status = "MTB"
        if status == "OK":
            nw = sum(a > b for a, b in sets)
            nl = sum(b > a for a, b in sets)
            complete = (nw == 2 and nl < nw and len(sets) == nw + nl
                        and all(D.legal_set(a, b, i == best_of - 1, tb_at) for i, (a, b) in enumerate(sets)))
        else:
            complete = False
        rnd = fs_round(x.round_label)
        if x.cat.startswith("itf"):
            level = "ITF"
        elif x.cat == "challenger-men-singles":
            level = "CHQ" if re.match(r"^Q\d", rnd) else "CH"  # not QF (the round-label bug of ../data.py)
        else:
            level = "W125Q" if re.match(r"^Q\d", rnd) else "W125"
        surf = str(x.surface_text).lower()
        indoor = 1.0 if "indoor" in surf else (0.0 if "outdoor" in surf else np.nan)
        surface = D.surface_of(re.sub(r"\s*\(.*", "", surf).strip())
        win_slug, los_slug = (x.home_slug, x.away_slug) if w_home else (x.away_slug, x.home_slug)
        win_disp, los_disp = (x.home, x.away) if w_home else (x.away, x.home)
        out.append({"event_id": x.event_id, "tour": x.tour, "level": level, "slug": x.slug, "cat": x.cat,
                    "tourney_name": x.tournament, "country": x.country, "surface": surface, "indoor_fs": indoor,
                    "day": x.day, "round": rnd, "best_of": best_of, "tb_at": tb_at, "status": status,
                    "complete": bool(complete), "w_norm": slug_norm(win_slug), "l_norm": slug_norm(los_slug),
                    "w_disp": win_disp, "l_disp": los_disp, "w_slug": win_slug, "l_slug": los_slug,
                    "gw": sum(a for a, b in sets), "gl": sum(b for a, b in sets), "nsets": len(sets),
                    "n_tb": sum(1 for a, b in sets if max(a, b) == 7 and min(a, b) == 6),
                    "sets_str": " ".join(f"{a}-{b}" for a, b in sets), "file": x.file})
    d = pd.DataFrame(out)
    # event = slug + season (latest-season pages); Monday of the first match's week as the tournament date
    d["season"] = d.day.dt.year
    first = d.groupby(["cat", "slug"]).day.transform("min")
    d["tdate"] = first - pd.to_timedelta(first.dt.weekday, unit="D")
    d["tourney_id"] = "fs-" + d.cat.str.replace("-singles", "", regex=False) + "-" + d.slug + "-" + d.tdate.dt.strftime("%Y%m%d")
    return d


# ------------------------------------------------------------------------------------------------ player keys
def player_index(t):
    """Committed player keys per tour active since 2024, with (surname token, first initial) lookups."""
    recent = t[pd.to_datetime(t.day) >= "2024-01-01"]
    keys = defaultdict(set)
    for tour, a, b in zip(recent.tour, recent.pa, recent.pb):
        keys[tour].add(a)
        keys[tour].add(b)
    allkeys = defaultdict(set)
    for tour, a, b in zip(t.tour, t.pa, t.pb):
        allkeys[tour].add(a)
        allkeys[tour].add(b)
    by_tok = defaultdict(list)
    for tour, ks in keys.items():
        for k in ks:
            for tok in k.split():
                by_tok[(tour, tok)].append(k)
    return keys, allkeys, by_tok


def map_player(tour, nkey, disp, keys, allkeys, by_tok):
    if nkey in allkeys[tour]:
        return nkey, "exact"
    m = re.match(r"^(.*?)\s+((?:[A-Z]\.\s*)+)$", str(disp or "").strip())
    if not m:
        return nkey, "new"
    sur = D.norm_name(m.group(1)).split()
    ini = m.group(2).replace(".", "").split()[0].lower()
    if not sur:
        return nkey, "new"
    cands = set(by_tok.get((tour, sur[0]), []))
    for s in sur[1:]:
        cands &= set(by_tok.get((tour, s), []))
    # surname tokens plus a first-name token that starts with the initial
    good = [k for k in cands if any(tok.startswith(ini) and tok not in sur for tok in k.split())]
    slug_toks = set(nkey.split())
    good2 = [k for k in good if len(set(k.split()) & slug_toks) >= max(1, len(sur))]
    pick = good2 if len(good2) == 1 else (good if len(good) == 1 else [])
    if len(pick) == 1:
        return pick[0], "surname+initial"
    return nkey, "new"


# ------------------------------------------------------------------------------------------------ extras
def tml_and_sackmann_meta():
    """tourney_id -> indoor (TML), (tourney_id, winner norm, loser norm) -> minutes (TML + Sackmann)."""
    frames = []
    for p in sorted(glob.glob(str(PRIVATE / "raw/tml/*.csv"))) + sorted(glob.glob(str(PRIVATE / "raw/tml/atp_quali/*.csv"))):
        d = pd.read_csv(p, usecols=lambda c: c in ("tourney_id", "tourney_name", "indoor", "winner_name", "loser_name",
                                                    "minutes", "surface", "tourney_date"), dtype=str)
        d["src"] = "tml"
        frames.append(d)
    for p in sorted(glob.glob(str(SACK / "sackmann_*_fork/*_matches_*.csv"))):
        d = pd.read_csv(p, usecols=lambda c: c in ("tourney_id", "tourney_name", "winner_name", "loser_name", "minutes",
                                                    "surface", "tourney_date"), dtype=str)
        d["src"] = "sackmann"
        frames.append(d)
    m = pd.concat(frames, ignore_index=True)
    ind = m[m.get("indoor").isin(["I", "O"])].groupby("tourney_id").indoor.agg(lambda s: s.mode().iloc[0])
    m["minutes"] = pd.to_numeric(m.minutes, errors="coerce")
    mm = m[m.minutes.between(15, 400)]
    mins = {(a, D.norm_name(b), D.norm_name(c)): v for a, b, c, v in
            zip(mm.tourney_id, mm.winner_name, mm.loser_name, mm.minutes)}
    names = m[m.get("indoor").isin(["I", "O"])][["tourney_name", "indoor"]].copy()
    return ind, mins, names


def name_key(n):
    n = re.sub(r"\b(\d+|indoor|outdoor|cup|open|championships?|challenger|international|w\d+|m\d+)\b", " ",
               str(n).lower())
    return " ".join(D.norm_name(n).split())


def tennisdb_rows():
    rows = []
    for f in sorted(glob.glob(str(IMP / "raw/tennisdb/*.html.gz"))):
        tour = "M" if Path(f).name.startswith("atp") else "W"
        for r in parse_page(gzip.decompress(Path(f).read_bytes()).decode("utf-8", "replace")):
            r["tour"] = tour
            rows.append(r)
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    d = d[d.date.notna() & d.winner.notna() & d.loser.notna()].drop_duplicates(["tour", "match_id"])
    d["id_src"] = d.id_src.fillna("").astype(str)
    d["w_norm"], d["l_norm"] = d.winner.map(D.norm_name), d.loser.map(D.norm_name)
    d["day"] = pd.to_datetime(d.date)
    return d


KNOWN = ["Hard", "Clay", "Grass", "Carpet"]


def dense_end(t: pd.DataFrame) -> dict:
    """(tour, level) -> last day whose trailing 7 days hold at least half of that circuit's 2025 weekly mean of rows."""
    out = {}
    day = pd.to_datetime(t.day)
    for (tr, lv), g in day.groupby([t.tour, t.level]):
        wk = ((g >= "2025-01-01") & (g < "2026-01-01")).sum() / 52.0
        daily = g[g >= "2026-01-01"].value_counts().sort_index()
        if daily.empty or wk < 5:
            continue
        r = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()), fill_value=0).rolling(7).sum()
        ok = r[r >= 0.5 * wk]
        if len(ok):
            out[(tr, lv)] = ok.index.max()
    return out


def fill_surfaces(ti: pd.DataFrame, td_surface: dict) -> None:
    """Fill unknown surfaces in place, recording surface_basis (source = as committed):
    1 tennisdb: the TennisDB row matched to it; 2 same_event: majority of the event's (mtid) known rows;
    3 same_name: the latest earlier/later edition with the same tour and exact tournament name;
    4 name_token_lookup: ../resolve.competition() with ../surfaces.csv, the rule predictions use for request text."""
    import resolve as RS
    ti["surface_basis"] = np.where(ti.surface.isin(KNOWN), "source", "")
    unk = lambda: ~ti.surface.isin(KNOWN)  # noqa: E731
    v = ti.row_id.map(td_surface)
    m = unk() & v.notna()
    ti.loc[m, "surface"], ti.loc[m, "surface_basis"] = v[m], "tennisdb"
    kn = ti[ti.surface.isin(KNOWN)]
    maj = kn.groupby("mtid").surface.agg(lambda s: s.mode().iloc[0])
    v = ti.mtid.map(maj)
    m = unk() & v.notna()
    ti.loc[m, "surface"], ti.loc[m, "surface_basis"] = v[m], "same_event"
    kn = ti[ti.surface.isin(KNOWN)].sort_values("tdate")
    last = kn.groupby(["tour", "tourney_name"]).surface.last()
    v = pd.Series([last.get((a, b)) for a, b in zip(ti.tour, ti.tourney_name)], index=ti.index)
    m = unk() & v.notna()
    ti.loc[m, "surface"], ti.loc[m, "surface_basis"] = v[m], "same_name"
    # 4: a guess only, NOT written to surface (about 90% right when tested out of time; results/surface_lookup_accuracy.csv)
    sf = token_lookup(ti)
    m = unk() & ~ti.tourney_name.astype(str).str.contains("World Tennis Tour", case=False)
    names = ti.loc[m, ["tour", "tourney_name"]].drop_duplicates()
    look = {}
    for tr, nm_ in names.itertuples(index=False):
        c = RS.competition(f"{'WTA' if tr == 'W' else 'ATP'} {nm_}", sf)
        if c["surface"] in KNOWN:
            look[(tr, nm_)] = c["surface"]
    v = pd.Series([look.get((a, b)) for a, b in zip(ti.tour, ti.tourney_name)], index=ti.index)
    ti["surface_guess"] = np.where(m & v.notna(), v, "")


def token_lookup(t: pd.DataFrame) -> dict:
    """(tour, token) -> (surface, last year, base level), the rule ../validate.py uses to write ../surfaces.csv."""
    import resolve as RS
    s = t[t.surface.isin(KNOWN)].assign(base=t.level.str.replace("Q", "", regex=False))
    s = s[["tour", "tourney_name", "surface", "year", "base"]].drop_duplicates()
    rows = {}
    for tr, nm_, sf_, yr, lv in s.sort_values("year").itertuples(index=False):
        for w in RS.tokens(nm_):
            if w in RS.GENERIC or w.isdigit() or len(w) <= 2:
                continue
            rows[(tr, w)] = (sf_, int(yr), lv)
    return rows


def lookup_accuracy(t: pd.DataFrame) -> pd.DataFrame:
    """Out-of-time accuracy of the name-token surface lookup: events of year Y with a known surface, lookup built
    from rows of earlier years only."""
    import resolve as RS
    out = []
    for y in (2024, 2025, 2026):
        lk = token_lookup(t[t.year < y])
        ev = t[(t.year == y) & t.surface.isin(KNOWN)].drop_duplicates(["tour", "tourney_name"])
        for grp, lv in (("Challenger", ["CH", "CHQ"]), ("WTA 125", ["W125", "W125Q"]), ("tour", ["T", "TQ"]),
                        ("ITF", ["ITF"])):
            e = ev[ev.level.isin(lv)]
            n = ok = 0
            for tr, nm_, sf_ in zip(e.tour, e.tourney_name, e.surface):
                c = RS.competition(f"{'WTA' if tr == 'W' else 'ATP'} {nm_}", lk)
                if c["surface"] in KNOWN:
                    n += 1
                    ok += c["surface"] == sf_
            out.append({"year": y, "levels": grp, "events": len(e), "resolved": n, "correct": ok,
                        "accuracy": round(ok / n, 3) if n else None})
    return pd.DataFrame(out)


def main():
    RES.mkdir(exist_ok=True)
    t = pd.read_parquet(PRIVATE / "table.parquet")
    t["ref_date"] = pd.to_datetime(np.where(t.date_kind.eq("MATCH"), t.day, t.tdate))
    t["winner_norm"] = np.where(t.a_won.eq(1), t.pa, t.pb)
    t["loser_norm"] = np.where(t.a_won.eq(1), t.pb, t.pa)
    t["pair"] = [" | ".join(sorted((a, b))) for a, b in zip(t.pa, t.pb)]
    receipt = {"inputs": {}}
    for p in [PRIVATE / "table.parquet"]:
        receipt["inputs"][str(p.relative_to(Path.home()))] = hashlib.sha256(p.read_bytes()).hexdigest()

    # ---- indoor + minutes for committed rows
    ind, mins, names = tml_and_sackmann_meta()
    extras = pd.DataFrame({"row_id": t.row_id})
    extras["indoor"] = t.tourney_id.map(ind).map({"I": 1.0, "O": 0.0})
    extras["indoor_basis"] = np.where(extras.indoor.notna(), "tml_event", "")
    names["k"] = names.tourney_name.map(name_key)
    nm = names.groupby("k").indoor.agg(lambda s: (s == "I").mean())
    nn = names.groupby("k").size()
    nm = nm[(nn >= 1) & ((nm >= 0.9) | (nm <= 0.1))]
    pd.DataFrame({"name_key": nm.index, "indoor_share": nm.values, "events": nn.reindex(nm.index).values}).to_csv(
        RES / "indoor_by_name.csv", index=False)
    miss = extras.indoor.isna()
    k = t.loc[miss, "tourney_name"].map(name_key)
    v = k.map(nm)
    extras.loc[miss & v.reindex(extras.index).notna(), "indoor"] = (v.dropna() >= 0.5).astype(float)
    extras.loc[miss & v.reindex(extras.index).notna(), "indoor_basis"] = "tml_same_name"
    nm_ind = t.tourney_name.astype(str).str.contains("indoor", case=False)
    nm_out = t.tourney_name.astype(str).str.contains("outdoor", case=False)
    for mask, val, basis in ((nm_ind, 1.0, "name_says_indoor"), (nm_out, 0.0, "name_says_outdoor"),
                             (t.surface.eq("Carpet"), 1.0, "carpet")):
        m = extras.indoor.isna() & mask
        extras.loc[m, "indoor"] = val
        extras.loc[m, "indoor_basis"] = basis
    extras["minutes"] = [mins.get((a, w, l)) for a, w, l in zip(t.tourney_id.astype(str), t.winner_norm, t.loser_norm)]
    extras["minutes"] = pd.to_numeric(extras.minutes, errors="coerce")
    extras["exact_day"] = np.where(t.date_kind.eq("MATCH"), pd.to_datetime(t.day).dt.strftime("%Y-%m-%d"), None)
    extras["exact_src"] = np.where(t.date_kind.eq("MATCH"), "committed_match_date", "")

    # ---- TennisDB exact dates for tour-level rows (and the ESPN cross-check)
    td = tennisdb_rows()
    xc = []
    td_surface = {}
    if len(td):
        tl = t[t.level.isin(["T", "TQ", "G", "GQ", "F", "D", "O"]) & (pd.to_datetime(t.tdate) >= "2013-12-01")]
        key = defaultdict(list)
        for i, tour, w, l, rd in zip(tl.index, tl.tour, tl.winner_norm, tl.loser_norm, tl.ref_date):
            key[(tour, w, l)].append((i, rd))
        hit, hsrc, hsurf = {}, {}, {}
        for tour, w, l, dd, src, sf in zip(td.tour, td.w_norm, td.l_norm, td.day, td.id_src, td.surface):
            for i, rd in key.get((tour, w, l), []):
                if -3 <= (dd - rd).days <= 16:
                    if i not in hit:
                        hit[i], hsrc[i], hsurf[i] = dd, src, D.surface_of(str(sf).lower())
                    break
        idx = np.array(list(hit))
        dd = pd.to_datetime(pd.Series([hit[i] for i in idx]))
        src = np.array([hsrc[i] for i in idx])
        td_surface.update({t.at[i, "row_id"]: hsurf[i] for i in idx if hsurf[i]})
        if len(idx):
            committed_match = t.loc[idx, "date_kind"].eq("MATCH").to_numpy()
            diff = (dd.to_numpy() - pd.to_datetime(t.loc[idx, "day"]).to_numpy()).astype("timedelta64[D]").astype(int)
            qual = t.loc[idx, "round"].astype(str).str.match(r"^Q\d").to_numpy()
            # a TennisDB source x (main draw / qualifying) is used for exact dates only if, on the committed rows
            # that already have ESPN match dates, it has n >= 100, >= 90% the same day and >= 95% within a day
            use = np.zeros(len(idx), bool)
            for sname in sorted(set(src)):
                for rname, rm in (("main draw", ~qual), ("qualifying", qual)):
                    m = committed_match & (src == sname) & rm
                    if m.sum():
                        same = int((np.abs(diff[m]) == 0).sum())
                        w1 = int((np.abs(diff[m]) <= 1).sum())
                        ok = m.sum() >= 100 and same >= 0.90 * m.sum() and w1 >= 0.95 * m.sum()
                        xc.append({"check": f"tennisdb[{sname or 'no-id'}] {rname} vs committed ESPN match dates"
                                            f" -> {'used' if ok else 'not used'}",
                                   "n": int(m.sum()), "same_day": same, "within_1_day": w1})
                        if ok:
                            use |= (src == sname) & rm
            xc.append({"check": "tennisdb rows matched to committed tour-level rows", "n": int(len(td)),
                       "same_day": int(len(idx)), "within_1_day": int(len(idx))})
            # used dates get known = day + 2 in features.load_table (a day of slack)
            new_exact = ~committed_match & use
            rid = t.loc[idx[new_exact], "row_id"].to_numpy()
            pos = pd.Index(extras.row_id).get_indexer(rid)
            extras.loc[extras.index[pos], "exact_day"] = dd[new_exact].dt.strftime("%Y-%m-%d").to_numpy()
            extras.loc[extras.index[pos], "exact_src"] = "tennisdb"

    # ---- Flashscore rows
    fs = flashscore_rows()
    new = pd.DataFrame()
    if len(fs):
        fs.to_parquet(IMP / "fs_rows.parquet")
        s = to_schema(fs)
        keys, allkeys, by_tok = player_index(t)
        mw = [map_player(tr, k, dsp, keys, allkeys, by_tok) for tr, k, dsp in zip(s.tour, s.w_norm, s.w_disp)]
        ml = [map_player(tr, k, dsp, keys, allkeys, by_tok) for tr, k, dsp in zip(s.tour, s.l_norm, s.l_disp)]
        s["w_key"], s["w_basis"] = [m[0] for m in mw], [m[1] for m in mw]
        s["l_key"], s["l_basis"] = [m[0] for m in ml], [m[1] for m in ml]
        s["pair"] = [" | ".join(sorted((a, b))) for a, b in zip(s.w_key, s.l_key)]
        # match against committed rows
        bypair = defaultdict(list)
        sub = t[pd.to_datetime(t.tdate) >= "2024-06-01"]
        for i, tour, pr, rd, w, z, ok in zip(sub.index, sub.tour, sub.pair, sub.ref_date, sub.winner_norm, sub.sets_str, sub.complete):
            bypair[(tour, pr)].append((i, rd, w, z, ok))
        dup = np.full(len(s), -1)
        for j, (tour, pr, dd, wk, z, ok) in enumerate(zip(s.tour, s.pair, s.day, s.w_key, s.sets_str, s.complete)):
            best = None
            for i, rd, w, zh, okh in bypair.get((tour, pr), []):
                gap = (dd - rd).days
                other = not (w == wk and z == zh)  # the same score first: the two may have met twice inside 16 days
                if -3 <= gap <= 16 and not (other and ok and okh and abs(gap) > 6) and (best is None or (other, abs(gap)) < best[1]):
                    best = (i, (other, abs(gap)))
            if best:
                dup[j] = best[0]
        s["dup_of"] = dup
        # cross-check on the overlap
        o = s[s.dup_of >= 0]
        tt = t.loc[o.dup_of]
        both = o.complete.to_numpy() & tt.complete.to_numpy()
        same_w = o.w_key.to_numpy() == tt.winner_norm.to_numpy()
        same_sets = o.sets_str.to_numpy() == tt.sets_str.to_numpy()
        same_g = (o.gw.to_numpy() + o.gl.to_numpy()) == (tt.ga.to_numpy() + tt.gb.to_numpy())
        for lvl in sorted(set(o.level)):
            m = (o.level.to_numpy() == lvl) & both
            xc.append({"check": f"flashscore_vs_committed {lvl} (both complete)", "n": int(m.sum()),
                       "same_winner": int((same_w & m).sum()), "same_sets": int((same_sets & m).sum()),
                       "same_total_games": int((same_g & m).sum())})
        # exact dates for the matched committed rows
        md = o[~tt.date_kind.eq("MATCH").to_numpy()]
        pos = pd.Index(extras.row_id).get_indexer(t.loc[md.dup_of, "row_id"].to_numpy())
        extras.loc[extras.index[pos], "exact_day"] = md.day.dt.strftime("%Y-%m-%d").to_numpy()
        extras.loc[extras.index[pos], "exact_src"] = "flashscore"
        miss = extras.loc[extras.index[pos], "indoor"].isna().to_numpy() & md.indoor_fs.notna().to_numpy()
        extras.loc[extras.index[pos[miss]], "indoor"] = md.indoor_fs.to_numpy()[miss]
        extras.loc[extras.index[pos[miss]], "indoor_basis"] = "flashscore_header"
        # new rows: only after the committed circuit's dense coverage ends (before it, an unmatched Flashscore row is
        # more likely a name or date mismatch than a missing match; those rows are counted, not added)
        cut = dense_end(t)
        lim = np.array([cut.get((a, l_), pd.Timestamp("2100-01-01")) for a, l_ in zip(s.tour, s.level)],
                       dtype="datetime64[ns]")
        s["after_cut"] = s.day.to_numpy() > lim
        receipt["new_row_cut"] = {f"{k[0]}|{k[1]}": v.strftime("%Y-%m-%d") for k, v in cut.items()}
        receipt["flashscore_unmatched_before_cut"] = int(((s.dup_of < 0) & ~s.after_cut).sum())
        n = s[(s.dup_of < 0) & s.after_cut].copy()
        rng = np.array([int(hashlib.md5(f"{a}|{b}|{x}".encode()).hexdigest()[:8], 16) for a, b, x in
                        zip(n.w_key, n.l_key, n.day.astype(str))])
        flip = (rng % 2) == 1
        new = pd.DataFrame({
            "tour": n.tour, "level": n.level, "source": "flashscore", "src_list": "flashscore", "n_sources": 1,
            "winner_conflict": False, "file": n.file, "tourney_id": n.tourney_id, "mtid": n.tour + "|" + n.tourney_id,
            "tourney_name": n.tourney_name, "surface": n.surface, "tdate": n.tdate, "day": n.day,
            "known": n.day + pd.Timedelta(days=1), "date_kind": "MATCH", "year": n.tdate.dt.year, "round": n["round"],
            "best_of": n.best_of, "tb_at": n.tb_at, "status": n.status, "complete": n.complete,
            "pa": np.where(flip, n.l_key, n.w_key), "pb": np.where(flip, n.w_key, n.l_key),
            "name_a": np.where(flip, n.l_disp, n.w_disp), "name_b": np.where(flip, n.w_disp, n.l_disp),
            "ga": np.where(flip, n.gl, n.gw), "gb": np.where(flip, n.gw, n.gl), "a_won": (~flip).astype(int),
            "nsets": n.nsets, "n_tb": n.n_tb, "sets_str": n.sets_str,
        })
        for c in ["a_svpt", "a_1stWon", "a_2ndWon", "a_SvGms", "b_svpt", "b_1stWon", "b_2ndWon", "b_SvGms", "a_rank",
                  "b_rank"]:
            new[c] = np.nan
        new["row_id"] = NEW_ID0 + np.arange(len(new))
        new["indoor"] = n.indoor_fs.fillna(0.0).to_numpy()
        new["indoor_basis"] = np.where(n.indoor_fs.notna(), "flashscore_header", "flashscore_header_plain")
        k2 = n.tourney_name.map(name_key).map(nm)
        fill = new.indoor.isna().to_numpy() & k2.notna().to_numpy()
        new.loc[fill, "indoor"] = (k2[fill].to_numpy() >= 0.5).astype(float)
        new.loc[fill, "indoor_basis"] = "tml_same_name"
        new["minutes"] = np.nan
        new["exact_day"] = n.day.dt.strftime("%Y-%m-%d").to_numpy()
        new["exact_src"] = "flashscore"
        new["new_row"] = True
        new["src_new"] = "flashscore"
        new["w_basis"], new["l_basis"] = n.w_basis.to_numpy(), n.l_basis.to_numpy()
        s.to_parquet(IMP / "fs_schema_rows.parquet")
        pb = pd.concat([s[["tour", "level", "w_basis"]].rename(columns={"w_basis": "b"}),
                        s[["tour", "level", "l_basis"]].rename(columns={"l_basis": "b"})])
        pb.groupby(["tour", "level", "b"]).size().rename("player_slots").reset_index().to_csv(
            RES / "crosscheck_player_keys.csv", index=False)
    # ---- Flashscore event headers -> indoor by venue name (ITF rows whose event has no TML flag)
    fs_ind = pd.Series(dtype=float)
    if len(fs):
        ev = fs.assign(k=fs.tournament.map(name_key),
                       ind=fs.surface_text.astype(str).str.contains("indoor", case=False).astype(float))
        ev = ev.drop_duplicates(["cat", "slug"])
        share = ev.groupby("k").ind.mean()
        cnt = ev.groupby("k").size()
        fs_ind = share[(share >= 0.9) | (share <= 0.1)]
        # check against TML's own indoor flags for the same venue key (plain header read as outdoor)
        both = fs_ind.index.intersection(nm.index)
        agree = int(((fs_ind[both] >= 0.5) == (nm[both] >= 0.5)).sum())
        xc.append({"check": "flashscore ITF venue indoor (plain header = outdoor) vs TML tour/Challenger venue indoor, same city key (different events can share a city)",
                   "n": int(len(both)), "same_winner": agree})
        miss = extras.indoor.isna().to_numpy() & t.level.isin(["ITF", "UTR"]).to_numpy()
        v = t.tourney_name.map(name_key).map(fs_ind).to_numpy()
        m = miss & ~np.isnan(v.astype(float))
        extras.loc[m, "indoor"] = (v[m].astype(float) >= 0.5).astype(float)
        extras.loc[m, "indoor_basis"] = "flashscore_same_name"
        pd.DataFrame({"name_key": fs_ind.index, "indoor_share": fs_ind.values,
                      "events": cnt.reindex(fs_ind.index).values}).to_csv(RES / "indoor_by_name_flashscore.csv",
                                                                         index=False)
    pd.DataFrame(xc).to_csv(RES / "crosscheck_sources.csv", index=False)
    extras.to_parquet(IMP / "row_extras.parquet")

    # ---- improved table
    base = t.drop(columns=["ref_date", "winner_norm", "loser_norm", "pair"]).merge(extras, on="row_id", how="left")
    base["new_row"], base["src_new"] = False, ""
    ti = pd.concat([base, new.drop(columns=[c for c in ("w_basis", "l_basis") if c in new])], ignore_index=True)
    ti["indoor"] = pd.to_numeric(ti.indoor, errors="coerce")
    lookup_accuracy(t).to_csv(RES / "surface_lookup_accuracy.csv", index=False)
    fill_surfaces(ti, td_surface)
    ti.to_parquet(IMP / "table_improved.parquet")
    # ---- events
    ev = ti.groupby("mtid").agg(tour=("tour", "first"), level=("level", "first"), name=("tourney_name", "first"),
                                surface=("surface", "first"), indoor=("indoor", "max"),
                                indoor_basis=("indoor_basis", "first"), tdate=("tdate", "first"),
                                first_day=("day", "min"), last_day=("day", "max"), rows=("row_id", "size"),
                                exact_rows=("exact_day", lambda s: int(s.notna().sum())),
                                new_rows=("new_row", "sum"))
    ev.reset_index().to_parquet(IMP / "events.parquet")
    # ---- coverage
    ti["lg"] = ti.level.map({"ITF": 0, "UTR": 0, "CH": 1, "CHQ": 1, "W125": 1, "W125Q": 1, "G": 3}).fillna(2).astype(int)
    ti["month"] = pd.to_datetime(ti.day).dt.strftime("%Y-%m")
    c26 = ti[pd.to_datetime(ti.day) >= "2026-01-01"].pivot_table(index=["tour", "level", "new_row"], columns="month",
                                                                  values="row_id", aggfunc="size", fill_value=0)
    c26.to_csv(RES / "coverage_2026_by_month.csv")
    cov = ti.groupby(["tour", "level"]).agg(rows=("row_id", "size"), new_rows=("new_row", "sum"),
                                            last_day_before=("day", lambda s: None),
                                            last_day=("day", "max"))
    cov["last_day_before"] = t.groupby(["tour", "level"]).day.max().reindex(cov.index)
    cov["surface_known_share_before"] = t.groupby(["tour", "level"]).surface.apply(lambda s: round(s.isin(["Hard", "Clay", "Grass", "Carpet"]).mean(), 3)).reindex(cov.index)
    cov["surface_known_share"] = ti.groupby(["tour", "level"]).surface.apply(lambda s: round(s.isin(["Hard", "Clay", "Grass", "Carpet"]).mean(), 3))
    cov["indoor_known_share"] = ti.groupby(["tour", "level"]).indoor.apply(lambda s: round(s.notna().mean(), 3))
    cov["exact_date_share"] = ti.groupby(["tour", "level"]).exact_day.apply(lambda s: round(s.notna().mean(), 3))
    cov["minutes_share"] = ti.groupby(["tour", "level"]).minutes.apply(lambda s: round(s.notna().mean(), 3))
    cov.reset_index().to_csv(RES / "coverage_summary.csv", index=False)
    receipt["rows"] = {"committed": int(len(t)), "flashscore_parsed": int(len(fs)), "new_rows": int(len(new)),
                       "tennisdb_rows": int(len(td))}
    (IMP / "build_receipt.json").write_text(json.dumps(receipt, indent=1, default=str))
    print(json.dumps(receipt["rows"]), flush=True)
    print(pd.DataFrame(xc).to_string(), flush=True)


if __name__ == "__main__":
    main()
