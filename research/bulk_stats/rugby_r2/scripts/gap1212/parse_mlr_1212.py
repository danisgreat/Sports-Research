"""Parse saved Major League Rugby official match pages (raw/mlr_1212/*.clean.gz) -> gap_1212/data/mlr_*.csv
Offline, rerunnable. Only fields the page states; nothing computed except sub on/off minutes taken from the page's substitution
events (relatedPlayer/secondaryPlayer; the one who is a starter in the line-up is the player off)."""
import gzip, re, json, csv, glob, os, hashlib
ROOT = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/rugby_r2"
OUT = ROOT + "/gap_1212/data"
BANNED = re.compile(r"odds|price|fantasy|bet|salary|marketvalue|ticket|vote|poll|prediction", re.I)
CUT = "2026-12-09"
rec = {}
for r in csv.DictReader(open(ROOT + "/raw/mlr_1212/RECEIPTS.csv")):
    if r["http_status"] == "200": rec[r["raw_path"]] = r
slugmap = {}
if os.path.exists(OUT + "/_mlr_slug_map.csv"):
    for row in csv.reader(open(OUT + "/_mlr_slug_map.csv")):
        if row[5]: slugmap[row[5]] = row[0]
def flat(prefix, d, out):
    for k, v in (d or {}).items():
        if BANNED.search(k): continue
        if isinstance(v, dict): flat(prefix + k + ".", v, out)
        elif not isinstance(v, list): out[prefix + k] = v
G, L, PS, TS, E, R = [], [], [], [], [], []
files = sorted(glob.glob(ROOT + "/raw/mlr_1212/*.clean.gz"))
for fp in files:
    rp = "raw/mlr_1212/" + os.path.basename(fp)
    r = rec.get(rp)
    if not r: continue
    t = gzip.open(fp).read().decode("utf8", "replace")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
    if not m: continue
    d = json.loads(m.group(1))["props"]["pageProps"]["data"]; g = d["game"]
    if g["date"] > CUT or g["period"]["type"] != "PostMatch": continue
    url = r["url"]; gid = g["id"]; rpid = slugmap.get(url, "")
    prov = {"source_url": url, "retrieved_at": r["retrieved_at"], "source_type": "original", "raw_sha256": r["sha256"]}
    home, away = g["homeTeam"], g["awayTeam"]
    ht = ""
    evs = d["events"]["data"]
    for e in evs:
        if (e.get("type") or {}).get("name") == "period" and (e.get("qualificationType") or {}).get("name") == "end period" and (e.get("period") or {}).get("shortName") in ("HT",):
            ht = f"{e['homeScore']}-{e['awayScore']}"
    refs = [(x["role"]["name"], x["referee"]["name"]) for x in g.get("referees") or []]
    G.append(dict(game_uuid=gid, rugbypass_game_id=rpid, slug=g["slug"], season=g["season"]["name"], competition=g["competition"]["name"],
                  week=g["gameweek"]["week"], round_type=g["gameweek"]["round"]["name"], date=g["date"], kickoff_utc=g["time"],
                  venue=(g.get("venue") or {}).get("name"), attendance=g.get("attendance"), home_team=home["name"], away_team=away["name"],
                  home_score=g["homeScore"], away_score=g["awayScore"], ht_score=ht, game_time=g.get("gameTime"),
                  referee="; ".join(n for ro, n in refs if ro == "referee"), assistant_referees="; ".join(n for ro, n in refs if "touch judge" in ro),
                  tmo="; ".join(n for ro, n in refs if "television" in ro), **prov))
    starting = {}
    for side, tm in (("home", home), ("away", away)):
        for p in d["lineups"][side + "Team"]: starting[p["player"]["id"]] = p["starting"]
    on, off = {}, {}
    for e in evs:
        if (e.get("type") or {}).get("name") == "substitution":
            a, b = e.get("relatedPlayer") or {}, e.get("secondaryPlayer") or {}
            if starting.get(b.get("id")) and not starting.get(a.get("id")): a, b = b, a
            if a.get("id"): off.setdefault(a["id"], (e["minute"], e["second"]))
            if b.get("id"): on.setdefault(b["id"], (e["minute"], e["second"]))
    pos = {}
    for side in ("home", "away"):
        for p in d["stats"][side + "TeamPlayersStats"]:
            pos[p["player"]["id"]] = (p["player"].get("position") or {})
    for side, tm in (("home", home), ("away", away)):
        for p in d["lineups"][side + "Team"]:
            pl = p["player"]; ps = pos.get(pl["id"], {})
            L.append(dict(game_uuid=gid, rugbypass_game_id=rpid, team=tm["name"], side=side, player_uuid=pl["id"], player=pl["name"], player_slug=pl.get("slug"),
                          shirt=p["shirtNumber"], starting=p["starting"], captain=p["captain"], is_manager=p["manager"], position=ps.get("name"),
                          field_position=ps.get("fieldPosition"), sub_on_minute=on.get(pl["id"], ("", ""))[0], sub_on_second=on.get(pl["id"], ("", ""))[1],
                          sub_off_minute=off.get(pl["id"], ("", ""))[0], sub_off_second=off.get(pl["id"], ("", ""))[1], **prov))
        for p in d["stats"][side + "TeamPlayersStats"]:
            row = dict(game_uuid=gid, rugbypass_game_id=rpid, team=tm["name"], side=side, player_uuid=p["player"]["id"], player=p["player"]["name"], **prov)
            flat("", p.get("stats"), row); PS.append(row)
        row = dict(game_uuid=gid, rugbypass_game_id=rpid, team=tm["name"], side=side, **prov); flat("", d["stats"][side + "TeamStats"].get("stats"), row); TS.append(row)
    for i, e in enumerate(evs):
        ty = (e.get("type") or {}).get("name"); q = (e.get("qualificationType") or {}).get("name")
        E.append(dict(game_uuid=gid, rugbypass_game_id=rpid, seq=i, type=ty, qualification=q, team=(e.get("team") or {}).get("name"),
                      player=(e.get("relatedPlayer") or {}).get("name"), player2=(e.get("secondaryPlayer") or {}).get("name"),
                      period=(e.get("period") or {}).get("name"), minute=e.get("minute"), second=e.get("second"), home_score=e.get("homeScore"), away_score=e.get("awayScore"), **prov))
def w(name, rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys: keys.append(k)
    first = [k for k in ("game_uuid", "rugbypass_game_id", "team", "side", "player_uuid", "player") if k in keys]
    prov = ["source_url", "retrieved_at", "source_type", "raw_sha256"]
    keys = first + [k for k in keys if k not in first and k not in prov] + prov
    with open(f"{OUT}/{name}", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=keys); wr.writeheader(); wr.writerows(rows)
    print(name, len(rows), len(keys), "cols")
w("mlr_games.csv", G); w("mlr_lineups.csv", L); w("mlr_player_game_stats.csv", PS); w("mlr_team_game_stats.csv", TS); w("mlr_events.csv", E)
