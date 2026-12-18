"""nflverse/nfldata CSVs -> data/. Betting columns dropped by NAME before storage or reading values."""
import csv, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
D = sys.argv[1]
F = Fetcher(D)
R = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/"
BET = re.compile(r"odds|moneyline|spread|total_line|(^|_)line($|_)|price|bet", re.I)
FILES = ["games.csv", "teams.csv", "rosters.csv", "standings.csv", "draft_picks.csv", "draft_values.csv", "trades.csv"]
SEASONS = {str(y) for y in range(2021, 2027)}
dropped = {}


def sanitize_for(name):
    def s(body):
        text = body.decode("utf-8-sig")
        rd = csv.reader(io.StringIO(text))
        header = next(rd)
        keep = [i for i, h in enumerate(header) if not BET.search(h)]
        dropped[name] = [h for h in header if BET.search(h)]
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow([header[i] for i in keep])
        for row in rd:
            w.writerow([row[i] if i < len(row) else "" for i in keep])
        return out.getvalue().encode("utf-8")
    return s


summary = []
for name in FILES:
    url = R + name
    st, body = F.get(url, "nfldata/" + name, sanitize=sanitize_for(name))
    if st != 200:
        summary.append((name, st, 0)); continue
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"))))
    hdr = list(rows[0].keys()) if rows else []
    assert not any(BET.search(h) for h in hdr)
    if "season" in hdr and name not in ("draft_values.csv",):
        rows = [r for r in rows if r["season"] in SEASONS]
    if name == "games.csv":
        rows = [r for r in rows if r["gameday"] <= "2026-12-05"]  # season to date only
    out_name = {"games.csv": "games.csv", "rosters.csv": "rosters.csv", "standings.csv": "standings.csv",
                "teams.csv": "teams.csv", "draft_picks.csv": "draft_picks.csv", "draft_values.csv": "draft_values.csv",
                "trades.csv": "trades.csv"}[name]
    with open(os.path.join(D, "data", out_name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["competition"] + hdr + ["source_url"])
        w.writeheader()
        for r in rows:
            r = dict(r); r["competition"] = "NFL"; r["source_url"] = url
            w.writerow(r)
    summary.append((name, st, len(rows)))
with open(os.path.join(D, "data", "_nfldata_files.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["file", "http_status", "rows_kept_2021_2026", "columns_dropped_by_name"])
    for n, st, c in summary:
        w.writerow([n, st, c, ";".join(dropped.get(n, []))])
for x in summary: print(x, dropped.get(x[0]))
