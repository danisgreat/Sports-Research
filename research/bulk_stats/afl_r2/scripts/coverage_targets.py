"""Writes COVERAGE_TARGETS.csv: counts of raw files saved per competition/season (no derived stats).
AFL: game pages saved (afltables). Wikipedia: season page saved + number of goals.behinds scorelines found in the page text (raw count / 2 ~ games)."""
import csv, gzip, os, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rec = {}
for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"), newline="")):
    rec[r["url"]] = r
afl = collections.Counter(); listed = collections.Counter(); lastd = {}
for r in csv.DictReader(open(os.path.join(ROOT, "data", "afltables_games_index.csv"), newline="")):
    # 10 Dec 2026: count the game page files actually present in raw/ (not the receipt status alone)
    fn = os.path.join(ROOT, "raw", "afltables.com_afl_stats_games_%s_%s.html.gz" % (r["season"], r["game_code"]))
    if rec.get(r["game_url"], {}).get("http_status") == "200" and os.path.exists(fn) and os.path.getsize(fn) > 1000:
        afl[r["season"]] += 1
        t = gzip.open(fn).read().decode("latin-1")
        m = re.search(r"<title>[^<]*?(\d{1,2}-[A-Za-z]{3}-\d{4})", t)
        if m:
            import datetime
            d = datetime.datetime.strptime(m.group(1), "%d-%b-%Y").date().isoformat()
            lastd[r["season"]] = max(lastd.get(r["season"], ""), d)
for y in range(2021, 2027):
    rr = rec.get(f"https://afltables.com/afl/seas/{y}.html")
    if rr and rr["raw_path"]:
        t = gzip.open(os.path.join(ROOT, rr["raw_path"])).read().decode("latin-1")
        listed[str(y)] = len(set(re.findall(r"stats/games/%d/\d+\.html" % y, t)))
wiki = {}
for r in csv.DictReader(open(os.path.join(ROOT, "data", "wikipedia_pages_index.csv"), newline="")):
    if r["http_status"] == "200" and r["season"]:
        rr = rec.get(r["final_url"]) or rec.get(r["url"])
        n = ""
        if rr and rr["raw_path"]:
            t = gzip.open(os.path.join(ROOT, rr["raw_path"])).read().decode("utf8", "ignore")
            t = re.sub(r"<[^>]+>", " ", t)
            n = len(re.findall(r"\b\d{1,2}\.\d{1,2}\s*\(\d{1,3}\)", t))
        wiki.setdefault((r["competition"], r["season"]), []).append((r["title"], n))
# 10 Dec 2026 (gap-fill): official fixtures/results JSON from aflapi.afl.com.au (official_1210/raw), Squiggle, WAFL match pages
OFF = os.path.join(ROOT, "official_1210", "raw")
off = {}; seen = set()
import json, glob
for fn in glob.glob(os.path.join(OFF, "aflapi.afl.com.au_afl_v2_matches*competitionId_*")):
    m = re.search(r"competitionId_(\d+)_compSeasonId_(\d+)", fn)
    if not m: continue
    try: d = json.load(gzip.open(fn))
    except Exception: continue
    for x in d.get("matches", []):
        if x["id"] in seen: continue
        seen.add(x["id"])
        ym = re.search(r"(20\d\d)", (x["compSeason"].get("name") or "") + " " + (x["compSeason"].get("shortName") or ""))
        if not ym: continue
        k = (int(m.group(1)), int(ym.group(1)))
        r = off.setdefault(k, [0, 0, ""])
        r[0] += 1
        if x.get("status") == "CONCLUDED":
            r[1] += 1; r[2] = max(r[2], x["utcStartTime"][:10])
sq = {}
for fn in glob.glob(os.path.join(OFF, "api.squiggle.com.au__q_games_year_*")):
    y = int(re.search(r"year_(\d+)", fn).group(1)); g = json.load(gzip.open(fn))["games"]
    sq[y] = (len(g), sum(1 for z in g if z.get("complete") == 100))
wafl_pages = len(glob.glob(os.path.join(OFF, "www.wafl.com.au_match_league-*-2026.gz")))
OFFMAP = {"AFLW": [3], "VFL": [7], "VFLW": [11], "SANFL": [14], "WAFL": [12], "Talent League": [13, 4], "Talent League Girls": [5, 6]}
cfg = [("AFL", "AFL"), ("AFLW", "AFLW"), ("VFL", "VFL"), ("VFLW", "VFLW"), ("SANFL", "SANFL"), ("SANFLW", "SANFLW"),
       ("WAFL", "WAFL"), ("WAFLW", "WAFLW"), ("QAFL", "QAFL/QAFLW (state league)"), ("NTFL", "NTFL (state league)"),
       ("TSL", "Tasmanian State League (state league)"), ("Talent League", "Coates Talent League"),
       ("Talent League Girls", "Talent League Girls")]
out = []
for key, name in cfg:
    for y in (2026, 2025, 2024, 2023, 2022, 2021):
        season = "2026" if y == 2026 else ("2025 (and 2025-26)" if y == 2025 else str(y))
        if key == "AFL":
            n = afl[str(y)]; L = listed[str(y)]
            status = "complete" if L and n >= L else ("partial" if n else "none")
            sqt = f"; Squiggle API cross-check {sq[y][0]} games ({sq[y][1]} complete), counts equal AFL Tables" if y in sq and sq[y][0] == L else ""
            out.append([name, season, status, n, f"afltables.com game pages (player stats, quarter scores, umpires, crowd, venue) + Wikipedia season page (saved 9 Dec); last game date saved {lastd.get(str(y), 'n/a')}" + ("; Brownlow Medal pages saved" if str(y) in lastd else "") + sqt + "; official aflapi.afl.com.au fixtures/results JSON saved", "" if status == "complete" else f"{n} of {L} game pages saved", "none" if status == "complete" else "resume: run_afltables.sh"])
            continue
        pages = wiki.get((key, str(y)), [])
        o = [off[(c, y)] for c in OFFMAP.get(key, []) if (c, y) in off]
        if key == "WAFL" and y == 2026 and wafl_pages:
            out.append([name, season, "partial", wafl_pages, f"wafl.com.au (ALLOWED) 2026 League match pages with per-player stats saved (Nuxt payload, Champion Data) + fixtures-and-results and stats pages + Wikipedia season article (saved 9 Dec); aflapi.afl.com.au lists no 2026 WAFL matches", "96 League games in 2026 fixtures; other WAFL grades, WAFLW and earlier years: no per-year URL known (year selector is client-side)", "wafl.com.au year pages if a stable URL is found; scripts/fetch_wafl.py"])
            continue
        if o:
            tot_n = sum(z[0] for z in o); tot_c = sum(z[1] for z in o); last = max(z[2] for z in o)
            extra = ""
            if key == "WAFL" and y == 2026:
                extra = f"; WAFL 2026 League per-game player-stat pages saved from wafl.com.au: {wafl_pages} (of 96)"
            if tot_n == 0 and not extra:
                o = []
            else:
                gap = "no quarter scores and no player/team match stats in the feed (match stats host api.afl.com.au refused 403; footywire stopped)" if not extra else "feed lists no 2026 WAFL matches; match pages from wafl.com.au 2026 only (other years: no per-year URL)"
                out.append([name, season, "partial", tot_c or wafl_pages, "aflapi.afl.com.au official fixtures/results JSON (original; teams, goals/behinds/total, venue, UTC start, round)" + extra + "; " + ("Wikipedia season article (saved 9 Dec) " if pages else "") + f"; fixture rows {tot_n}, concluded {tot_c}, last concluded {last or 'n/a'}", gap, "none permitted for match stats; refresh with scripts/run_aflapi.sh only if new seasons appear"])
                continue
        if pages:
            tot = sum(p[1] for p in pages if p[1] != "")
            out.append([name, season, "partial", f"season page saved ({'; '.join(p[0] for p in pages)}); ~{tot//2} scorelines in page text", "en.wikipedia.org season article", "season article only (saved 9 Dec before the en.wikipedia.org stop; no new Wikipedia fetches); no per-game player/team stats from a permitted source: official league sites RULES_UNKNOWN or unreachable, footywire challenge-blocked (stopped), afl.com.au pages carry no match data without the RULES_UNKNOWN API hosts", "none permitted; recheck if league site rules are published"])
        else:
            out.append([name, season, "none", 0, "", "no Wikipedia season page found (404 on title variants) and official sites RULES_UNKNOWN", "none permitted"])
gen = [k for k, v in wiki.items()]
out.append(["AFL post-season 2021-2026: Brownlow Medal (final, round by round, team totals)", "2026", "complete" if os.path.exists(os.path.join(ROOT, "raw", "afltables.com_afl_brownlow_brownlow2026.html.gz")) else "none", sum(1 for y in range(2021, 2027) if os.path.exists(os.path.join(ROOT, "raw", "afltables.com_afl_brownlow_brownlow%d.html.gz" % y))), "afltables.com/afl/brownlow (NO_RULES_FILE)", "2021-2026 pages saved 10 Dec 2026; other awards not on AFL Tables", "none"])
out.append(["AFL Draft 2026 / other awards (All-Australian, Coleman, Rising Star)", "2026", "none", 0, "", "no permitted data source: afl.com.au draft tracker loads from api.afl.com.au (RULES_UNKNOWN; page rendered in headless Chromium with other hosts blocked shows headlines only); Wikipedia stopped; AFL Tables has no draft/awards pages beyond Brownlow", "none permitted"])
out.append(["AFL International Cup", "all", "partial", "general article saved", "en.wikipedia.org/wiki/AFL_International_Cup", "no per-edition results source permitted", "none"])
with open(os.path.join(ROOT, "COVERAGE_TARGETS.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]); w.writerows(out)
print(len(out), "rows")
