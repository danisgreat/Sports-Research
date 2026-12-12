"""FotMob league-id discovery (<=150 page requests in total, >=6.5 s apart, separate raw folder raw/fotmob_disc).
Pass 1: one league page per candidate id (current season) -> name, seasons, fixture counts.
Pass 2: one page for the newest complete previous season per verified league (full-season match count).
Same transform as the downloader (banned keys dropped by name). Resumable (RECEIPTS)."""
import sys, re, json, time, csv, os, urllib.parse
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BAN = re.compile(r"odds|poll|betting|bet365|bookmaker|fantasy|predict|insight|coupon|tipster|wager", re.I)
KEEP_TOP = ("general", "header", "content", "fixtures", "details", "allAvailableSeasons")
CAP = 148
def scrub(x):
    if isinstance(x, dict): return {k: scrub(v) for k, v in x.items() if not BAN.search(k)}
    if isinstance(x, list): return [scrub(v) for v in x]
    return x
def transform(body):
    m = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    if not m: return b'{"_note":"no __NEXT_DATA__ in page"}'
    pp = json.loads(m.group(1))["props"]["pageProps"]
    pp = {k: v for k, v in pp.items() if k in KEEP_TOP}
    if "content" in pp and isinstance(pp["content"], dict):
        for k in ("h2h", "table", "buzz"): pp["content"].pop(k, None)
    pp = scrub(pp)
    pp["_saved_note"] = "FotMob __NEXT_DATA__.props.pageProps; banned keys dropped by name"
    return json.dumps(pp, ensure_ascii=False).encode()
F = gapx.Fetcher("soccer_r2", "fotmob_disc", delay=6.5, transform=transform)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def nreq():
    return max(0, sum(1 for _ in open(F.receipts)) - 1)
def fetch(url):
    if url in F.done: return F.get_one(url)[1]
    if nreq() >= CAP: raise SystemExit("CAP reached")
    st, body, loc = F.get_one(url)
    if st != 200: log("HTTP", st, url, loc); return None
    return body

# (id, slug, group, note) -- ids from web search (V-search) or memory (M)
C = [(40,"first-division","BEL"),(9495,"league-women","W"),(113,"league","APAC"),(223,"j-league","APAC"),(135,"super-league-1","X"),(298,"concacaf-gold-cup","INT")]
res = {}
out = os.path.join(F.folder, "data", "_fotmob_more_discovery_raw2.json")
try:
    for lid, slug, grp in C:
        body = fetch(f"https://www.fotmob.com/leagues/{lid}/matches/{slug}")
        if body is None: res[lid] = {"id": lid, "slug": slug, "group": grp, "ok": False}; continue
        pp = json.loads(body); det = pp.get("details", {}); am = (pp.get("fixtures") or {}).get("allMatches", [])
        res[lid] = {"id": lid, "slug": slug, "group": grp, "ok": bool(det), "name": det.get("name"), "country": det.get("country"),
                    "gender": det.get("gender"), "provider": det.get("dataProvider"), "seopath": det.get("seopath"),
                    "selected": det.get("selectedSeason"), "latest": det.get("latestSeason"), "seasons": pp.get("allAvailableSeasons", [])[:14],
                    "listed": len(am), "finished": sum(1 for m in am if m.get("status", {}).get("finished"))}
        log("P1", lid, res[lid]["name"], res[lid]["selected"], res[lid]["listed"], res[lid]["finished"], "seasons", res[lid]["seasons"][:3])
    # pass 2
    for lid, r in list(res.items()):
        if not r.get("ok") or r["group"] == "X" or not r["seasons"]: continue
        seas = r["seasons"]; sel = r["selected"]
        prev = next((s for s in seas if s != sel), None)
        if not prev: continue
        if r["group"] == "INT" and lid in (114, 273): prev = None
        if not prev: continue
        q = urllib.parse.quote(prev, safe="")
        body = fetch(f"https://www.fotmob.com/leagues/{lid}/matches/{r['slug']}?season={q}")
        if body is None: continue
        pp = json.loads(body); det = pp.get("details", {}); am = (pp.get("fixtures") or {}).get("allMatches", [])
        r["prev_season"] = prev; r["prev_selected"] = det.get("selectedSeason"); r["prev_listed"] = len(am)
        r["prev_finished"] = sum(1 for m in am if m.get("status", {}).get("finished"))
        log("P2", lid, r["name"], prev, "->", det.get("selectedSeason"), r["prev_listed"], r["prev_finished"])
finally:
    json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
log("finished; requests used", nreq())
