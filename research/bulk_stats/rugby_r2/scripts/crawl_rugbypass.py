"""RugbyPass: competition season fixture lists (the page's own season filter POST) -> one match-centre page per game.
Resumable via RECEIPTS.csv. Usage: crawl_rugbypass.py discover | matches"""
import csv, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://www.rugbypass.com/"
# uri -> season labels wanted
WINTER = ["2021/22", "2022/23", "2023/24", "2024/25", "2025/26", "2026/27"]
CAL = ["2021", "2022", "2023", "2024", "2025", "2026"]
COMPS = {u: None for u in ["european-champions-cup", "challenge-cup", "pro-d2", "japan-rugby-league-one",
         "major-league-rugby", "currie-cup", "bunnings-npc", "the-rugby-championship"]}
def want_label(lab):
    try: y = int(str(lab)[:4])
    except ValueError: return False
    return 2021 <= y <= 2026
INDEX = os.path.join(ROOT, "data", "_season_list_index.csv")
GAME_FIELDS = ["id", "dateId", "epoch", "round", "tournamentUri", "tournamentTitle", "optaCompId", "status", "played",
               "postponed", "canceled", "venue", "url", "homeScore", "awayScore"]


def jsvar(text, name):
    i = text.find(name + ":[")
    if i < 0:
        return None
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
                if depth == 0:
                    return json.loads(text[i:j + 1])


def discover(f):
    rows = []
    for uri, wanted in COMPS.items():
        st, body, _ = f.get(BASE + uri + "/fixtures-results/")
        if st != 200:
            print("listing fail", uri, st, flush=True); continue
        text = body.decode("utf-8", "replace")
        seasons = jsvar(text, "seasons") or []
        lab = {s["label"]: s for s in seasons}
        print(uri, "seasons available:", [s["label"] for s in seasons][:8], flush=True)
        for w in [l for l in lab if want_label(l)] if wanted is None else wanted:
            if w not in lab:
                print("  missing season", uri, w, flush=True); continue
            s = lab[w]
            fields = {"action": "filter-fixtures", "season": s["season"], "team": 0, "comp": 0}
            key = BASE + uri + "/fixtures-results/#POST:" + "&".join(f"{k}={v}" for k, v in fields.items())
            d = None
            for attempt in range(8):
                st, data = f.post_multipart(BASE + uri + "/fixtures-results/", fields)
                try:
                    d = json.loads(data); break
                except (json.JSONDecodeError, TypeError):
                    f.done.pop(key, None)   # the site answered with its HTML page: not the season list; retry later
                    print("  html instead of json, retry", uri, w, attempt, flush=True)
                    time.sleep(60)
            if d is None:
                print("  season fail", uri, w, flush=True); continue
            n = 0
            for block in (d.get("currentGameDays") or []) + (d.get("currentFinalGameDays") or []):
                tl = block.get("tournaments") or []
                for t in (tl.values() if isinstance(tl, dict) else tl):
                    for g in t.get("games", []):
                        if "homeTeam" not in g or "awayTeam" not in g:
                            continue
                        r = {k: g.get(k) for k in GAME_FIELDS}
                        r.update(comp_uri=uri, season_label=w, season_code=s["season"],
                                 home_id=g["homeTeam"]["id"], home=g["homeTeam"]["name"],
                                 away_id=g["awayTeam"]["id"], away=g["awayTeam"]["name"])
                        rows.append(r); n += 1
            print("  ", uri, w, s["season"], "games", n, flush=True)
    seen = set(); out = []
    for r in rows:
        if r["id"] in seen: continue
        seen.add(r["id"]); out.append(r)
    os.makedirs(os.path.dirname(INDEX), exist_ok=True)
    with open(INDEX, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    print("indexed", len(out), flush=True)


def matches(f):
    rows = list(csv.DictReader(open(INDEX)))
    todo = [r for r in rows if r["played"] == "True" and r["url"] and "%" not in r["url"]
            and "women" not in (r["tournamentTitle"] or "").lower() and r["comp_uri"] != "the-rugby-championship"]  # TRC 2021-25 already in round one
    print("match pages:", len(todo), flush=True)
    for n, r in enumerate(todo, 1):
        st, body, _ = f.get(r["url"], max_hops=2)
        if st != 200:
            print("FAIL", r["id"], st, flush=True)
        if n % 50 == 0:
            print("progress", n, "/", len(todo), flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    f = Fetcher(ROOT, delay=1.5)
    try:
        if sys.argv[1] == "discover":
            discover(f)
        else:
            matches(f)
    except HostStopped as e:
        print("HOST STOPPED:", e, flush=True)
