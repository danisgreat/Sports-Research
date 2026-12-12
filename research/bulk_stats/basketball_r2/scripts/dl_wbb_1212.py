"""NCAA women's D-I basketball: sportsdataverse/wehoop-wbb-data (ESPN-derived), raw.githubusercontent.com (robots NO_RULES_FILE for the full URL).
Licence file of the repo (read 12 Dec 2026): CC BY 4.0 (LICENSE). source_type=workaround (original provider ESPN; espn.com is BLOCKED/RULES_UNKNOWN for scripts).
Parquet as published; columns whose NAME looks like odds/betting/fantasy are dropped before storage. Resumable."""
import sys, os, io, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
import pyarrow.parquet as pq
BAD = re.compile(r"odds|spread|moneyline|over_?under|betting|fantasy|wager|ticket|favorite|prob_win|win_prob|win_?probability|price", re.I)
def sanitize(body):
    try: pf = pq.ParquetFile(io.BytesIO(body))
    except Exception: return body
    names = pf.schema_arrow.names; keep = [n for n in names if not BAD.search(n)]
    if len(keep) == len(names): return body
    out = io.BytesIO(); pq.write_table(pq.read_table(io.BytesIO(body), columns=keep), out, compression="zstd"); return out.getvalue()
F = gapx.Fetcher("basketball_r2", "wbb_1212", delay=2.5, source_type="workaround", transform=sanitize)
def log(*a): print(*a, flush=True)
BASE = "https://raw.githubusercontent.com/sportsdataverse/wehoop-wbb-data/main/"
try:
    for f in ("LICENSE", "README.md"): F.get(BASE + f)
    sets = [("schedules", "wbb_schedule_{s}"), ("team_box", "team_box_{s}"), ("player_box", "player_box_{s}"), ("officials", "officials_{s}"),
            ("game_rosters", "game_rosters_{s}"), ("rosters", "rosters_{s}"), ("standings", "standings_{s}"),
            ("pbp", "play_by_play_{s}"), ("shots", "shots_{s}"), ("player_season_stats", "player_season_stats_{s}"), ("team_season_stats", "team_season_stats_{s}")]
    for tier in (sets[:7], sets[7:9], sets[9:]):
        for s in (2026, 2027, 2025, 2024, 2023, 2022, 2021):
            for d, stem in tier:
                name = stem.format(s=s)
                st, body, _ = F.get(f"{BASE}wbb/{d}/parquet/{name}.parquet")
                log(s, d, st, len(body) if body else 0)
except gapx.HostStopped as e: log("HOST STOPPED", e)
except gapx.Refused as e: log("REFUSED", e)
log("finished")
