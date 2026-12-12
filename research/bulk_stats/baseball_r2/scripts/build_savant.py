"""Daily Baseball Savant statcast CSVs -> data/statcast_pitches_<season>.csv.gz (one file per season; competition, season, source_url prefixed)."""
import csv, gzip, io, os, sys, datetime as dt, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, dl_savant
D = os.path.join(common.ROOT, "data")
def main():
    summ = collections.OrderedDict()
    for y in range(2021, 2027):
        out = None; w = None; n = 0; days = 0; empty = 0; d = dt.date(y, 3, 15); end = min(dt.date(y, 11, 12), dt.date(2026, 12, 5)); hdr = None
        while d <= end:
            u = dl_savant.url(d)
            if common.have(u):
                days += 1
                rows = list(csv.reader(io.StringIO(common.read_raw(u).decode("utf-8-sig"))))
                if len(rows) > 1:
                    if out is None:
                        out = gzip.open(os.path.join(D, f"statcast_pitches_{y}.csv.gz.tmp"), "wt", newline="", encoding="utf-8"); w = csv.writer(out); hdr = rows[0]
                        w.writerow(["competition", "season", "source_url"] + hdr)
                    if rows[0] != hdr: print("header change", y, d)
                    for r in rows[1:]: w.writerow(["MLB", y, u] + r); n += 1
                else: empty += 1
            d += dt.timedelta(days=1)
        if out:
            out.close(); tmp = os.path.join(D, f"statcast_pitches_{y}.csv.gz.tmp")
            with gzip.open(tmp, "rt", encoding="utf-8") as chk:
                while chk.read(1 << 22): pass
            os.replace(tmp, os.path.join(D, f"statcast_pitches_{y}.csv.gz"))
        summ[y] = {"days_fetched": days, "days_empty": empty, "pitches": n}
    json.dump(summ, open(os.path.join(D, "_savant_counts.json"), "w"), indent=1); print(summ)
if __name__ == "__main__": main()
