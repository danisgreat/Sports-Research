import sys, re, urllib.parse, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher, HostStopped
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=3.0)
out = open(os.path.join(D, "wiki_pages.tsv"), "a")
T = []
for y in range(2021, 2027):
    S = f"{y}–{str(y+1)[2:]}"; E = str(y + 1)
    T += [("LNB", S, f"{S}_Pro_A_season")]
    T += [("BCL", S, f"{S}_Basketball_Champions_League_{x}") for x in ("regular_season", "Regular_Season", "Play-ins", "play-ins", "Round_of_16", "round_of_16", "qualifying_rounds")]
    T += [("EC", S, f"{S}_EuroCup_Basketball_{x}") for x in ("regular_season", "Regular_Season")]
    T += [("EL", S, f"{E}_EuroLeague_Play-In"), ("EL", S, f"{E}_EuroLeague_Play-in")]
    T += [("LBA", S, f"{E}_LBA_Playoffs"), ("LBA", S, f"{E}_LBA_playoffs"), ("ACB", S, f"{E}_ACB_Playoffs"), ("BSL", S, f"{E}_Basketbol_Süper_Ligi_Playoffs"),
          ("BBL", S, f"{E}_Basketball_Bundesliga_Playoffs"), ("CBA", S, f"{E}_CBA_Playoffs"), ("NBL", S, f"{E}_NBL_Finals")]
done = set(l.split("\t")[4].strip() for l in open(os.path.join(D, "wiki_pages.tsv")))
try:
    for comp, S, title in T:
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title, safe="()_,'!-")
        if url in done: continue
        done.add(url)
        st, body = F.get(url, "wikipedia/" + comp + "/" + re.sub(r"[^A-Za-z0-9_.-]", "_", title)[:150] + ".html")
        kind = "main" if title.endswith("Pro_A_season") else "stage"
        out.write(f"{comp}\t{S}\t{kind}\t{st}\t{url}\n"); out.flush(); print(st, title, flush=True)
except HostStopped as e:
    print("STOP", e)
print("DONE")
