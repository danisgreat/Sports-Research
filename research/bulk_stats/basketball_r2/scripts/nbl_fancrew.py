"""NBL 2021-22..2026-27 from www.fancrew.com.au (season pages -> game pages). Resumable. Drops fantasy fields by name."""
import re, sys, time
from datetime import date
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher, HostStopped, Refused
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=2.0)
SEASONS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
CUTOFF = date(2026, 12, 5)

def sanitize(b):
    # rule 4: remove SuperCoach fantasy score ("sc") and player "ratings" by field name, values unseen
    b = re.sub(rb'(\\?"sc\\?":)-?[0-9.]+', rb'\1null', b)
    b = re.sub(rb'(\\?"ratings\\?":)\{[^{}]*\}', rb'\1null', b)
    return b

def season_of(d):
    return f"{d.year}-{str(d.year+1)[2:]}" if d.month >= 8 else f"{d.year-1}-{str(d.year)[2:]}"

games = []
for s in SEASONS:
    st, body = F.get(f"https://www.fancrew.com.au/seasons/{s}", f"nbl_fancrew/seasons/{s}.html", sanitize=sanitize)
    hrefs = sorted(set(re.findall(r'href="(/games/[^"?]+)"', body.decode("utf-8", "replace"))))
    n = 0
    for h in hrefs:
        m = re.search(r'-(\d\d)-(\d\d)-(\d{4})$', h)
        if not m: continue
        d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if season_of(d) != s or d > CUTOFF: continue
        games.append((s, h)); n += 1
    print(s, "games", n, flush=True)

for i, (s, h) in enumerate(games):
    url = "https://www.fancrew.com.au" + h
    try:
        st, body = F.get(url, f"nbl_fancrew/games/{s}/{h.split('/')[-1]}.html", sanitize=sanitize)
    except HostStopped as e:
        print("STOP", e, flush=True); break
    except Refused as e:
        print("REFUSED", e, flush=True); continue
    except Exception as e:
        print("ERR", type(e).__name__, e, url, flush=True); time.sleep(5); continue
    if i % 25 == 0: print(i, len(games), st, url, flush=True)
print("DONE", flush=True)
