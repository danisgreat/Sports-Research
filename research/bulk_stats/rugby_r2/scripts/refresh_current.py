"""Refresh RugbyPass season lists for still-running seasons and fetch match pages not yet saved (9 Dec 2026).
Usage: refresh_current.py <root: rugby_union | rugby_r2>   (raw pages + light index only; no parsing/derived tables)
Same fetch rules as the first crawl: one connection, 1.5 s delay, stop on 403/429. Resumable via RECEIPTS.csv.
The previous season-list raw body is kept as <name>.20261206.gz before the refresh overwrites it."""
import csv, gzip, json, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
BULK = os.path.dirname(os.path.dirname(HERE))
root_name = sys.argv[1]
ROOT = os.path.join(BULK, root_name)
sys.path.insert(0, os.path.join(BULK, "rugby_r2", "scripts"))
from politefetch import Fetcher, HostStopped
from crawl_rugbypass import jsvar, GAME_FIELDS

BASE = "https://www.rugbypass.com/"
TARGETS = {
    "rugby_union": {"premiership": ["2026/27"], "top-14": ["2026/27"], "united-rugby-championship": ["2026/27"],
                    "internationals": ["2026"]},
    "rugby_r2": {"european-champions-cup": ["2026/27"], "challenge-cup": ["2026/27"], "pro-d2": ["2026/27"],
                 "japan-rugby-league-one": ["2026/27"]},
}[root_name]
INDEX = os.path.join(ROOT, "data", "_season_list_index.csv")


def refresh(f, rows):
    byid = {r["id"]: r for r in rows}
    changed = 0
    for uri, labels in TARGETS.items():
        f.done.pop(BASE + uri + "/fixtures-results/", None)
        st, body, _ = f.get(BASE + uri + "/fixtures-results/")
        seasons = jsvar(body.decode("utf-8", "replace"), "seasons") or []
        lab = {s["label"]: s for s in seasons}
        for w in labels:
            if w not in lab:
                print("missing season", uri, w, flush=True); continue
            s = lab[w]
            fields = {"action": "filter-fixtures", "season": s["season"], "team": 0, "comp": 0}
            key = BASE + uri + "/fixtures-results/#POST:" + "&".join(f"{k}={v}" for k, v in fields.items())
            old = f.done.pop(key, None)
            if old and os.path.exists(os.path.join(ROOT, old)):
                bak = os.path.join(ROOT, old[:-3] + ".20261206.gz")
                if not os.path.exists(bak):
                    shutil.copy(os.path.join(ROOT, old), bak)
            d = None
            for attempt in range(6):
                st, data = f.post_multipart(BASE + uri + "/fixtures-results/", fields)
                try:
                    d = json.loads(data); break
                except (json.JSONDecodeError, TypeError):
                    f.done.pop(key, None); print("  html instead of json, retry", uri, w, attempt, flush=True); time.sleep(60)
            if d is None:
                if old: f.done[key] = old
                print("season fail", uri, w, flush=True); continue
            n = 0
            for block in (d.get("currentGameDays") or []) + (d.get("currentFinalGameDays") or []):
                tl = block.get("tournaments") or []
                for t in (tl.values() if isinstance(tl, dict) else tl):
                    for g in t.get("games", []):
                        if "homeTeam" not in g or "awayTeam" not in g:
                            continue
                        r = {k: g.get(k) for k in GAME_FIELDS}
                        r.update(comp_uri=uri, season_label=w, season_code=s["season"], home_id=g["homeTeam"]["id"],
                                 home=g["homeTeam"]["name"], away_id=g["awayTeam"]["id"], away=g["awayTeam"]["name"])
                        r = {k: ("" if v is None else v) for k, v in r.items()}
                        n += 1
                        prev = byid.get(str(r["id"]))
                        if prev is None or any(str(prev.get(k)) != str(r[k]) for k in ("played", "homeScore", "awayScore", "url", "dateId")):
                            changed += 1
                        new = {k: str(v) for k, v in r.items()}
                        if prev is not None:   # keep the first-crawl labels (a game can sit in several lists, e.g. Six Nations and Internationals)
                            for k in ("played", "homeScore", "awayScore", "url", "dateId", "epoch", "status", "postponed", "canceled", "venue", "round"):
                                prev[k] = new[k]
                        else:
                            byid[str(r["id"])] = new
            print(uri, w, "games listed", n, flush=True)
    print("rows added/changed:", changed, flush=True)
    return list(byid.values())


def main():
    f = Fetcher(ROOT, delay=1.5)
    rows = list(csv.DictReader(open(INDEX)))
    shutil.copy(INDEX, INDEX + ".bak_20261206") if not os.path.exists(INDEX + ".bak_20261206") else None
    try:
        rows = refresh(f, rows)
        with open(INDEX, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        if root_name == "rugby_union":
            sys.path.insert(0, os.path.join(BULK, "rugby_union", "scripts"))
            from crawl_rugbypass_bfs import in_scope
            ok = lambda r: in_scope(r["tournamentUri"], r["tournamentTitle"], r["season_code"])
        else:
            ok = lambda r: "women" not in (r["tournamentTitle"] or "").lower() and r["comp_uri"] != "the-rugby-championship"
        # 10 Dec 2026 fix: a match page saved before the game was played (retrieved < kickoff + 3 h) is stale; fetch it again
        import datetime as _dt
        rt = {}
        for rr in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"), newline="")):
            if rr["http_status"] == "200": rt[rr["url"]] = rr["retrieved_at"]
        nstale = 0
        for r in rows:
            u = r["url"]
            if r["played"] == "True" and u in f.done and u in rt and r.get("epoch"):
                got = _dt.datetime.fromisoformat(rt[u]).timestamp()
                if got < int(r["epoch"]) + 3 * 3600:
                    f.done.pop(u); nstale += 1
        print("stale pre-kickoff pages to refetch:", nstale, flush=True)
        todo = [r for r in rows if r["played"] == "True" and r["url"] and "%" not in r["url"] and ok(r)
                and r["url"] not in f.done]
        print("new match pages to fetch:", len(todo), flush=True)
        for n, r in enumerate(todo, 1):
            st, body, _ = f.get(r["url"], max_hops=2)
            print(r["comp_uri"], r["season_label"], r["id"], st, flush=True)
        print("DONE", flush=True)
    except HostStopped as e:
        print("HOST STOPPED:", e, flush=True)
        open(os.path.join(BULK, "rugby_r2", "STOPPED_HOSTS.txt"), "a").write(str(e) + "\n")


if __name__ == "__main__":
    main()
