"""FotMob server-rendered pages (www.fotmob.com; robots: User-agent * Allow / , Disallow /api/* -> pages ALLOWED for every
agent token, full URL audited per request by gapx). League fixture pages /leagues/<id>/matches/<slug>?season=<s> give the
match ids; per match /match/<id> carries __NEXT_DATA__ with team stats (xG, xGOT, shots, possession, corners, cards ...),
shot map with per-shot xG, line-ups with formation, player stats, events, momentum, venue/weather/referee.
BANNED FIELDS are dropped BY NAME before saving (odds polls, betting insights, fantasy fields, predictions); only
props.pageProps minus those keys is stored. source_type=original (FotMob is the publisher of its xG model and stats).
Back-seasons 2021 to 2025 (owner approved 12 Dec 2026), same raw folder and receipts as the 10 Dec run so the extractor picks the pages up. Finished matches with kickoff <= 2026-12-09 only. Resumable via raw/fotmob_1210/RECEIPTS.csv."""
import sys, re, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx

BAN = re.compile(r"odds|poll|betting|bet365|bookmaker|fantasy|predict|insight|coupon|tipster|wager", re.I)
KEEP_TOP = ("general", "header", "content", "fixtures", "details", "allAvailableSeasons")
CUTOFF = "2026-12-09T23:59:59Z"

def scrub(x):
    if isinstance(x, dict):
        return {k: scrub(v) for k, v in x.items() if not BAN.search(k)}
    if isinstance(x, list):
        return [scrub(v) for v in x]
    return x

def transform(body):
    m = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    if not m:
        return b'{"_note":"no __NEXT_DATA__ in page"}'
    pp = json.loads(m.group(1))["props"]["pageProps"]
    pp = {k: v for k, v in pp.items() if k in KEEP_TOP}
    if "content" in pp and isinstance(pp["content"], dict):
        pp["content"].pop("h2h", None); pp["content"].pop("table", None); pp["content"].pop("buzz", None)
    pp = scrub(pp)
    pp["_saved_note"] = "FotMob __NEXT_DATA__.props.pageProps; banned keys (odds/poll/betting/fantasy/predict/insight) dropped by name"
    return json.dumps(pp, ensure_ascii=False).encode()

F = gapx.Fetcher("soccer_r2", "fotmob_1210", delay=2.4, transform=transform)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

# (fotmob league id, slug, season-kind)
EURO_LG = [(87,"laliga"),(55,"serie"),(54,"bundesliga"),(53,"ligue-1"),(57,"eredivisie"),(61,"liga-portugal"),
           (47,"premier-league"),(42,"champions-league"),(73,"europa-league"),(48,"championship")]
CAL_LG = [(130,"mls"),(268,"serie"),(45,"copa-libertadores")]
EU_SEASONS = ["2024/2025","2023/2024","2022/2023","2021/2022"]
CAL_SEASONS = ["2024","2023","2022","2021"]
PLAN = []
for i in range(4):  # newest season of every league first
    for lid, slug in EURO_LG: PLAN.append((lid, slug, EU_SEASONS[i]))
    for lid, slug in CAL_LG: PLAN.append((lid, slug, CAL_SEASONS[i]))
PLAN.append((77, "world-cup", "2022"))

def league_matches(lid, slug, season):
    u = f"https://www.fotmob.com/leagues/{lid}/matches/{slug}?season={season.replace('/', '%2F')}"
    st, body, _ = F.get(u)
    if st != 200:
        log("league page", lid, season, st); return []
    pp = json.loads(body)
    det = pp.get("details", {})
    if str(det.get("selectedSeason")) != season:
        log("SKIP season not served as asked", lid, slug, season, "got", det.get("selectedSeason")); return []
    am = (pp.get("fixtures") or {}).get("allMatches", [])
    out = [m["id"] for m in am if m.get("status", {}).get("finished") and not m["status"].get("cancelled")
           and m["status"].get("utcTime", "9") <= CUTOFF]
    log("league", lid, det.get("name"), det.get("selectedSeason"), "listed", len(am), "finished<=cutoff", len(out))
    return out

try:
    for lid, slug, s in PLAN:
        ids = league_matches(lid, slug, s)
        n = 0
        for mid in reversed(ids):
            st, _, _ = F.get(f"https://www.fotmob.com/match/{mid}")
            n += 1
            if n % 50 == 0: log("progress", lid, s, n, "/", len(ids))
        log("done", lid, s, n)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
