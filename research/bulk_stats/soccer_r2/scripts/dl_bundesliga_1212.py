"""bundesliga.com (official DFL site; robots ALLOWED for script and Claude agent, full URL audited per request by gapx).
Matchday page /en/<comp>/matchday/<season>/<md> lists the match links; match page .../liveticker carries Angular transfer-state JSON
with match data (score, kick-off, referee, stadium), line-ups (starting eleven, bench, coaches, formation), live-blog events
(goal incl. the source's own per-goal xG value, cards, substitutions, VAR, stats blocks).
The transform keeps only those JSON entries (matchdays/*.json and lineup.json) and drops commentary/video/image/embed entries and any
key matching odds|bet|fantasy|predict|poll|insight|ticket|price by name. source_type=original.
Scope: 2. Bundesliga 2021-22..2026-27 (gap: no player data), Bundesliga 2021-22 (gap). Kick-off <= 2026-12-09 is applied in the extractor."""
import sys, re, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BAN = re.compile(r"odds|bet|fantasy|predict|poll|insight|ticket|price|tipp|wager", re.I)
DROP_ENTRY = {"freetext", "image", "video", "embed"}
def scrub(x):
    if isinstance(x, dict): return {k: scrub(v) for k, v in x.items() if not BAN.search(k)}
    if isinstance(x, list): return [scrub(v) for v in x]
    return x
def transform(body):
    t = body.decode("utf-8", "replace")
    links = sorted(set(re.findall(r'/en/[a-z0-9-]+/matchday/\d{4}-\d{4}/\d+/[a-z0-9-]+(?:/liveticker)?', t)))
    out = {"links": links, "entries": []}
    m = re.search(r'<script id="ng-state"[^>]*>(.*?)</script>', t, re.S)
    if m:
        d = json.loads(m.group(1))
        for k, v in d.items():
            u = str(v.get("u")) if isinstance(v, dict) else ""
            if "wapp.bapi.bundesliga.com" in u and "/matchdays/" in u:
                v = json.loads(json.dumps(v))
                for mk, mv in (v.get("b", {}) or {}).items():
                    if isinstance(mv, dict):
                        for dk in ("environment", "highlight", "liveBlogInfos"): mv.pop(dk, None)
                        lb = mv.get("liveBlogEntries")
                        if isinstance(lb, dict):
                            mv["liveBlogEntries"] = {a: b for a, b in lb.items() if b.get("entryType") not in DROP_ENTRY}
                out["entries"].append(scrub(v))
    return json.dumps(out, ensure_ascii=False).encode()
F = gapx.Fetcher("soccer_r2", "bundesliga_1212", delay=2.5, transform=transform)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
PLAN = []
for s in ("2026-2027", "2025-2026", "2024-2025", "2023-2024", "2022-2023", "2021-2022"): PLAN.append(("2bundesliga", s, 34 if s != "2026-2027" else 13))
PLAN.append(("bundesliga", "2021-2022", 34))
try:
    for comp, season, nmd in PLAN:
        n = 0
        for md in range(1, nmd + 1):
            u = f"https://www.bundesliga.com/en/{comp}/matchday/{season}/{md}"
            st, body, _ = F.get(u)
            if st != 200: log("matchday", comp, season, md, st); continue
            links = [l for l in json.loads(body)["links"] if l.startswith(f"/en/{comp}/matchday/{season}/{md}/")]
            slugs = sorted({l.replace("/liveticker", "") for l in links})
            for sl in slugs:
                st, _, _ = F.get("https://www.bundesliga.com" + sl + "/liveticker"); n += 1
                if st != 200: log("match", sl, st)
            log("done", comp, season, md, "matches", len(slugs))
        log("season done", comp, season, n)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
