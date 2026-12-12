"""Spot check for the 12 Dec 2026 gap-fill tables: 20 random rows per table are re-read from the RAW file (a different code path from the extractor) and compared.
python3 -I scripts/gap1212/verify_1212.py [table ...]   (seed fixed so the sample is repeatable)"""
import collections, sys, os, re, gzip, csv, json, io, random, glob, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "data")
random.seed(1212)
def rows(name):
    for p in (name + ".csv", name + ".csv.gz"):
        fp = os.path.join(DATA, p)
        if os.path.exists(fp):
            return list(csv.DictReader(gzip.open(fp, "rt", encoding="utf-8", newline="") if p.endswith("gz") else open(fp, encoding="utf-8", newline="")))
    out = []
    for fp in sorted(glob.glob(os.path.join(DATA, name + "_part*.csv.gz"))):
        out += list(csv.DictReader(gzip.open(fp, "rt", encoding="utf-8", newline="")))
    return out
def sample(rs, n=20): return random.sample(rs, min(n, len(rs)))
def res(name, ok, n, notes):
    print(f"VERIFY {name}: {ok}/{n} sampled rows match the raw file" + (f"  [{'; '.join(notes[:4])}]" if notes else ""))
def v_nhl2021_skater_box():
    import pyarrow.parquet as pq
    p = glob.glob(os.path.join(ROOT, "raw", "nhl_mirror_2021_1212", "*skater_box_2021.parquet.clean.gz"))[0]
    t = pq.read_table(io.BytesIO(gzip.open(p).read())).to_pandas()
    ok = 0; notes = []; S = sample(rows("nhl2021_skater_box"))
    for r in S:
        m = t[(t["game_id"].astype(str) == r["game_id"]) & (t["player_id"].astype(str) == r["player_id"])]
        if len(m) == 1 and all(str(m.iloc[0][c]) == r[c] or (str(m.iloc[0][c]) in ("None", "nan") and r[c] == "") for c in ("goals", "assists", "pim", "shots_on_goal", "toi")): ok += 1
        else: notes.append(f"{r['game_id']}/{r['player_id']}")
    res("nhl2021_skater_box", ok, len(S), notes)
def v_nhl2021_goalie_box():
    import pyarrow.parquet as pq
    p = glob.glob(os.path.join(ROOT, "raw", "nhl_mirror_2021_1212", "*goalie_box_2021.parquet.clean.gz"))[0]
    t = pq.read_table(io.BytesIO(gzip.open(p).read())).to_pandas()
    ok = 0; notes = []; S = sample(rows("nhl2021_goalie_box"))
    for r in S:
        m = t[(t["game_id"].astype(str) == r["game_id"]) & (t["player_id"].astype(str) == r["player_id"])]
        if len(m) == 1 and all(str(m.iloc[0][c]) == r[c] or (str(m.iloc[0][c]) in ("None", "nan") and r[c] == "") for c in ("saves", "goals_against") if c in r): ok += 1
        else: notes.append(f"{r['game_id']}/{r['player_id']}")
    res("nhl2021_goalie_box", ok, len(S), notes)
def v_dk(name, goalie):
    ok = 0; notes = []; S = sample(rows(name))
    for r in S:
        raw = None
        u = r["source_url"]
        fn = glob.glob(os.path.join(ROOT, "raw", "metalligaen_1212", "*" + re.sub(r"[^A-Za-z0-9._-]+", "_", urllib.parse.urlparse(u).path.strip("/") + "_" + urllib.parse.urlparse(u).query)[:120] + "*"))
        for f in fn[:1]:
            d = json.loads(gzip.open(f).read())
            pl = d.get("players") or d.get("data") or d
            txt = json.dumps(d, ensure_ascii=False)
            if r["name"] in txt and (r.get("games_played", "") == "" or re.search(r'"games_played":\s*"?%s"?' % re.escape(r["games_played"]), txt)): ok += 1
            else: notes.append(r["name"])
    res(name, ok, len(S), notes)
def v_liiga_gk():
    ok = 0; notes = []; S = sample(rows("liiga_goalie_game_logs"))
    for r in S:
        f = os.path.join(ROOT, "raw", "liiga_gk_1212", f"liiga.fi_api_v2_players_info_{r['player_id']}_games_{r['season_param']}.gz")
        try: d = json.loads(gzip.open(f).read())
        except Exception: notes.append("missing " + f); continue
        L = d.get(r["tournament_key"], [])
        hit = [g for g in L if str(g.get("gameId", "")) == r["game_id"]]
        if hit and any(str(g.get("goalsAgainst", "")) == r["goals_against"] and str(g.get("blockedOrSavedShots") if g.get("blockedOrSavedShots") is not None else "") == r["blocked_or_saved_shots"] for g in hit): ok += 1
        else: notes.append(f"{r['player_id']}/{r['game_id']}")
    res("liiga_goalie_game_logs", ok, len(S), notes)
def v_swe(name, kind):
    ok = 0; notes = []; S = sample(rows(name))
    for r in S:
        base = os.path.join(ROOT, "raw", "swe_pdf")
        f = [x for x in glob.glob(os.path.join(base, f"*_{r['game_id']}_playersummary.pdf.clean.gz"))]
        if not f: notes.append("no raw " + r["game_id"]); continue
        text = gzip.open(f[0], "rt", encoding="utf-8", errors="replace").read()
        nm = r["name"]; line = [l for l in text.splitlines() if nm.split(",")[0].strip() in l and re.search(r"\b%s\b" % re.escape(r["no"]), l)]
        if not line: notes.append(f"{r['game_id']}/{nm}"); continue
        nums = re.findall(r"-?\d+", line[0])
        want = [r["g"], r["a"], r["tp"], r["pim"]] if kind == "sk" else [r["ga"], r["svs"]]
        if all(w in nums for w in want if w != ""): ok += 1
        else: notes.append(f"{r['game_id']}/{nm}: {line[0].strip()[:80]}")
    res(name, ok, len(S), notes)
def v_oly(name):
    ok = 0; notes = []; S = sample([x for x in rows(name) if x.get("position") not in ("Team Totals", "Coach")])
    for r in S:
        mid = r.get("match_page_id")
        f = os.path.join(ROOT, "raw", "olympedia_1212", f"www.olympedia.org_results_{mid}.gz") if mid else None
        if name == "oly_hockey_player_tournament": f = os.path.join(ROOT, "raw", "olympedia_1212", f"www.olympedia.org_results_{r['event_id']}.gz")
        try: t = gzip.open(f).read().decode("utf-8", "replace")
        except Exception: notes.append("no raw"); continue
        aid = r.get("athlete_id")
        okrow = False
        for m in (re.finditer(r'/athletes/%s">[^<]*</a>.{0,80}?</td>(.*?)</tr>' % aid, t, re.S) if aid else []):
            cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]
            want = [r.get("goals", ""), r.get("assists", "")]
            if all(w in cells for w in want if w): okrow = True; break
        if okrow: ok += 1
        else: notes.append(f"{mid}/{aid}")
    res(name, ok, len(S), notes)
def v_fin(name):
    ok = 0; notes = []; S = sample(rows(name))
    for r in S:
        u = r["source_url"].split(" | ")[0]
        rec = {}
        with open(os.path.join(ROOT, "raw", "leijonat_1212", "RECEIPTS.csv"), newline="", encoding="utf-8") as f:
            for x in csv.DictReader(f): rec[x["url"]] = x["raw_path"]
        break
    rec = {}
    with open(os.path.join(ROOT, "raw", "leijonat_1212", "RECEIPTS.csv"), newline="", encoding="utf-8") as f:
        for x in csv.DictReader(f):
            if x["http_status"] == "200": rec[x["url"]] = x["raw_path"]
    for r in S:
        u = r["source_url"].split(" | ")[0]
        try: d = json.loads(gzip.open(os.path.join(ROOT, rec[u])).read())
        except Exception: notes.append("no raw"); continue
        txt = json.dumps(d, ensure_ascii=False)
        if name == "fin_games":
            g = [g for b in d for g in b["Games"] if str(g["GameID"]) == r["game_id"]]
            good = bool(g) and str(g[0].get("HomeGoals", "")) == r["home_goals"] and str(g[0].get("AwayGoals", "")) == r["away_goals"]
        elif name == "fin_player_games":
            nm = r["player_name"]
            ru = r["source_url"].split(" | ")[1]; rd = json.loads(gzip.open(os.path.join(ROOT, rec[ru])).read())
            side = rd["homeRoster" if r["side"] == "home" else "awayRoster"]
            good = any(f"{p['PlayerLastName']} {p['PlayerFirstName']}".strip() == nm and str(p["PlayerJerseyNr"]) == r["jersey"] for p in side)
            if good and r["goals_from_events"] != "0":
                good = txt.count(f'"ScorerJersey": {r["jersey"]},') >= int(r["goals_from_events"])
        elif name == "fin_game_events":
            good = r["event_type"] in txt and (r["game_time_s"] == "" or f'"GameTime": {r["game_time_s"]}' in txt)
        else:
            good = False
        if good: ok += 1
        else: notes.append(f"{r.get('game_id')}")
    res(name, ok, len(S), notes)

def v_he(name):
    """he_player_games: re-read the raw box page; find the player's table row by site player id (link) and compare G A Pt +/- Sh PIM."""
    rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "raw", "hockeyeast_1212", "RECEIPTS.csv"), encoding="utf-8")) if r["http_status"] == "200"}
    ok = 0; notes = []; S = sample(rows(name))
    for r in S:
        rc = rec.get(r["source_url"])
        if not rc: notes.append("no receipt"); continue
        t = gzip.open(os.path.join(ROOT, rc["raw_path"]), "rt", encoding="utf-8", errors="replace").read()
        found = None
        for tr in re.findall(r"<tr>\s*<td nowrap>.*?</tr>", t, re.S):
            if re.search(r"[=/]%s\b" % re.escape(r["player_id"]), tr) and r["player"].split()[-1] in tr:
                cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                found = cells; break
        if not found: notes.append(f"{r['game_key']}/{r['player']} row not found"); continue
        want = [r["g"], r["a"], r["pts"], r["plus_minus"], r["sh"], r["pim"]]
        if found[1:7] == want: ok += 1
        else: notes.append(f"{r['game_key']}/{r['player']}: raw {found[1:7]} vs {want}")
    res(name, ok, len(S), notes)
def v_he_goalies(name):
    rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "raw", "hockeyeast_1212", "RECEIPTS.csv"), encoding="utf-8")) if r["http_status"] == "200"}
    ok = 0; notes = []; S = sample(rows(name))
    for r in S:
        rc = rec.get(r["source_url"])
        if not rc: notes.append("no receipt"); continue
        t = re.sub(r"<[^>]+>", " ", gzip.open(os.path.join(ROOT, rc["raw_path"]), "rt", encoding="utf-8", errors="replace").read()); t = re.sub(r"\s+", " ", t)
        i = t.find(r["player"])
        seg = t[i:i + 160] if i >= 0 else ""
        if i >= 0 and all(re.search(r"\b%s\b" % re.escape(str(r[c])), seg) for c in ("ga",) if r.get(c, "") != ""): ok += 1
        else: notes.append(f"{r['game_key']}/{r['player']}")
    res(name, ok, len(S), notes)
def c_he():
    G = rows("he_games"); P = rows("he_player_games"); n = collections.Counter(); bad = []
    byg = collections.defaultdict(list)
    for r in P: byg[r["game_key"]].append(r)
    for g in G:
        ps = byg.get(g["game_key"], []); n["games"] += 1
        for side in ("away", "home"):
            tg = int(g[side + "_goals"]); pg = sum(int(x["g"] or 0) for x in ps if x["side"] == side)
            n["player goals == team goals"] += (tg == pg)
            if tg != pg: bad.append((g["game_key"], side, tg, pg))
            if g[side + "_shots"] != "":
                n["shots compared"] += 1; n["player shots == team shots"] += (int(g[side + "_shots"]) == sum(int(x["sh"] or 0) for x in ps if x["side"] == side))
    for k, v in n.items(): print("CHECK he:", k, v)
    print("   differ goals", len(bad), bad[:6])
def c_oly():
    """internal consistency of the Olympedia tables"""
    import collections
    M = rows("oly_hockey_matches"); PG = rows("oly_hockey_player_games"); EV = rows("oly_hockey_match_events"); PT = rows("oly_hockey_player_tournament"); TT = rows("oly_hockey_team_tournament")
    n = collections.Counter(); bad = collections.defaultdict(list)
    toi = lambda x: int(x) if x not in ("", None) else 0
    pgm = collections.defaultdict(list); tot_rows = collections.defaultdict(dict)
    for r in PG:
        if r["position"] == "Team Totals": tot_rows[r["match_page_id"]][r["team"]] = r
        else: pgm[r["match_page_id"]].append(r)
    for mid, d in tot_rows.items():
        for team, t in d.items():
            pl = [r for r in pgm[mid] if r["team"] == team]
            ok = all(sum(toi(r[c]) for r in pl) == toi(t[c]) for c in ("goals", "assists", "pim", "saves"))
            n["team-totals row == sum of its player rows (G, A, PIM, saves)"] += ok; n["team-totals rows"] += 1
            if not ok and len(bad["totals"]) < 6: bad["totals"].append((mid, team, [sum(toi(r[c]) for r in pl) for c in ("goals", "assists", "pim", "saves")], [t[c] for c in ("goals", "assists", "pim", "saves")]))
    ev = collections.defaultdict(list)
    for r in EV: ev[r["match_page_id"]].append(r)
    toi = lambda x: int(x) if x not in ("", None) else 0
    for m in M:
        mid = m["match_page_id"]; hs, as_ = int(m["home_score"]), int(m["away_score"])
        ps_h = [toi(x) for x in m["period_scores_home"].split("|") if x != ""]; ps_a = [toi(x) for x in m["period_scores_away"].split("|") if x != ""]
        so = any(e["kind"] == "shootout" for e in ev[mid])
        n["matches"] += 1
        n["period scores sum == final score (non-shootout games)"] += (so or (sum(ps_h) == hs and sum(ps_a) == as_)); n["non-shootout-or-ok denominators"] += 1
        if not (so or (sum(ps_h) == hs and sum(ps_a) == as_)): bad["period"].append((mid, m["score_text"], ps_h, ps_a))
        gh = sum(toi(r["goals"]) for r in pgm[mid] if r["team"] == m["home_team"]); ga = sum(toi(r["goals"]) for r in pgm[mid] if r["team"] == m["away_team"])
        ok = (gh == hs - (1 if so and hs > as_ else 0) and ga == as_ - (1 if so and as_ > hs else 0)) or (gh == hs and ga == as_)
        n["player goals sum == team score (shoot-out winner excluded)"] += ok
        if not ok: bad["players"].append((mid, m["score_text"], gh, ga, so))
        ngoal = sum(1 for e in ev[mid] if e["kind"] == "goal")
        n["goal list rows == total goals (shoot-out winner excluded)"] += (ngoal in (hs + as_, hs + as_ - 1 if so else -9))
        if ngoal not in (hs + as_, hs + as_ - 1 if so else -9): bad["goals"].append((mid, m["score_text"], ngoal, so))
    # tournament totals vs per-game lines
    agg = collections.defaultdict(lambda: collections.Counter())
    for r in PG:
        if r["position"] == "Team Totals": continue
        k = (r["event_id"], r["athlete_id"]); agg[k]["gp"] += 1
        for c in ("goals", "assists", "pim"): agg[k][c] += toi(r[c])
    for r in PT:
        k = (r["event_id"], r["athlete_id"]); a = agg.get(k)
        if not a or r["gp"] == "": continue
        n["player-tournaments compared"] += 1
        ok = a["gp"] == toi(r["gp"]) and a["goals"] == toi(r["goals"]) and a["assists"] == toi(r["assists"]) and a["pim"] == toi(r["pim"])
        n["tournament GP/G/A/PIM == sum of match lines"] += ok
        if not ok and len(bad["tour"]) < 8: bad["tour"].append((r["event"], r["athlete"], r["gp"], a["gp"], r["goals"], a["goals"], r["assists"], a["assists"], r["pim"], a["pim"]))
    for k, v in n.items(): print("CHECK oly:", k, v)
    for k, v in bad.items(): print("   differ", k, len(v), v[:6])

CHECKS = {"nhl2021_skater_box": v_nhl2021_skater_box, "nhl2021_goalie_box": v_nhl2021_goalie_box, "dk_skater_season": lambda: v_dk("dk_skater_season", False),
          "dk_goalie_season": lambda: v_dk("dk_goalie_season", True), "liiga_goalie_game_logs": v_liiga_gk, "swe_player_games": lambda: v_swe("swe_player_games", "sk"),
          "swe_goalie_games": lambda: v_swe("swe_goalie_games", "gk"), "oly_hockey_player_games": lambda: v_oly("oly_hockey_player_games"),
          "oly_hockey_player_tournament": lambda: v_oly("oly_hockey_player_tournament"), "fin_games": lambda: v_fin("fin_games"), "fin_player_games": lambda: v_fin("fin_player_games"),
          "fin_game_events": lambda: v_fin("fin_game_events"), "oly_consistency": c_oly, "he_player_games": lambda: v_he("he_player_games"), "he_goalie_games": lambda: v_he_goalies("he_goalie_games"), "he_consistency": c_he}
if __name__ == "__main__":
    for k in (sys.argv[1:] or CHECKS):
        try: CHECKS[k]()
        except Exception as e: print("VERIFY", k, "ERROR", type(e).__name__, str(e)[:150])
