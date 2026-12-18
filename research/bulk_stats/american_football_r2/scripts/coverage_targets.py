"""Writes COVERAGE_TARGETS.csv (counts of saved games per competition/season; no derived stats)."""
import csv, gzip, os, re, glob
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R1 = os.path.join(os.path.dirname(R), "american_football")
rows = []
def add(*a): rows.append(a)
# NFL games.csv (nflverse/nfldata)
nfl = {}
for r in csv.DictReader(open(os.path.join(R1, "data/games.csv"))):
    if r.get("home_score") not in ("", None): nfl[r["season"]] = nfl.get(r["season"], 0) + 1
for s in ("2026", "2025"):
    add("NFL", s if s == "2026" else "2025-26", "partial", nfl.get(s, 0), "nflverse/nfldata games.csv (scores, QBs, coaches, roof/weather, referee, stadium); Wikipedia team pages (schedule, attendance, rosters); Fox box scores by separate crawler",
        "no play-by-play or player game stats: nflverse release files live on github.com (RULES_UNKNOWN 403)", "Fox crawler owns box scores; PBP none permitted")
for s in ("2021", "2022", "2023", "2024"):
    add("NFL", s, "partial", nfl.get(s, 0), "nfldata games.csv + Wikipedia", "no PBP/player game stats (github.com releases refused)", "none")
# CFL
cfl = {}
for r in csv.DictReader(open(os.path.join(R, "data/cfl_games.csv"))): cfl[r["season"]] = cfl.get(r["season"], 0) + 1
for s in sorted(cfl, reverse=True):
    add("CFL", s, "partial", cfl[s], "Wikipedia team-season pages (final scores, venue, attendance); Grey Cup line score/stats/officials", "no box scores: cfl.ca/static.cfl.ca/api.cfl.ca/cfldb/TSN RULES_UNKNOWN or unreachable", "Fox crawler may carry CFL box scores")
# FBS from play-level files
for s in ("2026", "2025", "2024", "2023", "2022", "2021"):
    import io, pyarrow.parquet as pq
    p = os.path.join(R, f"raw/raw.githubusercontent.com_sportsdataverse_cfbfastR-cfb-data_main_cfb_team_box_parquet_team_box_{s}.parquet.gz")
    n = 0
    if os.path.exists(p):
        n = len(set(pq.read_table(io.BytesIO(gzip.open(p).read()), columns=["game_id"]).column("game_id").to_pylist()))
    pages = len([f for f in glob.glob(os.path.join(R, f"raw/en.wikipedia.org_wiki_{s}_*_football_team.gz"))])
    add("NCAA FBS", s if s == "2026" else s + ("-26" if s == "2025" else ""), "partial (workaround data present; completeness vs full slate not verified)" if n else "partial", n,
        f"source_type=workaround (original ESPN/CFBD blocked): sportsdataverse cfbfastR-cfb-data team/player box, drives, linescores, schedule, pbp parquet + cfbfastR-data play-level CSV; games = distinct game_id in team_box (includes FCS/other opponents); + {pages} Wikipedia FBS/FCS team-season pages saved",
        "no per-game team box score or final-score table from a permitted source other than Wikipedia team pages; ESPN/NCAA/CFBD/sports-reference RULES_UNKNOWN or BLOCKED", "parse step later; bowls/CFP pages saved")
for t, why in [("NCAA FCS", "Wikipedia FCS team-season pages (schedule/scores) only; no box-score source"),
               ("UFL", "Wikipedia UFL season pages 2024-2026 + 2024/2025 championship_game + 2026_United_Bowl pages"), ("ELF", "Wikipedia ELF season pages 2021-2025 (playoffs/final inline; no separate final pages exist) + 2026 successor-league pages (European Football Alliance / American Football League Europe)"),
               ("GFL", "Wikipedia 2020-2026_German_Football_League season pages (not '_season' titles), German_Football_League_2, GFL2, German_Bowl_XL-XLII; no pages for German Bowl XLIII+ or GFL2 seasons (404)"), ("X-League", "Wikipedia has NO X-League season articles (all titles 404): saved X-League_(Japan) overview, Japan_X_Bowl, Rice_Bowl, Koshien_Bowl, Tokyo_Bowl, Pearl/Green_Bowl, Asahi_Soft_Drink_Challengers, All_X-League_Team, defunct franchises; Rice Bowl 71st+ pages 404"),
               ("LFA", "Wikipedia LFA season pages 2021-2024, 2026; no 2025_LFA_season article (404; Wikipedia list skips 2025); Tazon_Mexico, Continental_Football_League_(2026)"), ("IFAF World Championship", "Wikipedia 2025_IFAF_World_Championship, 2023_IFAF_World_Championship, IFAF_World_Championship, Women's, Junior, Flag, regional pages; no 2021 edition page (404)")]:
    add(t, "2021-2026", "see README_TARGETS", "", why, "official league sites RULES_UNKNOWN / unreachable", "")
with open(os.path.join(R, "COVERAGE_TARGETS.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]); w.writerows(rows)
print(len(rows), "rows")
