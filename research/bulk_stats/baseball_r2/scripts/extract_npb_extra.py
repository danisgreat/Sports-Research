"""NPB extra fields (12 Dec 2026), offline from raw/npb.jp_games_<year>_schedule_<mm>_detail.html.gz (53 monthly schedule pages, source_type=original, host npb.jp).
These pages were not read by extract_npb.py. They carry, per game: home-side team (left), score, venue, scheduled start, remark (comment), and the winning / losing pitcher
names (勝 / 敗) or the two pitchers marked 分 (draw), and cancelled games (中止).  Output: data/npb_schedule_results.csv(.gz).
Values as printed (Japanese names kept as on the page; no transliteration). Rows dated after 9 Dec 2026 are not written.  The 'game_key' follows extract_npb.py (YYYYMMDD_<home>-<visitor>-<no>)
so rows join to npb_games / npb_pitching_box. Run: python3 -I scripts/extract_npb_extra.py   (after extract_npb.py; it does not modify npb_games/npb_batting_box/npb_pitching_box)"""
import csv, glob, gzip, html, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
rec = {r["raw_path"]: (r["url"], r["retrieved_at"]) for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"), newline="", encoding="utf-8")) if r["http_status"] == "200" and r["raw_path"]}


def tx(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).replace("\xa0", " ").strip()


def div(r, cls):
    m = re.search(r'<div class="%s">(.*?)</div>' % cls, r, re.S)
    return tx(m.group(1)) if m else ""


H = ["game_key", "game_date", "year", "month_page", "team_left", "team_right", "score_left", "state_mark", "score_right", "remark_in_cell", "venue", "start_time", "weather", "comment",
     "win_pitcher", "loss_pitcher", "draw_pitchers", "pitcher_text_raw", "game_path", "source_file", "source_url", "retrieved_at"]
rows = []
for f in sorted(glob.glob(os.path.join(RAW, "npb.jp_games_*_schedule_*_detail.html.gz"))):
    base = os.path.basename(f)
    y, mo = re.match(r"npb\.jp_games_(\d{4})_schedule_(\d{2})_detail", base).groups()
    url, ts = rec.get("raw/" + base, ("", ""))
    t = gzip.open(f, "rt", encoding="utf-8").read()
    for d, r in re.findall(r'<tr id="date(\d{4})"[^>]*>(.*?)</tr>', t, re.S):
        if 'class="team1"' not in r:
            continue
        date = f"{y}-{d[:2]}-{d[2:]}"
        if date > CUTOFF:
            continue
        path = (re.search(r'href="(/scores/\d{4}/\d{4}/[^"]+/)"', r) or [None, ""])[1]
        gm = re.match(r"/scores/(\d{4})/(\d{2})(\d{2})/([a-z]+)-([a-z]+)-(\d+)/", path)
        key = f"{gm.group(1)}{gm.group(2)}{gm.group(3)}_{gm.group(4)}-{gm.group(5)}-{gm.group(6)}" if gm else ""
        td0 = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)[0]
        mid = tx(re.sub(r'<div class="(team1|team2|score1|score2|state)">.*?</div>', "", td0, flags=re.S))
        pits = [tx(p) for p in re.findall(r'<div class="pit">(.*?)</div>', r, re.S)]
        win = next((p.split("：", 1)[1] for p in pits if p.startswith("勝：")), "")
        loss = next((p.split("：", 1)[1] for p in pits if p.startswith("敗：")), "")
        draw = "|".join(p.split("：", 1)[1] for p in pits if p.startswith("分："))
        rows.append([key, date, y, mo, div(r, "team1"), div(r, "team2"), div(r, "score1"), div(r, "state"), div(r, "score2"), mid, div(r, "place"), div(r, "time"), div(r, "weather"),
                     div(r, "comment"), win, loss, draw, " / ".join(p for p in pits if p), path, base, url, ts])
p = os.path.join(DATA, "npb_schedule_results.csv")
for old in (p, p + ".gz"):
    if os.path.exists(old):
        os.remove(old)
with open(p, "w", newline="", encoding="utf-8") as fo:
    w = csv.writer(fo); w.writerow(H); w.writerows(rows)
if os.path.getsize(p) > 3 * 1024 * 1024:
    with open(p, "rb") as fi, gzip.open(p + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(p)
print("npb_schedule_results rows", len(rows))
