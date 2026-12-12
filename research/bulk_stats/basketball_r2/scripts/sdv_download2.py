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

SEASONS = [2026, 2027, 2025, 2024, 2023, 2022, 2021]
JOBS = []
# NBA Stats-derived mirror (original provider NBA Stats): lineups + schedules
for s in SEASONS:
    JOBS.append(("NBA (NBA Stats mirror)", s, "hoopR-nba-data".replace("hoopR-nba-data","hoopR-nba-stats-data"), "nba_stats/schedules/parquet/nba_schedule_%d.parquet" % s, "nbastats/schedules/nba_schedule_%d.parquet" % s))
for s in SEASONS:
    JOBS.append(("NBA (NBA Stats mirror)", s, "hoopR-nba-stats-data", "nba_stats/lineups/parquet/lineups_%d.parquet" % s, "nbastats/lineups/lineups_%d.parquet" % s))
# NCAA men D-I, stats.ncaa.org-derived mirror
for d in ["schedule", "team_box", "player_box", "rosters", "pbp", "shots", "lineups"]:
    for s in SEASONS:
        JOBS.append(("NCAA D-I men (stats.ncaa.org mirror)", s, "ncaa-mbb-hoops-data", "mbb/%s/parquet/ncaa_mbb_%s_%d.parquet" % (d, d, s), "ncaa_mbb/%s/ncaa_mbb_%s_%d.parquet" % (d, d, s)))
def run():
    for comp, s, repo, path, rawname in JOBS:
        url = f"https://raw.githubusercontent.com/sportsdataverse/{repo}/main/{path}"
        try:
            st, body = F.get(url, "sdv/" + rawname, sanitize=sanitize)
            print(comp, s, path, st, len(body) if body else 0, flush=True)
        except HostStopped as e:
            print("HOST STOPPED", e, flush=True); sys.exit(3)
        except Refused as e:
            print("REFUSED", e, flush=True); sys.exit(4)
        except Exception as e:
            print("ERR", url, repr(e), flush=True); time.sleep(10)
if __name__ == "__main__":
    run(); print("DONE", flush=True)
