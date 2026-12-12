#!/usr/bin/env python3
"""daviscup.com / billiejeankingcup.com / unitedcup.com public pages (robots ALLOWED per exact path). Pages are Next.js shells:
they carry team nominations (players per team) but tie scores/rubbers load client-side from a host not on the allowed list,
so only nominations are in the raw pages. Raw saved, nothing parsed. 2026 and 2025 stages only."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gap_common"))
from gapfetch import Gap
ROOT = os.path.join(HERE, "..", "official_1210")
g = Gap(ROOT, delay=2.5); g.stopfile = os.path.join(ROOT, "..", "STOPPED_HOSTS.txt"); g.stopped_hosts.add("www.wtatennis.com")
urls = []
for y in (2026, 2025):
    for s in ("finals", "qualifiers", "world-group-i", "world-group-ii", "group-iii", "group-iv", "group-v"):
        urls.append(f"https://www.daviscup.com/en/draws-results/{y}/{s}")
    for s in ("finals", "play-offs", "qualifiers", "group-i", "group-ii"):
        urls.append(f"https://www.billiejeankingcup.com/en/draws-results/{y}/{s}")
urls += ["https://www.unitedcup.com/en/scores/champions", "https://www.unitedcup.com/en/scores/teams", "https://www.unitedcup.com/en/scores/group-standings"]
for u in urls:
    if u in g.f.done or g.f.status.get(u) in ("404", "400"): continue
    st, b = g.get(u); print(u, st, len(b), flush=True)
    if st is None and b in (b"STOPPED", b"STOPPED_HOST", b"CHALLENGE"): print("host stopped", flush=True)
