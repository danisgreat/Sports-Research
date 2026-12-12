"""Open-data GitHub CSVs on raw.githubusercontent.com (audit: NO_RULES_FILE for every reader). sportsdataverse/cfbfastR-data
(CC BY 4.0): legacy CFBD-style FBS play-level player-stat tables per season, season rosters, and the games list.
Columns whose NAME looks like betting/odds are dropped before storage (RULES_v2 rule 4); sha256 of the original is in RECEIPTS.csv."""
import os, sys, re, gzip, csv, io, time, hashlib, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, "/home/user/Sports-Research")
from politefetch import Fetcher, HostStopped, UA
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/"
BAD = re.compile(r"(spread|odds|moneyline|over_?under|betting|wager|prediction|fantasy|^pick|_pick$|^tip)", re.I)
urls = [B + "data/games_in_data_repo.csv"]
for y in (2026, 2025, 2024, 2023, 2022, 2021):
    urls += [B + f"rosters/csv/cfb_rosters_{y}.csv", B + f"player_stats/csv/player_stats_{y}.csv"]
import ml.source_audit as s
r = s.audit([urls[0]])[0]
assert r["script"] in ("ALLOWED", "NO_RULES_FILE"), r
f = Fetcher(ROOT, delay=2.0)
for u in urls:
    if u in f.done:
        continue
    f._wait()
    req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    try:
        resp = f.opener.open(req, timeout=300); st, body = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        st, body = e.code, b""
    except Exception as e:
        f._record(u, "ERR:" + type(e).__name__, b"", ""); print("ERR", u, e, flush=True); continue
    if st in (403, 429):
        f._record(u, st, body, ""); open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write("raw.githubusercontent.com\n"); print("STOPPED", st); break
    rp = ""
    if st == 200:
        text = body.decode("utf-8", "replace")
        rd = csv.reader(io.StringIO(text)); hdr = next(rd)
        keep = [i for i, h in enumerate(hdr) if not BAD.search(h)]
        dropped = [h for h in hdr if BAD.search(h)]
        out = io.StringIO(); w = csv.writer(out); w.writerow([hdr[i] for i in keep])
        for row in rd:
            w.writerow([row[i] if i < len(row) else "" for i in keep])
        rp = os.path.join("raw", f._name(u))
        with gzip.open(os.path.join(ROOT, rp), "wb") as g:
            g.write(out.getvalue().encode())
        f.done[u] = rp
        if dropped:
            open(os.path.join(ROOT, "SANITIZED.csv"), "a").write(f"{u},{';'.join(dropped)}\n")
    f._record(u, st, body, rp); print(st, len(body), u, flush=True)
print("DONE", flush=True)
