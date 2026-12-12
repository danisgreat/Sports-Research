"""Hand-check: 20 random output rows per source recomputed from the underlying match-level tables with plain csv / dict code (no pandas
roll-up, no shared code with the builders except the column names). Seeded sample, results in logs/verify_<source>.txt and data/verify_summary.csv.
Run: python3 -I verify.py [source ...]"""
import sys, os, csv, gzip, glob, re, random, json, unicodedata
from collections import defaultdict
import pandas as pd

B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
OUT = B + "/player_year/soccer"
DATA = OUT + "/data"
LOGS = OUT + "/logs"
CUTOFF = "2026-12-09"
SEED = 20261212
N = 20
csv.field_size_limit(10**9)


def rows(path):
    if not path.startswith("/"):
        path = B + "/" + path
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            yield r


def read_out(name):
    fs = sorted(glob.glob(f"{DATA}/{name}.csv")) + sorted(glob.glob(f"{DATA}/{name}.csv.gz")) + sorted(glob.glob(f"{DATA}/{name}_part*.csv.gz"))
    return pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in fs], ignore_index=True)


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def ssum(vals):
    v = [fnum(x) for x in vals if x not in (None, "")]
    v = [x for x in v if x is not None]
    return sum(v) if v else None


def norm_date(s):
    return s[:10] if s and re.match(r"^\d{4}-\d{2}-\d{2}", s) else None


def toks(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


def compare(out_row, rec, statcols):
    """-> list of (col, output, recomputed) differences"""
    diffs = []
    for c in statcols:
        o = out_row[c]
        o = None if o == "" else float(o)
        r = rec.get(c)
        if o is None and r is None:
            continue
        if o is None or r is None or abs(o - r) > 1e-5:
            diffs.append((c, o, r))
    return diffs


def run(source, table, statcols, keycols, recompute_all):
    """Two samples: 20 uniformly random rows (seed 20261212) and 20 'busy' rows (top quartile by number of non-zero stat columns, seed 7)."""
    out = read_out(table)
    res = {}
    for label, pool_idx, seed in (("random", list(range(len(out))), SEED),
                                  ("busy", None, 7)):
        if pool_idx is None:
            nz = (out[statcols].apply(pd.to_numeric, errors="coerce").fillna(0) != 0).sum(axis=1)
            pool_idx = list(out.index[nz >= nz.quantile(0.75)])
        rnd = random.Random(seed)
        idx = rnd.sample(pool_idx, min(N, len(pool_idx)))
        sample = [out.iloc[i].to_dict() for i in idx]
        recs = recompute_all(sample)
        lines = [f"verify {source} [{label} sample]: {len(sample)} rows (seed {seed}) of {len(out)} output rows, columns compared: {len(statcols)}"]
        ok = 0
        nonblank = 0
        for s, rc in zip(sample, recs):
            nonblank += sum(1 for c in statcols if s[c] != "" and fnum(s[c]) not in (None, 0.0))
            d = compare(s, rc, statcols)
            key = " | ".join(f"{k}={s.get(k, '')}" for k in keycols)
            if not d:
                ok += 1
                lines.append(f"OK   {key}")
            else:
                lines.append(f"MISS {key}: " + "; ".join(f"{c}: output={o} recomputed={r}" for c, o, r in d))
        lines.append(f"cells compared: {len(sample) * len(statcols)}, of which non-blank and non-zero in the output: {nonblank}")
        lines.append(f"RESULT {source} [{label}]: {ok}/{len(sample)} rows equal")
        with open(f"{LOGS}/verify_{source}_{label}.txt", "w") as f:
            f.write("\n".join(lines) + "\n")
        print(lines[-1])
        res[label] = (len(sample), ok, nonblank)
    return dict(source=source, columns_compared=len(statcols), random_rows_checked=res["random"][0], random_rows_equal=res["random"][1],
                random_nonzero_cells=res["random"][2], busy_rows_checked=res["busy"][0], busy_rows_equal=res["busy"][1], busy_nonzero_cells=res["busy"][2], seed=SEED)


def statcols_of(table, first, last):
    h = list(read_out(table).columns)
    return h[h.index(first):h.index(last) + 1]


# =============================================================================================== fotmob
FM_MAP = {"minutes_played": "minutes", "goals": "goals", "assists": "assists", "owngoal": "own_goals", "total_shots": "shots", "ShotsOnTarget": "shots_on_target",
          "ShotsOffTarget": "shots_off_target", "blocked_shots": "shots_blocked_by_opponent", "chances_created": "chances_created",
          "big_chance_missed_title": "big_chances_missed", "big_chance_created_team_title": "big_chances_created", "accurate_passes": "passes_completed",
          "accurate_passes_total": "passes_attempted", "long_balls_accurate": "long_balls_completed", "long_balls_accurate_total": "long_balls_attempted",
          "accurate_crosses": "crosses_completed", "accurate_crosses_total": "crosses_attempted", "dribbles_succeeded": "dribbles_completed",
          "dribbles_succeeded_total": "dribbles_attempted", "touches": "touches", "touches_opp_box": "touches_in_opposition_box",
          "passes_into_final_third": "passes_into_final_third", "line_breaking_passes": "line_breaking_passes", "dispossessed": "dispossessed",
          "recoveries": "recoveries", "clearances": "clearances", "headed_clearance": "headed_clearances", "defensive_actions": "defensive_actions",
          "tackles": "tackles", "interceptions": "interceptions", "shot_blocks": "blocks", "dribbled_past": "dribbled_past", "duel_won": "duels_won",
          "duel_lost": "duels_lost", "ground_duels_won": "ground_duels_won", "ground_duels_won_total": "ground_duels_attempted", "aerials_won": "aerial_duels_won",
          "aerials_won_total": "aerial_duels_attempted", "fouls": "fouls_committed", "was_fouled": "fouls_drawn", "Offsides": "offsides", "corners": "corners",
          "shots_woodwork": "hit_woodwork", "clearance_off_the_line": "clearances_off_the_line", "conceded_penalties": "penalties_conceded",
          "penalties_won": "penalties_won", "last_man_tackle": "last_man_tackles", "errors_led_to_goal": "errors_led_to_goal", "errors_led_to_shot": "errors_led_to_shot",
          "missed_penalty": "penalties_missed", "saves": "gk_saves", "saves_inside_box": "gk_saves_inside_box", "goals_conceded": "gk_goals_conceded",
          "keeper_diving_save": "gk_diving_saves", "punches": "gk_punches", "keeper_sweeper": "gk_sweeper_actions", "keeper_high_claim": "gk_high_claims",
          "player_throws": "gk_throws", "saved_penalties": "gk_penalties_saved", "saved_penalties_in_shootout": "gk_shootout_penalties_saved",
          "expected_goals": "xg", "expected_goals_on_target_variant": "xgot", "expected_goals_non_penalty": "npxg", "expected_assists": "xa"}


def rc_fotmob(sample):
    pids = {s["source_player_id"] for s in sample}
    match = {}
    for r in rows("soccer_r2/data/fotmob_matches.csv.gz"):
        match[r["match_id"]] = (r["league"], r["season"], norm_date(r["kickoff_utc"]))
    ps = defaultdict(list)
    for r in rows("soccer_r2/data/fotmob_player_stats.csv.gz"):
        if r["player_id"] in pids:
            ps[r["player_id"]].append(r)
    roles = defaultdict(set)
    for r in rows("soccer_r2/data/fotmob_lineups.csv.gz"):
        if r["player_id"] in pids:
            roles[(r["match_id"], r["player_id"])].add(r["role"])
    cards = defaultdict(lambda: defaultdict(int))
    pens = defaultdict(int)
    for r in rows("soccer_r2/data/fotmob_events.csv.gz"):
        if r["list_name"] != "events" or r["player_id"] not in pids:
            continue
        k = (r["match_id"], r["player_id"])
        if r["event_type"] == "Card":
            cards[k][r["card"]] += 1
        if r["event_type"] == "Goal" and r["goal_description"] == "Penalty" and r["own_goal"] != "TRUE":
            pens[k] += 1
    res = []
    for s in sample:
        acc = defaultdict(list)
        for r in ps[s["source_player_id"]]:
            m = match.get(r["match_id"])
            if not m or m[0] != s["competition"] or m[1] != s["season_label"] or m[2] is None or m[2] > CUTOFF or m[2][:4] != s["calendar_year"] or r["team_id"] != s["team_id"]:
                continue
            key = (r["match_id"], r["player_id"])
            st = "starter" in roles[key]
            sub = "sub" in roles[key]
            others = any(r[c] != "" for c in FM_MAP if c != "minutes_played")
            app = 1 if (r["minutes_played"] != "" or others or st) else 0
            cd = cards.get(key, {})
            if not (app or cd.get("Yellow", 0) + cd.get("YellowRed", 0) + cd.get("Red", 0)):
                continue
            for c, o in FM_MAP.items():
                acc[o].append(r[c])
            acc["appearances"].append(app)
            acc["starts"].append(1 if st else 0)
            acc["sub_appearances"].append(1 if (sub and not st and app) else 0)
            acc["yellow_cards"].append(cd.get("Yellow", 0))
            acc["second_yellow_red_cards"].append(cd.get("YellowRed", 0))
            acc["straight_red_cards"].append(cd.get("Red", 0))
            acc["penalty_goals"].append(pens.get(key, 0))
            acc["games_with_xg"].append(1 if r["expected_goals"] != "" else 0)
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


# =============================================================================================== fox
FOX_PREFIX = ["international-club-friendlies", "efl-cup", "eredivisie", "europa-league", "laliga-2", "ligue1", "paraguayan-primera-division", "chilean-primera-division",
              "australian-a-league-women", "fifa-arab-cup", "friendlies-men", "italian-coppa-italia", "ncaa-mens-soccer", "scottish-cup"]


def fox_group(c):
    if c.startswith("OTHER:"):
        for p in FOX_PREFIX:
            if c[6:] == p or c[6:].startswith(p + "-"):
                return "OTHER:" + p
    return c


def rc_fox(sample):
    games = {}
    for r in rows("fox_r2/data/soccer/games.csv"):
        games[r["game_id"]] = (fox_group(r["competition"]), r["season"], r["date"], r["is_final"], r["home_team"], r["away_team"])
    pids = {s["source_player_id"] for s in sample}
    byg = defaultdict(list)
    anyev = defaultdict(bool)
    for r in rows("fox_r2/data/soccer/lineups.csv"):
        if r["events"] != "":
            anyev[r["game_id"]] = True
        m = re.search(r"athletes/(\d+)", r["player_uri"])
        if m and m.group(1) in pids:
            byg[(m.group(1), r["game_id"], r["side"])].append(r)
    res = []
    T = r"\d+(?:\+\d+)?'"
    for s in sample:
        acc = defaultdict(list)
        for (pid, gid, side), rs in byg.items():
            if pid != s["source_player_id"]:
                continue
            g = games.get(gid)
            if not g or g[3] != "True" or g[2] > CUTOFF or g[0] != s["competition"] or g[1] != s["season_label"] or g[2][:4] != s["calendar_year"]:
                continue
            team = rs[0]["team"] or (g[4] if side == "home" else g[5])
            if team != s["team"]:
                continue
            starter = any(r["role"] == "STARTERS" for r in rs)
            cnt = defaultdict(int)
            for r in rs:
                for tok in r["events"].split(";"):
                    tok = tok.strip()
                    n = len(re.findall(T, tok))
                    for name, key in (("Own Goal", "own_goals"), ("Goal", "goals"), ("Yellow and Red Card", "second_yellow_red_cards"), ("Yellow Card", "yellow_cards"), ("Red Card", "red_cards")):
                        if tok.startswith(name):
                            cnt[key] += n
                            break
                    else:
                        if tok.startswith("Sub In"):
                            cnt["sub_in"] = max(cnt["sub_in"], max(n, 1))
                        elif tok.startswith("Sub Out"):
                            cnt["sub_out"] += max(n, 1)
            ev = anyev[gid]
            app = 1 if (starter or (ev and cnt["sub_in"] > 0)) else 0
            if not starter and not ev:
                continue
            ncard = sum(cnt[k] for k in ("yellow_cards", "second_yellow_red_cards", "red_cards", "goals", "own_goals")) if ev else 0
            if not (app or ncard):
                continue
            acc["appearances"].append(app)
            acc["starts"].append(1 if starter else 0)
            acc["matches_with_event_text"].append(1 if ev else 0)
            acc["sub_appearances"].append((1 if (not starter and cnt["sub_in"] > 0) else 0) if ev else None)
            acc["subbed_off"].append((1 if cnt["sub_out"] > 0 else 0) if ev else None)
            for k in ("goals", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"):
                acc[k].append(cnt[k] if ev else None)
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


# =============================================================================================== futbol24
def rc_futbol24(sample):
    matches = {}
    for r in rows("browser_r2/data/f24_matches.csv.gz"):
        matches[r["match_id"]] = r
    want = defaultdict(list)   # match -> sample indexes
    for i, s in enumerate(sample):
        for mid, r in matches.items():
            pass
    sel = {}
    for mid, r in matches.items():
        d = norm_date(r["date"])
        if d is None or d > CUTOFF or r["status"] == "Postp.":
            continue
        for i, s in enumerate(sample):
            if r["league"] == s["competition"] and r["season"] == s["season_label"] and d[:4] == s["calendar_year"] and s["team"] in (r["team1"], r["team2"]):
                sel.setdefault(mid, []).append(i)
    lu = defaultdict(list)
    for r in rows("browser_r2/data/f24_lineups.csv.gz"):
        if r["match_id"] in sel:
            lu[(r["match_id"], r["side"])].append(r)
    evs = defaultdict(list)
    for r in rows("browser_r2/data/f24_events.csv.gz"):
        if r["match_id"] in sel and r["kind"] == "action":
            evs[r["match_id"]].append(r)

    def attach(mid, side, name):
        c = [(p["person"], toks(p["person"])) for p in lu[(mid, side)]]
        t = toks(name)
        e1 = [p for p, x in c if x == t]
        if len(e1) == 1:
            return e1[0]
        if len(e1) > 1:
            return None
        w = [p for p, x in c if sorted(x) == sorted(t)]
        if len(w) == 1:
            return w[0]
        sn = [p for p, x in c if x and t and x[-1] == t[-1]]
        if len(sn) == 1:
            return sn[0]
        sb = [p for p, x in c if x and (set(x) >= set(t) or set(t) >= set(x))]
        if len(sb) == 1:
            return sb[0]
        return None

    res = [defaultdict(list) for _ in sample]
    for mid, idxs in sel.items():
        r = matches[mid]
        per = defaultdict(lambda: defaultdict(float))    # (side, name) -> stats
        seenl = {}
        for side in ("home", "away"):
            for p in lu[(mid, side)]:
                k = (side, p["person"])
                a = 1 if (p["role"] == "starter" or p["sub_minute"] != "") else 0
                st = per[k]
                st["appearances"] = max(st["appearances"], a)
                st["starts"] = max(st["starts"], 1 if p["role"] == "starter" else 0)
                st["sub_appearances"] = max(st["sub_appearances"], 1 if (p["role"] == "bench" and p["sub_minute"] != "") else 0)
                st["subbed_off"] = max(st["subbed_off"], 1 if (p["role"] == "starter" and p["sub_minute"] != "") else 0)
                seenl[k] = True
        SD = {"host": "home", "guest": "away"}
        OP = {"home": "away", "away": "home"}
        for e in evs[mid]:
            es = SD.get(e["side"])
            if es is None or not e["player"]:
                continue
            t = e["type"]
            credits = []
            if t in ("Goal", "Penal"):
                credits.append((es, e["player"], "goals"))
                if t == "Penal":
                    credits.append((es, e["player"], "penalty_goals"))
                if e["related_player"]:
                    credits.append((es, e["related_player"], "assists"))
            elif t == "Own Goal":
                credits.append((OP[es], e["player"], "own_goals"))
            elif t == "Missed Penal":
                credits.append((es, e["player"], "penalties_missed"))
            elif t == "Yellow Card":
                credits.append((es, e["player"], "yellow_cards"))
            elif t == "Yellow/Red card":
                credits.append((es, e["player"], "second_yellow_red_cards"))
            elif t == "Red Card":
                credits.append((es, e["player"], "red_cards"))
            for side, name, stat in credits:
                person = attach(mid, side, name)
                k = (side, person if person is not None else name)
                per[k][stat] += 1
                if person is None:
                    per[k]["_events_only"] = 1
        for i in idxs:
            s = sample[i]
            side = "home" if r["team1"] == s["team"] else "away"
            k = (side, s["player_name"])
            if k not in per:
                continue
            st = per[k]
            evonly = st.get("_events_only", 0) == 1 and k not in seenl
            S = ["goals", "penalty_goals", "assists", "own_goals", "penalties_missed", "yellow_cards", "second_yellow_red_cards", "red_cards"]
            if st["appearances"] == 0 and not evonly and sum(st[x] for x in S) == 0:
                continue
            for c in ["appearances", "starts", "sub_appearances", "subbed_off"] + S:
                res[i][c].append(st[c])
            res[i]["match_rows_from_events_only"].append(1 if evonly else 0)
    return [{c: ssum(v) for c, v in d.items()} for d in res]


# =============================================================================================== pl_sdp
def rc_pl_sdp(sample):
    matches = {}
    for r in rows("soccer_r2/data/pl_sdp_matches.csv"):
        matches[r["match_id"]] = (r["season"], norm_date(r["kickoff"]), r["home_team_id"], r["away_team_id"])
    pids = {s["source_player_id"] for s in sample}
    lu = {}
    for r in rows("soccer_r2/data/pl_sdp_lineups.csv.gz"):
        if r["player_id"] in pids:
            lu[(r["match_id"], r["player_id"])] = r
    cr = defaultdict(lambda: defaultdict(int))   # (match, pid) -> stats
    sides = {}
    for r in rows("soccer_r2/data/pl_sdp_events.csv.gz"):
        mid = r["match_id"]
        t = r["event_type"]
        if t == "goal":
            if r["player_id"] in pids:
                if r["goal_type"] == "Own":
                    cr[(mid, r["player_id"])]["own_goals"] += 1
                else:
                    cr[(mid, r["player_id"])]["goals"] += 1
                    if r["goal_type"] == "Penalty":
                        cr[(mid, r["player_id"])]["penalty_goals"] += 1
            if r["goal_type"] != "Own" and r["assist_player_id"] in pids:
                cr[(mid, r["assist_player_id"])]["assists"] += 1
        elif t == "card" and r["player_id"] in pids:
            k = {"Yellow": "yellow_cards", "SecondYellow": "second_yellow_red_cards", "StraightRed": "red_cards"}.get(r["card_type"])
            if k:
                cr[(mid, r["player_id"])][k] += 1
        elif t == "sub":
            if r["player_on_id"] in pids:
                cr[(mid, r["player_on_id"])]["sub_on"] += 1
            if r["player_off_id"] in pids:
                cr[(mid, r["player_off_id"])]["subbed_off"] += 1
    res = []
    for s in sample:
        acc = defaultdict(list)
        pid = s["source_player_id"]
        for (mid, p), st in list(cr.items()) + [((m, q), {}) for (m, q) in lu if q == pid and (m, q) not in cr]:
            if p != pid:
                continue
            m = matches.get(mid)
            if not m or m[1] is None or m[1] > CUTOFF or m[0] != s["season_label"] or m[1][:4] != s["calendar_year"]:
                continue
            l = lu.get((mid, pid))
            tid = l["team_id"] if l else None
            if tid is None:
                # event-only player: team from the event side is not stored in cr; fall back to skipping (checked via lineups)
                continue
            if tid != s["team_id"]:
                continue
            starter = l is not None and l["role"] == "starter"
            app = 1 if (starter or st.get("sub_on", 0) > 0) else 0
            evsum = sum(st.get(k, 0) for k in ("goals", "assists", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"))
            if not (app or evsum):
                continue
            acc["appearances"].append(app)
            acc["starts"].append(1 if starter else 0)
            acc["sub_appearances"].append(1 if (not starter and st.get("sub_on", 0) > 0) else 0)
            acc["subbed_off"].append(1 if st.get("subbed_off", 0) > 0 else 0)
            for k in ("goals", "penalty_goals", "assists", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"):
                acc[k].append(st.get(k, 0))
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


# =============================================================================================== statsbomb (r2 events)
def rc_statsbomb(sample):
    m = {}
    for r in rows("soccer_r2/data/statsbomb_matches.csv"):
        m[r["match_id"]] = r
    pids = {s["source_player_id"] for s in sample}
    endm = defaultdict(float)
    evs = []
    for r in rows("soccer_r2/data/statsbomb_events.csv.gz"):
        try:
            per = int(r["period"])
        except Exception:
            continue
        if per > 4:
            continue
        t = int(r["minute"]) + int(r["second"]) / 60
        if t > endm[r["match_id"]]:
            endm[r["match_id"]] = t
        if r["player_id"] in pids:
            evs.append(r)
    eids = {r["id"] for r in evs}
    det = {}
    for r in rows("soccer_r2/data/statsbomb_event_details.csv.gz"):
        if r["event_id"] in eids:
            det[r["event_id"]] = r
    lu = defaultdict(list)
    for r in rows("soccer_r2/data/statsbomb_lineups.csv.gz"):
        if r["player_id"] in pids:
            lu[(r["match_id"], r["player_id"])].append(r)
    byk = defaultdict(list)
    for r in evs:
        byk[(r["match_id"], r["player_id"])].append(r)

    def mm(t):
        if not t or ":" not in t:
            return None
        a, b = t.split(":")[:2]
        return int(a) + int(b) / 60
    SAVES = {"Shot Saved", "Shot Saved to Post", "Penalty Saved", "Save", "Shot Saved Off Target"}
    res = []
    for s in sample:
        acc = defaultdict(list)
        for (mid, pid), L in lu.items():
            if pid != s["source_player_id"]:
                continue
            mt = m[mid]
            d = mt["match_date"]
            if mt["competition_name"] != s["competition"] or mt["season_name"] != s["season_label"] or d[:4] != s["calendar_year"] or d > CUTOFF:
                continue
            if L[0]["team_id"] != s["team_id"]:
                continue
            sp = [r for r in L if r["position"] != ""]
            if not sp:
                continue
            minutes = 0.0
            for r in sp:
                on = mm(r["from"])
                off = mm(r["to"]) if r["to"] else endm[mid]
                minutes += off - on
            cards = []
            for r in L:
                if r["cards"]:
                    cards += json.loads(r["cards"])
            c = defaultdict(float)
            xg = None
            for e in byk.get((mid, pid), []):
                dd = det.get(e["id"], {})
                t = e["type"]
                if t == "Shot":
                    c["shots"] += 1
                    if dd.get("shot_outcome") in ("Goal", "Saved", "Saved to Post"):
                        c["shots_on_target"] += 1
                    if dd.get("shot_outcome") == "Goal":
                        c["goals"] += 1
                        if dd.get("shot_type") == "Penalty":
                            c["penalty_goals"] += 1
                    if e["shot_statsbomb_xg"] != "":
                        xg = (xg or 0) + float(e["shot_statsbomb_xg"])
                if t == "Pass":
                    c["passes"] += 1
                    if dd.get("pass_outcome", "") == "":
                        c["passes_completed"] += 1
                    if dd.get("pass_cross") == "TRUE":
                        c["crosses"] += 1
                if dd.get("pass_goal_assist") == "TRUE":
                    c["assists"] += 1
                if dd.get("pass_shot_assist") == "TRUE":
                    c["key_passes"] += 1
                if t == "Dribble":
                    c["dribbles_attempted"] += 1
                    if dd.get("dribble_outcome") == "Complete":
                        c["dribbles_completed"] += 1
                if t == "Duel" and dd.get("duel_type") == "Tackle":
                    c["tackles"] += 1
                for typ, col in (("Interception", "interceptions"), ("Clearance", "clearances"), ("Block", "blocks"), ("Ball Recovery", "ball_recoveries"), ("Pressure", "pressures"),
                                 ("Foul Committed", "fouls_committed"), ("Foul Won", "fouls_won"), ("Dispossessed", "dispossessed"), ("Miscontrol", "miscontrols"),
                                 ("Dribbled Past", "dribbled_past"), ("Offside", "offsides"), ("Own Goal Against", "own_goals")):
                    if t == typ:
                        c[col] += 1
                if t == "Goal Keeper":
                    if dd.get("goalkeeper_type") in SAVES:
                        c["gk_saves"] += 1
                    if dd.get("goalkeeper_type") in ("Goal Conceded", "Penalty Conceded"):
                        c["gk_goals_conceded"] += 1
            started = any(r["start_reason"] == "Starting XI" for r in sp)
            acc["appearances"].append(1)
            acc["starts"].append(1 if started else 0)
            acc["sub_appearances"].append(0 if started else 1)
            acc["minutes"].append(round(minutes, 1))
            for col in ("shots", "shots_on_target", "goals", "penalty_goals", "assists", "key_passes", "passes", "passes_completed", "crosses", "dribbles_attempted",
                        "dribbles_completed", "tackles", "interceptions", "clearances", "blocks", "ball_recoveries", "pressures", "fouls_committed", "fouls_won",
                        "dispossessed", "miscontrols", "dribbled_past", "offsides", "gk_saves", "gk_goals_conceded", "own_goals"):
                acc[col].append(c[col])
            acc["xg"].append(xg)
            acc["games_with_xg"].append(1 if xg is not None else 0)
            acc["yellow_cards"].append(sum(1 for x in cards if x["card_type"] == "Yellow Card"))
            acc["second_yellow_red_cards"].append(sum(1 for x in cards if x["card_type"] == "Second Yellow"))
            acc["red_cards"].append(sum(1 for x in cards if x["card_type"] == "Red Card"))
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


def rc_statsbomb_r1(sample):
    games = {r["sb_match_id"]: r for r in rows("soccer/data/statsbomb_games.csv")}
    pids = {s["source_player_id"] for s in sample}
    prs = defaultdict(list)
    for r in rows("soccer/data/player_game_stats.csv"):
        if r["player_id"] in pids:
            prs[r["player_id"]].append(r)
    MAPR = {"appeared": "appearances", "started": "starts", "minutes": "minutes", "goals": "goals", "penalty_goals": "penalty_goals", "assists": "assists", "shots": "shots",
            "shots_on_target": "shots_on_target", "passes": "passes", "passes_completed": "passes_completed", "fouls_committed": "fouls_committed", "saves": "gk_saves",
            "own_goals": "own_goals", "yellow_cards": "yellow_cards", "red_cards": "red_cards"}
    res = []
    for s in sample:
        acc = defaultdict(list)
        for r in prs[s["source_player_id"]]:
            g = games.get(r["sb_match_id"])
            if not g or g["competition"] != s["competition"] or g["season"] != s["season_label"] or g["date"][:4] != s["calendar_year"] or r["team"] != s["team"] or g["date"] > CUTOFF:
                continue
            if r["appeared"] != "1":
                continue
            for k, o in MAPR.items():
                acc[o].append(r[k])
            acc["sub_appearances"].append(1 if r["started"] == "0" else 0)
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


# =============================================================================================== 11v11
def rc_11v11(sample):
    D = "soccer_r2/data/"
    matches = {}
    for f in ("m11_matches.csv", "m11x_matches.csv"):
        for r in rows(D + f):
            matches[r["source_game_id"]] = r
    names = {s["player_name"] for s in sample}
    sel = {}
    for mid, r in matches.items():
        d = norm_date(r["date"])
        if d is None or d > CUTOFF or not re.match(r"^\s*\d+", r["home_score"] or "") or not re.match(r"^\s*\d+", r["away_score"] or ""):
            continue
        for i, s in enumerate(sample):
            if r["competition"] == s["competition"] and r["season"] == s["season_label"] and d[:4] == s["calendar_year"] and s["team"] in (r["home_team"], r["away_team"]):
                sel.setdefault(mid, []).append(i)
    lu = defaultdict(dict)
    haslu = set()
    for f in ("m11_lineups.csv", "m11x_lineups.csv.gz"):
        for r in rows(D + f):
            if r["source_game_id"] in sel:
                k = (r["side"], r["player"])
                lu[r["source_game_id"]][k] = max(lu[r["source_game_id"]].get(k, 0), 1 if r["role"] == "starter" else 0)
                haslu.add(r["source_game_id"])
    OP = {"home": "away", "away": "home"}
    cred = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    seen = set()
    for f in ("m11_goals.csv", "m11_own_goal_rows_old_competitions.csv", "m11x_goals.csv"):
        for r in rows(D + f):
            if r["source_game_id"] not in sel:
                continue
            key = (r["source_game_id"], r["side"], r["player"], r["minute"], r["type_title"])
            if key in seen:
                continue
            seen.add(key)
            mid = r["source_game_id"]
            if r["type_title"] == "Own goal":
                cred[mid][(OP[r["side"]], r["player"])]["own_goals"] += 1
            else:
                cred[mid][(r["side"], r["player"])]["goals"] += 1
                if r["type_title"] == "Penalty":
                    cred[mid][(r["side"], r["player"])]["penalty_goals"] += 1
    for f in ("m11_cards.csv", "m11x_cards.csv"):
        for r in rows(D + f):
            if r["source_game_id"] in sel:
                cred[r["source_game_id"]][(r["side"], r["player"])]["yellow_cards" if r["card"] == "Y" else "red_cards"] += 1
    for f in ("m11_subs.csv", "m11x_subs.csv"):
        for r in rows(D + f):
            if r["source_game_id"] in sel:
                cred[r["source_game_id"]][(r["side"], r["player_on"])]["sub_on"] += 1
                cred[r["source_game_id"]][(r["side"], r["player_off"])]["subbed_off"] += 1
    res = []
    for i, s in enumerate(sample):
        acc = defaultdict(list)
        for mid, idxs in sel.items():
            if i not in idxs:
                continue
            r = matches[mid]
            side = "home" if r["home_team"] == s["team"] else "away"
            k = (side, s["player_name"])
            inl = k in lu[mid]
            st = cred[mid].get(k, {})
            if not inl and not st:
                continue
            starter = lu[mid].get(k, 0)
            ev = sum(st.get(x, 0) for x in ("goals", "own_goals", "yellow_cards", "red_cards", "sub_on", "subbed_off"))
            if inl and starter == 0 and st.get("sub_on", 0) == 0 and ev == 0:
                continue
            app = (1.0 if (starter == 1 or st.get("sub_on", 0) > 0) else 0.0) if (inl or st.get("sub_on", 0) > 0) else None
            acc["appearances"].append(app)
            acc["starts"].append(float(starter) if inl else None)
            acc["sub_appearances"].append((1.0 if (starter == 0 and st.get("sub_on", 0) > 0) else 0.0) if inl else None)
            acc["subbed_off"].append(1.0 if st.get("subbed_off", 0) > 0 else 0.0)
            for c in ("goals", "penalty_goals", "own_goals", "yellow_cards", "red_cards"):
                acc[c].append(st.get(c, 0))
            acc["lineup_table_for_match"].append(1 if mid in haslu or mid in lineup_any(D) else 0)
            acc["match_rows_not_in_lineup"].append(0 if inl else 1)
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


_LA = {}


def lineup_any(D):
    if not _LA:
        for f in ("m11_lineups.csv", "m11x_lineups.csv.gz"):
            for r in rows(D + f):
                _LA[r["source_game_id"]] = 1
    return _LA


# =============================================================================================== small sources
def rc_skillcorner(sample):
    g = {r["source_game_id"]: r for r in rows("soccer_r2/data/skillcorner_games.csv")}
    pr = defaultdict(list)
    for r in rows("soccer_r2/data/skillcorner_player_game.csv"):
        pr[r["player_id"]].append(r)
    res = []
    for s in sample:
        acc = defaultdict(list)
        for r in pr[s["source_player_id"]]:
            gg = g.get(r["source_game_id"])
            if not gg or gg["competition_code"] != s["competition"] or gg["season"] != s["season_label"] or gg["date"][:4] != s["calendar_year"] or gg["date"] > CUTOFF or r["team"] != s["team"]:
                continue
            mp = fnum(r["minutes_played"])
            if not (mp and mp > 0):
                continue
            acc["appearances"].append(1)
            acc["starts"].append(r["started"])
            acc["sub_appearances"].append(1 if r["started"] == "0" else 0)
            for c, o in (("minutes_played", "minutes"), ("goals", "goals"), ("own_goals", "own_goals"), ("yellow_cards", "yellow_cards"), ("red_cards", "red_cards")):
                acc[o].append(r[c])
        res.append({c: ssum(v) for c, v in acc.items()})
    return res


def rc_brasileirao(sample):
    g = {r["source_game_id"]: r for r in rows("soccer_r2/data/brasileirao_games.csv")}
    names = {s["player_name"] for s in sample}
    res = [defaultdict(list) for _ in sample]
    cnt = [defaultdict(lambda: defaultdict(float)) for _ in sample]
    OP = {"home": "away", "away": "home"}
    for f, kind in (("brasileirao_goals.csv", "g"), ("brasileirao_cards.csv", "c")):
        for r in rows("soccer_r2/data/" + f):
            if r["player"] not in names:
                continue
            gg = g.get(r["source_game_id"])
            if not gg:
                continue
            side = "home" if r["team"] == gg["home_team"] else "away"
            for i, s in enumerate(sample):
                if r["player"] != s["player_name"] or gg["competition_code"] != s["competition"] or gg["season"] != s["season_label"] or gg["date"][:4] != s["calendar_year"] or gg["date"] > CUTOFF:
                    continue
                if kind == "g":
                    if r["goal_type"] == "Gol Contra":
                        tm = gg["away_team"] if side == "home" else gg["home_team"]
                        c = "own_goals"
                    else:
                        tm = r["team"]
                        c = "goals"
                    if tm != s["team"]:
                        continue
                    cnt[i][r["source_game_id"]][c] += 1
                    if r["goal_type"] == "Penalty":
                        cnt[i][r["source_game_id"]]["penalty_goals"] += 1
                else:
                    if r["team"] != s["team"]:
                        continue
                    cnt[i][r["source_game_id"]]["yellow_cards" if r["card"] == "Amarelo" else "red_cards"] += 1
    out = []
    for i, s in enumerate(sample):
        d = {}
        for c in ("goals", "penalty_goals", "own_goals", "yellow_cards", "red_cards"):
            d[c] = ssum([cnt[i][m].get(c, 0) for m in cnt[i]]) if cnt[i] else None
            if cnt[i] and d[c] is None:
                d[c] = 0.0
        out.append(d)
    return out


def rc_openfootball(sample):
    gs = {}
    for f in ("soccer/data/games.csv", "soccer_r2/data/games_openfootball_r2.csv"):
        for r in rows(f):
            gs[r["game_id"]] = r
    names = {s["player_name"] for s in sample}
    OP = {"home": "away", "away": "home"}
    out = []
    allg = []
    for f in ("soccer/data/goals.csv", "soccer_r2/data/goals_openfootball_r2.csv"):
        for r in rows(f):
            if r["player"] in names:
                allg.append(r)
    for s in sample:
        c = defaultdict(float)
        seen = False
        for r in allg:
            if r["player"] != s["player_name"]:
                continue
            g = gs.get(r["game_id"])
            if not g or g["status"] != "played" or g["competition_code"] != s["competition"] or g["season"] != s["season_label"] or g["date"][:4] != s["calendar_year"] or g["date"] > CUTOFF:
                continue
            if r["own_goal"] == "1":
                side = OP[r["side"]]
                key = "own_goals"
            else:
                side = r["side"]
                key = "goals"
            team = g["home_team"] if side == "home" else g["away_team"]
            if team != s["team"]:
                continue
            seen = True
            c[key] += 1
            if key == "goals" and r["penalty"] == "1":
                c["penalty_goals"] += 1
        out.append({k: c.get(k, 0.0) for k in ("goals", "penalty_goals", "own_goals")} if seen else {})
    return out


def rc_martj42(sample):
    res = {}
    for r in rows("soccer_r2/data/martj42_results.csv.gz"):
        k = (r["date"], r["home_team"], r["away_team"])
        res.setdefault(k, r)
    names = {s["player_name"] for s in sample}
    gsr = [r for r in rows("soccer_r2/data/martj42_goalscorers.csv.gz") if r["scorer"] in names or r["assist"] in names]
    out = []
    for s in sample:
        c = defaultdict(float)
        seen = False
        for r in gsr:
            m = res.get((r["date"], r["home_team"], r["away_team"]))
            if not m or m["tournament"] != s["competition"] or r["date"][:4] != s["calendar_year"] or r["date"] > CUTOFF:
                continue
            credited = "home" if r["team"] == r["home_team"] else "away"
            if r["scorer"] == s["player_name"]:
                if r["own_goal"] == "TRUE":
                    team = r["away_team"] if credited == "home" else r["home_team"]
                    if team == s["team"]:
                        c["own_goals"] += 1
                        seen = True
                else:
                    if r["team"] == s["team"]:
                        c["goals"] += 1
                        seen = True
                        if r["penalty"] == "TRUE":
                            c["penalty_goals"] += 1
            if r["own_goal"] != "TRUE" and r["assist"] == s["player_name"] and r["team"] == s["team"]:
                c["assists"] += 1
                seen = True
        out.append({k: c.get(k, 0.0) for k in ("goals", "penalty_goals", "own_goals", "assists")} if seen else {})
    return out


def rc_wikipedia(sample):
    bm = {r["box_id"]: r for r in rows("soccer_r2/data/wiki_footballbox_matches.csv")}
    names = {s["player_name"] for s in sample}
    gl = [r for r in rows("soccer_r2/data/wiki_footballbox_goals.csv") if r["player"] in names]
    OP = {"home": "away", "away": "home"}
    out = []
    for s in sample:
        c = defaultdict(float)
        seen = False
        for r in gl:
            m = bm.get(r["box_id"])
            if not m or r["player"] != s["player_name"] or not m["date"] or m["date"] > CUTOFF or m["competition_code"] != s["competition"] or m["season"] != s["season_label"] or m["date"][:4] != s["calendar_year"]:
                continue
            side = OP[r["side"]] if r["own_goal"] == "1" else r["side"]
            team = m["home_team"] if side == "home" else m["away_team"]
            if team != s["team"]:
                continue
            seen = True
            if r["own_goal"] == "1":
                c["own_goals"] += 1
            else:
                c["goals"] += 1
                if r["penalty"] == "1":
                    c["penalty_goals"] += 1
        out.append({k: c.get(k, 0.0) for k in ("goals", "penalty_goals", "own_goals")} if seen else {})
    return out


SPECS = {
    "fotmob": ("fotmob_player_year", ("appearances", "games_with_xg"), ["competition", "season_label", "calendar_year", "team", "player_name", "source_player_id"], rc_fotmob),
    "fox_soccer": ("fox_soccer_player_year", ("appearances", "red_cards"), ["competition", "season_label", "calendar_year", "team", "player_name", "source_player_id"], rc_fox),
    "futbol24": ("futbol24_player_year", ("appearances", "match_rows_from_events_only"), ["competition", "season_label", "calendar_year", "team", "player_name"], rc_futbol24),
    "pl_sdp": ("pl_sdp_player_year", ("appearances", "red_cards"), ["competition", "season_label", "calendar_year", "team", "player_name", "source_player_id"], rc_pl_sdp),
    "statsbomb": ("statsbomb_player_year", ("appearances", "games_with_xg"), ["competition", "season_label", "calendar_year", "team", "player_name", "source_player_id"], rc_statsbomb),
    "statsbomb_r1": ("statsbomb_r1_player_year", ("appearances", "red_cards"), ["competition", "season_label", "calendar_year", "team", "player_name", "source_player_id"], rc_statsbomb_r1),
    "11v11": ("m11_player_year", ("appearances", "match_rows_not_in_lineup"), ["competition", "season_label", "calendar_year", "team", "player_name"], rc_11v11),
    "skillcorner": ("skillcorner_player_year", ("appearances", "red_cards"), ["competition", "season_label", "calendar_year", "team", "player_name", "source_player_id"], rc_skillcorner),
    "brasileirao": ("brasileirao_player_year", ("goals", "red_cards"), ["competition", "season_label", "calendar_year", "team", "player_name"], rc_brasileirao),
    "openfootball": ("openfootball_player_year", ("goals", "own_goals"), ["competition", "season_label", "calendar_year", "team", "player_name"], rc_openfootball),
    "martj42": ("martj42_player_year", ("goals", "assists"), ["competition", "calendar_year", "team", "player_name"], rc_martj42),
    "wikipedia": ("wikipedia_player_year", ("goals", "own_goals"), ["competition", "season_label", "calendar_year", "team", "player_name"], rc_wikipedia),
}

if __name__ == "__main__":
    which = sys.argv[1:] or list(SPECS)
    summ = []
    for src in which:
        table, (a, b), key, fn = SPECS[src]
        stat = statcols_of(table, a, b)
        summ.append(run(src, table, stat, key, fn))
    old = f"{DATA}/verify_summary.csv"
    df = pd.DataFrame(summ)
    if os.path.exists(old) and len(which) < len(SPECS):
        prev = pd.read_csv(old)
        df = pd.concat([prev[~prev.source.isin(df.source)], df], ignore_index=True)
    df.to_csv(old, index=False)
