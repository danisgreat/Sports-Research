"""en.wikipedia.org /wiki/ season pages for 10 competitions, 2021-22..2026-27, plus linked stage articles. Resumable."""
import re, sys, time, urllib.parse, json, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher, HostStopped, Refused
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=3.0)
COMP = {
 "EL":  (["{S}_EuroLeague"], r"EuroLeague"),
 "EC":  (["{S}_EuroCup_Basketball"], r"EuroCup_Basketball"),
 "NBL": (["{S}_NBL_season"], r"NBL_(season|finals|Finals)"),
 "ACB": (["{S}_ACB_season", "{S}_Liga_ACB_season"], r"ACB"),
 "BSL": (["{S}_Basketbol_Süper_Ligi", "{S}_Basketbol_Süper_Ligi_season"], r"Basketbol_Süper_Ligi"),
 "LBA": (["{S}_LBA_season", "{S}_Lega_Basket_Serie_A"], r"(LBA|Lega_Basket_Serie_A)"),
 "BBL": (["{S}_Basketball_Bundesliga", "{S}_Basketball_Bundesliga_season"], r"Basketball_Bundesliga"),
 "LNB": (["{S}_LNB_Pro_A_season", "{S}_LNB_Élite_season", "{S}_Betclic_Élite_season", "{S}_LNB_Pro_A"], r"(Pro_A|lite)"),
 "CBA": (["{S}_CBA_season", "{S}_Chinese_Basketball_Association_season"], r"(CBA|Chinese_Basketball_Association)"),
 "BCL": (["{S}_Basketball_Champions_League"], r"Basketball_Champions_League"),
}
STAGE = re.compile(r"(regular_season|[Pp]lay-?[Oo]ffs|[Pp]lay-[Ii]n|Final_Four|Top_16|Round_of_16|[Gg]roup|[Qq]uarter|[Ff]inals|[Qq]ualif|[Ss]eason|Champions_League|EuroCup_Basketball|EuroLeague|Bundesliga|Süper_Ligi)")
seasons = [f"{y}–{str(y+1)[2:]}" for y in range(2021, 2027)]
out = open(os.path.join(D, "wiki_pages.tsv"), "a")
seen = set()
def get(title, comp, season, kind):
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title, safe="()_,'!-")
    if url in seen: return None
    seen.add(url)
    st, body = F.get(url, "wikipedia/" + comp + "/" + re.sub(r"[^A-Za-z0-9_.-]", "_", title)[:150] + ".html")
    out.write(f"{comp}\t{season}\t{kind}\t{st}\t{url}\n"); out.flush()
    print(st, comp, season, kind, title, flush=True)
    return body if st == 200 else None
try:
    for comp, (names, key) in COMP.items():
        for S in seasons:
            endy = "20" + S[-2:]
            body = None
            for n in names:
                body = get(n.format(S=S), comp, S, "main")
                if body: break
            if not body: continue
            t = body.decode("utf-8", "replace")
            links = set()
            for h in re.findall(r'href="(?:https://en\.wikipedia\.org/wiki/|\./|/wiki/)([^"#?]+)"', t):
                h = urllib.parse.unquote(h)
                if not (h.startswith(S + "_") or h.startswith(endy + "_")): continue
                if not re.search(key, h) or ":" in h: continue
                if "awards" in h.lower() or "transactions" in h.lower() or "draft" in h.lower(): continue
                links.add(h)
            for h in sorted(links):
                get(h, comp, S, "stage")
except HostStopped as e:
    print("STOP", e, flush=True)
print("DONE", flush=True)
