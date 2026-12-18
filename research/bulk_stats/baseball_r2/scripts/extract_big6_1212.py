"""Offline extractor: raw/big6_1212 (www.big6.gr.jp Tokyo Big6 league game pages; original source).
Outputs data/big6_games, big6_batting_box, big6_pitching_box, big6_game_notes (.csv.gz).  Pitcher decision marks are kept as printed text only."""
import csv, gzip, os, re, html, urllib.parse
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
def tx(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
games, bat, pit, notes = [], [], [], []
for r in csv.DictReader(open("raw/big6_1212/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] != "200" or "game.php?" not in r["url"]: continue
    q = urllib.parse.parse_qs(urllib.parse.urlparse(r["url"]).query)
    season, gd, gnd, vs = q["s"][0], q["gd"][0], q["gnd"][0], q["vs"][0]
    if gd > "2026-12-09": continue
    gid = f"{season}_{gd}_{gnd}_{vs}"
    t = gzip.open(r["raw_path"]).read().decode("utf-8", "replace"); t = re.sub(r"<script.*?</script>", "", t, flags=re.S)
    pv = dict(source_url=r["url"], retrieved_at=r["retrieved_at"], source_type="original")
    teamnames = [m.start() for m in re.finditer(r'class="gamescore-box-teamname"', t)]
    body = t[:teamnames[2]] if len(teamnames) >= 4 else t
    names = [tx(x) for x in re.findall(r'class="gamescore-box-teamname">(.*?)</td>', body)][:2]
    card = tx(re.search(r'class="gamescore-card">(.*?)</span>', t).group(1)) if 'gamescore-card' in t else ""
    gname = tx(re.search(r'class="gamescore-gamename">(.*?)</span>', t).group(1)) if 'gamescore-gamename' in t else ""
    info = tx(re.search(r'class="gamescore-gameinfo">(.*?)</span>', t, flags=re.S).group(1)) if 'gamescore-gameinfo' in t else ""
    ump = tx(re.search(r'class="gamescore-umpire">(.*?)</span>', t, flags=re.S).group(1)) if 'gamescore-umpire' in t else ""
    runs = re.findall(r'<tr class="gamescore-score-run">(.*?)</tr>', body, flags=re.S)
    ls = []
    for row in runs[:2]:
        cells = [tx(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
        ls.append(cells)
    st = re.search(r"開始(\d+:\d+)", info); en = re.search(r"終了(\d+:\d+)", info); at = re.search(r"観衆\s*([\d,]+)", info)
    # box tables in order: batting A, batting B, pitching A, pitching B
    tabs = re.findall(r'<tr class="gamescore-box-itemname">(.*?)(?=<tr class="gamescore-box-itemname">|<td[^>]*class="gamescore-box-teamname|$)', body, flags=re.S)
    ti = {"bat": 0, "pit": 0}
    for blk in tabs:
        head = tx(blk.split('<tr class="gamescore-box-content"')[0])
        kind = "pit" if "回" in head else "bat"
        side = ["away", "home"][ti[kind]] if ti[kind] < 2 else "extra"; ti[kind] += 1
        team = names[ti[kind] - 1] if ti[kind] - 1 < len(names) else ""
        n = 0
        for row in re.findall(r'<tr class="gamescore-box-content"[^>]*>(.*?)(?=<tr class="gamescore-box-content"|$)', blk, flags=re.S):
            cells = [tx(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
            pidm = re.search(r"[?&]p=([A-Za-z0-9]+)", row)
            is_tot = cells and cells[0 if kind == "pit" else 1] == "計"
            if kind == "bat":
                if len(cells) < 8: continue
                n += 1
                bat.append(dict(game_id=gid, season_code=season, date=gd, game_no_of_day=gnd, side=side, team=team, line_no=n, is_team_total=int(is_tot), pos_printed=cells[0], player_id=pidm.group(1) if pidm else "",
                    player=cells[1], class_school=cells[2], ab=cells[3], h=cells[4], rbi=cells[5], so=cells[6], bb=cells[7], **pv))
            else:
                if len(cells) < 9: continue
                n += 1
                pit.append(dict(game_id=gid, season_code=season, date=gd, game_no_of_day=gnd, side=side, team=team, line_no=n, is_team_total=int(is_tot), player_id=pidm.group(1) if pidm else "", player=cells[0],
                    class_school=cells[1], ip_printed=cells[2], pitches=cells[3], batters_faced=cells[4], h=cells[5], so=cells[6], bb=cells[7], er=cells[8], **pv))
    for tr in re.findall(r'<tr valign="top"[^>]*>(.*?)</tr>', body, flags=re.S):
        c = re.findall(r'<td[^>]*class="gamescore-gamesummery-(?:content|itemname)"[^>]*>(.*?)</td>', tr, flags=re.S)
        if len(c) == 3: notes.append(dict(game_id=gid, date=gd, item=tx(c[1]), away_text=tx(c[0]), home_text=tx(c[2]), **pv))
    games.append(dict(game_id=gid, season_code=season, date=gd, game_no_of_day=gnd, vs_code=vs, matchup_printed=card, game_name=gname, away_team=names[0] if names else "", home_team=names[1] if len(names) > 1 else "",
        away_linescore="|".join(ls[0][1:-1]) if ls else "", home_linescore="|".join(ls[1][1:-1]) if len(ls) > 1 else "", away_runs=ls[0][-1] if ls else "", home_runs=ls[1][-1] if len(ls) > 1 else "",
        start_time=st.group(1) if st else "", end_time=en.group(1) if en else "", attendance=(at.group(1).replace(",", "") if at else ""), umpires_printed=ump,
        n_batting_rows=sum(1 for b in bat if b["game_id"] == gid), **pv))
def w(name, rows):
    if not rows: print(name, 0); return
    with gzip.open(f"data/{name}.csv.gz", "wt", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
    print(name, len(rows))
w("big6_games", games); w("big6_batting_box", bat); w("big6_pitching_box", pit); w("big6_game_notes", notes)
