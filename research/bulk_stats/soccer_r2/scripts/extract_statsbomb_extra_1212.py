"""Offline extractor: StatsBomb open data, additional competition-seasons (raw/statsbomb_extra_1212, see dl_statsbomb_extra_1212.py)
-> data/statsbomb_x1212_matches.csv, statsbomb_x1212_lineups.csv.gz, statsbomb_x1212_events.csv.gz (core event columns, same meaning as
statsbomb_events), statsbomb_x1212_player_match.csv.gz (per player per match: starter, minutes from line-up positions, goals, assists, shots,
own goals, cards; derived by counting events). Matches dated 2021-01-01 .. 2026-12-09 only. Shot xG is StatsBomb's own value, kept as printed.
Licence: StatsBomb Public Data User Agreement (attribution: StatsBomb). source_type=original. Existing statsbomb_* tables are untouched."""
import csv, gzip, json, os, re, collections
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
RAW = D + "/raw/statsbomb_extra_1212"; CUT = "2026-12-09"; START = "2021-01-01"
G = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
rec = {r["url"]: (r["raw_path"], r["retrieved_at"]) for r in csv.DictReader(open(RAW + "/RECEIPTS.csv", newline="")) if r["http_status"] == "200" and r["raw_path"]}
def load(url): return json.load(gzip.open(os.path.join(D, rec[url][0]))), rec[url][1]
LIC = "StatsBomb Public Data User Agreement (attribution: StatsBomb)"
def nm(o, k="name"): return (o or {}).get(k, "") if isinstance(o, dict) else ""
M, L, E, P = [], [], [], {}
for url in sorted(u for u in rec if "/matches/" in u):
    ms, ra = load(url)
    for m in ms:
        if not (START <= m["match_date"] <= CUT): continue
        mid = m["match_id"]; eu, lu = G + f"events/{mid}.json", G + f"lineups/{mid}.json"
        if eu not in rec or lu not in rec: continue
        h, a = m["home_team"], m["away_team"]
        M.append(dict(match_id=mid, competition_id=m["competition"]["competition_id"], competition_name=m["competition"]["competition_name"], country_name=m["competition"].get("country_name", ""),
                      season_id=m["season"]["season_id"], season_name=m["season"]["season_name"], match_date=m["match_date"], kick_off=m.get("kick_off", ""), match_week=m.get("match_week", ""),
                      competition_stage=nm(m.get("competition_stage")), home_team=h["home_team_name"], away_team=a["away_team_name"], home_score=m.get("home_score"), away_score=m.get("away_score"),
                      home_managers="; ".join(x["name"] for x in h.get("managers") or []), away_managers="; ".join(x["name"] for x in a.get("managers") or []),
                      stadium=nm(m.get("stadium")), referee=nm(m.get("referee")), source_url=url, retrieved_at=ra, source_type="original", licence=LIC))
        luj, lra = load(lu); tstart = {}
        for t in luj:
            for p in t["lineup"]:
                P[(mid, p["player_id"])] = dict(match_id=mid, match_date=m["match_date"], competition_name=m["competition"]["competition_name"], season_name=m["season"]["season_name"], team=t["team_name"],
                                                player_id=p["player_id"], player=p["player_name"], jersey_number=p.get("jersey_number", ""), starter="", minutes_from_positions="", goals=0, own_goals=0, assists=0, shots=0,
                                                shots_on_target=0, yellow_cards=0, red_cards=0, source_printed_xg_sum=0.0, source_url=lu, retrieved_at=lra, source_type="original", licence=LIC)
                pos = p.get("positions") or []
                L.append(dict(match_id=mid, team=t["team_name"], player_id=p["player_id"], player=p["player_name"], nickname=p.get("player_nickname") or "", jersey_number=p.get("jersey_number", ""),
                              country=nm(p.get("country")), positions="; ".join(f"{q['position']} {q['from']}-{q['to']}" for q in pos), cards="; ".join(f"{c['card_type']} {c['time']}" for c in p.get("cards") or []),
                              source_url=lu, retrieved_at=lra, source_type="original", licence=LIC))
        ev, era = load(eu)
        for e in ev:
            ty = nm(e.get("type")); pl = e.get("player") or {}
            loc = e.get("location") or ["", ""]
            E.append(dict(match_id=mid, event_id=e["id"], index=e["index"], period=e["period"], timestamp=e["timestamp"], minute=e["minute"], second=e["second"], type=ty, team=nm(e.get("team")),
                          player_id=pl.get("id", ""), player=pl.get("name", ""), position=nm(e.get("position")), location_x=loc[0], location_y=loc[1],
                          play_pattern=nm(e.get("play_pattern")), under_pressure=e.get("under_pressure", ""),
                          shot_outcome=nm((e.get("shot") or {}).get("outcome")) if "shot" in e else "", shot_statsbomb_xg=(e.get("shot") or {}).get("statsbomb_xg", "") if "shot" in e else "",
                          pass_recipient=nm((e.get("pass") or {}).get("recipient")) if "pass" in e else "", pass_goal_assist=(e.get("pass") or {}).get("goal_assist", "") if "pass" in e else "",
                          foul_card=nm((e.get("foul_committed") or {}).get("card")) if "foul_committed" in e else "", source_url=eu, retrieved_at=era, source_type="original", licence=LIC))
            key = (mid, pl.get("id"))
            if key in P and e["period"] <= 4:   # period 5 = penalty shoot-out, not counted
                r = P[key]
                if ty == "Shot":
                    r["shots"] += 1; xg = e["shot"].get("statsbomb_xg"); r["source_printed_xg_sum"] += xg or 0
                    oc = nm(e["shot"].get("outcome"))
                    if oc == "Goal": r["goals"] += 1
                    if oc in ("Goal", "Saved", "Saved To Post"): r["shots_on_target"] += 1
                if ty == "Own Goal Against": r["own_goals"] += 1
                card = nm((e.get("foul_committed") or {}).get("card")) or nm((e.get("bad_behaviour") or {}).get("card"))
                if card in ("Yellow Card", "Second Yellow"): r["yellow_cards"] += 1
                if card in ("Red Card", "Second Yellow"): r["red_cards"] += 1
            if ty == "Pass" and "goal_assist" in (e.get("pass") or {}):
                if key in P and e["period"] <= 4: P[key]["assists"] += 1
        # minutes from line-up positions (from/to as mm:ss; last "to" None = end of match)
        for t in luj:
            for p in t["lineup"]:
                pos = p.get("positions") or []
                if not pos: continue
                def mn(x): return int(x.split(":")[0]) if x else None
                end = max((e["minute"] for e in ev if e["period"] <= 4), default=90)
                tot = max((mn(q["to"]) if q.get("to") else end) for q in pos) - min(mn(q["from"]) for q in pos)   # positions can overlap/abut: first on to last off
                P[(mid, p["player_id"])]["minutes_from_positions"] = tot
                P[(mid, p["player_id"])]["starter"] = int(pos[0].get("start_reason") == "Starting XI")
def wr(name, rows, gz=True):
    if not rows: print(name, 0); return
    cols = list(dict.fromkeys(k for r in rows for k in r)); p = f"{D}/data/{name}.csv" + (".gz" if gz else "")
    with (gzip.open(p, "wt", newline="", encoding="utf-8") if gz else open(p, "w", newline="", encoding="utf-8")) as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    print(name, len(rows), os.path.getsize(p))
import glob as _g
for _f in _g.glob(D + "/data/statsbomb_x1212_events*.csv.gz"): os.remove(_f)
wr("statsbomb_x1212_matches", M, False); wr("statsbomb_x1212_lineups", L); wr("statsbomb_x1212_player_match", list(P.values()))
for i in range(0, len(E), 350000): wr(f"statsbomb_x1212_events_part{i // 350000 + 1:02d}", E[i:i + 350000])   # parts keep every file < 36 MB
