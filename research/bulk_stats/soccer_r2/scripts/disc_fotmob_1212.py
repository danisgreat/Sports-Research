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
C = [
 (108,"league-one","ENG"),(109,"league-two","ENG"),(117,"national-league","ENG"),(132,"fa-cup","ENG"),(133,"efl-cup","ENG"),(247,"community-shield","ENG"),
 (146,"2-bundesliga","GER"),(208,"3-liga","GER"),(209,"dfb-pokal","GER"),
 (86,"serie-b","ITA"),(141,"coppa-italia","ITA"),(140,"laliga2","ESP"),(138,"copa-del-rey","ESP"),
 (110,"ligue-2","FRA"),(134,"coupe-de-france","FRA"),
 (64,"premiership","SCO"),(123,"championship","SCO"),(40,"first-division-a","BEL"),(71,"super-lig","TUR"),(10216,"conference-league","UEFA"),
 (9134,"nwsl","W"),(9227,"wsl","W"),(9375,"womens-champions-league","W"),(9907,"liga-f","W"),(9676,"frauen-bundesliga","W"),(9677,"premiere-ligue-feminine","W"),(9495,"a-league-women","W"),(9906,"liga-mx-femenil","W"),
 (230,"liga-mx","AM"),(112,"liga-profesional","AM"),(113,"a-league","APAC"),(536,"saudi-pro-league","APAC"),(223,"j1-league","APAC"),(9080,"k-league-1","APAC"),(120,"super-league","APAC"),
 (50,"euro","INT"),(44,"copa-america","INT"),(9806,"uefa-nations-league","INT"),(9807,"uefa-nations-league-b","INT"),(10195,"world-cup-qualification-uefa","INT"),(10357,"world-cup-qualification-uefa","INT"),(114,"friendlies","INT"),(289,"africa-cup-nations","INT"),(290,"asian-cup","INT"),(10607,"euro-qualification","INT"),
 (135,"super-league","X"),(38,"bundesliga","X"),(69,"super-league","X"),(46,"superligaen","X"),(67,"allsvenskan","X"),(59,"eliteserien","X"),(196,"ekstraklasa","X"),(189,"liga-i","X"),(126,"premier-division","X"),(51,"veikkausliiga","X"),(298,"gold-cup","INT"),(273,"club-friendlies","INT"),
]
res = {}
out = os.path.join(F.folder, "data", "_fotmob_more_discovery_raw.json")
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
