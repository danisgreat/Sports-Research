"""12 Dec 2026 gap fill (offline): NCAA women's D-I basketball, seasons 2021-2027 (season = end year; 2027 = 2026-27 to 9 Dec 2026).
Source: sportsdataverse/wehoop-wbb-data (ESPN data republished; raw.githubusercontent.com), source_type=workaround, original_provider ESPN,
licence CC BY 4.0 (repo LICENSE read 12 Dec 2026; raw/wbb_1212 ... LICENSE.clean.gz). Raw: raw/wbb_1212 (dl_wbb_1212.py).
Tables (new, data/sdv_wbb_*): schedules, team_box, player_box, game_rosters, officials, standings, team_season_stats, player_season_stats, rosters, plays.
Values as published; ids kept. Dropped by name: banned (odds/fantasy/prediction/price ...) columns and display-only columns (logo, colour, headshot, href).
Rows of games dated after 2026-12-09 are dropped. The package's computed pbp columns are not tabled (only the ESPN play fields, same core list as sdv_nba_plays).
Shots (a subset of plays with coordinates) are kept in raw only.
Run: python3 -I scripts/extract_gap1212_wbb.py [table names]"""
import csv, glob, gzip, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import arrow_to_tables, load_receipts, CUTOFF
import pyarrow.parquet as pq
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWD = os.path.join(ROOT, "raw", "wbb_1212"); DATA = os.path.join(ROOT, "data")
REC = load_receipts(RAWD)
ONLY = sys.argv[1:]
DISPLAY = re.compile(r"logo|color|colour|headshot|href", re.I)
PBP_CORE = ["game_id", "season", "season_type", "game_date", "game_play_number", "id", "sequence_number", "period_number", "period_display_value",
            "clock_display_value", "wallclock", "type_id", "type_text", "type_abbreviation", "text", "short_description", "team_id", "scoring_play",
            "score_value", "shooting_play", "points_attempted", "away_score", "home_score", "athlete_id_1", "athlete_name_1", "athlete_id_2",
            "athlete_name_2", "athlete_id_3", "athlete_name_3", "coordinate_x_raw", "coordinate_y_raw", "home_team_id", "away_team_id"]
def files(d):
    out = []
    for p in sorted(glob.glob(os.path.join(RAWD, f"*wbb_{d}_parquet_*.parquet.clean.gz"))):
        if os.path.relpath(p, ROOT) not in REC: continue
        with gzip.open(p) as f:
            if f.read(4) != b"PAR1": continue
        out.append(p)
    return out
def prov(p):
    url, ts = REC.get(os.path.relpath(p, ROOT), ("", ""))
    return [("source_type", "workaround"), ("original_provider", "ESPN"), ("mirror_repo", "sportsdataverse/wehoop-wbb-data"),
            ("licence", "CC BY 4.0 (repo LICENSE)"), ("source_url", url), ("retrieved_at", ts)]
def cols_of(fs):
    cols = []
    for p in fs:
        for c in pq.ParquetFile(io.BytesIO(gzip.open(p).read())).schema_arrow.names:
            if c not in cols: cols.append(c)
    return cols
late, sched = set(), {}
for p in files("schedules"):
    t = pq.read_table(io.BytesIO(gzip.open(p).read()), use_threads=False).to_pydict()
    for i, g in enumerate(t["id"]):
        d = ""
        for c in ("date", "start_date", "game_date"):
            if c in t and t[c][i] not in (None, ""): d = str(t[c][i])[:10]; break
        (late.add(str(g)) if d > CUTOFF else sched.__setitem__(str(g), {k: t[k][i] for k in t}))
print("schedule games after cutoff dropped:", len(late))
for nm, d in (("sdv_wbb_schedules", "schedules"), ("sdv_wbb_team_box", "team_box"), ("sdv_wbb_player_box", "player_box"), ("sdv_wbb_game_rosters", "game_rosters"),
              ("sdv_wbb_officials", "officials"), ("sdv_wbb_standings", "standings"), ("sdv_wbb_team_season_stats", "team_season_stats"),
              ("sdv_wbb_player_season_stats", "player_season_stats"), ("sdv_wbb_rosters", "rosters"), ("sdv_wbb_plays", "pbp")):
    if ONLY and nm not in ONLY: continue
    fs = files(d)
    drop = [c for c in cols_of(fs) if DISPLAY.search(c)]
    w = arrow_to_tables(DATA, nm, fs, date_cols=("date", "start_date", "game_date"), extra_cols={p: prov(p) for p in fs},
                        keep_cols=PBP_CORE if d == "pbp" else None, drop_cols=drop,
                        drop_where=(("id" if d == "schedules" else "game_id"), late) if d not in ("standings", "team_season_stats", "player_season_stats", "rosters") else None)
    print(nm, w.rows)
