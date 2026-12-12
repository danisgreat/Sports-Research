#!/usr/bin/env python3
"""Flat raw-extract tables from the saved Premier League match-centre feed (pulselive SDP API, source_type=original).
Reads only files already on disk (no network): raw/official/premierleague/sdp/<season>/mwNN.json.gz (match lists) and
<matchId>_{stats,lineups,events}.json.gz. Files named pl_sdp_probe* are ignored unless --use-probe-lists is given
(then raw/official/pl_sdp_probe_mwNN.json.gz is used as the match list for a 2026 matchweek whose mwNN file is absent,
because RECEIPTS maps that matchweek URL to the probe file).
Values are written as the source gives them; nothing is derived except kickoff_utc (kickoff minus the stated BST/GMT offset).
Writes data/pl_sdp_{matches,team_stats,lineups,events}.csv[.gz]. Re-runnable: rebuilds from whatever is on disk.
Run: python3 -I scripts/extract_pl_sdp.py [--use-probe-lists]"""
import sys, os, re, csv, gzip, json, glob, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "official", "premierleague", "sdp")
OUT = os.path.join(ROOT, "data")
API = "https://sdp-prem-prod.premier-league-prod.pulselive.com/api"
USE_PROBE = "--use-probe-lists" in sys.argv[1:]
BANNED = re.compile(r"odds|price|spread|ticket|fantasy|bookmaker|predict|\bbet", re.I)


def receipts():
    r = {}
    p = os.path.join(ROOT, "RECEIPTS.csv")
    if os.path.exists(p):
        with open(p, newline="") as f:
            for row in csv.DictReader(f):
                if row.get("raw_path") and row.get("http_status") == "200":
                    r[row["raw_path"]] = (row["url"], row["retrieved_at"])
    return r


REC = receipts()


def prov(path, url):
    rel = os.path.relpath(path, ROOT)
    u, t = REC.get(rel, (url, ""))
    return rel, u, t


def load(path):
    with gzip.open(path) as f:
        return json.load(f)


def write_table(name, cols, rows):
    """CSV; gzip when over ~3 MB; split into _partNN when a gzip would exceed 90 MB. Removes stale variants."""
    for old in glob.glob(os.path.join(OUT, name + ".csv*")) + glob.glob(os.path.join(OUT, name + "_part*.csv*")):
        os.remove(old)
    plain = os.path.join(OUT, name + ".csv")
    with open(plain, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if r.get(c) is None else r.get(c) for c in cols])
    if os.path.getsize(plain) <= 3_000_000:
        return [plain]
    gz = plain + ".gz"
    with open(plain, "rb") as fi, gzip.open(gz, "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(plain)
    if os.path.getsize(gz) <= 90_000_000:
        return [gz]
    os.remove(gz)
    n = len(rows)
    k = 2
    while True:
        size = (n + k - 1) // k
        outs = []
        for i in range(k):
            pp = os.path.join(OUT, f"{name}_part{i + 1:02d}.csv.gz")
            with gzip.open(pp, "wt", newline="", compresslevel=9) as fo:
                w = csv.writer(fo)
                w.writerow(cols)
                for r in rows[i * size:(i + 1) * size]:
                    w.writerow(["" if r.get(c) is None else r.get(c) for c in cols])
            outs.append(pp)
        if all(os.path.getsize(p) <= 90_000_000 for p in outs):
            return outs
        for p in outs:
            os.remove(p)
        k += 1


def season_label(s):
    return f"{s}-{(int(s) + 1) % 100:02d}"


def kickoff_utc(k, tz):
    try:
        t = dt.datetime.strptime(k, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return ""
    off = {"BST": 1, "GMT": 0}.get(tz)
    if off is None:
        return ""
    return (t - dt.timedelta(hours=off)).strftime("%Y-%m-%dT%H:%M:%SZ")


def pname(p):
    if not p:
        return ""
    return p.get("knownName") or " ".join(x for x in (p.get("firstName"), p.get("lastName")) if x)


matches, stats_rows, lu_rows, ev_rows, checks = [], [], [], [], []
for sea in sorted(os.listdir(RAW)):
    d = os.path.join(RAW, sea)
    if not os.path.isdir(d) or not sea.isdigit():
        continue
    listed = {}
    mw_missing = []
    for mw in range(1, 39):
        p = os.path.join(d, f"mw{mw:02d}.json.gz")
        url = f"{API}/v1/competitions/8/seasons/{sea}/matchweeks/{mw}/matches"
        if not os.path.exists(p) and USE_PROBE:
            pp = os.path.join(ROOT, "raw", "official", f"pl_sdp_probe_mw{mw}.json.gz")
            rel = os.path.relpath(pp, ROOT)
            if os.path.exists(pp) and REC.get(rel, ("",))[0] == url:
                p = pp
        if not os.path.exists(p):
            mw_missing.append(mw)
            continue
        js = load(p)
        rel, u, t = prov(p, url)
        nxt = (js.get("pagination") or {}).get("_next")
        for m in js.get("data", []):
            listed[m["matchId"]] = (mw, m, rel, u, t, nxt)
    # continuation pages of a matchweek list (fetched later by off_pl_sdp.py) live in next_pages/ as mwNN_pK.json.gz
    for pf in sorted(glob.glob(os.path.join(d, "next_pages", "mw*_p*.json.gz"))):
        mm = re.match(r"mw(\d+)_p\d+\.json\.gz$", os.path.basename(pf))
        if not mm:
            continue
        mw = int(mm.group(1))
        js = load(pf)
        rel, u, t = prov(pf, f"{API}/v1/competitions/8/seasons/{sea}/matchweeks/{mw}/matches")
        nxt = (js.get("pagination") or {}).get("_next")
        for m in js.get("data", []):
            listed.setdefault(m["matchId"], (mw, m, rel, u, t, nxt))
    ids = sorted({os.path.basename(f).split("_")[0] for f in glob.glob(os.path.join(d, "*_*.json.gz"))
                  if not os.path.basename(f).startswith(("pl_sdp_probe", "mw"))}, key=int)
    n_ft = sum(1 for v in listed.values() if v[1].get("period") == "FullTime")
    checks.append((sea, len(listed), n_ft, len(ids), mw_missing,
                   sorted(f"mw{v[0]}" for v in {v[0]: v for v in listed.values() if v[5]}.values())))
    for mid in ids:
        files = {k: os.path.join(d, f"{mid}_{k}.json.gz") for k in ("stats", "lineups", "events")}
        have = {k: os.path.exists(p) for k, p in files.items()}
        ev = load(files["events"]) if have["events"] else {}
        lu = load(files["lineups"]) if have["lineups"] else []
        st = load(files["stats"]) if have["stats"] else []
        # player names from this match's line-up file
        names = {}
        for team in lu:
            for p in team.get("players", []):
                names[p.get("id")] = pname(p)
        side_of = {}
        for side in ("homeTeam", "awayTeam"):
            if ev.get(side):
                side_of[str(ev[side].get("id"))] = side[:-4]
        for s in st:
            side_of.setdefault(str(s.get("teamId")), (s.get("side") or "").lower())
        # matches
        lm = listed.get(mid)
        row = {"match_id": mid, "season_id": sea, "season": season_label(sea), "competition_id": 8,
               "in_match_list": 1 if lm else 0,
               "has_stats": int(have["stats"]), "has_lineups": int(have["lineups"]), "has_events": int(have["events"])}
        if lm:
            mw, m, rel, u, t = lm[:5]
            h, a = m.get("homeTeam", {}), m.get("awayTeam", {})
            row.update({"matchweek": mw, "competition": m.get("competition"), "period": m.get("period"),
                        "result_type": m.get("resultType"), "kickoff": m.get("kickoff"),
                        "kickoff_timezone": m.get("kickoffTimezone"),
                        "kickoff_utc": kickoff_utc(m.get("kickoff"), m.get("kickoffTimezone")),
                        "clock": m.get("clock"),
                        "home_team_id": h.get("id"), "home_team_name": h.get("name"), "home_team_short_name": h.get("shortName"),
                        "away_team_id": a.get("id"), "away_team_name": a.get("name"), "away_team_short_name": a.get("shortName"),
                        "home_score": h.get("score"), "away_score": a.get("score"),
                        "home_half_time_score": h.get("halfTimeScore"), "away_half_time_score": a.get("halfTimeScore"),
                        "home_red_cards": h.get("redCards"), "away_red_cards": a.get("redCards"),
                        "ground": m.get("ground"), "attendance": m.get("attendance"),
                        "source_file": rel, "source_url": u, "retrieved_at": t})
        else:
            h, a = ev.get("homeTeam", {}), ev.get("awayTeam", {})
            rel, u, t = prov(files["events"], f"{API}/v1/matches/{mid}/events")
            row.update({"home_team_id": h.get("id"), "home_team_name": h.get("name"), "home_team_short_name": h.get("shortName"),
                        "away_team_id": a.get("id"), "away_team_name": a.get("name"), "away_team_short_name": a.get("shortName"),
                        "source_file": rel, "source_url": u, "retrieved_at": t})
        matches.append(row)
        # team stats (long form, exactly as given)
        if have["stats"]:
            rel, u, t = prov(files["stats"], f"{API}/v3/matches/{mid}/stats")
            for s in st:
                base = {"match_id": mid, "season": season_label(sea), "team_id": s.get("teamId"), "side": s.get("side"),
                        "source_file": rel, "source_url": u, "retrieved_at": t}
                for k, v in (s.get("stats") or {}).items():
                    if BANNED.search(k):
                        continue
                    if isinstance(v, dict):
                        for k2, v2 in v.items():
                            stats_rows.append(dict(base, stat_name=f"{k}.{k2}", value=v2))
                    else:
                        stats_rows.append(dict(base, stat_name=k, value=v))
        # line-ups
        if have["lineups"]:
            rel, u, t = prov(files["lineups"], f"{API}/v1/matches/{mid}/lineups")
            for team in lu:
                tid = str(team.get("teamId"))
                pos = {}
                for ri, line in enumerate(team.get("lineup") or [], 1):
                    for si, pid in enumerate(line, 1):
                        pos[pid] = (ri, si)
                subs = team.get("subs") or []
                for p in team.get("players", []):
                    pid = p.get("id")
                    role = "starter" if pid in pos else ("sub" if pid in subs else "")
                    lu_rows.append({"match_id": mid, "season": season_label(sea), "team_id": tid,
                                    "side": side_of.get(tid, ""), "formation": team.get("formation"),
                                    "player_id": pid, "first_name": p.get("firstName"), "last_name": p.get("lastName"),
                                    "known_name": p.get("knownName"), "role": role,
                                    "lineup_row": pos.get(pid, ("", ""))[0], "lineup_slot": pos.get(pid, ("", ""))[1],
                                    "sub_list_order": (subs.index(pid) + 1) if pid in subs else "",
                                    "source_file": rel, "source_url": u, "retrieved_at": t})
        # events
        if have["events"]:
            rel, u, t = prov(files["events"], f"{API}/v1/matches/{mid}/events")
            for side in ("homeTeam", "awayTeam"):
                tm = ev.get(side) or {}
                for kind, etype in (("goals", "goal"), ("cards", "card"), ("subs", "sub")):
                    for i, e in enumerate(tm.get(kind) or [], 1):
                        r = {"match_id": mid, "season": season_label(sea), "side": side[:-4], "team_id": tm.get("id"),
                             "team_name": tm.get("name"), "event_type": etype, "list_order": i,
                             "period": e.get("period"), "minute": e.get("time"), "timestamp": e.get("timestamp"),
                             "goal_type": e.get("goalType"), "card_type": e.get("type"),
                             "player_id": e.get("playerId"), "player_name": names.get(e.get("playerId"), ""),
                             "assist_player_id": e.get("assistPlayerId"),
                             "assist_player_name": names.get(e.get("assistPlayerId"), ""),
                             "player_on_id": e.get("playerOnId"), "player_on_name": names.get(e.get("playerOnId"), ""),
                             "player_off_id": e.get("playerOffId"), "player_off_name": names.get(e.get("playerOffId"), ""),
                             "source_file": rel, "source_url": u, "retrieved_at": t}
                        extra = set(e) - {"period", "time", "timestamp", "goalType", "type", "playerId", "assistPlayerId",
                                          "playerOnId", "playerOffId"}
                        if extra:
                            r["other_fields_json"] = json.dumps({k: e[k] for k in sorted(extra)}, ensure_ascii=False)
                        ev_rows.append(r)

PROV = ["source_file", "source_url", "retrieved_at"]
tables = {
    "pl_sdp_matches": (["match_id", "season_id", "season", "competition_id", "competition", "matchweek", "period",
                        "result_type", "kickoff", "kickoff_timezone", "kickoff_utc", "clock",
                        "home_team_id", "home_team_name", "home_team_short_name",
                        "away_team_id", "away_team_name", "away_team_short_name",
                        "home_score", "away_score", "home_half_time_score", "away_half_time_score",
                        "home_red_cards", "away_red_cards", "ground", "attendance",
                        "in_match_list", "has_stats", "has_lineups", "has_events"] + PROV, matches),
    "pl_sdp_team_stats": (["match_id", "season", "team_id", "side", "stat_name", "value"] + PROV, stats_rows),
    "pl_sdp_lineups": (["match_id", "season", "team_id", "side", "formation", "player_id", "first_name", "last_name",
                        "known_name", "role", "lineup_row", "lineup_slot", "sub_list_order"] + PROV, lu_rows),
    "pl_sdp_events": (["match_id", "season", "side", "team_id", "team_name", "event_type", "list_order", "period",
                       "minute", "timestamp", "goal_type", "card_type", "player_id", "player_name",
                       "assist_player_id", "assist_player_name", "player_on_id", "player_on_name",
                       "player_off_id", "player_off_name", "other_fields_json"] + PROV, ev_rows),
}
for name, (cols, rows) in tables.items():
    outs = write_table(name, cols, rows)
    print(name, len(rows), "rows ->", ", ".join(os.path.relpath(o, ROOT) for o in outs))

print("\nCHECKS (season, listed in match lists, FullTime listed, matches with files, matchweek files absent, "
      "matchweeks whose list has an unfollowed _next page)")
for c in checks:
    print(*c)
evm = {e["match_id"] for e in ev_rows}
print("matches with an events file but zero events:", sorted(set(m["match_id"] for m in matches) - evm))
print("matches not in any non-probe match list:", [m["match_id"] for m in matches if not m["in_match_list"]])
print("lineup rows with role not starter/sub:", sum(1 for r in lu_rows if not r["role"]))
