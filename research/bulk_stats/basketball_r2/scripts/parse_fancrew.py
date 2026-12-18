"""Parse fancrew NBL game pages -> data/nbl_games.csv, nbl_team_box.csv, nbl_player_box.csv. Fantasy fields already removed."""
import csv, gzip, json, os, re
from datetime import datetime, timezone, timedelta
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
STATS = ["pts", "reb", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf", "fgm", "fga", "tpm", "tpa", "ftm", "fta"]
TEAMX = ["paint", "bench", "secondChance", "fastBreak", "offTurnovers"]
games, teams, players = [], [], []
dec = json.JSONDecoder()
for r in csv.DictReader(open(os.path.join(D, "RECEIPTS.csv"))):
    if "nbl_fancrew/games/" not in r["raw_path"] or r["http_status"] != "200": continue
    slug = r["url"].rsplit("/", 1)[1]
    season = r["raw_path"].split("/")[3]
    t = gzip.open(os.path.join(D, r["raw_path"])).read().decode("utf-8", "replace")
    s = "".join(json.loads('"' + c + '"') for c in re.findall(r'self.__next_f.push\(\[1,"(.*?)"\]\)\s*</script>', t, re.S))
    i = s.find('"sides":[')
    if i < 0: continue
    sides, _ = dec.raw_decode(s, i + len('"sides":'))
    gid = slug
    m = re.search(r'"href":"/games/' + re.escape(slug) + r'","phase":"(\w+)","startsAt":(\d+),"status":"([^"]*)"', s)
    starts = datetime.fromtimestamp(int(m.group(2)) / 1000, timezone.utc) if m else None
    status = m.group(3) if m else ""
    home = next(x for x in sides if x["key"] == "home"); away = next(x for x in sides if x["key"] == "away")
    g = dict(competition="Australia NBL", season=season, game_id=gid,
             date=(starts + timedelta(hours=10)).date().isoformat() if starts else "-".join(reversed(slug[-10:].split("-"))),
             start_utc=starts.isoformat() if starts else "", status=status,
             home_team=home["team"]["name"], away_team=away["team"]["name"], home_pts=home.get("score"), away_pts=away.get("score"))
    # quarter scores from scoring timeline when present
    tl = [tuple(map(int, x)) for x in re.findall(r'"hs":(\d+),"as":(\d+),"period":(\d+)', s)]
    per = {}
    for hs, as_, p in tl:
        a, b = per.get(p, (0, 0)); per[p] = (max(a, hs), max(b, as_))
    ph, pa = 0, 0
    for p in range(1, 9):
        if p in per:
            h, a = per[p]; g[f"home_q{p}" if p <= 4 else f"home_ot{p-4}"] = h - ph; g[f"away_q{p}" if p <= 4 else f"away_ot{p-4}"] = a - pa; ph, pa = h, a
    g["quarters_source"] = "scoring timeline" if per else ""
    if per and (ph, pa) != (g["home_pts"], g["away_pts"]): g["quarters_source"] = "timeline_mismatch"
    g["source_url"] = r["url"]
    games.append(g)
    for side, x in (("home", home), ("away", away)):
        tr = dict(competition="Australia NBL", season=season, game_id=gid, side=side, team=x["team"]["name"], team_code=x["team"]["code"])
        tr.update({k: x["totals"].get(k) for k in STATS + TEAMX}); tr["source_url"] = r["url"]; teams.append(tr)
        for pl in x["players"]:
            pr = dict(competition="Australia NBL", season=season, game_id=gid, side=side, team=x["team"]["name"], player=pl.get("name"),
                      number=pl.get("number"), pos=pl.get("pos"), starter=pl.get("starter"), played=pl.get("played"),
                      minutes=round(pl["secs"] / 60, 2) if pl.get("secs") is not None else None, plus_minus=pl.get("pm"))
            pr.update({k: pl.get(k) for k in STATS}); pr["efficiency"] = pl.get("eff"); pr["game_score"] = pl.get("gmsc"); pr["source_url"] = r["url"]
            players.append(pr)
def wr(name, rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys: keys.append(k)
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
os.makedirs(os.path.join(D, "data"), exist_ok=True)
wr("nbl_games.csv", games); wr("nbl_team_box.csv", teams); wr("nbl_player_box.csv", players)
from collections import Counter
print(Counter(g["season"] for g in games), Counter(g["quarters_source"] for g in games), len(teams), len(players))
