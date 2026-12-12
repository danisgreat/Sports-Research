"""Shared helpers for the raw-extract table builders (extract_*.py). Offline only: reads raw/ files, writes data/ tables.
Raw files are untrusted data; they are only parsed (json / csv / pyarrow / regex), never executed. Run builders with python3 -I.
Output rule: CSV; gzipped when the plain file would exceed ~3 MB; no single file over ~36 MB compressed (12 Dec 2026; was 85 MB) (rolls to _part01, _part02 ...)."""
import csv, gzip, io, os, re, glob

CUTOFF = "2026-12-09"
# Column names that must never appear in a table (odds / betting / fantasy / prediction / ticket).
BANNED = re.compile(r"odds|spread|moneyline|money_line|over_?under|total_line|betting|wager|fantasy|prediction|predicted|ticket|"
                    r"favou?rite|pickcenter|price|win_?prob|prob_?win|vegas|bookmaker|\bline_?total|recommend|(^|_)prob($|_)|^prob", re.I)
PLAIN_LIMIT = 3_000_000
PART_LIMIT = 36_000_000   # 12 Dec 2026: was 85 MB; every written file must stay under 40 MB (rows are checked every 20,000, so a part can overshoot by ~2 MB)


def banned(col):
    return bool(BANNED.search(col or ""))


def load_receipts(root, files=("RECEIPTS.csv",)):
    """raw_path -> (url, retrieved_at). Later rows win (refreshes). Accepts retrieved_at or fetched_at columns."""
    m = {}
    for fn in files:
        p = os.path.join(root, fn)
        if not os.path.exists(p):
            continue
        with open(p, newline="", encoding="utf-8", errors="replace") as f:
            for r in csv.DictReader(f):
                rp = (r.get("raw_path") or "").strip()
                if not rp:
                    continue
                st = str(r.get("http_status") or r.get("http") or "200").strip()
                if st not in ("200", ""):
                    continue
                m[rp] = ((r.get("url") or r.get("mirror_url") or "").strip(), (r.get("retrieved_at") or r.get("fetched_at") or "").strip())
    return m


def _remove_old(data_dir, name):
    for p in glob.glob(os.path.join(data_dir, name + ".csv")) + glob.glob(os.path.join(data_dir, name + ".csv.gz")) + \
             glob.glob(os.path.join(data_dir, name + "_part[0-9][0-9].csv.gz")):
        os.remove(p)


class TableWriter:
    """Streams rows. Starts as plain CSV in memory-backed temp; switches to gzip parts when large."""

    def __init__(self, data_dir, name, header, force_gzip=False):
        self.dir, self.name, self.header = data_dir, name, list(header)
        bad = [h for h in self.header if banned(h)]
        if bad:
            raise ValueError(f"{name}: banned columns {bad}")
        self.rows = 0
        self.tmp = os.path.join(data_dir, f".{name}.tmp.csv.gz")
        self.parts = []
        self.force_gzip = force_gzip
        self._open_part()

    def _open_part(self):
        p = os.path.join(self.dir, f".{self.name}.tmp{len(self.parts) + 1:02d}.csv.gz")
        self.raw = open(p, "wb")
        self.gz = gzip.GzipFile(fileobj=self.raw, mode="wb", compresslevel=6)
        self.txt = io.TextIOWrapper(self.gz, encoding="utf-8", newline="")
        self.w = csv.writer(self.txt)
        self.w.writerow(self.header)
        self.parts.append(p)
        self.uncompressed = 0

    def write(self, row):
        self.w.writerow(row)
        self.rows += 1
        if self.rows % 20000 == 0:
            self.txt.flush()
            if self.raw.tell() > PART_LIMIT:
                self._close_part()
                self._open_part()

    def writedict(self, d):
        self.write([d.get(h, "") for h in self.header])

    def _close_part(self):
        self.txt.flush(); self.txt.detach(); self.gz.close(); self.raw.close()

    def close(self):
        self._close_part()
        _remove_old(self.dir, self.name)
        outs = []
        if len(self.parts) == 1:
            p = self.parts[0]
            # plain size check
            with gzip.open(p, "rb") as f:
                size = 0
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    size += len(chunk)
            if size <= PLAIN_LIMIT and not self.force_gzip:
                dst = os.path.join(self.dir, self.name + ".csv")
                with gzip.open(p, "rb") as f, open(dst, "wb") as o:
                    o.write(f.read())
                os.remove(p)
            else:
                dst = os.path.join(self.dir, self.name + ".csv.gz")
                os.replace(p, dst)
            outs.append(dst)
        else:
            for i, p in enumerate(self.parts, 1):
                dst = os.path.join(self.dir, f"{self.name}_part{i:02d}.csv.gz")
                os.replace(p, dst)
                outs.append(dst)
        self.outputs = outs
        tot = sum(os.path.getsize(o) for o in outs)
        print(f"  {self.name}: {self.rows} rows -> {', '.join(os.path.basename(o) for o in outs)} ({tot / 1e6:.2f} MB)", flush=True)
        return outs


def write_table(data_dir, name, header, rows):
    w = TableWriter(data_dir, name, header)
    for r in rows:
        w.write(r)
    w.close()
    return w


def s(v):
    """Scalar to CSV text as recorded (None -> '')."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return v


def arrow_to_tables(data_dir, name, files, date_cols=(), extra_cols=None, keep_cols=None, drop_cols=(), drop_where=None):
    """Concatenate parquet files (paths) into one table name (CSV, gz, split). Columns = union in first-seen order.
    Banned columns are dropped by name. Rows whose first non-empty date column (YYYY-MM-DD prefix) > CUTOFF are dropped.
    extra_cols: dict path -> list of (col, value) provenance columns appended to each row."""
    import pyarrow.parquet as pq
    cols, schemas = [], {}
    for p in files:
        with open(p, "rb") as fh:
            b = _maybe_gunzip(fh.read())
        names = pq.ParquetFile(io.BytesIO(b)).schema_arrow.names
        schemas[p] = names
        for n in names:
            if n not in cols:
                cols.append(n)
    dropped = [c for c in cols if banned(c) or c in drop_cols or (keep_cols is not None and c not in keep_cols)]
    cols = [c for c in cols if c not in dropped]
    if keep_cols is not None:
        cols = [c for c in keep_cols if c in cols]
    prov = [c for c, _ in (next(iter(extra_cols.values())) if extra_cols else [])]
    w = TableWriter(data_dir, name, cols + prov)
    dropped_rows = 0
    dc = [c for c in date_cols if c in cols]
    for p in files:
        with open(p, "rb") as fh:
            b = _maybe_gunzip(fh.read())
        pf = pq.ParquetFile(io.BytesIO(b))
        have = [c for c in cols if c in schemas[p]]
        if drop_where and drop_where[0] in schemas[p] and drop_where[0] not in have:
            have.append(drop_where[0])
        pv = [v for _, v in (extra_cols or {}).get(p, [])]
        for batch in pf.iter_batches(batch_size=50000, columns=have, use_threads=False):
            d = batch.to_pydict()
            n = batch.num_rows
            colvals = [d.get(c) for c in cols]
            dw = d.get(drop_where[0]) if drop_where else None
            for i in range(n):
                if dw is not None and str(dw[i]) in drop_where[1]:
                    dropped_rows += 1
                    continue
                row = [(_cell(cv[i]) if cv is not None else "") for cv in colvals]
                if dc:
                    dv = ""
                    for c in dc:
                        v = d[c][i] if c in d else None
                        if v not in (None, ""):
                            dv = str(v)[:10]
                            break
                    if dv and re.match(r"\d{4}-\d{2}-\d{2}", dv) and dv > CUTOFF:
                        dropped_rows += 1
                        continue
                w.write(row + pv)
    w.close()
    w.dropped_cols, w.dropped_rows, w.columns = dropped, dropped_rows, cols + prov
    if dropped:
        print(f"    dropped columns ({len(dropped)}): {dropped if len(dropped) <= 25 else dropped[:25] + ['...']}")
    if dropped_rows:
        print(f"    dropped rows after cutoff: {dropped_rows}")
    return w


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        if v != v:
            return ""
        return repr(v) if not v.is_integer() else (str(int(v)) if abs(v) < 1e15 else repr(v))
    if isinstance(v, (list, dict)):
        import json
        return json.dumps(v, ensure_ascii=False, default=str)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def _maybe_gunzip(b):
    if b[:2] == b"\x1f\x8b":
        return gzip.decompress(b)
    return b
