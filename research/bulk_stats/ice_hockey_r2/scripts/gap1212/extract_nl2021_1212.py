"""Offline: Swiss National League season list 2020-21 (www.nationalleague.ch/api/games?season=2021, listed by the site's own schedule page; robots allows /api/games;
source_type=original) -> data/nl2021_schedule (games dated 2021-01-01 .. 2021-12-31 on the list; same columns as browser_r2 nl_schedule). The per-game pages of the
2020-21 season answer 'Seite nicht gefunden', so there are no player / event rows for it. Run: python3 -I scripts/gap1212/extract_nl2021_1212.py"""
import gzip, json, os, re, sys, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from extract_common import TableWriter, load_receipts
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
fn = os.path.join(ROOT, "raw", "gap1212_probe", "www.nationalleague.ch_api_games_season_2021_lang_de-CH.gz")
REC = load_receipts(os.path.join(ROOT, "raw", "gap1212_probe"))
url, ts = REC["raw/gap1212_probe/www.nationalleague.ch_api_games_season_2021_lang_de-CH.gz"]
d = json.loads(gzip.open(fn).read())
snake = lambda k: re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", k).lower()
DROP = {"vimeo_video_id", "highlight_vimeo_video_id", "has_highlight", "tv_partner", "has_my_sports", "is_current", "is_current_for_team"}   # video / TV / UI flags
cols = ["season_file"] + [snake(k) for k in d[0] if snake(k) not in DROP]
w = TableWriter(DATA, "nl2021_schedule", cols + ["source_type", "source_url", "retrieved_at"])
n = 0
for g in sorted(d, key=lambda x: x["date"]):
    if g["date"][:10] < "2021-01-01": continue
    row = {snake(k): v for k, v in g.items()}
    row["referees"] = "; ".join(row.get("referees") or [])
    row["season_file"] = 2021
    w.write([row.get(c, "") for c in cols] + ["original", url, ts]); n += 1
w.close(); print("nl2021_schedule rows", n)
