"""10 Dec 2026 WORKAROUND downloads for American football (owner amendment: original first, labelled public mirror for gaps). Hosts: raw.githubusercontent.com only
(audit script=NO_RULES_FILE; github.com / api.github.com are NOT used). Delay 2.5 s, one connection, host stopped on 403/429.
 A. cfbfastR-cfb-data 2026 files (ESPN, via sportsdataverse): re-read for the 2026 season to 9 Dec (old copies -> raw_prev_20261209/).
 B. nflverse/nfldata data/games.csv, standings.csv, teams.csv (NFL schedule/scores/rest/QB/coach/referee/roof/surface/weather): odds columns dropped by NAME.
 C. sportsdataverse/nfl-raw nfl/raw/<season>/<nflverse_game_id>.json (api.nfl.com Shield game JSON as committed by the mirror): games listed in games.csv with a final score and gameday <= 2026-12-09,
    seasons 2026, 2025 ... 2021. Keys whose NAME looks like odds/betting/ticket/fantasy are dropped recursively before storage.
Every file is indexed in WORKAROUND_FILES.csv (source_type=workaround). Resumable via RECEIPTS.csv (C skips saved files; A/B re-read once per run when REFRESH=1)."""
import os, sys, re, io, csv, gzip, json, shutil, time, hashlib, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, "/home/user/Sports-Research")
from politefetch import Fetcher, UA, HostStopped
import pyarrow.parquet as pq
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUT = "2026-12-09"
BADCOL = re.compile(r"(spread|odds|moneyline|over_?under|betting|wager|prediction|fantasy|pickcenter|^pick|_pick$|^tip|total_line)", re.I)
BADKEY = re.compile(r"odds|spread|moneyline|over_?under|betting|wager|ticket|fantasy|prediction|favorite", re.I)
import ml.source_audit as s
assert s.audit(["https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"])[0]["script"] in ("ALLOWED", "NO_RULES_FILE")
f = Fetcher(ROOT, delay=2.5)
idx = os.path.join(ROOT, "WORKAROUND_FILES.csv")
def log(row):
    csv.writer(open(idx, "a", newline="")).writerow(row)
def now(): return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
def fetch(u):
    f._wait()
    for attempt in range(3):
        try:
            resp = f.opener.open(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "identity"}), timeout=300)
            return resp.status, resp.read()
        except urllib.error.HTTPError as e: return e.code, (e.read() if e.fp else b"")
        except Exception as e:
            if attempt == 2: f._record(u, "ERR:" + type(e).__name__, b"", ""); return None, b""
            time.sleep(10); f._wait()
def store(u, st, body, repo, what, provider, kind):
    if st in (403, 429):
        f._record(u, st, body, ""); open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write("raw.githubusercontent.com\n"); raise HostStopped(f"{st} {u}")
    rp = ""; dropped = []; out = body
    if st == 200:
        if kind == "parquet":
            t = pq.read_table(io.BytesIO(body)); dropped = [c for c in t.column_names if BADCOL.search(c)]
            if dropped: t = t.drop(dropped)
            b = io.BytesIO(); pq.write_table(t, b, compression="zstd"); out = b.getvalue()
        elif kind == "csv":
            rd = csv.reader(io.StringIO(body.decode("utf-8", "replace"))); hdr = next(rd)
            keep = [i for i, h in enumerate(hdr) if not BADCOL.search(h)]; dropped = [h for h in hdr if BADCOL.search(h)]
            o = io.StringIO(); w = csv.writer(o); w.writerow([hdr[i] for i in keep])
            for r in rd: w.writerow([r[i] if i < len(r) else "" for i in keep])
            out = o.getvalue().encode()
        elif kind == "json":
            names = set()
            def clean(o):
                if isinstance(o, dict):
                    r = {}
                    for k, v in o.items():
                        if BADKEY.search(k): names.add(k); continue
                        r[k] = clean(v)
                    return r
                if isinstance(o, list): return [clean(v) for v in o]
                return o
            out = json.dumps(clean(json.loads(body)), separators=(",", ":")).encode(); dropped = sorted(names)
        rp = os.path.join("raw", f._name(u))
        with gzip.open(os.path.join(ROOT, rp), "wb") as g: g.write(out)
        f.done[u] = rp
        log(["workaround", provider, "sportsdataverse/" + repo if "/" not in repo else repo, u, what, now(), "branch main (commit id not exposed by raw host)", "see mirror repo LICENSE; provider terms not covered", ";".join(dropped), rp])
    f._record(u, st, body, rp); return st
def refresh_urls(urls):
    stamp = time.strftime("%Y%m%d")
    os.makedirs(os.path.join(ROOT, "raw_prev_20261209"), exist_ok=True)
    for u, repo, what, prov, kind in urls:
        if u in f.done and os.environ.get("REFRESH") == "1" and u not in refreshed:
            old = os.path.join(ROOT, f.done[u])
            if os.path.exists(old): shutil.copy2(old, os.path.join(ROOT, "raw_prev_20261209", os.path.basename(old) + ".prev"))
            f.done.pop(u)
        refreshed.add(u)
        if u in f.done: continue
        st, body = fetch(u); store(u, st, body, repo, what, prov, kind); print(st, len(body or b""), u, flush=True)
refreshed = set()
try:
    D = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-cfb-data/main/cfb/"
    A = []
    for d, stem in (("team_box", "team_box"), ("player_box", "player_box"), ("drives", "drives"), ("linescores", "linescores"), ("schedules", "cfb_schedule"), ("pbp", "play_by_play")):
        A.append((D + f"{d}/parquet/{stem}_2026.parquet", "cfbfastR-cfb-data", "ESPN " + d, "ESPN (via SportsDataverse) / CollegeFootballData", "parquet"))
    A.append(("https://raw.githubusercontent.com/sportsdataverse/cfbfastR-cfb-raw/main/cfb/schedules/csv/cfb_schedule_2026.csv", "cfbfastR-cfb-raw", "ESPN schedule (flat)", "ESPN (via SportsDataverse)", "csv"))
    N = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/"
    Bs = [(N + n + ".csv", "nflverse/nfldata", "NFL " + n, "NFL (Lee Sharpe / nflverse nfldata)", "csv") for n in ("games", "standings", "teams")]
    refresh_urls(Bs); refresh_urls(A)
    g = list(csv.DictReader(io.StringIO(gzip.open(os.path.join(ROOT, f.done[N + "games.csv"])).read().decode())))
    todo = [r for r in g if r["season"] in ("2026", "2025", "2024", "2023", "2022", "2021") and r["away_score"] not in ("", None) and r["gameday"] <= CUT]
    todo.sort(key=lambda r: (-int(r["season"]), int(r["week"]) if r["week"].isdigit() else 0, r["game_id"]))
    print("C: games to fetch", len(todo), flush=True)
    for r in todo:
        u = f"https://raw.githubusercontent.com/sportsdataverse/nfl-raw/main/nfl/raw/{r['season']}/{r['game_id']}.json"
        if u in f.done or f.status.get(u) == "404": continue
        st, body = fetch(u); store(u, st, body, "nfl-raw", "NFL game JSON " + r["game_id"], "NFL (api.nfl.com Shield) via sportsdataverse/nfl-raw", "json")
        if st != 200: print(st, u, flush=True)
except HostStopped as e:
    print("HOST STOPPED", e, flush=True); sys.exit(3)
print("DONE", flush=True)
