"""Rugby League Project (original source, robots ALLOWED, audited per request by gapx): competitions NOT in rugby_r2/league (which holds Championship, Queensland Cup,
NSW Cup, Challenge Cup 2021-26): Super League (+Finals), Women's Super League, League 1, Women's Challenge Cup, 1895 Cup, Magic Weekend, World Club Challenge,
men's/women's internationals, World Cups, Pacific Cup/Bowl/Championships, State of Origin, NSWRL / QRL Women's, Charity Shield, All Stars, Las Vegas, PM XIII ...
Gap fill 12 Dec 2026. Listing page -> match ids -> /matches/<id> summary. Resumable (RECEIPTS in raw/rlp_gaps_1212)."""
import sys, csv, re, time, importlib.util
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
spec = importlib.util.spec_from_file_location("crawl_rlp_mod", B + "/rugby_r2/league/scripts/crawl_rlp.py")
sys.path.insert(0, B + "/rugby_r2/league/scripts")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
parse_listing = mod.parse_listing
BASE = "https://www.rugbyleagueproject.org"
F = gapx.Fetcher("rugby_league", "rlp_gaps_1212", delay=2.2)
SKIP = re.compile(r"^(Telstra NRL|Telstra NRLW|NRL Finals|NRL Magic|Anzac|Witzer|NRL Pre-Season|Hostplus QLD|QLD Cup|Knock|Betfred Championship|Championship$|Betfred Challenge Cup$|Challenge Cup$)", re.I)
def wanted(name):
    if SKIP.search(name): return False
    return True
comps = []
for r in csv.DictReader(open(B + "/rugby_r2/league/data/_rlp_calendar_comps_20261209.csv")):
    y = int(r["year"])
    if y < 2021 or y > 2026 or r["matches"] in ("0", "") or not wanted(r["name"]): continue
    comps.append((y, r["comp_id"], r["name"]))
# priority: smaller / more valuable first
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
IDX = B + "/rugby_league/data/_rlp_gaps_index_1212.csv"
rows = []
try:
    for y, cid, name in comps:
        st, body, final = F.get(f"{BASE}/competitions/{cid}/results.html")
        text = body.decode("utf-8", "replace") if st == 200 else ""
        lst = parse_listing(text) if text else []
        if not lst and final:
            st2, body2, final2 = F.get(final.rsplit("/", 1)[0] + "/summary.html")
            if st2 == 200: lst = parse_listing(body2.decode("utf-8", "replace"))
        log("list", y, cid, name, st, len(lst))
        for mid, cons in lst: rows.append((name, y, cid, mid, cons, final))
    seen = set(); uniq = []
    for r in rows:
        if r[3] in seen: continue
        seen.add(r[3]); uniq.append(r)
    with open(IDX, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["competition", "season", "rlp_comp_id", "match_id", "constructed_url", "listing_url"]); w.writerows(uniq)
    log("matches to fetch", len(uniq))
    n = 0
    for name, y, cid, mid, cons, _ in uniq:
        n += 1
        ok = False
        if cons:
            st, body, final = F.get(cons, max_hops=2)
            if st == 200 and f'/matches/{mid}"' in body.decode("utf-8", "replace"): ok = True
        if not ok:
            st, body, final = F.get(f"{BASE}/matches/{mid}")
            if st != 200: log("FAIL", mid, st)
        if n % 100 == 0: log("progress", n, "/", len(uniq))
    log("finished")
except gapx.HostStopped as e:
    log("HOST STOPPED", e)
