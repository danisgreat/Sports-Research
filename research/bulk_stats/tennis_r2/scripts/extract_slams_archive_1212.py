#!/usr/bin/env python3
"""Extract tables for the 12 Dec 2026 archive downloads of the official Grand Slam feeds (source_type=original, robots ALLOWED, no network here):
  US Open 2022-2025 (+ 2026 doubles/mixed)   raw/usopen_1212 (+ day files of raw/usopen_1210 for 2026)  -> data/usopen_archive_matches, usopen_archive_match_stats
  Roland-Garros 2021-2025 + 2026 doubles    raw/rg_1212 (Nuxt SSR state, parsed not evaluated)           -> data/rolandgarros_archive_matches, rolandgarros_archive_match_stats
Same column layout as extract_slams.py plus: year (season), team{1,2}_partner_* (doubles), player_id2 in the stats table. Pro draws only (singles, qualifying
singles, doubles, mixed). Values as recorded. Banned names dropped (none present). RG 'excitementRate' (a model-style rating) is not stored. Cutoff 2026-12-09.
Usage: python3 -I scripts/extract_slams_archive_1212.py [usopen|rolandgarros]"""
import csv, glob, gzip, io, json, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import extract_slams as es, nuxtjs
es.PART_LIMIT = 9_000_000
ROOT = es.ROOT; RAW = es.RAW; CUT = es.CUTOFF
EXTRA_M = ["year", "team1_partner_player_id", "team1_partner_first_name", "team1_partner_last_name", "team1_partner_nation",
           "team2_partner_player_id", "team2_partner_first_name", "team2_partner_last_name", "team2_partner_nation"]
MH = es.MATCH_HDR + EXTRA_M; SH = es.STAT_HDR + ["year", "player_id2"]
cell = es.cell; snake = es.snake

def rec_of(folder): return es.load_receipts(folder)

def usopen():
    mw, sw = es.Writer("usopen_archive_matches", MH), es.Writer("usopen_archive_match_stats", SH)
    EV = {"Men's Singles", "Women's Singles", "Men's Doubles", "Women's Doubles", "Mixed Doubles", "Men's Qual Singles", "Women's Qual Singles"}
    chk = collections.Counter(); sets_issue = []; ace_issue = []; per_year = collections.Counter(); nostat = []
    for y in (2022, 2023, 2024, 2025, 2026):
        dfold = "usopen_1210" if y == 2026 else "usopen_1212"
        rec = rec_of("usopen_1212"); rec10 = rec_of("usopen_1210")
        days = {}
        for f in sorted(glob.glob(f"{RAW}/{dfold}/*feeds_{y}_completed_matches_days_day_*.json.gz")):
            d = json.loads(gzip.open(f).read())
            for m in d.get("matches", []):
                days[str(m["match_id"])] = (d, m, os.path.basename(f), dfold)
        for f in sorted(glob.glob(f"{RAW}/usopen_1212/*feeds_{y}_matches_complete_*.json.gz")):
            bn = os.path.basename(f); m = json.loads(gzip.open(f).read())["matches"][0]; mid = str(m["match_id"])
            if m.get("eventName") not in EV: continue
            dd, dm, dbn, dfo = days.get(mid, ({}, {}, "", dfold))
            label = dd.get("shortTitle") or dd.get("title") or ""
            es.SEASON = y; mdate = es.day_date(label)
            if mdate and mdate > CUT: continue
            url, ret = rec.get(bn, ("", "")); durl, dret = (rec10 if dfo == "usopen_1210" else rec).get(dbn, ("", ""))
            row = {"tournament": "us_open", "season": y, "year": y, "match_id": mid, "event_name": m.get("eventName"), "short_event_name": m.get("shortEventName"),
                   "event_code": dm.get("eventCode", m.get("eventCode")), "stats_event_code": m.get("eventCode"), "round_code": m.get("roundCode"),
                   "round_name": m.get("roundName"), "round_name_short": m.get("roundNameShort"), "court_name": m.get("courtName"), "court_id": m.get("courtId"),
                   "tourn_day": dm.get("eventDay", dd.get("dayId")), "day_label": label, "match_date": mdate, "epoch_ms": dm.get("epoch"), "duration": m.get("duration"),
                   "status": m.get("status"), "status_code": m.get("statusCode"), "stats_level": m.get("statsLevel"), "winner": m.get("winner"), "server": m.get("server"),
                   "last_serve_speed": m.get("last_serve_speed"), "upset": (m.get("flags") or {}).get("upset"),
                   "source_file": f"raw/usopen_1212/{bn}", "source_url": url, "retrieved_at": ret, "day_source_url": durl, "day_retrieved_at": dret}
            for i in (1, 2):
                tm = m[f"team{i}"]
                row.update({f"team{i}_player_id": tm.get("idA"), f"team{i}_first_name": tm.get("firstNameA"), f"team{i}_last_name": tm.get("lastNameA"),
                            f"team{i}_display_name": tm.get("displayNameA"), f"team{i}_nation": tm.get("nationA"), f"team{i}_seed": tm.get("seed"),
                            f"team{i}_entry_status": tm.get("entryStatus"), f"team{i}_total_sets_won": tm.get("totalSetsWon"), f"team{i}_won": tm.get("won"),
                            f"team{i}_challenges_available": tm.get("challengesAvailable"), f"team{i}_challenges_used": tm.get("challengesUsed"),
                            f"team{i}_partner_player_id": tm.get("idB"), f"team{i}_partner_first_name": tm.get("firstNameB"),
                            f"team{i}_partner_last_name": tm.get("lastNameB"), f"team{i}_partner_nation": tm.get("nationB")})
            sets = (dm.get("scores") or m.get("scores") or {}).get("sets") or []; csets = (m.get("scores") or {}).get("sets") or []
            for n, s in enumerate(sets[:5], 1):
                row[f"set{n}_t1_games"], row[f"set{n}_t1_tiebreak"] = s[0].get("score"), s[0].get("tiebreak")
                row[f"set{n}_t2_games"], row[f"set{n}_t2_tiebreak"] = s[1].get("score"), s[1].get("tiebreak")
            for n, v in enumerate(((m.get("scores") or {}).get("setDurations") or [])[:5], 1): row[f"set{n}_duration"] = v
            row["stats_feed_sets_raw"] = csets; row["sets_won_raw"] = (m.get("scores") or {}).get("setsWon"); row["game_score_raw"] = (m.get("scores") or {}).get("gameScore")
            mw.write([cell(row.get(h)) for h in MH]); per_year[(y, m.get("eventName"))] += 1
            reg = [s for s in sets if max(int(s[0]["score"]), int(s[1]["score"])) < 10]
            w1 = sum(1 for s in reg if int(s[0]["score"]) > int(s[1]["score"])); w2 = sum(1 for s in reg if int(s[1]["score"]) > int(s[0]["score"]))
            if m.get("statusCode") == "D" and sets:
                chk["completed_checked"] += 1
                if (w1, w2) != (m["team1"].get("totalSetsWon"), m["team2"].get("totalSetsWon")): sets_issue.append((y, mid, w1, w2, m["team1"].get("totalSetsWon"), m["team2"].get("totalSetsWon")))
            pid = {1: m["team1"].get("idA"), 2: m["team2"].get("idA")}; pid2 = {1: m["team1"].get("idB"), 2: m["team2"].get("idB")}
            n0 = 0
            for g, gv in m.items():
                if not (isinstance(gv, dict) and "match" in gv): continue
                if es.BANNED.search(g): chk["dropped_group_" + g] += 1; continue
                for scope, sv in gv.items():
                    sm = re.match(r"^set_(\d+)$", scope); sc, sno = ("set", int(sm.group(1))) if sm else (scope, "")
                    for tk, tv in sv.items():
                        tn = int(tk[-1]); items = tv.items() if isinstance(tv, dict) else [(g, tv)]
                        for st, val in items:
                            if es.BANNED.search(st): chk["dropped_stat_" + st] += 1; continue
                            sw.write([ "us_open", y, mid, sc, sno, tn, pid[tn] or "", g, st, "", cell(val), f"raw/usopen_1212/{bn}", url, ret, y, pid2[tn] or ""]); n0 += 1
            if n0 == 0: nostat.append((y, mid))
            try:
                bs = m["base_stats"]
                for tn in ("team_1", "team_2"):
                    vals = [bs[k][tn]["t_ace"] for k in bs if k.startswith("set_")]
                    if bs["match"][tn]["t_ace"] is None or None in vals: chk["ace_null_skipped"] += 1; continue
                    chk["ace_checked"] += 1
                    if bs["match"][tn]["t_ace"] != sum(vals): ace_issue.append((y, mid, tn))
            except KeyError: chk["no_base_stats"] += 1
    mw.close(); sw.close()
    print("[usopen_archive] per year/event:", dict(sorted(per_year.items())))
    print("[usopen_archive] checks", dict(chk), "| sets-won mismatches", len(sets_issue), sets_issue[:8], "| set-ace-sum mismatches", len(ace_issue), ace_issue[:5], "| zero-stat matches", nostat[:10])

def rg():
    rec = rec_of("rg_1212")
    mw, sw = es.Writer("rolandgarros_archive_matches", MH), es.Writer("rolandgarros_archive_match_stats", SH)
    files = sorted(glob.glob(f"{RAW}/rg_1212/www.rolandgarros.com_en-us_matches_20[0-9][0-9]_[SD][MD][0-9][0-9][0-9].gz"))
    chk = collections.Counter(); per = collections.Counter(); sets_issue = []; nostats = []
    for f in files:
        bn = os.path.basename(f); y = int(re.search(r"matches_(\d{4})_", bn).group(1))
        txt = gzip.open(f).read().decode("utf-8", "replace")
        if "matchStatistics:{aces" not in txt: chk["page_without_stats_skipped"] += 1; continue
        o = nuxtjs.parse_nuxt(txt); d = o["data"][0]; m = d["match"]; md = m["matchData"]
        ds = md.get("dateSchedule") or ""; mdate = "%s-%s-%s" % (ds[:4], ds[4:6], ds[6:8]) if re.match(r"^\d{8}$", ds) else ""
        if mdate and mdate > CUT: continue
        url, ret = rec.get(bn, ("", "")); um = m.get("umpire") or {}
        row = {"tournament": "roland_garros", "season": y, "year": y, "match_id": m["id"], "event_name": md.get("typeLabel"), "event_code": md.get("type"), "round_code": md.get("round"),
               "round_name": md.get("roundLabel"), "court_name": md.get("courtName"), "match_date": mdate, "epoch_ms": md.get("endTimestamp"), "duration_minutes": md.get("durationInMinutes"),
               "status": md.get("status"), "status_label": md.get("statusLabel"), "umpire": " ".join(x for x in (um.get("firstName"), um.get("lastName")) if x),
               "is_night_session": md.get("isNightSession"), "winner": "1" if m["teamA"].get("winner") else ("2" if m["teamB"].get("winner") else ""),
               "source_file": f"raw/rg_1212/{bn}", "source_url": url, "retrieved_at": ret}
        pids = {}; pids2 = {}
        for i, t in ((1, "teamA"), (2, "teamB")):
            tm = m[t]; ps = tm.get("players") or [{}]; p = ps[0]; q = ps[1] if len(ps) > 1 else {}
            pids[i], pids2[i] = p.get("id"), q.get("id")
            row.update({f"team{i}_player_id": p.get("id"), f"team{i}_first_name": p.get("firstName"), f"team{i}_last_name": p.get("lastName"), f"team{i}_short_name": p.get("shortName"),
                        f"team{i}_nation": p.get("country"), f"team{i}_sex": p.get("sex"), f"team{i}_seed": tm.get("seed"), f"team{i}_entry_status": tm.get("entryStatus"),
                        f"team{i}_ranking": p.get("ranking"), f"team{i}_ranking_double": p.get("rankingDouble"), f"team{i}_won": tm.get("winner"), f"team{i}_end_cause": tm.get("endCause"),
                        f"team{i}_partner_player_id": q.get("id"), f"team{i}_partner_first_name": q.get("firstName"), f"team{i}_partner_last_name": q.get("lastName"), f"team{i}_partner_nation": q.get("country")})
        ta, tb = m["teamA"]["sets"], m["teamB"]["sets"]
        for n, (a, b) in enumerate(zip(ta, tb), 1):
            if n > 5: break
            row[f"set{n}_t1_games"], row[f"set{n}_t1_tiebreak"] = a.get("score"), a.get("tieBreak"); row[f"set{n}_t2_games"], row[f"set{n}_t2_tiebreak"] = b.get("score"), b.get("tieBreak")
            row[f"set{n}_match_tiebreak"] = a.get("isMatchTieBreak") or b.get("isMatchTieBreak")
        mw.write([cell(row.get(h)) for h in MH]); per[(y, md.get("typeLabel"))] += 1
        w1 = sum(1 for a, b in zip(ta, tb) if int(a["score"]) > int(b["score"])); w2 = sum(1 for a, b in zip(ta, tb) if int(b["score"]) > int(a["score"]))
        if (w1, w2) != (sum(1 for a in ta if a.get("winner")), sum(1 for b in tb if b.get("winner"))): sets_issue.append((y, m["id"]))
        if (m["teamA"].get("endCause"), m["teamB"].get("endCause")) == ("", ""):
            chk["completed"] += 1
            if (w1 > w2) != bool(m["teamA"].get("winner")) or w1 == w2: chk["completed_winner_mismatch"] += 1
        n0 = 0
        for sec, sv in (d.get("matchStatisticsSection") or {}).items():
            if not isinstance(sv, dict): continue
            if sec == "matchStatistics": sc, sno, grp = "match", "", "statistics"
            elif re.match(r"^setStatistics(\d)$", sec): sc, sno, grp = "set", int(sec[-1]), "statistics"
            elif sec == "serviceStatistics": sc, sno, grp = "match", "", "service_statistics"
            else: continue
            for st, v in sv.items():
                if not isinstance(v, dict) or "teamAValue" not in v: continue
                if es.BANNED.search(st): chk["dropped_stat_" + st] += 1; continue
                for tn, key in ((1, "teamAValue"), (2, "teamBValue")):
                    sw.write(["roland_garros", y, m["id"], sc, sno, tn, pids[tn] or "", grp, snake(st), cell(v.get("label")), cell(v.get(key)), f"raw/rg_1212/{bn}", url, ret, y, pids2[tn] or ""]); n0 += 1
        if n0 == 0: nostats.append((y, m["id"]))
    mw.close(); sw.close()
    print("[rg_archive] per year/event:", dict(sorted(per.items()))); print("[rg_archive] checks", dict(chk), "set-winner-flag mismatches", sets_issue[:8], "zero-stat", nostats[:10])

if __name__ == "__main__":
    es.DATA = os.path.join(ROOT, "data")
    want = sys.argv[1:] or ["usopen", "rolandgarros"]
    if "usopen" in want: usopen()
    if "rolandgarros" in want: rg()
