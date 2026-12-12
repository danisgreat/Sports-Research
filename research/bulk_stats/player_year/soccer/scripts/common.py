"""Shared helpers for the soccer player-year builders (offline, reads only the extracted tables, python3 -I).
Spec: one row per player x competition x calendar year x team, within ONE source (no cross-source merging by name).
Only per-match counted stats are summed. Matches dated after 2026-12-09 and matches without a date are excluded and counted."""
import os, gzip, io, json, math, hashlib
import pandas as pd
import numpy as np

B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
OUT = B + "/player_year/soccer"
DATA = OUT + "/data"
PARTS = DATA + "/_parts"
CHK = DATA + "/checks"
CUTOFF = "2026-12-09"
FIRST_DAY = "2021-01-01"
PLAIN_LIMIT = 3_000_000        # gzip when the plain csv would exceed this
FILE_LIMIT = 34_000_000        # split a file into parts above this many bytes

for d in (DATA, PARTS, CHK):
    os.makedirs(d, exist_ok=True)


def rd(path, **kw):
    """Read a source table as text (ids stay text). Absolute path or relative to B."""
    if not path.startswith("/"):
        path = B + "/" + path
    return pd.read_csv(path, dtype=str, low_memory=False, **kw)


def num(s):
    return pd.to_numeric(s, errors="coerce")


def norm_date(s):
    """YYYY-MM-DD from a date or timestamp text; NaN when not parseable."""
    s = s.astype("string").str.strip()
    ok = s.str.match(r"^\d{4}-\d{2}-\d{2}")
    return s.str[:10].where(ok)


def window(mt, source, datecol="date"):
    """Apply the date window to the match table. Returns (kept mt, exclusion dict)."""
    d = mt[datecol]
    missing = d.isna()
    after = (~missing) & (d > CUTOFF)
    before = (~missing) & (d < FIRST_DAY)
    keep = (~missing) & (~after) & (~before)
    ex = dict(source=source, matches_in_source_table=len(mt), excluded_missing_date=int(missing.sum()),
              excluded_after_cutoff=int(after.sum()), excluded_before_2021=int(before.sum()),
              matches_kept=int(keep.sum()))
    return mt[keep].copy(), ex


def rollup(pm, keys, sums, labels=("player_name", "team")):
    """pm: player-match rows with date, match_key, the key columns and stats in `sums` (float, NaN = not recorded).
    Sums use min_count=1: NaN stays NaN when the stat was never recorded in the group. Labels = most frequent value."""
    pm = pm.sort_values(["date", "match_key"], kind="stable")
    g = pm.groupby(keys, sort=True, dropna=False)
    out = g[sums].sum(min_count=1)
    out.insert(0, "first_match_date", g["date"].min())
    out.insert(1, "last_match_date", g["date"].max())
    out.insert(2, "matches_in_group", g["match_key"].nunique())
    for c in labels:
        if c in pm.columns:
            out.insert(0, c, g[c].agg(lambda x: x.value_counts().index[0] if x.notna().any() else None))
            if c in ("player_name", "team"):
                out["n_variants_" + c] = g[c].nunique()
    if "retrieved_at" in pm.columns:
        out["retrieved_at_min"] = g["retrieved_at"].min()
        out["retrieved_at_max"] = g["retrieved_at"].max()
    return out.reset_index()


def fmt_num(df, cols):
    """Integers print without .0; fractional values keep up to 6 decimals."""
    for c in cols:
        if c in df.columns:
            s = df[c]
            if s.notna().any() and ((s.dropna() % 1) == 0).all():
                df[c] = s.astype("Int64")
            else:
                df[c] = s.round(6)
    return df


def write_table(df, name):
    """Write data/<name>.csv (or .csv.gz when > 3 MB, split into _partNN when > 34 MB). Returns list of file records."""
    os.makedirs(DATA, exist_ok=True)
    for f in os.listdir(DATA):          # remove an older version of the same table (any suffix / parts)
        if f == name + ".csv" or f == name + ".csv.gz" or (f.startswith(name + "_part") and (f.endswith(".csv") or f.endswith(".csv.gz"))):
            os.remove(os.path.join(DATA, f))
    txt = df.to_csv(index=False)
    raw = txt.encode("utf-8")
    recs = []
    if len(raw) <= PLAIN_LIMIT:
        p = f"{DATA}/{name}.csv"
        with open(p, "wb") as f:
            f.write(raw)
        recs.append(dict(file=os.path.basename(p), rows=len(df), bytes=len(raw)))
        return recs
    gz = gzip.compress(raw, 6, mtime=0)
    if len(gz) <= FILE_LIMIT:
        p = f"{DATA}/{name}.csv.gz"
        with open(p, "wb") as f:
            f.write(gz)
        recs.append(dict(file=os.path.basename(p), rows=len(df), bytes=len(gz)))
        return recs
    nparts = int(math.ceil(len(gz) / (FILE_LIMIT * 0.8)))
    step = int(math.ceil(len(df) / nparts))
    for i in range(nparts):
        part = df.iloc[i * step:(i + 1) * step]
        b = gzip.compress(part.to_csv(index=False).encode("utf-8"), 6, mtime=0)
        p = f"{DATA}/{name}_part{i + 1:02d}.csv.gz"
        with open(p, "wb") as f:
            f.write(b)
        recs.append(dict(file=os.path.basename(p), rows=len(part), bytes=len(b)))
    return recs


def coverage(source, pm, out, mt, keys_cy=("competition", "season_label", "calendar_year")):
    """Coverage per competition-year from the output table and the dated match table."""
    mt = mt.copy()
    mt["calendar_year"] = mt["date"].str[:4].astype(int)
    a = mt.groupby(list(keys_cy)).agg(matches_in_source=("match_key", "nunique"),
                                      first_match_date=("date", "min"), last_match_date=("date", "max")).reset_index()
    pm = pm.copy()
    pm["calendar_year"] = pm["date"].str[:4].astype(int)
    b = pm.groupby(list(keys_cy)).agg(matches_with_player_rows=("match_key", "nunique")).reset_index()
    o = out.groupby(list(keys_cy)).agg(output_rows=("player_key", "size"),
                                       distinct_players=("player_key", "nunique"),
                                       distinct_teams=("team", "nunique")).reset_index()
    cov = a.merge(b, on=list(keys_cy), how="outer").merge(o, on=list(keys_cy), how="outer")
    cov.insert(0, "source", source)
    cov["matches_with_player_rows"] = cov["matches_with_player_rows"].fillna(0).astype(int)
    cov["matches_without_player_rows"] = (cov["matches_in_source"].fillna(0) - cov["matches_with_player_rows"]).astype(int)
    return cov


def goal_check(source, pm, mt, universe="matches_with_rows", goals="goals", og="own_goals"):
    """Compare player goals (+ own goals credited to the opposing side) with the team scores, per match and per competition-year.
    pm needs: match_key, side (home/away), goals (+ own_goals). mt needs: match_key, competition, season_label, date, home_team,
    away_team, home_score, away_score. Returns (per-match frame, per competition-year frame)."""
    p = pm[["match_key", "side", goals] + ([og] if og in pm.columns else [])].copy()
    if og not in p.columns:
        p[og] = np.nan
    p[goals] = p[goals].fillna(0)
    p[og] = p[og].fillna(0)
    agg = p.groupby(["match_key", "side"])[[goals, og]].sum().unstack("side")
    agg.columns = [f"{a}_{b}" for a, b in agg.columns]
    agg = agg.reset_index()
    for c in (f"{goals}_home", f"{goals}_away", f"{og}_home", f"{og}_away"):
        if c not in agg.columns:
            agg[c] = 0
    agg = agg.fillna(0)
    mt = mt.copy()
    if "events_available" not in mt.columns:
        mt["events_available"] = True
    m = mt.merge(agg, on="match_key", how="left" if universe == "all_matches" else "inner")
    for c in (f"{goals}_home", f"{goals}_away", f"{og}_home", f"{og}_away"):
        m[c] = m[c].fillna(0)
    m["home_score_n"] = num(m["home_score"])
    m["away_score_n"] = num(m["away_score"])
    m["home_from_players"] = m[f"{goals}_home"] + m[f"{og}_away"]
    m["away_from_players"] = m[f"{goals}_away"] + m[f"{og}_home"]
    m["score_known"] = m["home_score_n"].notna() & m["away_score_n"].notna()
    m["equal_with_og"] = m["score_known"] & (m["home_from_players"] == m["home_score_n"]) & (m["away_from_players"] == m["away_score_n"])
    m["equal_goals_only"] = m["score_known"] & (m[f"{goals}_home"] == m["home_score_n"]) & (m[f"{goals}_away"] == m["away_score_n"])
    m["calendar_year"] = m["date"].str[:4].astype(int)
    m.insert(0, "source", source)
    cols = ["source", "match_key", "competition", "season_label", "date", "calendar_year", "home_team", "away_team", "home_score", "away_score",
            f"{goals}_home", f"{goals}_away", f"{og}_home", f"{og}_away", "home_from_players", "away_from_players",
            "score_known", "events_available", "equal_with_og", "equal_goals_only"]
    m = m[cols].rename(columns={f"{goals}_home": "player_goals_home", f"{goals}_away": "player_goals_away",
                                f"{og}_home": "own_goals_by_home_players", f"{og}_away": "own_goals_by_away_players"})
    k = ["source", "competition", "season_label", "calendar_year"]
    m["_team_goals"] = num(m["home_score"]) + num(m["away_score"])
    m["_pl_goals"] = m["player_goals_home"] + m["player_goals_away"]
    m["_pl_og"] = m["own_goals_by_home_players"] + m["own_goals_by_away_players"]
    s = m.groupby(k).agg(matches_checked=("match_key", "size"), matches_equal_with_og=("equal_with_og", "sum"),
                         matches_equal_goals_only=("equal_goals_only", "sum"),
                         player_goals_sum=("_pl_goals", "sum"), own_goals_sum=("_pl_og", "sum"),
                         team_score_sum=("_team_goals", "sum")).reset_index()
    ev = m[m["events_available"].astype(bool)].groupby(k).agg(matches_events_available=("match_key", "size"),
                                                              matches_equal_with_og_events_available=("equal_with_og", "sum")).reset_index()
    s = s.merge(ev, on=k, how="left")
    s["matches_events_available"] = s["matches_events_available"].fillna(0).astype(int)
    s["matches_equal_with_og_events_available"] = s["matches_equal_with_og_events_available"].fillna(0).astype(int)
    s["matches_equal_with_og"] = s["matches_equal_with_og"].astype(int)
    s["matches_equal_goals_only"] = s["matches_equal_goals_only"].astype(int)
    s["match_rate_with_og"] = (s["matches_equal_with_og"] / s["matches_checked"]).round(4)
    s["match_rate_goals_only"] = (s["matches_equal_goals_only"] / s["matches_checked"]).round(4)
    s["player_plus_og_sum"] = s["player_goals_sum"] + s["own_goals_sum"]
    s["goal_difference_vs_team_scores"] = s["player_plus_og_sum"] - s["team_score_sum"]
    s["comp_year_total_equal"] = s["goal_difference_vs_team_scores"] == 0
    m = m.drop(columns=["_team_goals", "_pl_goals", "_pl_og"])
    return m, s


def save_parts(source, out, cov, ex, gm, gs, files, extra=None):
    """Store the per-source bits that combine.py gathers (coverage, exclusions, goal checks, file list)."""
    cov.to_csv(f"{PARTS}/{source}__coverage.csv", index=False)
    pd.DataFrame([ex]).to_csv(f"{PARTS}/{source}__exclusions.csv", index=False)
    gs.to_csv(f"{PARTS}/{source}__goalcheck_by_comp_year.csv", index=False)
    mism = gm[~gm["equal_with_og"]]
    mism.to_csv(f"{CHK}/{source}_goal_mismatches_by_match.csv", index=False)
    pd.DataFrame(files).assign(source=source).to_csv(f"{PARTS}/{source}__files.csv", index=False)
    summ = dict(source=source, output_rows=len(out), distinct_players=int(out["player_key"].nunique()),
                matches_checked=int(len(gm)), matches_equal_with_og=int(gm["equal_with_og"].sum()),
                matches_equal_goals_only=int(gm["equal_goals_only"].sum()),
                comp_years=int(len(gs)), comp_years_goal_total_equal=int(gs["comp_year_total_equal"].sum()),
                comp_years_all_matches_equal=int((gs["matches_equal_with_og"] == gs["matches_checked"]).sum()),
                matches_events_available=int(gs["matches_events_available"].sum()),
                matches_equal_with_og_events_available=int(gs["matches_equal_with_og_events_available"].sum()))
    if extra:
        summ.update(extra)
    pd.DataFrame([summ]).to_csv(f"{PARTS}/{source}__summary.csv", index=False)
    print(source, summ)


def build_source(source, pm, mt, ex, sums, table, source_tables, id_cols=("source_player_id",), universe="matches_with_rows",
                 goals="goals", og="own_goals", group_extra=(), labels=("player_name", "team"), int_cols=None, extra_summary=None):
    """Common tail for every source: roll up to player x competition x calendar year x team, add provenance, write the table,
    coverage per competition-year and goal checks. pm needs: match_key, date, side, competition, season_label, team, player_name,
    source_player_id (NaN for name-only sources), optional team_key / team_id / retrieved_at, and the stats columns."""
    pm = pm[pm["date"].notna()].copy()
    pm["calendar_year"] = pm["date"].str[:4].astype(int)
    if "source_player_id" not in pm.columns:
        pm["source_player_id"] = np.nan
    pm["player_key"] = pm["source_player_id"].where(pm["source_player_id"].notna(), "name:" + pm["player_name"].astype("string"))
    if "team_key" not in pm.columns:
        pm["team_key"] = pm["team"]
    keys = ["competition", "season_label", "calendar_year", "team_key", "player_key"] + list(group_extra)
    out = rollup(pm, keys, sums, labels=labels)
    out["source"] = source
    out["source_player_id"] = out["player_key"].where(~out["player_key"].astype(str).str.startswith("name:"), None)
    out["source_tables"] = source_tables
    cols_front = ["source", "competition", "season_label", "calendar_year", "team"] + (["team_id"] if "team_id" in out.columns else []) + \
                 list(group_extra) + [l for l in labels if l not in ("player_name", "team", "team_id")] + ["player_name", "source_player_id"]
    cols_front = [c for c in cols_front if c in out.columns]
    rest = [c for c in out.columns if c not in cols_front and c not in ("team_key", "player_key")]
    prov = ["first_match_date", "last_match_date", "matches_in_group"] + [c for c in rest if c.startswith("n_variants_")] + \
           ["source_tables"] + [c for c in ("retrieved_at_min", "retrieved_at_max") if c in rest]
    stat_cols = [c for c in sums]
    final = out[cols_front + stat_cols + prov]
    final = fmt_num(final.copy(), stat_cols)
    files = write_table(final, table)
    o2 = out.copy()
    o2["team"] = o2["team"]
    cov = coverage(source, pm, o2, mt)
    gm, gs = goal_check(source, pm, mt, universe=universe, goals=goals, og=og)
    save_parts(source, o2, cov, ex, gm, gs, files, extra_summary)
    return final
