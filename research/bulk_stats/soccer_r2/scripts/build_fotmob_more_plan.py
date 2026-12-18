"""Builds scripts/fotmob_more_plan.csv (one row per league), scripts/fotmob_more_plan_seasons.csv (one row per league-season, in download order:
newest season first) and scripts/dl_fotmob_more_1212.py (copy of dl_fotmob_back_1212.py with this PLAN) from data/_fotmob_more_discovery_raw*.json
(the <=150 page checks made on 12 Dec 2026, raw/fotmob_disc)."""
import json, csv, re, os
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
d = json.load(open(D + "/data/_fotmob_more_discovery_raw.json")); d2 = json.load(open(D + "/data/_fotmob_more_discovery_raw2.json"))
d3 = json.load(open(D + "/data/_fotmob_more_discovery_raw3.json"))
for dd in (d2, d3):
    for k, v in dd.items():
        if v.get("ok"): d[k] = v
# not requested (ids from public web-search result pages; the downloader guards on selectedSeason and skips on mismatch/redirect)
UNV = {"10608": ("africa-cup-nations-qualification", "INT", "AFCON qualification", ["2026/2027", "2025", "2023"]),
       "489": ("club-friendlies", "INT", "Club friendlies", ["2026"]),
       "10457": ("uefa-nations-league-women", "INT", "UEFA Nations League A Women", ["2023/2024", "2025"]),
       "292": ("uefa-womens-championship", "INT", "Women's EURO (qualification)", ["2025", "2022"])}
PRIO = [108, 109, 117, 132, 133, 247, 146, 208, 209, 86, 141, 140, 138, 110, 134, 64, 123, 124, 125, 40, 71, 10216, 9134, 9227, 9375, 9907, 9676, 9677, 9495, 9906, 230, 112, 113, 536,
        223, 9080, 120, 50, 10607, 44, 9806, 9807, 10195, 10357, 289, 290, 298, 10242, 9821, 114, 38, 69, 46, 67, 59, 196, 189, 126, 51, 135]
def sy(s):
    m = re.match(r"(\d{4})", s); return int(m.group(1)) if m else 0
def seasons_for(r):
    lid = int(r["id"]); S = r["seasons"]; out = []
    cur = r["selected"]; fin = r["finished"]
    if lid in (114,): return [("2026", "", "finished to date (verified)")]
    if lid in (50,): return [("2024", "", "verified"), ("2020", "", "EURO 2020 played Jun-Jul 2021 (verified list)")]
    if lid == 44: return [("2024", "", "verified"), ("2021", "", "verified list")]
    if lid in (9806, 9807): return [(s, "", "") for s in ("2026/2027", "2024/2025", "2022/2023")]
    if lid == 10242: return [("2025 Qatar", "", "verified"), ("2021", "", "verified list")]
    if lid == 9821: return [("2026/2027", "", ""), ("2024/2025", "", ""), ("2023/2024", "", ""), ("2022/2023", "", "unverified")]
    if lid == 10195: return [("2025/2026", "", ""), ("2021/2022", "", "")]
    if lid == 10357: return [("2026", "", ""), ("2021/2022", "", "")]
    if lid == 289: return [("2025", "", ""), ("2023", "", "played Jan-Feb 2024"), ("2021", "", "played Jan-Feb 2022")]
    if lid == 290: return [("2023", "", "played Jan-Feb 2024")]
    if lid == 10607: return [("2022/2023", "", "FotMob lists 9 only"), ("2023", "", "unverified count")]
    if lid == 298: return [("2023", "", ""), ("2021", "", "unverified")]
    for s in S:
        y = sy(s)
        if y > 2026 or y < 2020: continue
        if s == cur and fin == 0: continue
        if "/" in s and "Apertura" not in s and "Clausura" not in s:           # European season 2020/2021 -> only Jan-May 2021 in scope
            if y == 2020: out.append((s, "2021-01-01", "Jan-May 2021 only"))
            else: out.append((s, "", ""))
        elif "Clausura" in s or "Apertura" in s:
            if y == 2020 and "Apertura" in s: continue
            if y == 2020: out.append((s, "2021-01-01", "Clausura 2021 (Jan-May)"))
            elif y == 2019: continue
            else: out.append((s, "", ""))
        else:
            if y == 2020: continue
            out.append((s, "", ""))
    return out
def est(r, s, mind):
    full = r.get("prev_listed") or r["listed"]
    if s == r["selected"]: return r["finished"], "verified: finished to date"
    if s == r.get("prev_selected"): return r["prev_listed"], "verified: listed in that season"
    e = full if not mind else int(full * 0.5)
    return e, "estimate (same size as the verified season)"
leagues, seasons = [], []
for lid in PRIO:
    r = d.get(str(lid))
    if not r or not r.get("ok"): continue
    ss = seasons_for(r)
    if r["group"] == "X": ss = [x for x in ss if sy(x[0]) >= 2021]
    tot = 0
    for s, mind, note in ss:
        e, basis = est(r, s, mind); tot += e
        seasons.append(dict(league_id=lid, slug=r["seopath"], name=r["name"], season=s, min_date=mind, est_matches=e, basis=basis, note=note, startyear=sy(s)))
    leagues.append(dict(league_id=lid, slug=r["seopath"], name=r["name"], country=r["country"], gender=r["gender"], provider=r["provider"], group=r["group"],
                        seasons_available_first14="; ".join(r["seasons"]), current_season=r["selected"], current_finished_to_date=r["finished"], current_listed=r["listed"],
                        prev_season=r.get("prev_selected") or "", prev_listed=r.get("prev_listed") or "", planned_seasons="; ".join(x[0] for x in ss),
                        est_matches_total=tot, verified_by_page_request="yes", status="verified id, name, seasons"))
for lid, (slug, grp, name, ss) in ((int(k), v) for k, v in UNV.items()):
    for s in ss:
        seasons.append(dict(league_id=lid, slug=slug, name=name, season=s, min_date="", est_matches=30, basis="unverified guess", note="id from web-search result page; downloader skips if the page does not serve the season", startyear=sy(s)))
    leagues.append(dict(league_id=lid, slug=slug, name=name, country="", gender="", provider="", group=grp, seasons_available_first14="", current_season="", current_finished_to_date="",
                        current_listed="", prev_season="", prev_listed="", planned_seasons="; ".join(ss), est_matches_total=30 * len(ss), verified_by_page_request="no", status="id from web search only (not requested)"))
# gap row: EFL Championship 2020/21 (matches from 2021-01-01 only; dl_fotmob_back_1212.py starts at 2021/22; TM mirror has no Championship)
seasons.append(dict(league_id=48, slug="championship", name="Championship", season="2020/2021", min_date="2021-01-01", est_matches=330, basis="estimate (Jan-May 2021 part of 552 matches, unverified)", note="ENG-CH calendar-year 2021 gap", startyear=2020))
leagues.append(dict(league_id=48, slug="championship", name="Championship", country="ENG", gender="male", provider="opta", group="ENG", seasons_available_first14="(page not re-requested; id verified by the running downloader)", planned_seasons="2020/2021 (Jan-May 2021 only)", est_matches_total=330, verified_by_page_request="id known from running downloader", status="gap row"))
order = {lid: i for i, lid in enumerate(PRIO + [10608, 489, 10457, 292])}
seasons.sort(key=lambda x: (-x["startyear"], order.get(x["league_id"], 99)))
for i, x in enumerate(seasons, 1): x["order"] = i
cum = 0
for x in seasons: cum += x["est_matches"]; x["cum_est_matches"] = cum
def wr(p, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(p, "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
wr(D + "/scripts/fotmob_more_plan.csv", leagues); wr(D + "/scripts/fotmob_more_plan_seasons.csv", [{k: x[k] for k in ("order", "league_id", "slug", "name", "season", "min_date", "est_matches", "cum_est_matches", "basis", "note")} for x in seasons])
plan_lit = "PLAN = [\n" + "".join(f"    ({x['league_id']}, {x['slug']!r}, {x['season']!r}, {x['min_date']!r}),\n" for x in seasons) + "]\n"
tpl = open(D + "/scripts/dl_fotmob_back_1212.py").read()
head = tpl[:tpl.index("# (fotmob league id")]
head = head.replace('Back-seasons 2021 to 2025 (owner approved 12 Dec 2026), same raw folder and receipts as the 10 Dec run so the extractor picks the pages up.',
                    'PLAN for the further leagues (England L1/L2/National League/cups, 2. Bundesliga, 3. Liga, Serie B, LaLiga2, Ligue 2, cups, Scotland, Belgium, Turkey, Conference League, women, Americas, Asia, internationals), newest season first; built by scripts/build_fotmob_more_plan.py from the 12 Dec 2026 page checks. NOT started: the main session chains it after dl_fotmob_back_1212.py. Same raw folder and receipts as the 10 Dec run so the extractor picks the pages up.')
body = '''import urllib.parse
%s
def league_matches(lid, slug, season, mind):
    u = f"https://www.fotmob.com/leagues/{lid}/matches/{slug}?season={urllib.parse.quote(season, safe='')}"
    st, body, _ = F.get(u)
    if st != 200:
        log("league page", lid, season, st); return []
    pp = json.loads(body)
    det = pp.get("details", {})
    if str(det.get("selectedSeason")) != season:
        log("SKIP season not served as asked", lid, slug, season, "got", det.get("selectedSeason")); return []
    am = (pp.get("fixtures") or {}).get("allMatches", [])
    lo = (mind + "T00:00:00Z") if mind else ""
    out = [m["id"] for m in am if m.get("status", {}).get("finished") and not m["status"].get("cancelled")
           and m["status"].get("utcTime", "9") <= CUTOFF and m["status"].get("utcTime", "9") >= lo]
    log("league", lid, det.get("name"), det.get("selectedSeason"), "listed", len(am), "finished in window", len(out))
    return out

try:
    for lid, slug, s, mind in PLAN:
        ids = league_matches(lid, slug, s, mind)
        n = 0
        for mid in reversed(ids):
            st, _, _ = F.get(f"https://www.fotmob.com/match/{mid}")
            n += 1
            if n %% 50 == 0: log("progress", lid, s, n, "/", len(ids))
        log("done", lid, s, n)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
''' % plan_lit
open(D + "/scripts/dl_fotmob_more_1212.py", "w").write(head + body)
open(D + "/scripts/run_fotmob_more_1212.sh", "w").write('#!/bin/bash\n# NOT STARTED. Chain after dl_fotmob_back_1212.py has finished (never two FotMob downloaders at once).\ncd "$(dirname "$0")/.." && exec python3 -I scripts/dl_fotmob_more_1212.py >> fotmob_dl_more_1212.log 2>&1\n')
os.chmod(D + "/scripts/run_fotmob_more_1212.sh", 0o755)
print(len(leagues), "leagues", len(seasons), "league-seasons", "est matches", cum)
