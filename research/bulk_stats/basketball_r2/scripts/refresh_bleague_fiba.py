"""10 Dec 2026 refresh (original sources, www.bleague.jp and www.fiba.basketball, both ALLOWED). Previous raw copies kept in raw/bleague_prev_20261209 and raw/fiba/events_prev_20261209.
B.League: re-read the Dec 2026 month pages (tabs 1-3) and the day pages 2026-12-05..2026-12-09 (games finished after the 9 Dec 08:30 UTC read), append new ScheduleKeys to bleague_index.tsv.
FIBA: re-read every /events/<event>/games page (current events change status/scores)."""
import sys, os, re, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped, Refused
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=3.0)
seen = set(tuple(l.rstrip("\n").split("\t")[:4]) for l in open(os.path.join(D, "bleague_index.tsv")))
idx = open(os.path.join(D, "bleague_index.tsv"), "a")
def get(url, name):
    st, b = F.get(url, name, refetch=True)
    return st, (b.decode("utf8", "replace") if b else "")
try:
    for mon in ("11", "12"):
        for tab in (1, 2, 3):
            u = f"https://www.bleague.jp/schedule/?tab={tab}&year=2026&mon={mon}&event=&club=&ha=&fb="
            st, t = get(u, f"bleague/schedule/2026_{tab}_{mon}.html")
            days = sorted(set(re.findall(r'data-day="(\d+)"', t)))
            print("MONTH", tab, mon, st, len(days), flush=True)
            cal = 2026
            for d in days:
                dt = datetime.date(cal, int(mon), int(d))
                if dt < datetime.date(2026, 12, 5) or dt > datetime.date(2026, 12, 9): continue
                du = f"https://www.bleague.jp/schedule/?tab={tab}&year=2026&mon={mon}&day={d}&event=&club=&ha=&fb="
                st, dtp = get(du, f"bleague/schedule/2026_{tab}_{mon}_{d}.html")
                keys = sorted(set(re.findall(r"ScheduleKey=(\d+)", dtp))); new = 0
                for k in keys:
                    row = ("2026", str(tab), f"{cal}-{mon}-{d}", k)
                    if row not in seen: seen.add(row); new += 1; idx.write("\t".join(row) + f"\t{du}\n"); idx.flush()
                print("DAY", tab, mon, d, st, len(keys), "new", new, flush=True)
    B = "https://www.fiba.basketball/en/"
    st, t = F.get(B + "events-sitemap_index.xml", "fiba/events-sitemap_index.xml", refetch=True)
    t = t.decode("utf8", "replace") if t else ""
    KEEP = re.compile(r"world-cup|olympic|eurobasket|americup|afrobasket|asiacup|asia-cup|qualif|world-finals|europe-cup|champions-league", re.I)
    SKIP = re.compile(r"u1[5-9]|u2\d|youth|3x3|wheelchair|mini|next-gen|polynesian|micronesian|melanesian|cocaba|cbc-|centrobasket|small-countries|wasl|west-asia|liga-sudamericana|south-american", re.I)
    ev = [l.split("/events/")[1].split("/")[0] for l in re.findall(r"<loc>([^<]+)</loc>", t) if "/events/" in l and "fiba.basketball" in l]
    ev = [e for e in ev if KEEP.search(e) and not SKIP.search(e)]
    print("EVENTS", len(ev), flush=True)
    for e in ev:
        st, _ = get(B + f"events/{e}/games", f"fiba/events/{e}_games.html"); print(st, "event", e, flush=True)
except HostStopped as e: print("HOST STOPPED", e, flush=True); sys.exit(3)
except Refused as e: print("REFUSED", e, flush=True); sys.exit(4)
print("DONE", flush=True)
