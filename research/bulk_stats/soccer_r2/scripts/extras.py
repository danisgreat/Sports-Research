"""Brasileirao_Dataset (2021-2024 Serie A: managers, formations, venue, team stats, goals, cards) and SkillCorner open data
(20 A-League 2024-25 matches: line-ups, positions, minutes, goals, cards) -> tidy CSVs mapped to openfootball game ids."""
import csv, gzip, io, json, os, sys
from collections import defaultdict
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from namemap import build
D = sys.argv[1]
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(D, "RECEIPTS.csv"), encoding="utf-8")) if r["http_status"] == "200"}
def body(u): return gzip.open(os.path.join(D, rec[u]["raw_path"])).read().decode("utf-8")
of = list(csv.DictReader(open(os.path.join(D, "data", "games_openfootball_r2.csv"), encoding="utf-8")))
ofg = defaultdict(list)
for r in of: ofg[(r["competition_code"], r["season"])].append(r)
maps = []
def wr(name, rows):
    if not rows: print("empty", name); return
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
def link(code, season, games, src):
    """games: list of dict with home, away, hs, as, date -> adds openfootball ids/names."""
    ofl = ofg.get((code, season), [])
    m = build([(g["home"], g["away"], g["hs"], g["as"], g["date"]) for g in games], [(r["home_team"], r["away_team"], r["home_ft"], r["away_ft"], r["date"]) for r in ofl])
    for t, e in sorted(m.items()):
        maps.append(dict(competition_code=code, season=season, source=src, source_team=t, openfootball_team=e["openfootball_team"],
                         shared_games=e["shared"], agreeing_games=e["agree"], how="verified_this_season" if e["verified"] else "unverified (proposed: %s)" % e["proposed"]))
    idx = defaultdict(list)
    for r in ofl: idx[(r["home_team"], r["away_team"])].append(r)
    ag = n = 0
    for g in games:
        oh, oa = m.get(g["home"], {}).get("openfootball_team", ""), m.get(g["away"], {}).get("openfootball_team", "")
        c = [r for r in idx.get((oh, oa), []) if abs((datetime.fromisoformat(r["date"]) - datetime.fromisoformat(g["date"])).days) <= 2]
        r = c[0] if len(c) == 1 else None
        g["openfootball_game_id"] = r["game_id"] if r else ""; g["home_team_openfootball"] = oh; g["away_team_openfootball"] = oa
        if r and r["home_ft"] != "":
            n += 1; ag += (str(g["hs"]), str(g["as"])) == (r["home_ft"], r["away_ft"])
    return ag, n
# ---- Brasileirao_Dataset
B = "https://raw.githubusercontent.com/adaoduque/Brasileirao_Dataset/master/"
full = list(csv.DictReader(io.StringIO(body(B + "campeonato-brasileiro-full.csv"))))
stats = list(csv.DictReader(io.StringIO(body(B + "campeonato-brasileiro-estatisticas-full.csv"))))
gols = list(csv.DictReader(io.StringIO(body(B + "campeonato-brasileiro-gols.csv"))))
cart = list(csv.DictReader(io.StringIO(body(B + "campeonato-brasileiro-cartoes.csv"))))
games = {}
for r in full:
    d = datetime.strptime(r["data"], "%d/%m/%Y").date()
    season = str(d.year - 1) if d.month <= 3 else str(d.year)   # 2020 season ended Feb 2021; later seasons start April-May
    if season not in ("2021", "2022", "2023", "2024"): continue
    games[r["ID"]] = dict(competition_code="BRA-SA", season=season, source_game_id=r["ID"], round=r["rodata"], date=d.isoformat(),
                          kickoff_local_as_written=r["hora"], home=r["mandante"], away=r["visitante"], hs=r["mandante_Placar"], **{"as": r["visitante_Placar"]},
                          home_formation=r["formacao_mandante"], away_formation=r["formacao_visitante"], home_manager=r["tecnico_mandante"],
                          away_manager=r["tecnico_visitante"], venue=r["arena"].strip(), source_url=B + "campeonato-brasileiro-full.csv")
xb = []
for s in ("2021", "2022", "2023", "2024"):
    gl = [g for g in games.values() if g["season"] == s]
    ag, n = link("BRA-SA", s, gl, "Brasileirao_Dataset")
    xb.append(dict(competition_code="BRA-SA", season=s, source="Brasileirao_Dataset", games=len(gl), shared=n, agree=ag))
wr("brasileirao_games.csv", [dict(g, home_team=g.pop("home"), away_team=g.pop("away"), home_ft=g.pop("hs"), away_ft=g.pop("as")) for g in games.values()])
ts = []
for r in stats:
    g = games.get(r["partida_id"])
    if not g: continue
    vals = [r[k] for k in ("chutes", "chutes_no_alvo", "posse_de_bola", "passes", "precisao_passes", "faltas", "escanteios")]
    empty = all(v in ("", "0", "None", "0%") for v in vals)
    ts.append(dict(competition_code="BRA-SA", season=g["season"], source_game_id=r["partida_id"], openfootball_game_id=g["openfootball_game_id"],
                   team=r["clube"], shots=r["chutes"], shots_on_target=r["chutes_no_alvo"], possession=r["posse_de_bola"], passes=r["passes"],
                   pass_accuracy=r["precisao_passes"], fouls=r["faltas"], yellow_cards=r["cartao_amarelo"], red_cards=r["cartao_vermelho"],
                   offsides=r["impedimentos"], corners=r["escanteios"], stats_present=int(not empty), source_url=B + "campeonato-brasileiro-estatisticas-full.csv"))
wr("brasileirao_team_game_stats.csv", ts)
wr("brasileirao_goals.csv", [dict(competition_code="BRA-SA", season=games[r["partida_id"]]["season"], source_game_id=r["partida_id"],
                                  openfootball_game_id=games[r["partida_id"]]["openfootball_game_id"], team=r["clube"], player=r["atleta"], minute=r["minuto"],
                                  goal_type=r["tipo_de_gol"], source_url=B + "campeonato-brasileiro-gols.csv") for r in gols if r["partida_id"] in games])
wr("brasileirao_cards.csv", [dict(competition_code="BRA-SA", season=games[r["partida_id"]]["season"], source_game_id=r["partida_id"],
                                  openfootball_game_id=games[r["partida_id"]]["openfootball_game_id"], team=r["clube"], card=r["cartao"], player=r["atleta"],
                                  shirt=r["num_camisa"], position=r["posicao"], minute=r["minuto"], source_url=B + "campeonato-brasileiro-cartoes.csv")
                             for r in cart if r["partida_id"] in games])
# ---- SkillCorner
S = "https://raw.githubusercontent.com/SkillCorner/opendata/master/data/matches/{i}/{i}_match.json"
idx = json.loads(body("https://raw.githubusercontent.com/SkillCorner/opendata/master/data/matches.json"))
sg, sp = [], []
for m in idx:
    u = S.format(i=m["id"]); d = json.loads(body(u))
    ce = d["competition_edition"]["season"]["name"]
    season = ce.replace("/20", "-")
    dt = d["date_time"]
    g = dict(competition_code="AUS-AL", season=season, source_game_id=d["id"], date=dt[:10], kickoff_utc=dt,
             round=(d.get("competition_round") or {}).get("name", ""), home=d["home_team"]["name"], away=d["away_team"]["name"],
             hs=d["home_team_score"], **{"as": d["away_team_score"]}, venue=(d.get("stadium") or {}).get("name", ""),
             home_coach=" ".join(filter(None, [((d.get("home_team_coach") or {}).get("first_name") or ""), ((d.get("home_team_coach") or {}).get("last_name") or "")])).strip(),
             away_coach=" ".join(filter(None, [((d.get("away_team_coach") or {}).get("first_name") or ""), ((d.get("away_team_coach") or {}).get("last_name") or "")])).strip(),
             referees="; ".join(" ".join(filter(None, [r.get("first_name"), r.get("last_name")])) for r in (d.get("referees") or [])), source_url=u)
    sg.append(g)
    tid = {d["home_team"]["id"]: d["home_team"]["name"], d["away_team"]["id"]: d["away_team"]["name"]}
    for p in d["players"]:
        pt = (p.get("playing_time") or {}).get("total") or {}
        sp.append(dict(competition_code="AUS-AL", season=season, source_game_id=d["id"], team=tid.get(p["team_id"], p["team_id"]), player_id=p["id"],
                       player=p.get("short_name", ""), number=p.get("number"), position=(p.get("player_role") or {}).get("name", ""),
                       start_time=p.get("start_time"), end_time=p.get("end_time"), started=int(p.get("start_time") == "00:00:00"),
                       minutes_played=pt.get("minutes_played", ""), goals=p.get("goal"), own_goals=p.get("own_goal"),
                       yellow_cards=p.get("yellow_card"), red_cards=p.get("red_card"), source_url=u))
ag, n = link("AUS-AL", "2024-25", sg, "SkillCorner")
xb.append(dict(competition_code="AUS-AL", season="2024-25", source="SkillCorner", games=len(sg), shared=n, agree=ag))
oid = {g["source_game_id"]: g["openfootball_game_id"] for g in sg}
for p in sp: p["openfootball_game_id"] = oid.get(p["source_game_id"], "")
wr("skillcorner_games.csv", [dict(g, home_team=g.pop("home"), away_team=g.pop("away"), home_ft=g.pop("hs"), away_ft=g.pop("as")) for g in sg])
wr("skillcorner_player_game.csv", sp)
wr("_team_map_extras.csv", maps); wr("_xcheck_extras_vs_openfootball.csv", xb)
for x in xb: print(x)
for m in maps:
    if not m["openfootball_team"]: print("UNMAPPED", m)
