"""12 Dec 2026 WORKAROUND (source_type=workaround; original provider NHL api-web.nhle.com is BLOCKED for AI agents): season key 2021 (= 2020-21,
games 2021-01-13 .. 2021-07-07) of sportsdataverse/fastRhockey-nhl-data, same datasets as dl_nhl_mirror.py (which covered keys 2022-2027).
Odds/betting/fantasy-like column names dropped by name before storage. Licence read from the repo's LICENSE file (fetched below)."""
import sys, os, io, re, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
import pyarrow.parquet as pq
BAD = re.compile(r"odds|spread|moneyline|over_?under|betting|fantasy|wager|ticket_price|favorite|win_prob", re.I)
dropped = {}
def scrub(b):
    try: pf = pq.ParquetFile(io.BytesIO(b)); names = pf.schema_arrow.names
    except Exception: return b
    keep = [n for n in names if not BAD.search(n)]
    if len(keep) == len(names): return b
    dropped["cols"] = [n for n in names if BAD.search(n)]
    t = pq.read_table(io.BytesIO(b), columns=keep); out = io.BytesIO(); pq.write_table(t, out, compression="zstd"); return out.getvalue()
F = gapx.Fetcher("ice_hockey_r2", "nhl_mirror_2021_1212", delay=2.5, source_type="workaround", transform=scrub)
FL = gapx.Fetcher("ice_hockey_r2", "nhl_mirror_2021_licence", delay=2.5, source_type="workaround"); FL.last = F.last
BASE = "https://raw.githubusercontent.com/sportsdataverse/fastRhockey-nhl-data/main"
DATASETS = [("schedules", "nhl_schedule_{s}"), ("game_info", "game_info_{s}"), ("linescore", "linescore_{s}"), ("team_box", "team_box_{s}"),
            ("skater_box", "skater_box_{s}"), ("goalie_box", "goalie_box_{s}"), ("game_rosters", "game_rosters_{s}"), ("officials", "officials_{s}"),
            ("penalties", "penalties_{s}"), ("scoring", "scoring_{s}"), ("scratches", "scratches_{s}"), ("three_stars", "three_stars_{s}"),
            ("shots_by_period", "shots_by_period_{s}"), ("rosters", "rosters_{s}"), ("pbp_lite", "play_by_play_lite_{s}"), ("shifts", "shifts_{s}")]
try:
    for lic in ("LICENSE", "LICENSE.md"):
        st, b, _ = FL.get(f"{BASE}/{lic}")
        print("licence", lic, st, b[:120].replace(b"\n", b" "), flush=True)
    for d, stem in DATASETS:
        st, b, _ = F.get(f"{BASE}/nhl/{d}/parquet/{stem.format(s=2021)}.parquet")
        print(d, st, len(b), dropped.pop("cols", ""), flush=True)
except (gapx.HostStopped, gapx.Refused) as e:
    print("STOP", e); sys.exit(3)
print("ALL DONE")
