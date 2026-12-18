"""Offline extractor: raw/ncaa_1212 data.ncaa.com daily scoreboard JSON -> data/ncaa_baseball_scoreboard_games.csv.gz (game-level results only;
no player data exists on this source).  Broadcast 'network' field dropped.  Cutoff 2026-12-09."""
import csv, gzip, json, os, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
rows = []
for r in csv.DictReader(open("raw/ncaa_1212/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] != "200" or not r["raw_path"]: continue
    m = re.search(r"baseball/(d\d)/(\d{4})/(\d\d)/(\d\d)/scoreboard", r["url"])
    if not m: continue
    div, y, mo, d = m.groups(); sd = f"{y}-{mo}-{d}"
    if sd > "2026-12-09": continue
    j = json.loads(gzip.open(r["raw_path"]).read())
    for g in j.get("games", []):
        g = g["game"]; a, h = g["away"], g["home"]
        rows.append(dict(division=div.upper(), scoreboard_date=sd, ncaa_game_id=g.get("gameID"), game_url=g.get("url"), start_date_printed=g.get("startDate"), start_epoch=g.get("startTimeEpoch"),
            game_state=g.get("gameState"), final_message=g.get("finalMessage"), current_period=g.get("currentPeriod"), contest_name=g.get("contestName"), bracket_round=g.get("bracketRound"),
            away_team=a["names"].get("full"), away_short=a["names"].get("short"), away_seo=a["names"].get("seo"), away_score=a.get("score"), away_winner=a.get("winner"), away_record_printed=a.get("description"),
            away_rank=a.get("rank"), away_conference=";".join(c.get("conferenceName", "") for c in a.get("conferences", [])),
            home_team=h["names"].get("full"), home_short=h["names"].get("short"), home_seo=h["names"].get("seo"), home_score=h.get("score"), home_winner=h.get("winner"), home_record_printed=h.get("description"),
            home_rank=h.get("rank"), home_conference=";".join(c.get("conferenceName", "") for c in h.get("conferences", [])),
            source_url=r["url"], retrieved_at=r["retrieved_at"], source_type="original"))
rows.sort(key=lambda x: (x["scoreboard_date"], x["division"], x["ncaa_game_id"] or ""))
with gzip.open("data/ncaa_baseball_scoreboard_games.csv.gz", "wt", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
import collections
print(len(rows), collections.Counter((x["division"], x["scoreboard_date"][:4]) for x in rows))
