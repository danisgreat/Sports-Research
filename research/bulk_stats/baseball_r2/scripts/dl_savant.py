"""Baseball Savant statcast_search CSV (pitch level), one request per day, MLB 2021 to 2026 (to 5 Dec).
Model win-probability columns are dropped by NAME before the raw file is stored (rule 4: predictions)."""
import csv, io, sys, os, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
DROP = {"home_win_exp", "bat_win_exp", "delta_home_win_exp"}
def scrub(body):
    t = body.decode("utf-8-sig")
    if not t.strip(): return body
    r = list(csv.reader(io.StringIO(t)))
    if not r: return body
    keep = [i for i, h in enumerate(r[0]) if h not in DROP]
    o = io.StringIO(); w = csv.writer(o, quoting=csv.QUOTE_NONNUMERIC if False else csv.QUOTE_MINIMAL)
    for row in r: w.writerow([row[i] for i in keep if i < len(row)])
    return o.getvalue().encode("utf-8")
def url(d, ptype="pitcher"):
    return ("https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfGT=R%7CPO%7C"
            f"&hfSea={d.year}%7C&player_type={ptype}&game_date_gt={d}&game_date_lt={d}&min_pitches=0&min_results=0"
            "&group_by=name&sort_col=pitches&sort_order=desc&type=details")
def main():
    common.log("download_savant.log", "start")
    for y in (2025, 2024, 2023, 2022, 2021, 2026):
        d = dt.date(y, 3, 15); end = min(dt.date(y, 11, 12), dt.date(2026, 12, 5))
        while d <= end:
            u = url(d)
            if not common.have(u):
                try: s, b = common.fetch_url(u, delay=2.0, scrub=scrub)
                except fetch.Stop as e: common.log("download_savant.log", f"STOP {e}"); return
                if s != 200: common.log("download_savant.log", f"{d} status {s}")
            d += dt.timedelta(days=1)
        common.log("download_savant.log", f"season {y} done")
if __name__ == "__main__": main()
