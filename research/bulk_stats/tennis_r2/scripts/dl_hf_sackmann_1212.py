"""WORKAROUND mirror: Hugging Face dataset Aneeshers/tennis-sackmann-archive (robots Allow /, audit ALLOWED; licence CC BY-NC-SA 4.0, LICENSE file
and README read 12 Dec 2026), archive of Jeff Sackmann's tennis_atp / tennis_wta / tennis_slam_pointbypoint. Original repos return 404 on
raw.githubusercontent.com (re-probed 12 Dec). source_type=workaround; provider Jeff Sackmann / Tennis Abstract."""
import sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "hf_sackmann_1212", delay=2.2, source_type="workaround")
H = "https://huggingface.co/datasets/Aneeshers/tennis-sackmann-archive/resolve/main/"
files = ["LICENSE", "README.md", "atp/UPSTREAM_README.md", "wta/UPSTREAM_README.md", "slam_pointbypoint/UPSTREAM_README.md",
         "slam_pointbypoint/data_dictionary.txt", "atp/matches_data_dictionary.txt", "atp/atp_players.csv", "wta/wta_players.csv"]
for y in range(2026, 2020, -1):
    files += [f"atp/atp_matches_{y}.csv", f"wta/wta_matches_{y}.csv", f"atp/atp_matches_qual_chall_{y}.csv",
              f"atp/atp_matches_futures_{y}.csv", f"wta/wta_matches_qual_itf_{y}.csv"]
slam = {2021: ["ausopen", "frenchopen", "usopen", "wimbledon"], 2022: ["usopen", "wimbledon"], 2023: ["usopen", "wimbledon"], 2024: ["usopen", "wimbledon"]}
for y in (2024, 2023, 2022, 2021):
    for s in slam[y]:
        for kind in ("matches", "points"):
            for suf in ("", "-doubles", "-mixed"):
                if y == 2024 and s == "wimbledon" and suf: continue
                if y == 2022 and s == "usopen" and False: pass
                files.append(f"slam_pointbypoint/{y}-{s}-{kind}{suf}.csv")
try:
    for f in files:
        try:
            st, b, _ = F.get(H + f)
        except gapx.Refused as e:
            print("REFUSED", f, e); continue
        print(time.strftime("%H:%M:%S"), f, st, len(b), flush=True)
except gapx.HostStopped as e:
    print("STOP", repr(e))
print("finished")
