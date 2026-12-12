"""Offline extractor: FBref Big-5 player/team SEASON stats via the archived mirror JaseZiv/worldfootballR_data (workaround; no licence
file in the repo, repo archived; original provider FBref / Sports Reference). Reads raw/fbref_mirror/*.rds (gzip), writes
data/fbref_mirror_big5_<team|player>_<type>_1212.csv.gz for Season_End_Year >= 2021 (season = Aug..May ending that year; the mirror
stops at 2023 = 2022-23, partial for that season). Season-level (NOT per match). Provenance columns added. No odds/value columns exist."""
import gzip, glob, os, csv, tempfile, pyreadr, pandas as pd
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
rec = {r["url"]: r["retrieved_at"] for r in csv.DictReader(open(D + "/raw/fbref_mirror/RECEIPTS.csv")) if r["http_status"] == "200"}
tmp = tempfile.mkdtemp(dir="/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/w")
BASE = "https://raw.githubusercontent.com/JaseZiv/worldfootballR_data/master/data/fb_big5_advanced_season_stats/"
for f in sorted(glob.glob(D + "/raw/fbref_mirror/*.rds.gz")):
    name = os.path.basename(f).split("_advanced_season_stats_")[-1][:-len(".rds.gz")]   # big5_player_standard
    url = BASE + name + ".rds"
    p = os.path.join(tmp, name + ".rds"); open(p, "wb").write(gzip.open(f).read())
    df = list(pyreadr.read_r(p).values())[0]
    df = df[df.Season_End_Year >= 2021].copy()
    df["source_url"] = url; df["retrieved_at"] = rec.get(url, ""); df["source_type"] = "workaround"
    df["original_provider"] = "FBref (Sports Reference)"; df["mirror_repo"] = "JaseZiv/worldfootballR_data (archived; no licence file)"
    out = f"{D}/data/fbref_mirror_{name}_1212.csv.gz"
    df.to_csv(out, index=False, compression="gzip")
    print(name, len(df), sorted(df.Season_End_Year.unique()), os.path.getsize(out))
