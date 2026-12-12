"""StatsBomb Open Data (raw.githubusercontent.com) for in-scope competition-seasons -> team/player game stats, managers."""
import csv, json, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
D = sys.argv[1]
F = Fetcher(D)
R = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
TARGETS = [(9, 281, "Bundesliga", "GER-BL", "2023-24"), (7, 235, "Ligue 1", "FRA-L1", "2022-23"), (7, 108, "Ligue 1", "FRA-L1", "2021-22")]
ON_TARGET = {"Goal", "Saved", "Saved To Post"}


def get_json(path):
    st, body = F.get(R + path, "statsbomb/" + path)
    return json.loads(body) if st == 200 else None


def mins(t):
    if not t: return None
    p = t.split(":"); return int(p[0]) + int(p[1]) / 60


games, teams, players, coaches = [], [], [], []
for cid, sid, comp, code, season in TARGETS:
    ms = get_json(f"matches/{cid}/{sid}.json") or []
    for m in ms:
        mid = m["match_id"]; murl = R + f"matches/{cid}/{sid}.json"
        home, away = m["home_team"]["home_team_name"], m["away_team"]["away_team_name"]
        games.append(dict(competition=comp, competition_code=code, season=season, sb_match_id=mid, date=m["match_date"],
                          kick_off_local=m.get("kick_off", ""), home_team=home, away_team=away, home_score=m["home_score"],
                          away_score=m["away_score"], matchweek=m.get("match_week", ""), stadium=(m.get("stadium") or {}).get("name", ""),
                          referee=(m.get("referee") or {}).get("name", ""), source_url=murl))
        for side, key in (("home", "home_team"), ("away", "away_team")):
            for mg in m[key].get("managers", []) or []:
                coaches.append(dict(competition=comp, competition_code=code, season=season, sb_match_id=mid, team=m[key][key + "_name"],
                                    side=side, manager_id=mg.get("id"), manager=mg.get("name"), nickname=mg.get("nickname") or "",
                                    dob=mg.get("dob") or "", country=(mg.get("country") or {}).get("name", ""), source_url=murl))
        lu = get_json(f"lineups/{mid}.json"); ev = get_json(f"events/{mid}.json")
        if lu is None or ev is None:
            continue
        lurl, eurl = R + f"lineups/{mid}.json", R + f"events/{mid}.json"
        end_min = max((e["minute"] + e["second"] / 60) for e in ev)
        ts = defaultdict(lambda: defaultdict(float))
        ps = defaultdict(lambda: defaultdict(int))
        for e in ev:
            tn = e["type"]["name"]; team = e.get("team", {}).get("name"); pid = (e.get("player") or {}).get("id")
            pt = e.get("possession_team", {}).get("name")
            if pt and e.get("duration"): ts[pt]["poss_time"] += e["duration"]
            if tn == "Shot":
                ts[team]["shots"] += 1
                out = e["shot"]["outcome"]["name"]
                if out in ON_TARGET: ts[team]["shots_on_target"] += 1
                if pid: ps[pid]["shots"] += 1; ps[pid]["shots_on_target"] += out in ON_TARGET; ps[pid]["goals"] += out == "Goal"
                if e["shot"].get("type", {}).get("name") == "Penalty" and out == "Goal" and pid: ps[pid]["penalty_goals"] += 1
            elif tn == "Pass":
                if e["pass"].get("type", {}).get("name") == "Corner": ts[team]["corners"] += 1
                if e["pass"].get("goal_assist") and pid: ps[pid]["assists"] += 1
                if pid: ps[pid]["passes"] += 1; ps[pid]["passes_completed"] += "outcome" not in e["pass"]
            elif tn == "Foul Committed":
                ts[team]["fouls"] += 1
                if pid: ps[pid]["fouls_committed"] += 1
            elif tn == "Goal Keeper":
                if (e.get("goalkeeper") or e.get("goal_keeper") or {}).get("type", {}).get("name") in ("Shot Saved", "Shot Saved to Post", "Penalty Saved", "Save", "Shot Saved Off Target"):
                    ts[team]["saves"] += 1
                    if pid: ps[pid]["saves"] += 1
            elif tn == "Own Goal Against":
                ts[team]["own_goals_conceded"] += 1
                if pid: ps[pid]["own_goals"] += 1
            elif tn == "Offside":
                ts[team]["offsides"] += 1
        total_poss = sum(v["poss_time"] for v in ts.values()) or 1
        for t in lu:
            tname = t["team_name"]; side = "home" if tname == home else "away"
            yc = rc = 0
            for p in t["lineup"]:
                pos = p.get("positions") or []
                started = any(x.get("start_reason") == "Starting XI" for x in pos)
                on = min((mins(x.get("from")) for x in pos), default=None)
                offs = [mins(x.get("to")) if x.get("to") else end_min for x in pos]
                off = max(offs) if offs else None
                cards = [c["card_type"] for c in p.get("cards", [])]
                y = sum(1 for c in cards if c == "Yellow Card"); r = sum(1 for c in cards if c in ("Red Card", "Second Yellow"))
                yc += y; rc += r
                st = ps.get(p["player_id"], {})
                players.append(dict(competition=comp, competition_code=code, season=season, sb_match_id=mid, date=m["match_date"],
                                    team=tname, side=side, player_id=p["player_id"], player=p["player_name"],
                                    nickname=p.get("player_nickname") or "", jersey=p.get("jersey_number"),
                                    country=(p.get("country") or {}).get("name", ""), started=int(started), appeared=int(bool(pos)),
                                    position=(pos[0]["position"] if pos else ""), minute_on=round(on, 1) if on is not None else "",
                                    minute_off=round(off, 1) if off is not None else "",
                                    minutes=round(off - on, 1) if (on is not None and off is not None) else 0,
                                    goals=st.get("goals", 0), penalty_goals=st.get("penalty_goals", 0), assists=st.get("assists", 0),
                                    shots=st.get("shots", 0), shots_on_target=st.get("shots_on_target", 0), passes=st.get("passes", 0),
                                    passes_completed=st.get("passes_completed", 0), fouls_committed=st.get("fouls_committed", 0),
                                    saves=st.get("saves", 0), own_goals=st.get("own_goals", 0), yellow_cards=y, red_cards=r,
                                    source_url=lurl + " ; " + eurl))
            v = ts[tname]
            teams.append(dict(competition=comp, competition_code=code, season=season, sb_match_id=mid, date=m["match_date"], team=tname,
                              side=side, goals=m[side + "_score"], possession_share_event_time=round(100 * v["poss_time"] / total_poss, 1),
                              shots=int(v["shots"]), shots_on_target=int(v["shots_on_target"]), corners=int(v["corners"]),
                              fouls=int(v["fouls"]), yellow_cards=yc, red_cards=rc, saves=int(v["saves"]), offsides=int(v["offsides"]),
                              source_url=eurl + " ; " + lurl))
        print(code, season, mid, flush=True)


def w(name, rows):
    if not rows: return
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)


w("statsbomb_games.csv", games); w("team_game_stats.csv", teams); w("player_game_stats.csv", players); w("coaches_statsbomb.csv", coaches)
print("DONE", len(games), len(teams), len(players), len(coaches))
