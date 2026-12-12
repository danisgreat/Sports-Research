"""RugbyPass gap crawl (12 Dec 2026): competitions not yet downloaded (women's, U20, sevens, Rugby Europe, Celtic Challenge ...).
Same method as scripts/crawl_rugbypass.py (the site's own season-filter POST, then one match-centre page per played game) but
through gap_common/gapx.Fetcher (robots audit per request, host stop on 403/429/challenge). Resumable via raw/gap_rp/RECEIPTS.csv.
usage: gaprp.py discover | matches"""
import csv, json, os, re, sys, time, gzip, hashlib, urllib.request, urllib.parse, urllib.error, http.client
from datetime import datetime, timezone
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx

ROOT = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/rugby_r2"
BASE = "https://www.rugbypass.com/"
COMPS = ["womens-six-nations", "premiership-womens-rugby", "womens-internationals", "sevens", "world-rugby-u20-championship",
         "u20-six-nations", "rugby-europe-championship", "celtic-challenge", "premiership-cup", "rugby-world-cup",
         "super-rugby-aupiki", "wxv", "womens-rugby-world-cup", "pacific-four-series", "shute-shield", "the-rugby-championship",
         "super-rugby", "japan-rugby-league-one", "rugby-sevens-world-cup", "olympic-games-rugby-sevens", "womens-sevens"]
INDEX = os.path.join(ROOT, "gap_1212/data/_gap_season_list_index.csv")
GAME_FIELDS = ["id", "dateId", "epoch", "round", "tournamentUri", "tournamentTitle", "optaCompId", "status", "played",
               "postponed", "canceled", "venue", "url", "homeScore", "awayScore"]
CUT = "2026-12-09"

class RP(gapx.Fetcher):
    def post_multipart(self, url, fields):
        key = url + "#POST:" + "&".join(f"{k}={v}" for k, v in fields.items())
        if key in self.done:
            return 200, gzip.open(os.path.join(self.folder, self.done[key])).read()
        self.audit(url)
        host = urllib.parse.urlparse(url).hostname.lower()
        dt = time.time() - self.last.get(host, 0)
        if dt < self.delay: time.sleep(self.delay - dt)
        boundary = "----researchboundary7MA4YWxkTrZu0gW"
        body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                        for k, v in fields.items()) + f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "User-Agent": gapx.UA, "Accept-Encoding": "identity", "X-Requested-With": "XMLHttpRequest",
            "Content-Type": f"multipart/form-data; boundary={boundary}"})
        try:
            resp = self.opener.open(req, timeout=60); status, data = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, data = e.code, (e.read() if e.fp else b"")
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, OSError) as e:
            self.last[host] = time.time(); self._record(key, "ERR:" + type(e).__name__, b"", ""); return None, b""
        self.last[host] = time.time()
        if status in (403, 429):
            self._record(key, status, data, ""); self.stop(host, f"HTTP {status} at {key}"); raise gapx.HostStopped(host)
        raw_path = ""
        if status == 200:
            raw_path = os.path.join("raw", self.sub, self._name(key.replace("#POST:", "_POST_")))
            with gzip.open(os.path.join(self.folder, raw_path), "wb") as f: f.write(data)
            self.done[key] = raw_path
        self._record(key, status, data, raw_path)
        return status, data

def jsvar(text, name):
    i = text.find(name + ":[")
    if i < 0: return None
    i += len(name) + 1
    depth = 0; ins = False; esc = False
    for j in range(i, len(text)):
        c = text[j]
        if ins:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': ins = False
        else:
            if c == '"': ins = True
            elif c in "[{": depth += 1
            elif c in "]}":
                depth -= 1
                if depth == 0: return json.loads(text[i:j + 1])

def want_label(lab):
    try: y = int(str(lab)[:4])
    except ValueError: return False
    return 2021 <= y <= 2026

def discover(f):
    rows = []; status = []
    for uri in COMPS:
        try:
            st, body, _ = f.get(BASE + uri + "/fixtures-results/")
        except gapx.Refused as e:
            status.append((uri, "refused", str(e))); print("refused", uri, flush=True); continue
        if st != 200:
            status.append((uri, st, "")); print("listing fail", uri, st, flush=True); continue
        text = body.decode("utf-8", "replace")
        seasons = jsvar(text, "seasons") or []
        lab = {s["label"]: s for s in seasons}
        status.append((uri, 200, ";".join(s["label"] for s in seasons)))
        print(uri, "seasons:", [s["label"] for s in seasons][:12], flush=True)
        for w in [l for l in lab if want_label(l)]:
            s = lab[w]
            fields = {"action": "filter-fixtures", "season": s["season"], "team": 0, "comp": 0}
            d = None
            for attempt in range(5):
                st, data = f.post_multipart(BASE + uri + "/fixtures-results/", fields)
                try: d = json.loads(data); break
                except (json.JSONDecodeError, TypeError):
                    key = BASE + uri + "/fixtures-results/#POST:" + "&".join(f"{k}={v}" for k, v in fields.items()); f.done.pop(key, None)
                    print("  html instead of json, retry", uri, w, attempt, flush=True); time.sleep(30)
            if d is None: print("  season fail", uri, w, flush=True); continue
            n = 0
            for block in (d.get("currentGameDays") or []) + (d.get("currentFinalGameDays") or []):
                tl = block.get("tournaments") or []
                for t in (tl.values() if isinstance(tl, dict) else tl):
                    for g in t.get("games", []):
                        if "homeTeam" not in g or "awayTeam" not in g: continue
                        r = {k: g.get(k) for k in GAME_FIELDS}
                        r.update(comp_uri=uri, season_label=w, season_code=s["season"], home_id=g["homeTeam"]["id"], home=g["homeTeam"]["name"],
                                 away_id=g["awayTeam"]["id"], away=g["awayTeam"]["name"]); rows.append(r); n += 1
            print("  ", uri, w, s["season"], "games", n, flush=True)
    seen = set(); out = []
    for r in rows:
        if r["id"] in seen: continue
        seen.add(r["id"]); out.append(r)
    os.makedirs(os.path.dirname(INDEX), exist_ok=True)
    if out:
        with open(INDEX, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    with open(os.path.join(ROOT, "gap_1212/data/_gap_comp_probe.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["comp_uri", "http", "seasons_listed"]); w.writerows(status)
    print("indexed", len(out), flush=True)

def matches(f):
    rows = list(csv.DictReader(open(INDEX)))
    B = os.path.dirname(ROOT)
    held = set()
    for fo in ("rugby_union", "rugby_r2"):
        held |= {r["game_id"] for r in csv.DictReader(open(f"{B}/{fo}/data/games.csv"))}
    todo = [r for r in rows if r["played"] == "True" and r["url"] and "%" not in r["url"] and str(r["id"]) not in held
            and (r.get("epoch") or "0") != "" and datetime.fromtimestamp(float(r["epoch"] or 0), timezone.utc).strftime("%Y-%m-%d") <= CUT]
    print("already held (skipped):", sum(1 for r in rows if str(r["id"]) in held), flush=True)
    print("match pages:", len(todo), flush=True)
    for n, r in enumerate(todo, 1):
        try: st, body, _ = f.get(r["url"], max_hops=2)
        except gapx.Refused as e: print("REFUSED", r["id"], e, flush=True); continue
        if st != 200: print("FAIL", r["id"], st, flush=True)
        if n % 50 == 0: print("progress", n, "/", len(todo), flush=True)
    print("DONE", flush=True)

if __name__ == "__main__":
    f = RP("rugby_r2", "gap_rp", delay=2.2)
    try:
        discover(f) if sys.argv[1] == "discover" else matches(f)
    except gapx.HostStopped as e:
        print("HOST STOPPED:", e, flush=True)
