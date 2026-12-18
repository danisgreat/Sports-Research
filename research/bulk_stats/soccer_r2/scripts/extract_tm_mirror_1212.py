"""Offline extractor: Transfermarkt open dataset mirror (dcaribou/transfermarkt-datasets, CC0-1.0 repo licence) -> data/tm_*.csv.gz.
Reads raw/tm_mirror (double-gzipped CSV files as saved by gapx). Keeps rows dated 2021-01-01 .. 2026-12-09 (mirror ends 2026-07-06).
NOT stored: clubs.csv / players.csv / player_valuations.csv (market values) were never downloaded; no price/odds/valuation columns exist in the
tables used. Adds provenance: source_file (mirror URL), source_game_url (as given), retrieved_at, source_type=workaround,
original_provider=Transfermarkt, mirror_repo. Files split in parts so every file < 36 MB."""
import gzip, io, os, sys, csv
import pandas as pd
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
RAW = D + "/raw/tm_mirror"; OUT = D + "/data"
R2 = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/"
rec = {r["url"]: r["retrieved_at"] for r in csv.DictReader(open(RAW + "/RECEIPTS.csv")) if r["http_status"] == "200"}
def rd(name):
    b = gzip.open(f"{RAW}/pub-e682421888d945d684bcae8890b0ec20.r2.dev_data_{name}.gz").read()
    try: b = gzip.decompress(b)
    except Exception: pass
    return pd.read_csv(io.BytesIO(b), low_memory=False, dtype=str, keep_default_na=False, na_values=[""])
CUT = "2026-12-09"; START = "2021-01-01"
STD = {"ES1": "ESP-LL", "IT1": "ITA-SA", "L1": "GER-BL", "BE1": "BEL-1", "SC1": "SCO-1", "TR1": "TUR-1", "GR1": "GRE-1", "NL1": "NED-ED",
       "PO1": "POR-PL", "GB1": "ENG-PL", "FR1": "FRA-L1", "DFB": "GER-CUP", "CDR": "ESP-CUP", "CIT": "ITA-CI", "FAC": "ENG-FAC", "SFA": "SCO-CUP"}
comp = rd("competitions.csv.gz")
comp = comp[["competition_id", "name", "type", "country_name", "confederation"]].rename(columns={"name": "competition_name", "type": "competition_type_tm"})
comp["std_competition_proposed"] = comp.competition_id.map(STD)
comp["source_file"] = R2 + "competitions.csv.gz"; comp["retrieved_at"] = rec[R2 + "competitions.csv.gz"]
comp.to_csv(f"{OUT}/tm_competitions_1212.csv", index=False)
def prov(df, fname, url_col=None):
    df["source_file"] = R2 + fname; df["retrieved_at"] = rec[R2 + fname]
    df["source_type"] = "workaround"; df["original_provider"] = "Transfermarkt"; df["mirror_repo"] = "dcaribou/transfermarkt-datasets (CC0-1.0)"
    return df
def write_parts(df, base, max_rows):
    n = 0
    for i in range(0, len(df), max_rows):
        n += 1
        p = f"{OUT}/{base}_part{n:02d}.csv.gz"
        df.iloc[i:i + max_rows].to_csv(p, index=False, compression="gzip")
        print(p, os.path.getsize(p), len(df.iloc[i:i + max_rows]))
g = rd("games.csv.gz"); g = g[(g.date >= START) & (g.date <= CUT)].copy()
g = g.rename(columns={"url": "source_game_url", "season": "tm_season_start_year"}).merge(comp[["competition_id", "competition_name", "std_competition_proposed"]], on="competition_id", how="left")
g = prov(g, "games.csv.gz"); g.sort_values(["date", "game_id"]).to_csv(f"{OUT}/tm_games_1212.csv.gz", index=False, compression="gzip")
print("games", len(g), os.path.getsize(f"{OUT}/tm_games_1212.csv.gz"))
a = rd("appearances.csv.gz"); a = a[(a.date >= START) & (a.date <= CUT)].copy()
a = prov(a.sort_values(["date", "game_id", "player_club_id"]), "appearances.csv.gz")
write_parts(a, "tm_appearances_1212", 450000)
e = rd("game_events.csv.gz"); e = e[(e.date >= START) & (e.date <= CUT)].copy()
e = prov(e.sort_values(["date", "game_id", "minute"]), "game_events.csv.gz")
write_parts(e, "tm_game_events_1212", 600000)
l = rd("game_lineups.csv.gz"); l = l[(l.date >= START) & (l.date <= CUT)].copy()
l = prov(l.sort_values(["date", "game_id", "club_id"]), "game_lineups.csv.gz")
write_parts(l, "tm_game_lineups_1212", 450000)
