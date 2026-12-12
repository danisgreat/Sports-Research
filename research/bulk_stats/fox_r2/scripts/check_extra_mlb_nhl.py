"""Checks for the extra_mlb_nhl.py tables: python3 -I scripts/check_extra_mlb_nhl.py"""
import csv, gzip, json, os, random, re, collections
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = B + "/state"


def rd(path):
    for p in (path, path + ".gz"):
        if os.path.exists(p):
            return list(csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline="") if p.endswith(".gz") else open(p, encoding="utf-8", newline="")))
    raise FileNotFoundError(path)


random.seed(12)
for sport, d in (("mlb", "baseball"), ("nhl", "nhl")):
    o = f"{B}/data/{d}"
    games = [g for g in rd(o + "/games.csv") if g["date"] <= "2026-12-09"]
    ev = rd(o + "/events.csv")
    ee = rd(o + "/events_extra.csv")
    he = rd(o + "/game_header_extra.csv")
    gid = {g["game_id"] for g in games}
    print(sport, "games.csv rows <= cutoff", len(games), "game_header_extra rows", len(he), "same game ids:", gid == {x["game_id"] for x in he})
    c1, c2 = collections.Counter(x["game_id"] for x in ev if x["game_id"] in gid), collections.Counter(x["game_id"] for x in ee)
    print("  events_extra rows per game == events.csv rows per game:", sum(1 for k in gid if c1[k] == c2[k]), "of", len(gid), "| total", sum(c1.values()), sum(c2.values()))
    # seq alignment
    s1 = {(x["game_id"], x["seq"]) for x in ev if x["game_id"] in gid}
    s2 = {(x["game_id"], x["seq"]) for x in ee}
    print("  (game_id, seq) sets equal:", s1 == s2)
    # running score: last printed score of each game vs games.csv final
    last = {}
    for x in ee:
        if x["away_score_at_play"] != "":
            last[x["game_id"]] = (x["away_score_at_play"], x["home_score_at_play"])
    G = {g["game_id"]: g for g in games}
    n = ok = 0
    for k, v in last.items():
        n += 1
        ok += (v == (G[k]["away_score"], G[k]["home_score"]))
    print("  last running score on page == final score in games.csv:", ok, "of", n, "games with a printed running score")
    # monotone
    bad = 0
    prev = {}
    for x in ee:
        if x["away_score_at_play"] == "":
            continue
        cur = (int(x["away_score_at_play"]), int(x["home_score_at_play"]))
        p = prev.get(x["game_id"], (0, 0))
        if cur[0] < p[0] or cur[1] < p[1]:
            bad += 1
        prev[x["game_id"]] = cur
    print("  running scores decreasing steps:", bad)
    # header
    gl = {g["game_id"]: g for g in games}
    print("  game_notes non-empty:", sum(1 for x in he if x["game_notes"]), "headline non-empty:", sum(1 for x in he if x["event_headline"]), "penalty_score non-empty:", sum(1 for x in he if x["away_penalty_score"] != "" or x["home_penalty_score"] != ""))
    # spot check 20 per table vs raw
    def raw(gid_):
        return json.loads(gzip.decompress(open(f"{ST}/ext/{sport}/{gid_}.json.gz", "rb").read()))
    tabs = [("game_header_extra", he), ("events_extra", ee)]
    if sport == "mlb":
        tabs += [("inning_summaries", rd(o + "/inning_summaries.csv")), ("box_details", rd(o + "/box_details.csv"))]
    res = {}
    for name, rows in tabs:
        ok = 0
        for r in random.sample(rows, 20):
            e = raw(r["game_id"])
            h = e.get("header") or {}
            if name == "game_header_extra":
                ok += (h.get("gameNotes", "") == r["game_notes"] and e.get("eventHeadline", "") == r["event_headline"] and str((h.get("leftTeam") or {}).get("isLoser", "")) == r["away_is_loser"])
            elif name == "events_extra":
                seq = 0
                hit = None
                for sec in e["pbp"]["sections"]:
                    for grp in sec["groups"]:
                        for pl in grp.get("plays") or []:
                            seq += 1
                            if seq == int(r["seq"]):
                                hit = (grp, pl)
                grp, pl = hit
                ok += (str(pl.get("id", "")) == r["play_id"] and pl.get("subtitle", "") == r["subtitle"] and pl.get("gameInfo", "") == r["game_info"] and str(pl.get("leftTeamScore", "")) == r["away_score_at_play"] and grp.get("title", "") == r["group_title"])
            elif name == "inning_summaries":
                grps = [g for sec in e["pbp"]["sections"] for g in sec["groups"] if g.get("id") == r["group_id"] and g.get("title") == r["group_title"]]
                ok += any(" | ".join(str(x) for x in g.get("summaryItems") or []) == r["summary_items"] for g in grps)
            else:
                found = False
                for sec in e["boxscore"]["boxscoreSections"]:
                    for it in sec.get("boxscoreItems") or []:
                        for bd in it.get("boxscoreDetails") or []:
                            for dd in bd.get("details") or []:
                                if sec.get("title") == r["team"] and bd.get("title") == r["section"] and (dd.get("title") or "").strip().rstrip(":").strip() == r["label"] and dd.get("text") == r["text"]:
                                    found = True
                ok += found
        res[name] = f"{ok}/20"
    print("  spot-check 20 random rows vs raw JSON:", res)
if True:
    bd = rd(f"{B}/data/baseball/box_details.csv")
    ts = collections.defaultdict(dict)
    for x in rd(f"{B}/data/baseball/team_game_stats.csv"):
        if x["group"] == "BATTERS TOTALS":
            ts[(x["game_id"], x["side"])][x["stat"]] = x["value"]
    print("box_details side blank:", sum(1 for x in bd if not x["side"]), "of", len(bd))
    ok = n = 0
    for x in bd:
        if x["section"] == "BATTING" and x["label"] == "Team LOB" and x["side"]:
            v = ts.get((x["game_id"], x["side"]), {}).get("LOB")
            if v is not None:
                n += 1; ok += (v == x["text"].strip())
    print("box_details 'Team LOB' == BATTERS TOTALS LOB (team_game_stats):", ok, "of", n)
