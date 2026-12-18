"""Second workaround pass (name discovery for the football-data.co.uk-derived xgabora repo, schochastics, etc.)."""
import os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tgt_mirror.py")).read().split("# ---MAIN---")[0]
exec(compile(src, "tgt_mirror_head", "exec"))
XGS = "football-data.co.uk (J. Buchdahl); Elo columns dropped"
for repo in ["xgabora/Club-Football-Match-Data", "xgabora/Club-Football-Match-Data-2000-2025"]:
    for br in ["main"]:
        for nm in ["Matches.csv", "data/Matches.csv", "Data/Matches.csv", "dataset/Matches.csv", "Matches/Matches.csv"]:
            st = go(f"{repo}/{br}/{nm}", "football-data.co.uk divisions (E1 F1 N1 P1 USA BRA + Big5)", "FD", "2000-2026", "fd_matches_csv_whitelisted", XGS, repo, "not stated in README; check repo", whitelist(XG_KEEP))
            if st == 200: break
        else: continue
        break
    else: continue
    break
for nm in ["LICENSE", "LICENSE.md"]:
    go(f"xgabora/Club-Football-Match-Data-2000-2025/main/{nm}", "licence", "", "", "licence", "", "xgabora/Club-Football-Match-Data-2000-2025", "")
print("DONE", flush=True)
