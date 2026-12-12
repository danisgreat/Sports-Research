#!/usr/bin/env python3
"""Extra tables from already-saved tennis CSV mirrors (added 12 Dec 2026; no network, pure CSV parsing).
Reads raw/ via RECEIPTS.csv, always the NEWEST receipt per URL (the 10 Dec refresh copies win where present).
Writes new files only (match_stats.csv is untouched):
  tml_matches.csv(.gz)      every column of Tennismylife TML-Database yearly CSVs 2021-2026 + ongoing_tourneys.csv
                            (tourney id/name/surface/draw/level/indoor/date, seeds, entry, hand, height, ioc, age, rank, rank points,
                            score, best_of, round, minutes and all serve stats). One row per (tourney_id, match_num, winner_id, loser_id), same key as build_stats.py; the yearly file wins
                            over ongoing_tourneys. match_stats.csv only carries the serve-stat/minutes subset.
  tml_players.csv(.gz)      ATP_Database.csv player master as printed (id, player, atpname, birthdate, weight, height, turnedpro,
                            birthplace, coaches, hand, backhand, ioc)
  mcp_matches.csv(.gz)      Match Charting Project charting-{m,w}-matches.csv (+ tour column)
  mcp_points_<tour>_<2010s|2020s>.csv.gz   charting-{m,w}-points-*.csv, point-by-point as given (+ tour)
  mcp_stats_<Kind>.csv.gz   charting-{m,w}-stats-<Kind>.csv for Overview, KeyPointsReturn, KeyPointsServe, NetPoints, Rally,
                            ReturnDepth, ReturnOutcomes, ServeBasics, ServeDirection, ServeInfluence, ShotDirOutcomes,
                            ShotDirection, SnV (+ tour). Values and row labels as printed.
Every row: tour (MCP), source_url, source_file, retrieved_at. Rows whose match date is after 2026-12-09 are dropped.
Licence note: Match Charting Project data is CC BY-NC-SA 4.0 (credit: 'The Tennis Abstract Match Charting Project',
Jeff Sackmann / Tennis Abstract); TML-Database as published on GitHub (see its README).
Run: cd tennis_r2 && python3 -I scripts/extract_tennis_extra.py"""
import csv, gzip, io, os, re, glob, time

csv.field_size_limit(10**8)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CUT_INT = 20261209
MCP = "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/"
TML = "https://raw.githubusercontent.com/Tennismylife/TML-Database/master/"
PART_BYTES = 120_000_000  # uncompressed bytes per output part (gzip output stays well under 40 MB)

LATEST = {}
with open(os.path.join(ROOT, "RECEIPTS.csv"), newline="") as f:
    for r in csv.DictReader(f):
        if r["http_status"] != "200" or not r["raw_path"]:
            continue
        if not os.path.exists(os.path.join(ROOT, r["raw_path"])):
            continue
        if r["url"] not in LATEST or r["retrieved_at"] > LATEST[r["url"]][1]:
            LATEST[r["url"]] = (r["raw_path"], r["retrieved_at"])


def read_csv(url):
    rp, ts = LATEST[url]
    f = gzip.open(os.path.join(ROOT, rp), "rt", encoding="utf-8", errors="replace", newline="")
    rd = csv.reader(f)
    hdr = next(rd)
    return hdr, rd, {"source_url": url, "source_file": rp, "retrieved_at": ts}


class Writer:
    """gzip CSV writer rolling parts at PART_BYTES uncompressed."""

    def __init__(self, name, cols):
        for old in glob.glob(os.path.join(DATA, name + ".csv*")) + glob.glob(os.path.join(DATA, name + "_part*.csv*")):
            os.remove(old)
        self.name, self.cols, self.n, self.part, self.size = name, cols, 0, 0, 0
        self.files, self.f, self.w = [], None, None
        self.buf = []
        self.total_est = 0
        self._open()

    def _open(self):
        self.part += 1
        self.buf = []
        self.size = 0

    def write(self, row):
        b = io.StringIO()
        csv.writer(b).writerow(row)
        s = b.getvalue()
        if self.size + len(s) > PART_BYTES:
            self._flush()
            self._open()
        self.buf.append(s)
        self.size += len(s)
        self.n += 1

    def _flush(self):
        b = io.StringIO()
        csv.writer(b).writerow(self.cols)
        txt = b.getvalue() + "".join(self.buf)
        self.files.append((self.part, txt))

    def close(self):
        self._flush()
        total = sum(len(t) for _, t in self.files)
        out = []
        for part, txt in self.files:
            suffix = "" if len(self.files) == 1 else "_part%d" % part
            fn = os.path.join(DATA, self.name + suffix + ".csv")
            if total > 3_000_000:
                fn += ".gz"
                with gzip.open(fn, "wt", encoding="utf-8", newline="", compresslevel=9) as f:
                    f.write(txt)
            else:
                with open(fn, "w", encoding="utf-8", newline="") as f:
                    f.write(txt)
            assert os.path.getsize(fn) < 40_000_000, fn
            out.append(fn)
        return out, self.n


PROV = ["source_url", "source_file", "retrieved_at"]
BANNED = re.compile(r"odds|price|spread|ticket|fantasy|bookmaker|predict|\btips?\b|market|salary|poll|betting", re.I)


def date_of_match_id(mid):
    m = re.match(r"(\d{8})", mid)
    return int(m.group(1)) if m else 0


def main():
    t0 = time.time()
    res = {}
    # ---- TML matches
    urls = [TML + f"{y}.csv" for y in range(2021, 2027)] + [TML + "ongoing_tourneys.csv"]
    hdr0 = None
    seen = {}
    rows = []
    for u in urls:
        hdr, rd, prov = read_csv(u)
        hdr0 = hdr0 or hdr
        assert hdr == hdr0, (u, hdr)
        i_id, i_mn, i_d = hdr.index("tourney_id"), hdr.index("match_num"), hdr.index("tourney_date")
        for r in rd:
            if len(r) != len(hdr):
                continue
            if r[i_d] and int(r[i_d]) > CUT_INT:
                continue
            k = (r[i_id], r[i_mn], r[hdr.index("winner_id")], r[hdr.index("loser_id")])  # tourney_id+match_num alone repeats (e.g. 2025-5014)
            if k in seen:
                continue
            seen[k] = 1
            rows.append(r + [prov["source_url"], prov["source_file"], prov["retrieved_at"]])
    assert not any(BANNED.search(c) for c in hdr0)
    w = Writer("tml_matches", hdr0 + PROV)
    for r in rows:
        w.write(r)
    res["tml_matches"] = w.close()
    # ---- TML players
    hdr, rd, prov = read_csv(TML + "ATP_Database.csv")
    w = Writer("tml_players", hdr + PROV)
    for r in rd:
        if len(r) == len(hdr):
            w.write(r + [prov["source_url"], prov["source_file"], prov["retrieved_at"]])
    res["tml_players"] = w.close()
    # ---- MCP
    def mcp(name, tours, fname_fmt, outname):
        first = None
        w = None
        for t in tours:
            u = MCP + fname_fmt.format(g=t)
            hdr, rd, prov = read_csv(u)
            if w is None:
                assert not any(BANNED.search(c) for c in hdr), hdr
                w = Writer(outname, ["tour"] + hdr + PROV)
            for r in rd:
                if len(r) != len(hdr):
                    continue
                if date_of_match_id(r[0]) > CUT_INT:
                    continue
                w.write([{"m": "ATP", "w": "WTA"}[t]] + r + [prov["source_url"], prov["source_file"], prov["retrieved_at"]])
        res[outname] = w.close()
    mcp("matches", "mw", "charting-{g}-matches.csv", "mcp_matches")
    for kind in ["Overview", "KeyPointsReturn", "KeyPointsServe", "NetPoints", "Rally", "ReturnDepth", "ReturnOutcomes",
                 "ServeBasics", "ServeDirection", "ServeInfluence", "ShotDirOutcomes", "ShotDirection", "SnV"]:
        mcp(kind, "mw", "charting-{g}-stats-" + kind + ".csv", "mcp_stats_" + kind)
    for dec in ("2010s", "2020s"):
        mcp("points", "mw", "charting-{g}-points-" + dec + ".csv", "mcp_points_" + dec)
    for k, (paths, n) in res.items():
        print(k, n, [(os.path.basename(p), os.path.getsize(p)) for p in paths])
    print("seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
