"""Flat raw-extract tables for KBO (Korea) from the league's English site eng.koreabaseball.com Scoreboard.aspx pages
(robots ALLOWED; source_type=original), 10 Dec 2026. Reads only raw/kbo_eng_1210/*.gz (listed in raw/kbo_eng_1210/RECEIPTS.csv);
no network. Raw pages are untrusted data and are only parsed with regex. Values as recorded: team names in the site's own
upper-case spelling, line-score cells as printed ("-" = inning not played), game_state as printed ("FINAL" or the scheduled
start time for a game with no result). No derived fields. Re-runnable: rewrites data/kbo_*.
Run: python3 -I scripts/extract_kbo.py"""
import csv, glob, gzip, html, os, re, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWDIR = os.path.join(ROOT, "raw", "kbo_eng_1210")
DATA = os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
NINN = 15


def load_receipts():
    rec = {}
    for r in csv.DictReader(open(os.path.join(RAWDIR, "RECEIPTS.csv"), newline="", encoding="utf-8")):
        if r["http_status"] == "200" and r["raw_path"]:
            rec[os.path.basename(r["raw_path"])] = (r["url"], r["retrieved_at"])
    return rec


def write_table(name, header, rows, limit=90 * 1024 * 1024):
    os.makedirs(DATA, exist_ok=True)
    for old in glob.glob(os.path.join(DATA, name + ".csv")) + glob.glob(os.path.join(DATA, name + ".csv.gz")) + glob.glob(os.path.join(DATA, name + "_part*.csv*")):
        os.remove(old)
    p = os.path.join(DATA, name + ".csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    if os.path.getsize(p) <= 3 * 1024 * 1024:
        return p
    with open(p, "rb") as fi, gzip.open(p + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(p)
    assert os.path.getsize(p + ".gz") <= limit
    return p + ".gz"


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def parse_page(b):
    segs = b.split('class="scoreboard_time"')[1:]
    games = []
    for seg in segs:
        g = {}
        names = re.findall(r'<span class="team_name">(.*?)</span>', seg, re.S)
        g["away_team"], g["home_team"] = txt(names[0]), txt(names[1])
        logos = re.findall(r"ebl_h31_([A-Za-z0-9]+)\.png", seg)
        g["away_team_code"], g["home_team_code"] = (logos + ["", ""])[:2]
        m = re.search(r'lblAwayTeamScore_\d+">(.*?)</span>', seg, re.S); g["away_score"] = txt(m.group(1)) if m else ""
        m = re.search(r'lblHomeTeamScore_\d+">(.*?)</span>', seg, re.S); g["home_score"] = txt(m.group(1)) if m else ""
        m = re.search(r'lblGameState_\d+">(.*?)</span>', seg, re.S); g["game_state"] = txt(m.group(1)) if m else ""
        m = re.search(r'<span class="local_time">(.*?)</span>', seg, re.S); lt = txt(m.group(1)) if m else ""
        g["local_time"] = lt
        mm = re.match(r"^(.*?)\s*(\d{1,2}:\d{2})$", lt)
        g["venue"], g["start_time"] = (mm.group(1), mm.group(2)) if mm else (lt, "")
        for k, c in (("winning_pitcher", "w"), ("losing_pitcher", "l"), ("save_pitcher", "s")):
            m = re.search(r"<span class='local_%s'>(.*?)</span>" % c, seg, re.S)
            v = txt(m.group(1)) if m else ""
            g[k] = re.sub(r"^[WLS]:\s*", "", v)
        tb = re.search(r"<tbody>(.*?)</tbody>", seg, re.S)
        rows = re.findall(r"<tr>(.*?)</tr>", tb.group(1), re.S) if tb else []
        assert len(rows) == 2, len(rows)
        for side, row in zip(("away", "home"), rows):
            th = txt(re.search(r"<th[^>]*>(.*?)</th>", row, re.S).group(1))
            tds = re.findall(r"<td([^>]*)>(.*?)</td>", row, re.S)
            inn = [txt(v) for a, v in tds if "class" not in a]
            pt = [txt(v) for a, v in tds if 'class="point"' in a]
            ht = [txt(v) for a, v in tds if 'class="hit"' in a]
            assert len(inn) == NINN and len(pt) == 1 and len(ht) == 3, (len(inn), len(pt), len(ht))
            g[side + "_row_team"] = th
            for i, v in enumerate(inn, 1):
                g["%s_inn%02d" % (side, i)] = v
            g[side + "_r"] = pt[0]; g[side + "_h"], g[side + "_e"], g[side + "_b"] = ht
        games.append(g)
    return games


def main():
    rec = load_receipts()
    files = sorted(glob.glob(os.path.join(RAWDIR, "eng.koreabaseball.com_Schedule_Scoreboard.aspx_searchDate_*.gz")))
    G, D, dropped, mism, nopage = [], [], 0, 0, 0
    for f in files:
        bn = os.path.basename(f)
        d = re.search(r"searchDate_(\d{4}-\d{2}-\d{2})", bn).group(1)
        if d > CUTOFF:
            dropped += 1; continue
        b = gzip.open(f).read().decode("utf-8", "replace")
        m = re.search(r'txtSearchDate"[^>]*value="(\d{4})\.(\d\d)\.(\d\d)\(', b)
        pd = "%s-%s-%s" % m.groups() if m else ""
        if pd != d:
            mism += 1; continue
        url, ret = rec.get(bn, ("", ""))
        for i, g in enumerate(parse_page(b), 1):
            g.update(game_date=d, game_no_on_page=i, game_key="%s_%02d" % (d.replace("-", ""), i), source_file="raw/kbo_eng_1210/" + bn, source_url=url, retrieved_at=ret)
            G.append(g)
    hdr = ["game_key", "game_date", "game_no_on_page", "away_team", "home_team", "away_team_code", "home_team_code", "game_state",
           "away_score", "home_score", "venue", "start_time", "local_time", "winning_pitcher", "losing_pitcher", "save_pitcher"]
    for side in ("away", "home"):
        hdr += ["%s_inn%02d" % (side, i) for i in range(1, NINN + 1)] + [side + "_r", side + "_h", side + "_e", side + "_b"]
    hdr += ["source_file", "source_url", "retrieved_at"]
    p = write_table("kbo_games", hdr, [[g.get(h, "") for h in hdr] for g in G])
    print("kbo_games", len(G), p)
    dh = ["game_key", "game_date", "game_no_on_page", "away_team", "home_team", "decision", "pitcher_name", "source_file", "source_url", "retrieved_at"]
    for g in G:
        for k, c in (("winning_pitcher", "W"), ("losing_pitcher", "L"), ("save_pitcher", "S")):
            if g[k]:
                D.append([g["game_key"], g["game_date"], g["game_no_on_page"], g["away_team"], g["home_team"], c, g[k], g["source_file"], g["source_url"], g["retrieved_at"]])
    p = write_table("kbo_pitcher_decisions", dh, D)
    print("kbo_pitcher_decisions", len(D), p, "| pages", len(files), "dropped_after_cutoff", dropped, "date_mismatch_pages", mism)


if __name__ == "__main__":
    main()
