"""WORKAROUND downloads (owner amendment 2026-12-09, RULES_v2.md): public GitHub mirrors of refused/unreachable originals, only via
raw.githubusercontent.com. Odds/derived columns are dropped BY NAME (whitelist of raw columns) before anything is stored (SANITIZED.csv).
Every index row carries source_type=workaround, original provider, mirror repo, licence note. Usage: tgt_mirror.py [probe|all]"""
import csv, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tgt_common import D, Fetcher, Refused, HostStopped
from datetime import datetime, timezone
F = Fetcher(D, delay=2.0)
RAW = "https://raw.githubusercontent.com"
IDXP = os.path.join(D, "data", "targets_index_workaround.csv")
FIELDS = ["competition", "competition_code", "season", "kind", "source_type", "original_provider", "mirror_repo", "licence_note", "url", "http_status", "bytes", "raw_path", "retrieved_at"]
seen = set()
if os.path.exists(IDXP):
    seen = {r["url"] for r in csv.DictReader(open(IDXP, encoding="utf-8"))}
FD_KEEP = {"div", "date", "time", "hometeam", "awayteam", "fthg", "ftag", "ftr", "hthg", "htag", "htr", "referee", "hs", "as", "hst", "ast", "hf", "af", "hc", "ac", "hy", "ay", "hr", "ar", "attendance",
           "country", "league", "season", "home", "away", "hg", "ag", "res"}
XG_KEEP = {"division", "matchdate", "matchtime", "hometeam", "awayteam", "fthome", "ftaway", "ftresult", "hthome", "htaway", "htresult", "homeshots", "awayshots", "hometarget", "awaytarget",
           "homefouls", "awayfouls", "homecorners", "awaycorners", "homeyellow", "awayyellow", "homered", "awayred"}
def whitelist(keep):
    def f(body):
        try: text = body.decode("utf-8")
        except UnicodeDecodeError: text = body.decode("latin-1")
        rd = csv.reader(io.StringIO(text)); hdr = next(rd)
        idx = [i for i, h in enumerate(hdr) if h.strip().lower().lstrip("﻿") in keep]
        out = io.StringIO(); w = csv.writer(out, lineterminator="\n")
        w.writerow([hdr[i] for i in idx])
        for row in rd:
            if row: w.writerow([row[i] if i < len(row) else "" for i in idx])
        return out.getvalue().encode("utf-8")
    return f
def go(path, comp, code, season, kind, provider, repo, lic, san=None):
    url = f"{RAW}/{path}"
    try:
        st, body = F.get(url, "mirror/" + path.replace("/", "_"), sanitize=san)
    except HostStopped as e:
        print("STOPPED", e, flush=True); sys.exit(2)
    except Refused as e:
        print("REFUSED", e, flush=True); return None
    except Exception as e:
        print("ERR", type(e).__name__, url, flush=True); return None
    print(st, len(body or b""), path, flush=True)
    if url not in seen:
        r = F.done[url]
        new = not os.path.exists(IDXP)
        with open(IDXP, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if new: w.writeheader()
            w.writerow(dict(competition=comp, competition_code=code, season=season, kind=kind, source_type="workaround", original_provider=provider,
                            mirror_repo=repo, licence_note=lic, url=url, http_status=st, bytes=r["bytes"], raw_path=r["raw_path"], retrieved_at=r["retrieved_at"]))
        seen.add(url)
    return st
# ---MAIN---
JZ = "JaseZiv/worldfootballR_data"
LIC_JZ = "not stated in fetched README (repo archived by author); see repo LICENSE if any"
for lic in ["LICENSE", "LICENSE.md"]:
    go(f"{JZ}/master/{lic}", "licence", "", "", "licence", "FBref/Understat/Transfermarkt/FotMob", JZ, LIC_JZ)
go(f"{JZ}/master/README.md", "readme", "", "", "readme", "FBref/Understat", JZ, LIC_JZ)
go(f"{JZ}/master/raw-data/all_leages_and_cups/all_competitions.csv", "manifest", "", "", "manifest_csv", "FBref", JZ, LIC_JZ)
# FBref match results (score, xG columns where FBref has them, attendance, referee, match URL) per country; .rds (needs R to read)
for cc, comp in [("FRA", "Ligue 1 (+Ligue 2)"), ("NED", "Eredivisie"), ("POR", "Primeira Liga"), ("USA", "MLS"), ("BRA", "Brasileirao Serie A"), ("ENG", "EPL/EFL Championship"),
                 ("ESP", "La Liga"), ("ITA", "Serie A"), ("GER", "Bundesliga")]:
    go(f"{JZ}/master/data/match_results/{cc}_match_results.rds", comp, cc, "all seasons", "fbref_match_results_rds", "FBref (Sports Reference)", JZ, LIC_JZ)
for nm in ["UEFA_Champions_League", "UEFA%20Champions%20League", "UEFA-Champions-League", "UEFA_Champions_League_match_results", "UEFA_Europa_League", "UEFA_Europa_League_match_results", "Copa_Libertadores_de_Am%C3%A9rica", "FIFA_World_Cup", "Copa_America"]:
    go(f"{JZ}/master/data/match_results_cups/{nm}.rds", "cups probe", "", "", "fbref_cup_results_rds", "FBref (Sports Reference)", JZ, LIC_JZ)
for lg in ["EPL", "La_liga", "Bundesliga", "Serie_A", "Ligue_1", "RFPL"]:
    for pat in ["{}_shots.rds", "{}_shot_locations.rds", "{}.rds"]:
        pass
for nm in ["EPL_shots.rds", "EPL_shot_locations.rds", "EPL_2025_shots.rds", "epl_shots.rds", "EPL_understat_shots.rds"]:
    go(f"{JZ}/master/data/understat_shots/{nm}", "understat probe", "", "", "understat_shots_rds", "Understat", JZ, LIC_JZ)
# football-data.co.uk-derived match stats (shots, corners, cards, fouls) via xgabora: whitelisted raw columns only
XG = "xgabora/Club-Football-Match-Data-2000-2025"
for nm in ["Matches.csv", "MATCHES.csv", "matches.csv"]:
    st = go(f"{XG}/main/{nm}", "Big5+Ligue1+N1+P1+E1+USA+BRA (football-data.co.uk divisions)", "FD", "2000-2026 incl 2025-26, 2026-27", "fd_matches_csv_whitelisted", "football-data.co.uk (J. Buchdahl)", XG, "not stated in README fetched; check repo", whitelist(XG_KEEP))
    if st == 200: break
# footballcsv cache of football-data.co.uk (existence probe; whitelisted)
FC = "footballcsv/cache.footballdata"
for s in ["2025-26", "2024-25"]:
    for lg in ["fr.1", "nl.1", "pt.1", "eng.2", "eng.1"]:
        go(f"{FC}/master/{s}/{lg}.csv", "cache probe", lg, s, "fd_cache_csv_whitelisted", "football-data.co.uk (J. Buchdahl)", FC, "public domain per football.db project (verify in repo)", whitelist(FD_KEEP))
for lg in ["usa", "us.1", "br.1", "bra"]:
    go(f"{FC}/master/{lg}.csv", "cache probe", lg, "all", "fd_cache_csv_whitelisted", "football-data.co.uk (J. Buchdahl)", FC, "verify in repo", whitelist(FD_KEEP))
print("DONE", flush=True)
