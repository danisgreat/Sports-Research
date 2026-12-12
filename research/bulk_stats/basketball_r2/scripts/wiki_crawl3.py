import sys, re, urllib.parse, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher, HostStopped
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=3.0)
out = open(os.path.join(D, "wiki_pages.tsv"), "a")
T = [("NBL", "2021–22", "2021–22_NBL_regular_season"), ("LBA", "2021–22", "2021–22_LBA_regular_season"),
     ("LNB", "2021–22", "2021–22_Pro_A_regular_season"), ("LNB", "2022–23", "2022–23_Pro_A_regular_season"),
     ("CBA", "2022–23", "2022–23_CBA_regular_season"), ("CBA", "2023–24", "2023–24_CBA_season")]
done = set(l.split("\t")[4].strip() for l in open(os.path.join(D, "wiki_pages.tsv")))
for comp, S, title in T:
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title, safe="()_,'!-")
    if url in done: continue
    st, body = F.get(url, "wikipedia/" + comp + "/" + re.sub(r"[^A-Za-z0-9_.-]", "_", title)[:150] + ".html")
    out.write(f"{comp}\t{S}\tstage\t{st}\t{url}\n"); out.flush(); print(st, title, flush=True)
