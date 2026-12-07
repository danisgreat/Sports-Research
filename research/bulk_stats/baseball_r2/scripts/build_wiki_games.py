"""From data/wiki_tables.jsonl.gz: series game tables (Game/Date/Score/...) and per-game line scores (Team 1..n R H E)."""
import csv, gzip, json, os, re, sys
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
SC = re.compile(r"^(.*?)\s*[–—-]\s*(\d+)\s*,\s*(.*?)\s*[–—-]\s*(\d+)\s*$")
def clean(s): return re.sub(r"\[[^\]]*\]", "", s).strip()
g = open(os.path.join(D, "wiki_series_games.csv.tmp"), "w", newline="", encoding="utf-8"); gw = csv.writer(g)
gw.writerow(["competition", "season", "page", "game_label", "date_text", "team_1", "score_1", "team_2", "score_2", "venue", "duration", "attendance", "source_url"])
l = open(os.path.join(D, "wiki_linescores.csv.tmp"), "w", newline="", encoding="utf-8"); lw = csv.writer(l)
lw.writerow(["competition", "season", "page", "table_index", "caption", "team", "innings", "R", "H", "E", "source_url"])
for line in gzip.open(os.path.join(D, "wiki_tables.jsonl.gz"), "rt", encoding="utf-8"):
    t = json.loads(line); cols = t["columns"]
    if "Score" in cols and "Game" in cols:
        ci = {c: i for i, c in enumerate(cols)}
        for r in t["rows"]:
            m = SC.match(clean(r[ci["Score"]]))
            if not m: continue
            def get(*names):
                for n in names:
                    for c in cols:
                        if c.startswith(n): return clean(r[ci[c]])
                return ""
            gw.writerow([t["competition"], t["season"], t["page"], clean(r[ci["Game"]]), get("Date"), m.group(1), m.group(2), m.group(3), m.group(4),
                         get("Location", "Venue", "Stadium"), get("Time"), get("Attendance"), t["source_url"]])
    elif cols and cols[0] == "Team" and len(cols) > 4:
        for r in t["rows"]:
            cells = list(r)
            while cells and cells[-1] == "": cells.pop()
            nums = cells[1:]
            if len(nums) < 4 or not all(re.fullmatch(r"\d+|X|x|-", c) for c in nums): continue
            lw.writerow([t["competition"], t["season"], t["page"], t["table_index"], t["caption"], clean(cells[0]), "|".join(nums[:-3]), nums[-3], nums[-2], nums[-1], t["source_url"]])
g.close(); l.close()
for n in ('wiki_series_games.csv', 'wiki_linescores.csv'): os.replace(os.path.join(D, n + '.tmp'), os.path.join(D, n))
