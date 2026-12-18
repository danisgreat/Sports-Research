#!/usr/bin/env python3
"""Flat raw-extract tables from the cached WTA official JSON (api.wtatennis.com, NO_RULES_FILE, source_type=original).
No network. Reads official_1210/RECEIPTS.csv and only files whose receipt says HTTP 200 and whose decompressed bytes
match the receipt's sha256 (so a file the running downloader is still writing is skipped). Re-runnable: outputs are
written to a temp name and renamed.

Writes (tennis_r2/data/):
  wta_tournaments.csv     one row per tournament (group id, year, start date) from the list pages + match-list headers
  wta_matches.csv.gz      one row per match in every /tennis/tournaments/{id}/{year}/matches file
  wta_match_stats.csv.gz  one row per match x side (A/B) x set; set_num 0 = whole match, as the API gives it
  wta_tournament_winners.csv   (added 12 Dec 2026) long form of tournaments[].winners: one row per winner player (singles, or each
                               doubles partner) with player id, first/last/full name, country code, date of birth, seed as printed
                               (announcements.draws/players exist on every tournament object but are null in all 3,891 rows: no table)
Values are as recorded (snake_case names). Not kept: BinPacketBase64 (opaque live-scoring packet). Cutoff 2026-12-09.
Usage: python3 -I scripts/extract_wta.py
"""
import csv, gzip, hashlib, io, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OFF = os.path.join(ROOT, "official_1210")
OUT = os.path.join(ROOT, "data")
CUT = "2026-12-09"
HOST = "https://api.wtatennis.com"
MAX_BYTES = 90 * 1024 * 1024

csv.field_size_limit(10 ** 9)


def snake(k):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", k)
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "_", s)
    return s.lower()


def load_receipts():
    rec = {}
    with open(os.path.join(OFF, "RECEIPTS.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("http_status") == "200" and (r.get("url") or "").startswith(HOST) and r.get("raw_path"):
                rec[r["raw_path"]] = r      # last 200 receipt per file wins
    return rec


def read_ok(r):
    p = os.path.join(OFF, r["raw_path"])
    try:
        body = gzip.open(p).read()
    except Exception:
        return None
    if hashlib.sha256(body).hexdigest() != r.get("sha256"):
        return None
    try:
        return json.loads(body)
    except Exception:
        return None


def write_csv(name, fields, rows, gz):
    path = os.path.join(OUT, name + (".csv.gz" if gz else ".csv"))
    tmp = path + ".tmp"
    op = (lambda p: gzip.open(p, "wt", newline="", encoding="utf-8")) if gz else (lambda p: open(p, "w", newline="", encoding="utf-8"))
    with op(tmp) as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    os.replace(tmp, path)
    if os.path.getsize(path) > MAX_BYTES:
        sys.exit(f"{path} over 90 MB: split needed")
    return path


SIDE_RE = re.compile(r"^(.*?)(A2|B2|A|B)$")


def match_columns(keys):
    keys = set(keys) - {"BinPacketBase64"}
    side_bases = set()
    for k in keys:
        m = SIDE_RE.match(k)
        if m and (m.group(1) + "A") in keys and (m.group(1) + "B") in keys:
            side_bases.add(m.group(1))
    col = {}
    for k in keys:
        m = SIDE_RE.match(k)
        if m and m.group(1) in side_bases:
            col[k] = snake(m.group(1)) + "_" + m.group(2).lower()
        else:
            col[k] = snake(k)
    return col


def main():
    rec = load_receipts()
    skipped = []
    tourn, tourn_src = {}, {}
    match_files, stats_files = [], []
    for raw_path, r in rec.items():
        u = r["url"]
        if re.match(re.escape(HOST) + r"/tennis/tournaments/\?", u):
            d = read_ok(r)
            if d is None: skipped.append(raw_path); continue
            for t in d.get("content", []):
                key = (str(t["tournamentGroup"]["id"]), str(t["year"]), t.get("startDate") or "")
                tourn.setdefault(key, t); tourn_src.setdefault(key, r)
        elif re.search(r"/tennis/tournaments/\d+/\d{4}/matches$", u):
            match_files.append(r)
        elif re.search(r"/tennis/tournaments/\d+/\d{4}/matches/[^/]+/stats$", u):
            stats_files.append(r)

    # ---- matches
    matches, mkeys, tdates = [], set(), {}
    files_with_matches = 0
    for r in match_files:
        d = read_ok(r)
        if d is None: skipped.append(r["raw_path"]); continue
        gid, yr = re.search(r"/tournaments/(\d+)/(\d{4})/matches$", r["url"]).groups()
        t = d.get("tournament") or {}
        if t:
            key = (gid, yr, t.get("startDate") or "")
            tourn.setdefault(key, t); tourn_src.setdefault(key, r)
        tdates[(gid, yr)] = t.get("startDate") or ""
        files_with_matches += 1
        for m in d.get("matches") or []:
            mkeys.update(m.keys())
            matches.append((gid, yr, r, m))
    col = match_columns(mkeys)
    pref = ["EventID", "EventYear", "MatchID", "DrawMatchType", "DrawLevelType", "RoundID", "MatchState", "MatchTimeStamp", "MatchTimeTotal",
            "NumSets", "ScoreSys", "Winner", "ResultString", "ScoreString"]
    ordered = [k for k in pref if k in col] + sorted([k for k in col if k not in pref], key=lambda k: col[k])
    mfields = ["tournament_group_id", "tournament_year"] + [col[k] for k in ordered] + ["source_url", "retrieved_at"]
    mrows, mindex, dropped_after_cut = [], {}, 0
    for gid, yr, r, m in matches:
        day = (m.get("MatchTimeStamp") or "")[:10] or tdates.get((gid, yr), "")
        if day and day > CUT:
            dropped_after_cut += 1; continue
        row = {"tournament_group_id": gid, "tournament_year": yr, "source_url": r["url"], "retrieved_at": r["retrieved_at"]}
        for k in ordered:
            v = m.get(k)
            row[col[k]] = "" if v is None else (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
        mrows.append(row)
        mindex[(gid, yr, str(m.get("MatchID")))] = m
    mrows.sort(key=lambda x: (x["tournament_year"], x["tournament_group_id"], str(x["match_id"])))
    write_csv("wta_matches", mfields, mrows, gz=True)

    # ---- tournaments
    tfields = ["tournament_group_id", "tournament_group_name", "tournament_group_level", "year", "title", "start_date", "end_date",
               "surface", "in_outdoor", "city", "country", "singles_draw_size", "doubles_draw_size", "prize_money",
               "prize_money_currency", "live_scoring_id", "level", "status", "winner_singles_player_id", "winner_singles_name",
               "winner_singles_seed", "winner_doubles_player_ids", "winner_doubles_names", "winner_doubles_seed",
               "source_url", "retrieved_at"]
    trows = []
    for key, t in tourn.items():
        if (t.get("startDate") or "") > CUT: continue
        g = t.get("tournamentGroup") or {}
        ws = t.get("winners") or []
        sing = [w.get("singles") for w in ws if w.get("singles")]
        dbl = [w.get("doubles") for w in ws if w.get("doubles")]
        r = tourn_src[key]
        trows.append(dict(
            tournament_group_id=g.get("id"), tournament_group_name=g.get("name"), tournament_group_level=g.get("level"),
            year=t.get("year"), title=t.get("title"), start_date=t.get("startDate"), end_date=t.get("endDate"),
            surface=t.get("surface"), in_outdoor=t.get("inOutdoor"), city=t.get("city"), country=t.get("country"),
            singles_draw_size=t.get("singlesDrawSize"), doubles_draw_size=t.get("doublesDrawSize"), prize_money=t.get("prizeMoney"),
            prize_money_currency=t.get("prizeMoneyCurrency"), live_scoring_id=t.get("liveScoringId"), level=t.get("level"),
            status=t.get("status"),
            winner_singles_player_id=";".join(str((s.get("player") or {}).get("id")) for s in sing),
            winner_singles_name=";".join(str((s.get("player") or {}).get("fullName")) for s in sing),
            winner_singles_seed=";".join("" if s.get("seed") is None else str(s.get("seed")) for s in sing),
            winner_doubles_player_ids=" | ".join(";".join(str((p.get("player") or {}).get("id")) for p in d) for d in dbl),
            winner_doubles_names=" | ".join(";".join(str((p.get("player") or {}).get("fullName")) for p in d) for d in dbl),
            winner_doubles_seed=" | ".join(";".join("" if p.get("seed") is None else str(p.get("seed")) for p in d) for d in dbl),
            source_url=r["url"], retrieved_at=r["retrieved_at"]))
    trows.sort(key=lambda x: (str(x["year"]), str(x["start_date"]), str(x["tournament_group_id"])))
    write_csv("wta_tournaments", tfields, trows, gz=False)

    # ---- tournament winners (long) and tournament extras (added 12 Dec 2026)
    wfields = ["tournament_group_id", "year", "event", "winner_no", "player_id", "first_name", "last_name", "full_name",
               "country_code", "date_of_birth", "seed", "source_url", "retrieved_at"]
    wrows, xrows, xkeys = [], [], set()
    known_t = {"tournamentGroup", "year", "title", "startDate", "endDate", "surface", "inOutdoor", "city", "country", "singlesDrawSize",
               "doublesDrawSize", "prizeMoney", "prizeMoneyCurrency", "liveScoringId", "level", "status", "winners"}
    for key, t in tourn.items():
        if (t.get("startDate") or "") > CUT: continue
        g = t.get("tournamentGroup") or {}
        r = tourn_src[key]
        for wn, w in enumerate(t.get("winners") or [], 1):
            for ev in ("singles", "doubles"):
                v = w.get(ev)
                if not v:
                    continue
                for pn, pl in enumerate(v if isinstance(v, list) else [v], 1):
                    p = pl.get("player") or {}
                    wrows.append(dict(tournament_group_id=g.get("id"), year=t.get("year"), event=ev, winner_no=wn if ev == "singles" else f"{wn}.{pn}",
                                      player_id=p.get("id"), first_name=p.get("firstName"), last_name=p.get("lastName"),
                                      full_name=p.get("fullName"), country_code=p.get("countryCode"), date_of_birth=p.get("dateOfBirth"),
                                      seed=pl.get("seed"), source_url=r["url"], retrieved_at=r["retrieved_at"]))
        ex = {k: v for k, v in t.items() if k not in known_t}
        flat = {}
        def walk(o, pre=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, pre + snake(k) + "_")
            else:
                flat[pre[:-1]] = json.dumps(o, ensure_ascii=False) if isinstance(o, (list,)) else o
        walk(ex)
        xkeys.update(flat)
        flat.update(tournament_group_id=g.get("id"), year=t.get("year"), source_url=r["url"], retrieved_at=r["retrieved_at"])
        xrows.append(flat)
    wrows.sort(key=lambda x: (str(x["year"]), str(x["tournament_group_id"]), x["event"], str(x["winner_no"])))
    write_csv("wta_tournament_winners", wfields, wrows, gz=False)
    print("wta_tournament_winners", len(wrows), "other tournament-level keys (all null/empty in the data, no table written):", sorted(xkeys), "non-empty:", sum(1 for x in xrows if any(x.get(k) not in (None, "", "null") for k in xkeys)))

    # ---- stats
    base = ["aces", "dblflt", "ptswon1stserv", "ptsplayed1stserv", "ptstotwonserv", "totservplayed", "breakptsconv",
            "breakptsplayed", "servgamesplayed", "pts1stservlost", "totptswon", "acesss"]
    sfields = ["tournament_group_id", "tournament_year", "event_id", "event_year", "match_id", "draw_match_type", "draw_level_type",
               "set_num", "set_time", "side", "player_id", "player_id2", "score", "score_tb"] + base + ["source_url", "retrieved_at"]
    srows, cov = [], {}
    extra_keys = set()
    for r in stats_files:
        gid, yr, mid = re.search(r"/tournaments/(\d+)/(\d{4})/matches/([^/]+)/stats$", r["url"]).groups()
        c = cov.setdefault(yr, {"files": 0, "with_rows": 0, "empty": 0, "unreadable": 0, "after_cut": 0})
        d = read_ok(r)
        if d is None or not isinstance(d, list):
            c["unreadable"] += 1; skipped.append(r["raw_path"]); continue
        m = mindex.get((gid, yr, mid))
        if m is None and ((tdates.get((gid, yr), "") or "") > CUT):
            c["after_cut"] += 1; continue
        c["files"] += 1
        if not d:
            c["empty"] += 1; continue
        c["with_rows"] += 1
        for s in d:
            extra_keys.update(k for k in s if not (k in ("eventyear", "eventid", "matchid", "setnum", "settime", "scorea", "scoreb", "scoretb")
                                                    or (k[:-1] in base and k[-1] in "ab")))
            for side in ("A", "B"):
                sl = side.lower()
                row = dict(tournament_group_id=gid, tournament_year=yr, event_id=s.get("eventid"), event_year=s.get("eventyear"),
                           match_id=s.get("matchid"), draw_match_type=(m or {}).get("DrawMatchType", ""),
                           draw_level_type=(m or {}).get("DrawLevelType", ""), set_num=s.get("setnum"), set_time=s.get("settime"),
                           side=side, player_id=(m or {}).get("PlayerID" + side, ""), player_id2=(m or {}).get("PlayerID" + side + "2", ""),
                           score=s.get("score" + sl), score_tb=s.get("scoretb"), source_url=r["url"], retrieved_at=r["retrieved_at"])
                for b in base:
                    row[b] = s.get(b + sl, "")
                srows.append(row)
    srows.sort(key=lambda x: (x["tournament_year"], x["tournament_group_id"], str(x["match_id"]), int(x["set_num"] or 0), x["side"]))
    write_csv("wta_match_stats", sfields, srows, gz=True)

    # ---- summary
    print("tournaments", len(trows), "match files", files_with_matches, "matches", len(mrows), "dropped after cutoff", dropped_after_cut)
    print("stats rows", len(srows), "unknown stat keys (not written):", sorted(extra_keys))
    print("skipped (incomplete/unreadable) files", len(skipped))
    elig = {}
    for gid, yr, r, m in matches:
        if m.get("MatchState") == "F":
            e = elig.setdefault(yr, {})
            k = m.get("DrawMatchType", "") + m.get("DrawLevelType", "")
            e[k] = e.get(k, 0) + 1
    for yr in sorted(set(cov) | set(elig)):
        print(yr, "stats files", cov.get(yr, {}), "finished matches by type+level", elig.get(yr, {}))


if __name__ == "__main__":
    main()
