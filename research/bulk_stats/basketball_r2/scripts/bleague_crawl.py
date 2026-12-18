"""B.LEAGUE official site (www.bleague.jp, robots ALLOWED for generic agents). schedule month page -> day pages -> game_detail pages. Raw HTML only.
Resumable via RECEIPTS.csv. Stops the host on 403/429. Order: 2026-27 and 2025-26 first, B.PREMIER/B1 (tab1) then tab2/tab3; then 2024-25..2021-22."""
import sys, os, re, time, html, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped, Refused
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=3.0)
TODAY = datetime.date(2026, 12, 9)
MONS = ["09", "10", "11", "12", "01", "02", "03", "04", "05"]
PLAN = [(y, t) for y in (2026, 2025) for t in (1, 2, 3)] + [(y, t) for y in (2024, 2023, 2022, 2021) for t in (1, 2, 3)]
idx = open(os.path.join(D, "bleague_index.tsv"), "a")
def get(url, name):
    st, b = F.get(url, "bleague/" + name)
    return st, (b.decode("utf8", "replace") if b else "")
def run():
    for y, tab in PLAN:
        for mon in MONS:
            cal_year = y if mon in ("09", "10", "11", "12") else y + 1
            u = f"https://www.bleague.jp/schedule/?tab={tab}&year={y}&mon={mon}&event=&club=&ha=&fb="
            st, t = get(u, f"schedule/{y}_{tab}_{mon}.html")
            if st != 200: print(st, u, flush=True); continue
            days = sorted(set(re.findall(r'data-day="(\d+)"', t)))
            print("MONTH", y, tab, mon, "days", len(days), flush=True)
            for d in days:
                try:
                    if datetime.date(cal_year, int(mon), int(d)) > TODAY: continue
                except ValueError: continue
                du = f"https://www.bleague.jp/schedule/?tab={tab}&year={y}&mon={mon}&day={d}&event=&club=&ha=&fb="
                st, dt = get(du, f"schedule/{y}_{tab}_{mon}_{d}.html")
                if st != 200: print(st, du, flush=True); continue
                keys = sorted(set(re.findall(r"ScheduleKey=(\d+)", dt)))
                for k in keys:
                    idx.write(f"{y}\t{tab}\t{cal_year}-{mon}-{d}\t{k}\t{du}\n"); idx.flush()  # game_detail pages are JS-rendered (box scores come from an unaudited host): not fetched
                print("DAY", y, tab, mon, d, len(keys), flush=True)
if __name__ == "__main__":
    try: run(); print("DONE", flush=True)
    except HostStopped as e: print("HOST STOPPED", e, flush=True); sys.exit(3)
    except Refused as e: print("REFUSED", e, flush=True); sys.exit(4)
