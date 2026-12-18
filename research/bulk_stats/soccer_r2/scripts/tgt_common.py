"""Shared helpers for the target-competition downloaders (index rows; resumable via RECEIPTS in fetchlib)."""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, Refused, HostStopped
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IFIELDS = ["competition", "competition_code", "season", "kind", "source", "url", "http_status", "raw_path"]


def index_row(fname, row):
    p = os.path.join(D, "data", fname)
    new = not os.path.exists(p)
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=IFIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def seen_index(fname):
    p = os.path.join(D, "data", fname)
    s = set()
    if os.path.exists(p):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                s.add(r["url"])
    return s


def fetch(F, idxname, url, rawname, meta, seen):
    """Fetch (cached through receipts), write one index row the first time. Returns (status, body) or (None, None)."""
    try:
        st, body = F.get(url, rawname)
    except HostStopped as e:
        print("STOPPED", e, flush=True); sys.exit(2)
    except Refused as e:
        print("REFUSED", e, flush=True)
        if url not in seen:
            index_row(idxname, dict(meta, kind=meta.get("kind", ""), url=url, http_status="REFUSED", raw_path="")); seen.add(url)
        return None, None
    except Exception as e:
        print("ERR", type(e).__name__, url, flush=True)
        import time; time.sleep(5)
        return None, None
    if url not in seen:
        rp = F.done[url]["raw_path"]
        index_row(idxname, dict(meta, url=url, http_status=st, raw_path=rp)); seen.add(url)
    return st, body
