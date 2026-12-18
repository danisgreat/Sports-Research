"""Major League Rugby official match pages (www.majorleague.rugby/matches/<slug>), seasons 2025 (+ the 2026 pages only if listed).
Slugs are built from the RugbyPass game list (week + team names): season-2025-major-league-rugby-<week>-<home>-vs-<away>.
A page carries an anonymous bearer token in its __NEXT_DATA__ (authData): it is REDACTED before saving (transform) and never used.
The site's /api/ path (robots Disallow) is never requested. Playoff pages have random slug suffixes: not guessable, so not fetched.
Resumable (raw/mlr_1212/RECEIPTS.csv). Usage: dl_mlr_1212.py [all]"""
import sys, csv, re, itertools
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
JWT = re.compile(rb"eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}")
def redact(body):
    return JWT.sub(b"REDACTED_TOKEN", body)
f = gapx.Fetcher("rugby_r2", "mlr_1212", delay=2.5, transform=redact)
def slugs(name):
    n = name.lower().replace("&", "and")
    base = re.sub(r"[^a-z0-9]+", "-", n).strip("-")
    v = {"houston sabercats": ["houston-sabercats"], "anthem rugby carolina": ["anthem-rc", "anthem-rugby-carolina"],
         "rugby fc los angeles": ["rugby-fc-los-angeles", "los-angeles", "rugby-fc-la", "rfc-los-angeles", "la-giltinis", "los-angeles-giltinis", "rugby-atl"],
         "san diego legion": ["san-diego-legion", "california-legion"], "nola gold": ["nola-gold"], "old glory dc": ["old-glory-dc"]}
    return v.get(n, [base])
rows = [r for r in csv.DictReader(open(B + "/rugby_r2/data/games.csv")) if r["competition"] == "Major League Rugby" and r["season"] in ("2025",)]
want = [r for r in rows if r["round"].isdigit() and (r["has_lineups"] != "True" or (len(sys.argv) > 1 and sys.argv[1] == "all"))]
print("games to find:", len(want), flush=True)
out = open(B + "/rugby_r2/gap_1212/data/_mlr_slug_map.csv", "a", newline="")
w = csv.writer(out)
found = 0
for r in want:
    ok = None
    for h, a in itertools.product(slugs(r["home_team"]), slugs(r["away_team"])):
        url = f"https://www.majorleague.rugby/matches/season-{r['season']}-major-league-rugby-{r['round']}-{h}-vs-{a}"
        try: st, body, _ = f.get(url, max_hops=1)
        except gapx.Refused as e: print("REFUSED", url, e, flush=True); continue
        if st == 200: ok = url; break
    w.writerow([r["game_id"], r["season"], r["round"], r["home_team"], r["away_team"], ok or ""]); out.flush()
    found += bool(ok)
    print(r["game_id"], r["round"], r["home_team"], "|", r["away_team"], "->", "OK" if ok else "none", flush=True)
print("DONE found", found, "of", len(want), flush=True)
