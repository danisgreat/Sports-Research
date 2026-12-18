"""Flat raw-extract tables for the Champions Hockey League from www.chl.hockey JSON feeds (source_type=original), 10 Dec 2026.
Inputs (already in ../raw, listed in ../RECEIPTS.csv; no network): season schedule feeds, per-match live-event teams /
players / actions / scoreboard feeds. Values as recorded (snake_case names); no derived fields. Re-runnable: rewrites
data/chl_*.csv[.gz]. Run: python3 -I scripts/extract_chl.py"""
import csv, glob, gzip, json, os, re, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
SEASONS = ("2021/22", "2022/23", "2023/24", "2024/25", "2025/26", "2026/27")


def load_receipts():
    rec = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"), newline="", encoding="utf-8")):
        if r["http_status"] == "200" and r["raw_path"]:
            rec[r["raw_path"]] = (r["url"], r["retrieved_at"])
    return rec


def write_table(name, header, rows, limit=90 * 1024 * 1024):
    os.makedirs(DATA, exist_ok=True)
    for old in glob.glob(os.path.join(DATA, name + ".csv")) + glob.glob(os.path.join(DATA, name + ".csv.gz")) + glob.glob(os.path.join(DATA, name + "_part*.csv*")):
        os.remove(old)
    p = os.path.join(DATA, name + ".csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    if os.path.getsize(p) <= 3 * 1024 * 1024:
        return [p]
    with open(p, "rb") as fi, gzip.open(p + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(p)
    if os.path.getsize(p + ".gz") <= limit:
        return [p + ".gz"]
    nparts = os.path.getsize(p + ".gz") // limit + 2
    os.remove(p + ".gz")
    out, part, chunk = [], 1, max(1, -(-len(rows) // nparts))
    for i in range(0, len(rows), chunk):
        q = os.path.join(DATA, f"{name}_part{part:02d}.csv.gz")
        with gzip.open(q, "wt", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows[i:i + chunk])
        out.append(q); part += 1
    return out


def snake(s):
    s = s.replace("%", " pct")
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def load(path):
    p = os.path.join(RAW, path)
    if not os.path.exists(p):
        return None
    d = json.loads(gzip.open(p).read())
    return d.get("data") if isinstance(d, dict) else None


def props(o):
    return {p["shortName"]: p.get("value") for p in ((o or {}).get("stats") or {}).get("properties", [])}


def pname(p):
    return " ".join(x for x in (p.get("firstName"), p.get("lastName")) if x)


SK = [("TOI", "toi_sec"), ("G", "goals"), ("A", "assists"), ("PIM", "pim"), ("Sh", "shots"), ("S", "shots_on_goal"),
      ("BS", "blocked_shots"), ("FO", "faceoffs"), ("FOW", "faceoffs_won"), ("SV", "saves"), ("GA", "goals_against"), ("SV%", "save_pct")]
TK = [("Sh", "shots"), ("S", "shots_on_goal"), ("S%", "shots_efficiency_pct"), ("PP", "power_plays"), ("PP%", "power_play_efficiency_pct"),
      ("PIM", "pim"), ("PK%", "penalty_kill_efficiency_pct"), ("Sv", "saves"), ("Sv%", "save_pct"), ("FOW", "faceoffs_won"), ("SB", "blocked_shots"), ("Hits", "hits")]


def main():
    rec = load_receipts()
    page = gzip.open(os.path.join(RAW, "www.chl.hockey_en_schedule.gz")).read().decode("utf8", "replace")
    pairs = re.findall(r"baseFeedsUrl: '([^']+)',\s*liveFeedsUrl: '[^']+',\s*season: '([^']+)'", page)
    sched = []
    for u, s in pairs:
        if s not in SEASONS:
            continue
        fn = "www.chl.hockey_" + re.sub(r"[^A-Za-z0-9._-]+", "_", u.split("://", 1)[1].replace("?", "_")).strip("_") + ".gz"
        fn = fn.replace("www.chl.hockey_www.chl.hockey_", "www.chl.hockey_")
        d = json.loads(gzip.open(os.path.join(RAW, fn)).read())["data"]
        for m in d:
            sched.append((s, m, fn))
    print("schedule rows", len(sched), collections.Counter(s for s, _, _ in sched))
    M, PS, EV, PER, TS = [], [], [], [], []
    skipped = collections.Counter(); fails = []; checks = collections.Counter(); bad = []
    per_season = collections.Counter()
    for s, m, sfn in sched:
        mid = m["_entityId"]
        if m.get("status") != "finished" or m["startDate"][:10] > CUTOFF:
            skipped[f"{s} status={m.get('status')} start={m['startDate'][:10]}"] += 1; continue
        base = f"www.chl.hockey_api_s3_live_q_live-event-{mid}-"
        files = {k: base + k + ".json.gz" for k in ("teams", "players", "actions", "scoreboard")}
        try:
            sb, tm, pl, ac = (load(files[k]) for k in ("scoreboard", "teams", "players", "actions"))
        except Exception as e:
            fails.append((mid, type(e).__name__)); continue
        if not sb:
            fails.append((mid, "no scoreboard")); continue
        prov = {k: [files[k]] + list(rec.get("raw/" + files[k], ("", ""))) for k in files}
        per_season[s] += 1
        h, a = sb["teams"]["home"], sb["teams"]["away"]
        sc = (sb.get("results") or {}).get("scores") or {}
        periods = (sb.get("results") or {}).get("periods") or []
        stage = sb.get("stage") or m.get("stage") or {}
        M.append([mid, sb.get("externalId"), s, sb.get("startDate"), sb.get("status"), (sb.get("state") or {}).get("name"), (sb.get("state") or {}).get("shortName"),
                  (stage.get("group") or {}).get("name"), (stage.get("round") or {}).get("order"), (stage.get("round") or {}).get("name"),
                  (sb.get("venue") or m.get("venue") or {}).get("_entityId"), (sb.get("venue") or m.get("venue") or {}).get("name"), sb.get("audience"),
                  h.get("_entityId"), h.get("externalId"), h.get("name"), h.get("shortName"), sc.get("home"),
                  a.get("_entityId"), a.get("externalId"), a.get("name"), a.get("shortName"), sc.get("away"),
                  "|".join(p.get("shortName") or "" for p in periods), (sb.get("link") or {}).get("url")] + prov["scoreboard"] +
                 # extra fields (12 Dec 2026), appended at the end: aggregate series score of two-leg ties, "date not confirmed" flag, feed modify time
                 [(sb.get("results") or {}).get("seriesScores", {}).get("home"), (sb.get("results") or {}).get("seriesScores", {}).get("away"),
                  sb.get("startDateNotConfirmed"), sb.get("_modifyDate")])
        # period scores
        ph = pa = 0
        for i, p in enumerate(periods, 1):
            ps = p.get("scores") or {}
            PER.append([mid, i, p.get("name"), p.get("shortName"), p.get("status"), ps.get("home"), ps.get("away")] + prov["scoreboard"])
            if p.get("shortName") != "SO":
                ph += ps.get("home") or 0; pa += ps.get("away") or 0
        so = [p for p in periods if p.get("shortName") == "SO"]
        checks["matches"] += 1
        exp_h = ph + (1 if so and (so[0].get("scores") or {}).get("home", 0) > (so[0].get("scores") or {}).get("away", 0) else 0)
        exp_a = pa + (1 if so and (so[0].get("scores") or {}).get("away", 0) > (so[0].get("scores") or {}).get("home", 0) else 0)
        if (exp_h, exp_a) == (sc.get("home"), sc.get("away")): checks["period_sum_eq_final(+1 SO winner)"] += 1
        else: bad.append((mid, "periods", ph, pa, "SO" if so else "", "final", sc.get("home"), sc.get("away")))
        # actions feed text, keyed by (actionType, externalId)
        actext = {}
        for p in ((ac or {}).get("results") or {}).get("periods") or []:
            for x in p.get("actions") or []:
                actext[(x.get("actionType"), str(x.get("externalId")))] = ((x.get("message") or {}).get("title"), (x.get("message") or {}).get("description"))
        ngoals = collections.Counter()
        seq = 0
        for i, p in enumerate(periods, 1):
            for x in p.get("actions") or []:
                seq += 1
                pls = x.get("players") or []
                pc = []
                for j in range(3):
                    q = pls[j] if j < len(pls) else {}
                    pc += [q.get("_entityId"), q.get("externalId"), pname(q) if q else None, q.get("number")]
                subs = []
                for y in x.get("actions") or []:
                    msg = y.get("message") or {}
                    subs.append(f"{y.get('actionType')}: {msg.get('title') or ''}" + (f" / {msg.get('description')}" if msg.get("description") else ""))
                at_ = actext.get((x.get("actionType"), str(x.get("externalId"))), (None, None))
                EV.append([mid, i, p.get("shortName"), seq, x.get("actionType"), x.get("externalId"), x.get("teamType"),
                           (x.get("time") or {}).get("regularTime"), (x.get("message") or {}).get("title"), (x.get("message") or {}).get("description")] +
                          pc + [len(pls), " || ".join(subs), at_[0], at_[1]] + prov["scoreboard"])
                if x.get("actionType") == "goal" and p.get("shortName") != "SO":
                    ngoals[x.get("teamType")] += 1
        if (ngoals["home"], ngoals["away"]) == (ph, pa): checks["goal_events_eq_period_goals"] += 1
        else: bad.append((mid, "goal events", ngoals["home"], ngoals["away"], "period goals", ph, pa))
        # team stats
        if tm:
            for side in ("home", "away"):
                t = tm["teams"][side]; pr = props(t)
                TS.append([mid, side, t.get("_entityId"), t.get("externalId"), t.get("name"), t.get("shortName")] + [pr.get(k) for k, _ in TK] + prov["teams"])
        # player stats
        if pl:
            g_sum = collections.Counter()
            for side in ("home", "away"):
                t = pl["teams"][side]
                for x in t.get("athletes") or []:
                    pr = props(x); pos = x.get("position") or {}
                    PS.append([mid, side, t.get("_entityId"), t.get("shortName"), x.get("_entityId"), x.get("externalId"), x.get("firstName"), x.get("lastName"),
                               x.get("number"), pos.get("name"), pos.get("shortName")] + [pr.get(k) for k, _ in SK] + prov["players"])
                    g_sum[side] += pr.get("G") or 0
            # player G includes the shootout-deciding goal, so compare with the final score
            if (g_sum["home"], g_sum["away"]) == (sc.get("home"), sc.get("away")): checks["player_goals_sum_eq_final_score"] += 1
            else: bad.append((mid, "player goals", g_sum["home"], g_sum["away"], "final", sc.get("home"), sc.get("away")))
        else:
            fails.append((mid, "no players feed"))
    pv = ["source_file", "source_url", "retrieved_at"]
    out = {}
    out["chl_matches"] = write_table("chl_matches", ["match_id", "external_id", "season", "start_date_utc", "status", "state", "state_short", "stage_group", "round_order", "round_name",
                                                     "venue_id", "venue_name", "audience", "home_team_id", "home_team_external_id", "home_team_name", "home_team_short",
                                                     "home_score", "away_team_id", "away_team_external_id", "away_team_name", "away_team_short", "away_score",
                                                     "periods_played", "match_page_path"] + pv +
                                                    ["series_score_home", "series_score_away", "start_date_not_confirmed", "feed_modify_date_utc"], M)
    out["chl_period_scores"] = write_table("chl_period_scores", ["match_id", "period_index", "period_name", "period_short", "period_status", "home_goals", "away_goals"] + pv, PER)
    eh = ["match_id", "period_index", "period_short", "seq", "action_type", "action_external_id", "team_side", "regular_time_sec", "title", "description"]
    for j in (1, 2, 3):
        eh += [f"player{j}_id", f"player{j}_external_id", f"player{j}_name", f"player{j}_number"]
    eh += ["n_players_listed", "sub_actions", "actions_feed_title", "actions_feed_description"]
    out["chl_events"] = write_table("chl_events", eh + pv, EV)
    out["chl_player_stats"] = write_table("chl_player_stats", ["match_id", "team_side", "team_id", "team_short", "player_id", "player_external_id", "first_name", "last_name",
                                                               "number", "position", "position_short"] + [c for _, c in SK] + pv, PS)
    out["chl_team_stats"] = write_table("chl_team_stats", ["match_id", "team_side", "team_id", "team_external_id", "team_name", "team_short"] + [c for _, c in TK] + pv, TS)
    print("rows: matches", len(M), "period_scores", len(PER), "events", len(EV), "player_stats", len(PS), "team_stats", len(TS))
    print("files:", {k: [os.path.basename(x) for x in v] for k, v in out.items()})
    print("matches per season:", sorted(per_season.items()))
    print("skipped:", dict(skipped))
    print("event types:", collections.Counter(r[4] for r in EV).most_common())
    print("checks:", dict(checks)); print("mismatches", len(bad)); [print("  ", b) for b in bad[:25]]
    print("parse failures", len(fails), fails[:20])


if __name__ == "__main__":
    main()
