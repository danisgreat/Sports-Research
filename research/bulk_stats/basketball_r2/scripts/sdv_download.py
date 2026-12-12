"""Download ESPN-derived open datasets (sportsdataverse repos) from raw.githubusercontent.com. Resumable via RECEIPTS.csv.
Parquet files as published; any column whose NAME looks like odds/betting/fantasy is dropped by name before storage (RULES_v2 rule 4)."""
import io, re, sys, os, time
import pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(__file__))
from fetchlib2 import Fetcher, HostStopped, Refused
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(BASE, delay=2.5)
BAD = re.compile(r"odds|spread|moneyline|over_?under|betting|fantasy|wager|ticket_price|favorite|\bprob_win|win_prob", re.I)

def sanitize(body):
    try:
        pf = pq.ParquetFile(io.BytesIO(body))
    except Exception:
        return body
    names = pf.schema_arrow.names
    keep = [n for n in names if not BAD.search(n)]
    if len(keep) == len(names):
        return body
    t = pq.read_table(io.BytesIO(body), columns=keep)
    out = io.BytesIO(); pq.write_table(t, out, compression="zstd")
    return out.getvalue()

LEAGUES = [
 # (competition, repo, folder, seasons)  ESPN season = year the season ends
 ("NBA", "hoopR-nba-data", "nba", [2026, 2027, 2025, 2024, 2023, 2022, 2021]),
 ("WNBA", "wehoop-wnba-data", "wnba", [2026, 2025, 2024, 2023, 2022, 2021]),
 ("NCAA D-I men", "hoopR-mbb-data", "mbb", [2026, 2027, 2025, 2024, 2023, 2022, 2021]),
]
# (dataset folder, file stem, schedule stem override)
DATASETS = [("schedules", "{lg}_schedule_{s}"), ("team_box", "team_box_{s}"), ("player_box", "player_box_{s}"),
            ("officials", "officials_{s}"), ("game_rosters", "game_rosters_{s}"), ("rosters", "rosters_{s}"),
            ("standings", "standings_{s}"), ("pbp", "play_by_play_{s}"), ("shots", "shots_{s}"),
            ("player_season_stats", "player_season_stats_{s}"), ("team_season_stats", "team_season_stats_{s}")]
ORDER = [("main", ["schedules", "team_box", "player_box", "officials", "game_rosters", "rosters", "standings"]),
         ("pbp", ["pbp", "shots"]), ("season", ["player_season_stats", "team_season_stats"])]
stem = dict(DATASETS)
def run():
    for tier, dsets in ORDER:
        for comp, repo, folder, seasons in LEAGUES:
            for s in seasons:
                for d in dsets:
                    name = stem[d].format(lg=folder, s=s)
                    url = f"https://raw.githubusercontent.com/sportsdataverse/{repo}/main/{folder}/{d}/parquet/{name}.parquet"
                    try:
                        st, body = F.get(url, f"sdv/{folder}/{d}/{name}.parquet", sanitize=sanitize)
                        print(comp, s, d, st, len(body) if body else 0, flush=True)
                    except HostStopped as e:
                        print("HOST STOPPED", e, flush=True); sys.exit(3)
                    except Refused as e:
                        print("REFUSED", e, flush=True); sys.exit(4)
                    except Exception as e:
                        print("ERR", url, repr(e), flush=True); time.sleep(10)
if __name__ == "__main__":
    run(); print("DONE", flush=True)
