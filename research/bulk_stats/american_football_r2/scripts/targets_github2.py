"""WORKAROUND (owner instruction 9 Dec 2026): ESPN is BLOCKED for the script reader, so the ESPN-derived open datasets that
sportsdataverse publishes as committed files are taken from raw.githubusercontent.com (NO_RULES_FILE). Only files, never github.com
or release redirects. Betting-named columns are dropped by name before storage (sha256 of the original is in RECEIPTS.csv).
Index: WORKAROUND_FILES.csv (source_type=workaround, original provider, mirror repo, url, retrieved, licence)."""
import os, sys, re, gzip, csv, io, hashlib, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, "/home/user/Sports-Research")
from politefetch import Fetcher, UA
import pyarrow as pa, pyarrow.parquet as pq
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-cfb-data/main/cfb/"
RW = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-cfb-raw/main/cfb/"
BAD = re.compile(r"(spread|odds|moneyline|over_?under|betting|wager|prediction|fantasy|pickcenter|^pick|_pick$|^tip)", re.I)
YEARS = (2026, 2025, 2024, 2023, 2022, 2021)
urls = []
for y in YEARS:
    urls += [(D + f"team_box/parquet/team_box_{y}.parquet", "cfbfastR-cfb-data", "ESPN team box"),
             (D + f"player_box/parquet/player_box_{y}.parquet", "cfbfastR-cfb-data", "ESPN player box"),
             (D + f"drives/parquet/drives_{y}.parquet", "cfbfastR-cfb-data", "ESPN drives"),
             (D + f"linescores/parquet/linescores_{y}.parquet", "cfbfastR-cfb-data", "ESPN linescores"),
             (D + f"schedules/parquet/cfb_schedule_{y}.parquet", "cfbfastR-cfb-data", "ESPN/CFBD schedule"),
             (RW + f"schedules/csv/cfb_schedule_{y}.csv", "cfbfastR-cfb-raw", "ESPN schedule (flat)")]
for y in YEARS:
    urls.append((D + f"pbp/parquet/play_by_play_{y}.parquet", "cfbfastR-cfb-data", "ESPN play-by-play"))
import ml.source_audit as s
assert s.audit([urls[0][0]])[0]["script"] in ("ALLOWED", "NO_RULES_FILE")
f = Fetcher(ROOT, delay=2.5)
idx = os.path.join(ROOT, "WORKAROUND_FILES.csv")
if not os.path.exists(idx):
    csv.writer(open(idx, "w", newline="")).writerow(["source_type", "original_provider", "mirror_repo", "mirror_url", "what", "retrieved_at", "commit", "licence", "dropped_columns", "raw_path"])
def log(row): csv.writer(open(idx, "a", newline="")).writerow(row)
for u, repo, what in urls:
    if u in f.done: continue
    f._wait()
    try:
        resp = f.opener.open(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "identity"}), timeout=300)
        st, body = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        st, body = e.code, b""
    except Exception as e:
        f._record(u, "ERR:" + type(e).__name__, b"", ""); continue
    if st in (403, 429):
        f._record(u, st, body, ""); open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write("raw.githubusercontent.com\n"); print("STOPPED", st); break
    rp = ""; dropped = []
    if st == 200:
        if u.endswith(".parquet"):
            t = pq.read_table(io.BytesIO(body)); dropped = [c for c in t.column_names if BAD.search(c)]
            if dropped: t = t.drop(dropped)
            b = io.BytesIO(); pq.write_table(t, b, compression="zstd"); out = b.getvalue()
        else:
            rd = csv.reader(io.StringIO(body.decode("utf-8", "replace"))); hdr = next(rd)
            keep = [i for i, h in enumerate(hdr) if not BAD.search(h)]; dropped = [h for h in hdr if BAD.search(h)]
            o = io.StringIO(); w = csv.writer(o); w.writerow([hdr[i] for i in keep])
            for r in rd: w.writerow([r[i] if i < len(r) else "" for i in keep])
            out = o.getvalue().encode()
        rp = os.path.join("raw", f._name(u))
        with gzip.open(os.path.join(ROOT, rp), "wb") as g: g.write(out)
        f.done[u] = rp
        log(["workaround", "ESPN (via SportsDataverse) / CollegeFootballData", "sportsdataverse/" + repo, u, what,
             __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds"), "branch main (commit id not resolvable without api.github.com)", "CC BY 4.0 (maintainers; provider terms not covered)", ";".join(dropped), rp])
    f._record(u, st, body, rp); print(st, len(body), u, dropped, flush=True)
print("DONE", flush=True)
