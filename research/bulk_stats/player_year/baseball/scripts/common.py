"""Shared helpers for the player-year builds (offline, pandas only)."""
import gzip, io, json, os
import numpy as np
import pandas as pd

BASE = os.environ.get('BULK_BASE', '/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats')
CUTOFF = '2026-12-09'      # nothing dated after this day is used
FIRST_DATE = '2021-01-01'  # calendar years 2021 .. 2026
GZ_OVER = 3_000_000        # write .csv.gz when the plain csv is over 3 MB
PART_MAX = 30_000_000      # split into parts when one gz would exceed this (limit is 36 MB)


def rd(path, **kw):
    """Read a csv / csv.gz with every column as text (no type guessing)."""
    return pd.read_csv(path, dtype=str, keep_default_na=True, low_memory=False, **kw)


def num(s):
    return pd.to_numeric(s, errors='coerce')


def mmss(s):
    """'16:45' or '1:02:03' -> seconds (NaN if blank / unparsable)."""
    s = s.astype('string').str.strip()
    parts = s.str.split(':', expand=True)
    for c in parts.columns:
        parts[c] = pd.to_numeric(parts[c], errors='coerce')
    if parts.shape[1] == 1:
        return pd.Series(np.nan, index=s.index)
    out = parts[0] * 60 + parts[1]
    if parts.shape[1] >= 3:
        three = parts[2].notna()
        out = out.where(~three, parts[0] * 3600 + parts[1] * 60 + parts[2])
    return out.astype('float64')


def year_of(date_series):
    return pd.to_numeric(date_series.astype('string').str[:4], errors='coerce')


def date_ok(d):
    """boolean mask: a real YYYY-MM-DD date inside 2021-01-01 .. cutoff"""
    d = d.astype('string')
    ok = d.str.match(r'^\d{4}-\d{2}-\d{2}$').fillna(False).astype(bool)
    lo = (d >= FIRST_DATE).fillna(False).astype(bool)
    hi = (d <= CUTOFF).fillna(False).astype(bool)
    return ok & lo & hi


def sum_min1(df, cols):
    return {c: (c, lambda x: x.sum(min_count=1)) for c in cols}


def write_table(df, outdir, base, log):
    """csv, or csv.gz when > 3 MB, split into _partNN files when a gz would pass PART_MAX."""
    os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):                     # remove older output of the same table
        if f == base + '.csv' or f == base + '.csv.gz' or (f.startswith(base + '_part') and f.endswith('.csv.gz')):
            os.remove(os.path.join(outdir, f))
    txt = df.to_csv(index=False, lineterminator='\n').encode('utf-8')
    files = []
    if len(txt) <= GZ_OVER:
        p = os.path.join(outdir, base + '.csv'); open(p, 'wb').write(txt); files.append(p)
    else:
        gz = gzip.compress(txt, 6, mtime=0)
        if len(gz) <= PART_MAX:
            p = os.path.join(outdir, base + '.csv.gz'); open(p, 'wb').write(gz); files.append(p)
        else:
            n = int(np.ceil(len(gz) / (PART_MAX * 0.8)))
            step = int(np.ceil(len(df) / n))
            for i in range(n):
                chunk = df.iloc[i * step:(i + 1) * step].to_csv(index=False, lineterminator='\n').encode('utf-8')
                p = os.path.join(outdir, f'{base}_part{i + 1:02d}.csv.gz')
                open(p, 'wb').write(gzip.compress(chunk, 6, mtime=0)); files.append(p)
    log.setdefault('tables', {})[base] = {'rows': int(len(df)), 'files': [{'file': os.path.basename(p), 'bytes': os.path.getsize(p)} for p in files]}
    return files


def save_log(log, path):
    with open(path, 'w') as f:
        json.dump(log, f, indent=1, default=str, ensure_ascii=False)
