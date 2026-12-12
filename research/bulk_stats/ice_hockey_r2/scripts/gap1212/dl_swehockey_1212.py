"""12 Dec 2026 gap fill: stats.swehockey.se (Svenska Ishockeyförbundet; robots NO_RULES_FILE; source_type=original) for HockeyAllsvenskan, SDHL and
SHL 2020-21 (+ PlayerSummary for all SHL games already held). Resumable from raw/*/RECEIPTS.csv. Audited per request/hop by gap_common/gapx.py.
Phases: 1 series discovery (season dropdown -> series dropdown), season tables (PlayersByTeam, Overview, Standings), 2 per-game Player Summary
(official PDF report, stored as pdftotext -layout text: the PDF holds only text; receipts keep the sha256 of the PDF as received),
3 per-game Events + LineUps HTML for the leagues not already held. 2.4 s gap, one connection per host (html and pdf share the gap timer)."""
import sys, os, re, json, subprocess, html as H
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOST = "https://stats.swehockey.se"
def pdf2txt(b):
    r = subprocess.run(["pdftotext", "-layout", "-", "-"], input=b, capture_output=True)
    return r.stdout if r.returncode == 0 and r.stdout.strip() else b"PDFTEXT_FAILED\n"
FH = gapx.Fetcher("ice_hockey_r2", "swe_html", delay=2.4)
FP = gapx.Fetcher("ice_hockey_r2", "swe_pdf", delay=2.4, transform=pdf2txt)
FP.last = FH.last
LEAGUES = [("HockeyAllsvenskan", 20962), ("SDHL", 20960), ("SHL", 20961)]
FIRST_SEASON = "2020-21"      # games dated before 2021-01-01 are dropped at extraction
CURRENT = "2026-27"
IDX = os.path.join(ROOT, "data", "swe_games_index.jsonl")
def log(*a): print(*a, flush=True)
def page(u, fresh=False):
    if fresh: FH.done.pop(u, None)
    st, b, _ = FH.get(u)
    return b.decode("utf-8", "replace") if st == 200 else None
def season_entries(t):
    out = []
    for val, txt in re.findall(r'<option[^>]*value="/ScheduleAndResults/(?:Overview|Schedule|Live)/(\d+)[^"]*"[^>]*>(20\d\d-\d\d)</option>', t):
        out.append((txt, int(val)))
    return out
def series_dropdown(t):
    skip = {"Live", "Overview", "Schedule", "Tot/H/A", "By Round"}
    out = []
    for v, n in re.findall(r'<option[^>]*value="/ScheduleAndResults/(?:Overview|Schedule|Live)/(\d+)[^"]*"[^>]*>([^<]*)</option>', t):
        n = H.unescape(n).strip()
        if n in skip or re.fullmatch(r"20\d\d-\d\d", n): continue
        if (n, int(v)) not in out: out.append((n, int(v)))
    return out
def games_of(t):
    """(game_id, date) for rows with a printed result (played games); date carried forward from the last dated row."""
    rows, cur = [], ""
    for tr in re.split(r"<tr>", t):
        d = re.search(r">(20\d\d-\d\d-\d\d)<", tr)
        if d: cur = d.group(1)
        m = re.search(r"/Game/Events/(\d+)[^>]*>\s*(\d+)\s*-\s*(\d+)", tr)
        if m: rows.append((m.group(1), cur))
    return rows
def main():
    global MISSING
    MISSING = set()
    import csv
    rp = os.path.join(ROOT, 'raw', 'swe_pdf', 'RECEIPTS.csv')
    if os.path.exists(rp):
        for r in csv.DictReader(open(rp, newline='', encoding='utf-8')):
            if r['http_status'] == '404': MISSING.add(r['url'])
    seen = {}
    if os.path.exists(IDX):
        for l in open(IDX): r = json.loads(l); seen[(r["league"], r["game_id"])] = r
    games = []   # (league, season, series, series_id, game_id, date)
    try:
        for league, lid in LEAGUES:
            t0 = page(f"{HOST}/ScheduleAndResults/Schedule/{lid}", fresh=True)
            ents = [(CURRENT, lid)] + [e for e in season_entries(t0) if e[0] >= FIRST_SEASON and e[0] != CURRENT]
            log(league, "seasons", ents)
            for season, eid in ents:
                te = t0 if eid == lid else page(f"{HOST}/ScheduleAndResults/Schedule/{eid}")
                if te is None: log("no page", league, season); continue
                ser = series_dropdown(te) or [(league, eid)]
                if league == "SHL" and season != FIRST_SEASON: ser = []   # SHL 2021-22.. games come from the existing index
                log(league, season, "series", ser)
                for name, sid in ser:
                    fresh = season == CURRENT
                    ts = te if sid == eid and not fresh else page(f"{HOST}/ScheduleAndResults/Schedule/{sid}", fresh=fresh)
                    if ts is None: continue
                    for sub in ("ScheduleAndResults/Overview", "ScheduleAndResults/Standings", "Teams/Info/PlayersByTeam", "Players/Statistics/ScoringLeaders", "Players/Statistics/LeadingGoaliesSVS"):
                        page(f"{HOST}/{sub}/{sid}", fresh=fresh)
                    for g, d in games_of(ts):
                        games.append((league, season, name, sid, g, d))
        # SHL games already held (2021-22 .. 2026-27): player summary only
        shl_idx = os.path.join(ROOT, "data", "shl_games_index.jsonl")
        for l in open(shl_idx):
            r = json.loads(l); games.append(("SHL", r["season"], r["series"], r["series_id"], r["game_id"], ""))
        # dedupe
        uniq = {}
        for g in games: uniq[(g[0], g[4])] = g
        games = list(uniq.values())
        log("games listed", len(games))
        with open(IDX, "w") as f:
            for g in games: f.write(json.dumps(dict(zip(("league", "season", "series", "series_id", "game_id", "date_listed"), g)), ensure_ascii=False) + "\n")
        order = {"HockeyAllsvenskan": 0, "SDHL": 1, "SHL": 2}
        games.sort(key=lambda g: (order[g[0]], g[1] != CURRENT, g[1], int(g[4])))
        # phase 2: player summary
        n = 0
        for league, season, name, sid, g, d in ([] if os.environ.get("SWE_PHASE") == "3" else games):   # SWE_PHASE=3: only the Events/LineUps pages (second process, other host than the PDF blob)
            if d and not ("2021-01-01" <= d <= "2026-12-09"): continue
            blob = f"https://swehockey.blob.core.windows.net/tsm-reports/game/{int(g)//10000*10000}/{g}_playersummary.pdf"
            if blob in FP.done or blob in MISSING: continue
            st, b, _ = FP.get_one(blob)   # direct blob URL (the host the site's own report link redirects to); 404 = report not published for that game
            n += 1
            if n % 200 == 0: log("playersummary", n, league, season)
        log("phase2 done", n)
        # phase 3: events + lineups for leagues not already held
        for league, season, name, sid, g, d in games:
            if league == "SHL" and season != FIRST_SEASON: continue
            if d and not ("2021-01-01" <= d <= "2026-12-09"): continue
            for k in ("Events", "LineUps"):
                FH.get(f"{HOST}/Game/{k}/{g}")
        log("phase3 done")
    except (gapx.HostStopped, gapx.Refused) as e:
        log("STOP", e); return 3
    log("ALL DONE"); return 0
if __name__ == "__main__":
    sys.exit(main())
