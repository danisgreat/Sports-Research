#!/usr/bin/env python3
"""Extra Grand Slam tables from the saved official feeds (added 12 Dec 2026; no network, parse-only, raw never executed).
  slams2026_day_feed_matches  every match in the US Open and Wimbledon completed_matches/days/day_N.json feeds (all events:
                              main-draw and qualifying singles, doubles with partner ids/names/nations, mixed, junior,
                              wheelchair/quad, invitation, 14&U ...). extract_slams.py only tabled the main-draw singles that have
                              a matches_complete stats file (712 / 713), so the other rows are new. Column in_singles_table says
                              whether the same (tournament, match_id) is in usopen2026_matches / wimbledon2026_matches.
                              Scores per set as printed (games, tiebreak, display text), set durations, sets won, game score.
  slams2026_event_days        the eventDays feed (day id, label, tourn day, event codes, qualifiers flag)
  rolandgarros2026_match_extra  fields of the Roland-Garros match page not in rolandgarros2026_matches: umpire country/short name,
                              match url, player card urls, wheelChair flag, hasService, per-set inProgress / winner flags, labels
Provenance on every row from the folder RECEIPTS.csv. Rows after 2026-12-09 dropped. Banned names dropped (none exist).
Run: cd tennis_r2 && python3 -I scripts/extract_slams_extra.py"""
import csv, glob, gzip, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nuxtjs  # noqa: E402  (own parser; does not evaluate)
import extract_slams as es  # noqa: E402  (helpers only; import has no side effects)

ROOT = os.path.dirname(HERE)
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
BANNED = es.BANNED


def write_csv(name, cols, rows):
    assert not any(BANNED.search(c) for c in cols), name
    for old in glob.glob(os.path.join(DATA, name + ".csv*")):
        os.remove(old)
    fn = os.path.join(DATA, name + ".csv")
    with open(fn, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([es.cell(r.get(c)) for c in cols])
    if os.path.getsize(fn) > 3_000_000:
        with open(fn, "rb") as fi, gzip.open(fn + ".gz", "wb", compresslevel=9) as fo:
            fo.write(fi.read())
        os.remove(fn)
        fn += ".gz"
    assert os.path.getsize(fn) < 40_000_000
    return fn, len(rows)


DAY_COLS = ["tournament", "season", "match_id", "event_name", "short_event_name", "event_code", "round_code", "round_name",
            "round_name_short", "court_name", "short_court_name", "court_id", "event_day", "day_id", "day_title", "day_short_title",
            "match_date", "epoch_ms", "duration", "stats_level", "status", "status_code", "winner", "upset",
            "team1_player_a_id", "team1_player_a_first", "team1_player_a_last", "team1_player_a_display", "team1_player_a_nation",
            "team1_player_b_id", "team1_player_b_first", "team1_player_b_last", "team1_player_b_display", "team1_player_b_nation",
            "team1_seed", "team1_entry_status", "team1_total_sets_won", "team1_won", "team1_serve",
            "team2_player_a_id", "team2_player_a_first", "team2_player_a_last", "team2_player_a_display", "team2_player_a_nation",
            "team2_player_b_id", "team2_player_b_first", "team2_player_b_last", "team2_player_b_display", "team2_player_b_nation",
            "team2_seed", "team2_entry_status", "team2_total_sets_won", "team2_won", "team2_serve",
            "sets_won_raw", "set_durations_raw", "sets_raw", "game_score_raw"] + \
           [f"set{n}_{t}_{k}" for n in range(1, 6) for t in ("t1", "t2") for k in ("games", "tiebreak")] + \
           ["in_singles_table", "source_file", "source_url", "retrieved_at"]


def day_feeds(tag, folder, name, singles_csv):
    rec = es.load_receipts(folder)
    D = os.path.join(RAW, folder)
    inset = set()
    with open(os.path.join(DATA, singles_csv), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            inset.add(r["match_id"])
    rows, days = [], []
    for f in sorted(glob.glob(os.path.join(D, "*completed_matches_days_day_*.json.gz")), key=lambda p: int(re.search(r"day_(\d+)", p).group(1))):
        bn = os.path.basename(f)
        d = json.loads(gzip.open(f).read())
        url, ret = rec.get(bn, ("", ""))
        mdate = es.day_date(d.get("shortTitle") or "") or es.day_date(d.get("title") or "")
        if mdate and mdate > CUTOFF:
            continue
        for m in d.get("matches") or []:
            sc = m.get("scores") or {}
            row = {"tournament": name, "season": es.SEASON, "match_id": m.get("match_id"), "event_name": m.get("eventName"),
                   "short_event_name": m.get("shortEventName"), "event_code": m.get("eventCode"), "round_code": m.get("roundCode"),
                   "round_name": m.get("roundName"), "round_name_short": m.get("roundNameShort"), "court_name": m.get("courtName"),
                   "short_court_name": m.get("shortCourtName"), "court_id": m.get("courtId"), "event_day": m.get("eventDay"),
                   "day_id": d.get("dayId"), "day_title": d.get("title"), "day_short_title": d.get("shortTitle"), "match_date": mdate,
                   "epoch_ms": m.get("epoch"), "duration": m.get("duration"), "stats_level": m.get("statsLevel"),
                   "status": m.get("status"), "status_code": m.get("statusCode"), "winner": m.get("winner"),
                   "upset": (m.get("flags") or {}).get("upset"), "sets_won_raw": sc.get("setsWon"),
                   "set_durations_raw": sc.get("setDurations"), "sets_raw": sc.get("sets"), "game_score_raw": sc.get("gameScore"),
                   "in_singles_table": "TRUE" if m.get("match_id") in inset else "FALSE",
                   "source_file": f"raw/{folder}/{bn}", "source_url": url, "retrieved_at": ret}
            for i in (1, 2):
                t = m.get(f"team{i}") or {}
                row.update({f"team{i}_player_a_id": t.get("idA"), f"team{i}_player_a_first": t.get("firstNameA"),
                            f"team{i}_player_a_last": t.get("lastNameA"), f"team{i}_player_a_display": t.get("displayNameA"),
                            f"team{i}_player_a_nation": t.get("nationA"), f"team{i}_player_b_id": t.get("idB"),
                            f"team{i}_player_b_first": t.get("firstNameB"), f"team{i}_player_b_last": t.get("lastNameB"),
                            f"team{i}_player_b_display": t.get("displayNameB"), f"team{i}_player_b_nation": t.get("nationB"),
                            f"team{i}_seed": t.get("seed"), f"team{i}_entry_status": t.get("entryStatus"),
                            f"team{i}_total_sets_won": t.get("totalSetsWon"), f"team{i}_won": t.get("won"), f"team{i}_serve": t.get("serve")})
            for n, st in enumerate(sc.get("sets") or [], 1):
                if n > 5 or len(st) != 2:
                    continue
                for t, side in ((1, st[0]), (2, st[1])):
                    row[f"set{n}_t{t}_games"] = side.get("score")
                    row[f"set{n}_t{t}_tiebreak"] = side.get("tiebreak")
            rows.append(row)
    # event days
    ed = glob.glob(os.path.join(D, "*completed_matches_eventDays.json.gz"))
    edrows = []
    for f in ed:
        bn = os.path.basename(f)
        url, ret = rec.get(bn, ("", ""))
        for e in json.loads(gzip.open(f).read()).get("eventDays") or []:
            edrows.append({"tournament": name, "season": es.SEASON, "order": e.get("order"), "message": e.get("message"),
                           "message_short": e.get("messageShort"), "tourn_day": e.get("tournDay"), "display_day": e.get("displayDay"),
                           "events": e.get("events"), "quals": e.get("quals"), "day_url": e.get("url"), "source_file": f"raw/{folder}/{bn}",
                           "source_url": url, "retrieved_at": ret})
    return rows, edrows


ED_COLS = ["tournament", "season", "order", "message", "message_short", "tourn_day", "display_day", "events", "quals", "day_url",
           "source_file", "source_url", "retrieved_at"]

RG_COLS = ["tournament", "season", "match_id", "match_url", "umpire_first_name", "umpire_last_name", "umpire_short_name",
           "umpire_country", "show_umpire", "excitement_rate", "date_schedule", "starting_at", "not_before", "day_session_label",
           "night_session_label", "from_label", "not_before_label"] + \
          [f"team{i}_{k}" for i in (1, 2) for k in ("player_id", "player_card_url", "wheel_chair", "has_service", "team_has_service",
                                                      "points", "winner_of_label", "set_winner_flags", "set_in_progress_flags")] + \
          ["source_file", "source_url", "retrieved_at"]


def rg_extra():
    folder = "rg_1210"
    rec = es.load_receipts(folder)
    files = sorted(glob.glob(os.path.join(RAW, folder, "www.rolandgarros.com_en-us_matches_2026_S[MD][0-9][0-9][0-9].gz")) +
                   glob.glob(os.path.join(RAW, folder, "www.rolandgarros.com_en-us_matches_2026_S[MD][0-9][0-9][0-9].clean.gz")))
    rows = []
    for f in files:
        bn = os.path.basename(f)
        o = nuxtjs.parse_nuxt(gzip.open(f).read().decode("utf-8", "replace"))
        d = o["data"][0]
        m, md = d["match"], d["match"]["matchData"]
        ds = md.get("dateSchedule") or ""
        if re.match(r"^\d{8}$", ds) and "%s-%s-%s" % (ds[:4], ds[4:6], ds[6:8]) > CUTOFF:
            continue
        um = m.get("umpire") or {}
        url, ret = rec.get(bn, ("", ""))
        row = {"tournament": "roland_garros", "season": es.SEASON, "match_id": m["id"], "match_url": m.get("url"),
               "umpire_first_name": um.get("firstName"), "umpire_last_name": um.get("lastName"), "umpire_short_name": um.get("shortName"),
               "umpire_country": um.get("country"), "show_umpire": m.get("showUmpire"), "excitement_rate": m.get("excitementRate"),
               "date_schedule": ds, "starting_at": md.get("startingAt"), "not_before": md.get("notBefore"),
               "day_session_label": md.get("daySessionLabel"), "night_session_label": md.get("nightSessionLabel"),
               "from_label": md.get("fromLabel"), "not_before_label": md.get("notBeforeLabel"),
               "source_file": f"raw/{folder}/{bn}", "source_url": url, "retrieved_at": ret}
        for i, t in ((1, "teamA"), (2, "teamB")):
            tm = m[t]
            p = (tm.get("players") or [{}])[0]
            row.update({f"team{i}_player_id": p.get("id"), f"team{i}_player_card_url": p.get("playerCardUrl"),
                        f"team{i}_wheel_chair": p.get("wheelChair"), f"team{i}_has_service": p.get("hasService"),
                        f"team{i}_team_has_service": tm.get("hasService"), f"team{i}_points": tm.get("points"),
                        f"team{i}_winner_of_label": tm.get("winnerOfLabel"),
                        f"team{i}_set_winner_flags": [s.get("winner") for s in tm.get("sets") or []],
                        f"team{i}_set_in_progress_flags": [s.get("inProgress") for s in tm.get("sets") or []]})
        rows.append(row)
    return rows


def main():
    t0 = time.time()
    all_rows, all_ed = [], []
    for tag, folder, name, sc in (("usopen", "usopen_1210", "us_open", "usopen2026_matches.csv"),
                                  ("wimbledon", "wimbledon_1210", "wimbledon", "wimbledon2026_matches.csv")):
        r, e = day_feeds(tag, folder, name, sc)
        all_rows += r
        all_ed += e
    res = {"slams2026_day_feed_matches": write_csv("slams2026_day_feed_matches", DAY_COLS, all_rows),
           "slams2026_event_days": write_csv("slams2026_event_days", ED_COLS, all_ed),
           "rolandgarros2026_match_extra": write_csv("rolandgarros2026_match_extra", RG_COLS, rg_extra())}
    for k, (p, n) in res.items():
        print(k, n, os.path.basename(p), os.path.getsize(p))
    print("seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
