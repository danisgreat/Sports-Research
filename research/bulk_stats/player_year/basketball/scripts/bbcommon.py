"""Shared helpers for the basketball player x competition x calendar-year tables.

Run every script with:  python3 -I <script>   (isolated mode).  Scripts add their own folder to sys.path.
Offline only: reads tables already extracted under bulk_stats/basketball_r2/data and bulk_stats/fox_r2/data/nba
(plus one raw file, see build_player_year.py: NCAA 2026 player box).  Nothing is fetched.
"""
import gzip
import io
import math
import os
import re

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(HERE)                       # .../player_year/basketball
B = os.path.dirname(os.path.dirname(P))         # .../bulk_stats
R2 = os.path.join(B, "basketball_r2")
R2D = os.path.join(R2, "data")
FOX = os.path.join(B, "fox_r2", "data", "nba")
OUT = os.path.join(P, "data")
VER = os.path.join(P, "verify")
LOGS = os.path.join(P, "logs")

CUTOFF = "2026-12-09"        # nothing dated after this date
FIRST_DATE = "2021-01-01"    # calendar years 2021 ..
GZ_OVER = 3 * 1024 * 1024    # gzip anything over 3 MB
PART_LIMIT = 30 * 1024 * 1024  # a part file stays well under 36 MB

# fixed output order of the counting-stat columns (a table keeps only those its source records)
STAT_ORDER = ["points", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb",
              "ast", "stl", "blk", "tov", "pf", "blocks_received", "dunks", "fouls_drawn", "blocks_against",
              "fouls_f", "fouls_m"]
# stats that count as "did something" when deciding whether a listed player played
PLAY_STATS = ["points", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast",
              "stl", "blk", "tov", "pf"]
KEYS = ["competition", "stage", "calendar_year", "team_key", "player_key"]


def read_csv(path, **kw):
    return pd.read_csv(path, dtype=str, keep_default_na=False, **kw)


def read_parquet_gz(path):
    import pyarrow.parquet as pq
    buf = io.BytesIO(gzip.open(path).read())
    return pq.read_table(buf).to_pandas()


# ---------------------------------------------------------------- dates
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
_US = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def iso_date(s):
    """'YYYY-MM-DD...' or 'MM/DD/YYYY' (US order, as stats.ncaa.org prints) -> 'YYYY-MM-DD'; else ''."""
    s = (s or "").strip()
    m = _ISO.match(s)
    if m:
        y, mo, d = m.groups()
    else:
        m = _US.match(s)
        if not m:
            return ""
        mo, d, y = m.groups()
    try:
        y, mo, d = int(y), int(mo), int(d)
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            return ""
    except ValueError:
        return ""
    return "%04d-%02d-%02d" % (y, mo, d)


def dates_series(s):
    return s.map(iso_date)


# ---------------------------------------------------------------- minutes
_MMSS = re.compile(r"^(\d+)(?:\.\d+)?:(\d{1,2})$")           # 'MM:SS', also G League 'MM.000000:SS'
_HMS = re.compile(r"^(\d+):(\d{2}):(\d{2})$")


def sec_mmss(s):
    """'23.000000:57' or '37:04' -> seconds. '' or anything else -> NaN."""
    m = _MMSS.match((s or "").strip())
    if not m:
        return math.nan
    return int(m.group(1)) * 60 + int(m.group(2))


def sec_hms(s):
    m = _HMS.match((s or "").strip())
    if not m:
        return math.nan
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def sec_decimal_minutes(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return math.nan
    return v * 60.0


def num(series):
    """Numeric conversion; '', '-', '+4' etc handled. Non-numbers -> NaN."""
    s = series.astype(str).str.strip()
    return pd.to_numeric(s.where(~s.isin(["", "-"])), errors="coerce")


# ---------------------------------------------------------------- aggregation
def _join_unique(df, keys, col):
    d = df.loc[df[col].notna() & (df[col].astype(str) != ""), keys + [col]].drop_duplicates()
    d = d.sort_values(keys + [col])
    return d.groupby(keys, sort=False)[col].agg(lambda s: ";".join(map(str, s)))


def aggregate(df, spec):
    """df: normalised game-level rows (see build_player_year.py). Returns the player-year table."""
    df = df.copy()
    df["calendar_year"] = df["game_date"].str[:4].astype(int)
    for c in spec["stats"] + ["plus_minus"]:
        if c not in df:
            df[c] = math.nan
    anyplay = pd.Series(False, index=df.index)
    for c in PLAY_STATS:
        if c in spec["stats"]:
            anyplay |= df[c].fillna(0) > 0
    df["played"] = (df["sec"].fillna(0) > 0) | anyplay
    if spec.get("has_starts"):
        df["started_played"] = df["started"].fillna(False).astype(bool) & df["played"]
    df["min_missing"] = df["played"] & df["sec"].isna()
    df["pm_ok"] = df["plus_minus"].notna() & df["played"]
    df = df.sort_values(["game_date", "game_id"], kind="stable")
    for c in ["played", "min_missing", "pm_ok"] + (["started_played"] if spec.get("has_starts") else []):
        df[c] = df[c].astype(int)
    keys = KEYS
    g = df.groupby(keys, sort=False, dropna=False)
    sumcols = list(spec["stats"]) + ["sec", "plus_minus"]
    sums = g[sumcols].sum(min_count=1)
    cnts = g[["played", "min_missing", "pm_ok"] + (["started_played"] if spec.get("has_starts") else [])].sum()
    meta = g.agg(team_id=("team_id", "last"), team_name=("team_name", "last"), player_name=("player_name", "last"),
                 first_game_date=("game_date", "min"), last_game_date=("game_date", "max"),
                 games_listed=("game_id", "size"))
    out = meta.join(cnts).join(sums)
    out = out.rename(columns={"played": "games_played", "started_played": "games_started",
                              "min_missing": "minutes_missing_games", "pm_ok": "plus_minus_games",
                              "sec": "sec_total", "plus_minus": "plus_minus_total"})
    out["player_id"] = _join_unique(df, keys, "player_id")
    out["season_labels"] = _join_unique(df, keys, "season_label")
    if spec.get("team_ids_recorded"):
        out["team_ids_recorded"] = _join_unique(df, keys, "team_id_recorded")
    out = out.reset_index()
    out["player_id"] = out["player_id"].fillna("")
    out["minutes_total"] = (out["sec_total"] / 60.0).round(2)
    if not spec.get("decimal_minutes"):
        out["seconds_total"] = out["sec_total"]
    if not spec["plus_minus_recorded"]:
        out["plus_minus_total"] = math.nan
        out["plus_minus_games"] = math.nan
    return out


def fmt_int_cols(out, cols):
    for c in cols:
        if c in out:
            v = out[c]
            ok = v.dropna()
            if len(ok) and not ((ok - ok.round()).abs() < 1e-9).all():
                raise ValueError("non-integral values in " + c)
            out[c] = v.round().astype("Int64")
    return out


# ---------------------------------------------------------------- writing
def write_table(df, name, outdir=OUT):
    """CSV (gzip if > 3 MB, split into parts below ~30 MB each). Returns list of (file, bytes, rows)."""
    os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):               # remove an older version of this table (this table only)
        if re.match(r"^%s(_part\d+)?\.csv(\.gz)?$" % re.escape(name), f):
            os.remove(os.path.join(outdir, f))
    text = df.to_csv(index=False, na_rep="", lineterminator="\n")
    raw = text.encode("utf-8")
    written = []
    if len(raw) <= GZ_OVER:
        p = os.path.join(outdir, name + ".csv")
        with open(p, "wb") as fh:
            fh.write(raw)
        return [(os.path.basename(p), len(raw), len(df))]
    z = gzip.compress(raw, 6)
    if len(z) <= PART_LIMIT:
        p = os.path.join(outdir, name + ".csv.gz")
        with open(p, "wb") as fh:
            fh.write(z)
        return [(os.path.basename(p), len(z), len(df))]
    nparts = int(math.ceil(len(z) / (PART_LIMIT * 0.7)))
    per = int(math.ceil(len(df) / nparts))
    for i in range(nparts):
        sub = df.iloc[i * per:(i + 1) * per]
        t = sub.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")
        z = gzip.compress(t, 6)
        assert len(z) < 36 * 1024 * 1024
        p = os.path.join(outdir, "%s_part%02d.csv.gz" % (name, i + 1))
        with open(p, "wb") as fh:
            fh.write(z)
        written.append((os.path.basename(p), len(z), len(sub)))
    return written


def read_table(name, outdir=OUT):
    """Read a table written by write_table (all parts), everything as str."""
    files = sorted(f for f in os.listdir(outdir) if re.match(r"^%s(_part\d+)?\.csv(\.gz)?$" % re.escape(name), f))
    if not files:
        raise FileNotFoundError(name)
    return pd.concat([read_csv(os.path.join(outdir, f)) for f in files], ignore_index=True)
