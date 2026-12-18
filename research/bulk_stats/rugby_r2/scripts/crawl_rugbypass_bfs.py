"""RugbyPass discovery by link-following: seeds = each competition's current fixtures/results page; every in-scope
match centre page lists the last five meetings of the pair (lastFiveGames: comp, season, id) and adjacent games of the
round (relatedGames). Follow those links that are in scope. Resumable: pages already in RECEIPTS.csv are read from raw/."""
import csv, json, os, re, sys
from collections import deque
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://www.rugbypass.com/"
SEED_COMPS = ["premiership", "top-14", "united-rugby-championship", "super-rugby", "six-nations",
              "the-rugby-championship", "rugby-world-cup", "internationals", "autumn-nations-series"]
WINTER = {"premiership", "top-14", "united-rugby-championship"}
TEST_URIS = {"six-nations", "the-rugby-championship", "rugby-world-cup", "internationals", "autumn-nations-series",
             "british-irish-lions", "nations-championship", "world-rugby-nations-championship", "pacific-nations-cup",
             "world-rugby-nations-cup", "rugbys-greatest-rivalry"}
INDEX = os.path.join(ROOT, "data", "_page_index.csv")


def in_scope(comp_uri, comp_title, season):
    try:
        y = int(str(season)[:4])
    except ValueError:
        return False
    title = (comp_title or "").lower()
    if "women" in title or "u20" in title or "7s" in title or "sevens" in title:
        return False
    if comp_uri in WINTER:
        return 2021 <= y <= 2026
    if comp_uri == "rugby-world-cup":
        return y == 2023
    if (comp_uri in TEST_URIS or (comp_uri or "").startswith("super-rugby") or "super rugby" in title
            or "nations championship" in title):
        return 2021 <= y <= 2026
    return False


def balanced(text, start):
    depth = 0; ins = False; esc = False
    for j in range(start, len(text)):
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
                    return text[start:j + 1]
    return None


def jsobj(text, name, opener):
    i = text.find(name + ":" + opener)
    if i < 0:
        return None
    s = balanced(text, i + len(name) + 1)
    try:
        return json.loads(s) if s else None
    except json.JSONDecodeError:
        return None


def game_url(g):
    base = g.get("baseUrl") or ""
    if not base.startswith(BASE + "live/"):
        return None
    return base + "?g=" + str(g["id"])


def main():
    f = Fetcher(ROOT, delay=1.5)
    q = deque(); seen = set(); index = []
    try:
        for uri in SEED_COMPS:
            st, body, _ = f.get(BASE + uri + "/fixtures-results/")
            if st != 200:
                print("seed fail", uri, st, flush=True); continue
            links = sorted(set(re.findall(r'https://www\.rugbypass\.com/live/[a-z0-9-]+/\?g=\d+', body.decode("utf-8", "replace"))))
            print("seed", uri, len(links), flush=True)
            for u in links:
                if u not in seen:
                    seen.add(u); q.append((u, "seed:" + uri))
        n = 0
        while q:
            url, via = q.popleft()
            if "%" in url:
                continue
            st, body, final = f.get(url, max_hops=2)
            n += 1
            if n % 50 == 0:
                print("pages", n, "queue", len(q), "inscope", sum(1 for r in index if r["in_scope"]), flush=True)
            if st != 200:
                print("FAIL", url, st, flush=True); continue
            text = body.decode("utf-8", "replace")
            g = jsobj(text, "game", "{")
            if not g:
                print("NOGAME", url, flush=True); continue
            scope = in_scope(g.get("compUri"), g.get("compTitle"), g.get("season"))
            index.append({"url": url, "game_id": g.get("id"), "comp_uri": g.get("compUri"), "comp_title": g.get("compTitle"),
                          "season": g.get("season"), "date": g.get("date"), "finished": g.get("finished"),
                          "in_scope": scope, "via": via})
            if not scope and not via.startswith("seed:"):
                continue
            for h in jsobj(text, "lastFiveGames", "[") or []:
                u = game_url(h)
                if u and u not in seen and in_scope(h.get("compUri"), h.get("compTitle"), h.get("season")):
                    seen.add(u); q.append((u, "h2h:" + str(g.get("id"))))
            if not scope:
                continue
            for u in re.findall(r'"link":"(https:\\/\\/www\.rugbypass\.com\\/live\\/[a-z0-9-]+\\/\?g=\d+)"', text):
                u = u.replace("\\/", "/")
                if u not in seen:
                    seen.add(u); q.append((u, "related:" + str(g.get("id"))))
        print("DONE pages", n, flush=True)
    except HostStopped as e:
        print("HOST STOPPED:", e, flush=True)
    finally:
        if index:
            with open(INDEX, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(index[0].keys())); w.writeheader(); w.writerows(index)


if __name__ == "__main__":
    main()
