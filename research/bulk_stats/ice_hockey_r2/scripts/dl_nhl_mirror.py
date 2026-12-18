"""WORKAROUND (RULES_v2 owner amendment): NHL API hosts (api-web.nhle.com, api.nhle.com) are BLOCKED for AI agents, so the public mirror
sportsdataverse/fastRhockey-nhl-data (original provider: NHL; built from fastRhockey-nhl-raw) is read as committed files from raw.githubusercontent.com
(audit script=NO_RULES_FILE). Parquet as published; any column whose NAME looks like odds/betting/fantasy is dropped by name before storage.
Index: data/WORKAROUND_FILES.csv (source_type=workaround). Resumable via RECEIPTS.csv; the in-season file set (season key 2027 = 2026-27) is re-read once per run
when env REFRESH=1 (old copy renamed *.prev_<date>)."""
import os, sys, io, re, csv, gzip, shutil, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch
from fetch import get, cached, Stop, ROOT, raw_name
import pyarrow.parquet as pq
fetch.DELAY["raw.githubusercontent.com"] = 2.5
BASE = "https://raw.githubusercontent.com/sportsdataverse/fastRhockey-nhl-data/main/nhl"
BAD = re.compile(r"odds|spread|moneyline|over_?under|betting|fantasy|wager|ticket_price|favorite|win_prob", re.I)
DATASETS = [("schedules", "nhl_schedule_{s}"), ("game_info", "game_info_{s}"), ("linescore", "linescore_{s}"), ("team_box", "team_box_{s}"),
            ("skater_box", "skater_box_{s}"), ("goalie_box", "goalie_box_{s}"), ("player_box", "player_box_{s}"), ("game_rosters", "game_rosters_{s}"),
            ("officials", "officials_{s}"), ("penalties", "penalties_{s}"), ("scoring", "scoring_{s}"), ("scratches", "scratches_{s}"),
            ("three_stars", "three_stars_{s}"), ("shots_by_period", "shots_by_period_{s}"), ("rosters", "rosters_{s}"),
            ("pbp_lite", "play_by_play_lite_{s}"), ("pbp", "play_by_play_{s}"), ("shifts", "shifts_{s}")]
SEASONS = [2027, 2026, 2025, 2024, 2023, 2022]   # key = year the season ends
dropped_log = {}
def scrub(b):
    try:
        pf = pq.ParquetFile(io.BytesIO(b)); names = pf.schema_arrow.names
    except Exception: return b
    keep = [n for n in names if not BAD.search(n)]
    if len(keep) == len(names): return b
    dropped_log["last"] = [n for n in names if BAD.search(n)]
    t = pq.read_table(io.BytesIO(b), columns=keep); out = io.BytesIO(); pq.write_table(t, out, compression="zstd"); return out.getvalue()
idx = os.path.join(ROOT, "data", "WORKAROUND_FILES.csv")
if not os.path.exists(idx):
    csv.writer(open(idx, "w", newline="")).writerow(["source_type", "original_provider", "mirror_repo", "mirror_url", "what", "retrieved_at", "commit", "licence", "dropped_columns", "raw_path", "http_status"])
refresh = os.environ.get("REFRESH") == "1"
stamp = time.strftime("%Y%m%d")
try:
    for s in SEASONS:
        for d, stem in DATASETS:
            url = f"{BASE}/{d}/parquet/{stem.format(s=s)}.parquet"
            if refresh and s == 2027:
                rp = os.path.join(ROOT, raw_name(url))
                if os.path.exists(rp) and not os.path.exists(rp + f".prev_{stamp}"): shutil.copy2(rp, rp + f".prev_{stamp}")
                dropped_log.pop("last", None)
                st, body = get(url, scrub=scrub)
            else:
                if cached(url) is not None: continue
                dropped_log.pop("last", None)
                st, body = get(url, scrub=scrub)
            print(s, d, st, len(body), flush=True)
            csv.writer(open(idx, "a", newline="")).writerow(["workaround", "NHL (api-web.nhle.com) via fastRhockey", "sportsdataverse/fastRhockey-nhl-data", url, f"NHL {d}", time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()), "branch main (commit id not exposed by raw host)", "see repo LICENSE (sportsdataverse); provider terms not covered", ";".join(dropped_log.get("last", [])), raw_name(url), st])
except Stop as e:
    print("STOP", e, flush=True); sys.exit(3)
print("DONE", flush=True)
