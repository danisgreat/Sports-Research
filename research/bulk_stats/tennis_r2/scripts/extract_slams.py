#!/usr/bin/env python3
"""Flat raw-extract tables for the 2026 Grand Slam official singles match feeds (source_type=original, robots ALLOWED):
  US Open     www.usopen.org     IBM-run JSON feeds   raw/usopen_1210/      -> data/usopen2026_matches, usopen2026_match_stats
  Wimbledon   www.wimbledon.com  same feeds           raw/wimbledon_1210/   -> data/wimbledon2026_matches, wimbledon2026_match_stats
  Roland-Garros www.rolandgarros.com  Nuxt page state raw/rg_1210/          -> data/rolandgarros2026_matches, rolandgarros2026_match_stats
No network. Raw files are untrusted data and are only parsed (json, and a non-evaluating literal parser for the Nuxt payload,
scripts/nuxtjs.py); nothing from raw/ is ever executed. Values as recorded (lists kept as compact JSON text), snake_case names,
source ids kept. Provenance columns (source_file, source_url, retrieved_at) come from each folder's RECEIPTS.csv.
Banned columns (odds/price/spread/ticket/fantasy/prediction ...) are dropped by name (none exist in these feeds; checked).
Cutoff 2026-12-09. The three matches tables share one header and the three match_stats tables share one header so they can be unioned.
Usage: python3 -I scripts/extract_slams.py [usopen|wimbledon|rolandgarros ...]   (default: all)"""
import csv, glob, gzip, io, json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nuxtjs  # noqa: E402  (own module; parses, never evaluates)

ROOT = os.path.dirname(HERE)
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
SEASON = 2026
BANNED = re.compile(r"odds|spread|moneyline|money_line|over_?under|total_line|betting|wager|fantasy|predict|ticket|favou?rite|pickcenter|price|"
                    r"win_?prob|prob_?win|vegas|bookmaker|recommend|(^|_)prob($|_)|^prob", re.I)
PART_LIMIT = 85_000_000
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}

SIDE = ["player_id", "first_name", "last_name", "display_name", "short_name", "nation", "sex", "seed", "entry_status", "ranking", "ranking_double",
        "total_sets_won", "won", "end_cause", "challenges_available", "challenges_used"]
MATCH_HDR = (["tournament", "season", "match_id", "event_name", "short_event_name", "event_code", "stats_event_code", "round_code", "round_name",
              "round_name_short", "court_name", "court_id", "tourn_day", "day_label", "match_date", "epoch_ms", "duration", "duration_minutes",
              "status", "status_code", "status_label", "stats_level", "winner", "server", "last_serve_speed", "upset", "umpire", "is_night_session"]
             + ["team1_" + c for c in SIDE] + ["team2_" + c for c in SIDE]
             + [f"set{n}_{t}_{k}" for n in range(1, 6) for t in ("t1", "t2") for k in ("games", "tiebreak")]
             + [f"set{n}_duration" for n in range(1, 6)] + [f"set{n}_match_tiebreak" for n in range(1, 6)]
             + ["stats_feed_sets_raw", "sets_won_raw", "game_score_raw", "source_file", "source_url", "retrieved_at", "day_source_url", "day_retrieved_at"])
STAT_HDR = ["tournament", "season", "match_id", "scope", "set_no", "team_no", "player_id", "stat_group", "stat", "label", "value",
            "source_file", "source_url", "retrieved_at"]
for h in MATCH_HDR + STAT_HDR:
    assert not BANNED.search(h), h


def cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return v


def snake(k):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", k)
    return s.lower()


def load_receipts(folder):
    rec = {}
    with open(os.path.join(RAW, folder, "RECEIPTS.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("http_status") == "200" and r.get("raw_path"):
                rec[os.path.basename(r["raw_path"])] = (r["url"], r["retrieved_at"])
    return rec


class Writer:
    """Streams rows to data/<name>.csv (plain when small) or gzip parts below PART_LIMIT."""
    def __init__(self, name, header):
        self.name, self.header, self.rows, self.parts = name, header, 0, []
        self.tmp = []
        self._open()

    def _open(self):
        p = os.path.join(DATA, f".{self.name}.tmp{len(self.parts) + 1:02d}.csv.gz")
        self.raw = open(p, "wb")
        self.gz = gzip.GzipFile(fileobj=self.raw, mode="wb", compresslevel=6)
        self.txt = io.TextIOWrapper(self.gz, encoding="utf-8", newline="")
        self.w = csv.writer(self.txt)
        self.w.writerow(self.header)
        self.parts.append(p)

    def _close(self):
        self.txt.flush(); self.txt.detach(); self.gz.close(); self.raw.close()

    def write(self, row):
        self.w.writerow(row)
        self.rows += 1
        if self.rows % 20000 == 0:
            self.txt.flush()
            if self.raw.tell() > PART_LIMIT:
                self._close(); self._open()

    def close(self):
        self._close()
        for old in glob.glob(os.path.join(DATA, self.name + ".csv")) + glob.glob(os.path.join(DATA, self.name + ".csv.gz")) + glob.glob(os.path.join(DATA, self.name + "_part[0-9][0-9].csv.gz")):
            os.remove(old)
        if len(self.parts) == 1:
            p = self.parts[0]
            with gzip.open(p, "rb") as f:
                data = f.read()
            if len(data) <= 3_000_000:
                dst = os.path.join(DATA, self.name + ".csv")
                with open(dst, "wb") as o:
                    o.write(data)
                os.remove(p)
            else:
                dst = os.path.join(DATA, self.name + ".csv.gz"); os.replace(p, dst)
            outs = [dst]
        else:
            outs = []
            for i, p in enumerate(self.parts, 1):
                dst = os.path.join(DATA, f"{self.name}_part{i:02d}.csv.gz"); os.replace(p, dst); outs.append(dst)
        print(f"  {self.name}: {self.rows} rows -> {', '.join(os.path.basename(o) for o in outs)} ({sum(os.path.getsize(o) for o in outs) / 1e6:.2f} MB)", flush=True)
        return outs


def day_date(label):
    """ISO date from the feed's own day label ('Day 3: Tuesday, September 1' / 'Day 1 Monday 29 June'), season 2026."""
    m = re.search(r"(%s)\s+(\d{1,2})\b" % "|".join(MONTHS), label or "", re.I)
    if m:
        return "%d-%02d-%02d" % (SEASON, MONTHS[m.group(1).lower()], int(m.group(2)))
    m = re.search(r"\b(\d{1,2})\s+(%s)\b" % "|".join(MONTHS), label or "", re.I)
    if m:
        return "%d-%02d-%02d" % (SEASON, MONTHS[m.group(2).lower()], int(m.group(1)))
    return ""


def ibm_tournament(tag, folder, host_prefix, name):
    """US Open / Wimbledon: days/day_N.json (schedule, scores) + matches/complete/<id>.json (stats) per singles match."""
    rec = load_receipts(folder)
    D = os.path.join(RAW, folder)
    days = {}   # match_id -> (day dict, day match)
    for f in sorted(glob.glob(os.path.join(D, "*completed_matches_days_day_*.json.gz"))):
        d = json.loads(gzip.open(f).read())
        for m in d.get("matches", []):
            if "Singles" in (m.get("eventName") or ""):
                days[str(m["match_id"])] = (d, m, os.path.basename(f))
    files = sorted(glob.glob(os.path.join(D, "*matches_complete_*.json.gz")))
    mw, sw = Writer(f"{tag}_matches", MATCH_HDR), Writer(f"{tag}_match_stats", STAT_HDR)
    chk = collections.Counter(); ev = collections.Counter(); dropped = 0; dropped_names = collections.Counter()
    sets_issue, ace_issue, tb_issue, setcount_issue, winner_issue = [], [], [], [], []
    stats_rows_per = {}
    for f in files:
        bn = os.path.basename(f)
        m = json.loads(gzip.open(f).read())["matches"][0]
        mid = str(m["match_id"])
        day = days.get(mid)
        dd, dm = (day[0], day[1]) if day else ({}, {})
        label = dd.get("shortTitle") or dd.get("title") or ""
        mdate = day_date(label)
        if mdate and mdate > CUTOFF:
            dropped += 1; continue
        url, ret = rec.get(bn, ("", ""))
        durl, dret = ("", "")
        if day:
            durl, dret = rec.get(day[2], ("", ""))
        row = {"tournament": name, "season": SEASON, "match_id": mid, "event_name": m.get("eventName"), "short_event_name": m.get("shortEventName"),
               "event_code": dm.get("eventCode", m.get("eventCode")), "stats_event_code": m.get("eventCode"), "round_code": m.get("roundCode"),
               "round_name": m.get("roundName"), "round_name_short": m.get("roundNameShort"), "court_name": m.get("courtName"), "court_id": m.get("courtId"),
               "tourn_day": dm.get("eventDay", dd.get("dayId")), "day_label": label, "match_date": mdate, "epoch_ms": dm.get("epoch"),
               "duration": m.get("duration"), "status": m.get("status"), "status_code": m.get("statusCode"), "stats_level": m.get("statsLevel"),
               "winner": m.get("winner"), "server": m.get("server"), "last_serve_speed": m.get("last_serve_speed"), "upset": (m.get("flags") or {}).get("upset"),
               "source_file": f"raw/{folder}/{bn}", "source_url": url, "retrieved_at": ret, "day_source_url": durl, "day_retrieved_at": dret}
        for i, t in ((1, "team1"), (2, "team2")):
            tm = m[t]
            row.update({f"team{i}_player_id": tm.get("idA"), f"team{i}_first_name": tm.get("firstNameA"), f"team{i}_last_name": tm.get("lastNameA"),
                        f"team{i}_display_name": tm.get("displayNameA"), f"team{i}_nation": tm.get("nationA"), f"team{i}_seed": tm.get("seed"),
                        f"team{i}_entry_status": tm.get("entryStatus"), f"team{i}_total_sets_won": tm.get("totalSetsWon"), f"team{i}_won": tm.get("won"),
                        f"team{i}_challenges_available": tm.get("challengesAvailable"), f"team{i}_challenges_used": tm.get("challengesUsed")})
            if tm.get("idB") or tm.get("firstNameB"):
                chk["doubles_partner_fields_present"] += 1
        # set scores: schedule feed (null tiebreak when no tiebreak); the stats feed prints "0" for those, so it is only used to cross-check
        sets = (dm.get("scores") or m.get("scores") or {}).get("sets") or []
        csets = (m.get("scores") or {}).get("sets") or []
        sd = (m.get("scores") or {}).get("setDurations") or []
        if len(csets) != len(sets):
            setcount_issue.append(mid)
        for n, s in enumerate(sets, 1):
            if n > 5:
                chk["sets_over_5"] += 1; break
            row[f"set{n}_t1_games"], row[f"set{n}_t1_tiebreak"] = s[0].get("score"), s[0].get("tiebreak")
            row[f"set{n}_t2_games"], row[f"set{n}_t2_tiebreak"] = s[1].get("score"), s[1].get("tiebreak")
            if n - 1 < len(csets):
                for j in (0, 1):
                    a, b = str(s[j].get("score")), str(csets[n - 1][j].get("score"))
                    ta, tb = s[j].get("tiebreak"), csets[n - 1][j].get("tiebreak")
                    if a != b or (str(ta) if ta is not None else "0") != (str(tb) if tb is not None else "0"):
                        tb_issue.append((mid, n))
        for n, v in enumerate(sd[:5], 1):
            row[f"set{n}_duration"] = v
        row["stats_feed_sets_raw"] = csets
        row["sets_won_raw"] = (m.get("scores") or {}).get("setsWon")
        row["game_score_raw"] = (m.get("scores") or {}).get("gameScore")
        mw.write([cell(row.get(h)) for h in MATCH_HDR])
        ev[(m.get("eventName"), m.get("statusCode"))] += 1
        # score consistency: sets won by games vs totalSetsWon
        # a third/deciding "set" printed as 10-7 style games is a match tie-break (not counted in totalSetsWon)
        reg = [s for s in sets if max(int(s[0]["score"]), int(s[1]["score"])) < 10]
        chk["match_tiebreak_sets"] += len(sets) - len(reg)
        w1 = sum(1 for s in reg if int(s[0]["score"]) > int(s[1]["score"])); w2 = sum(1 for s in reg if int(s[1]["score"]) > int(s[0]["score"]))
        if m.get("statusCode") == "D":
            chk["completed"] += 1
            if (w1, w2) != (m["team1"].get("totalSetsWon"), m["team2"].get("totalSetsWon")):
                sets_issue.append((mid, w1, w2, m["team1"].get("totalSetsWon"), m["team2"].get("totalSetsWon")))
            a1 = sum(1 for s in sets if int(s[0]["score"]) > int(s[1]["score"])); a2 = sum(1 for s in sets if int(s[1]["score"]) > int(s[0]["score"]))
            if (a1 > a2) != (m.get("winner") == "1") or (a1 == a2):   # match tie-break counted here
                chk["completed_winner_mismatch"] += 1
                winner_issue.append((mid, a1, a2, m.get("winner")))
        else:
            chk["not_completed_" + str(m.get("statusCode"))] += 1
        pid = {1: m["team1"].get("idA"), 2: m["team2"].get("idA")}
        nrows = 0
        for g, gv in m.items():
            if not (isinstance(gv, dict) and "match" in gv):
                continue
            if BANNED.search(g):
                chk["dropped_group_" + g] += 1; continue
            for scope, sv in gv.items():
                sm = re.match(r"^set_(\d+)$", scope)
                sc, sno = ("set", int(sm.group(1))) if sm else (scope, "")
                for tk, tv in sv.items():
                    tn = int(tk[-1])
                    items = tv.items() if isinstance(tv, dict) else [(g, tv)]
                    for st, val in items:
                        if BANNED.search(st):
                            chk["dropped_stat_" + st] += 1; continue
                        sw.write([name, SEASON, mid, sc, sno, tn, pid[tn] or "", g, st, "", cell(val), f"raw/{folder}/{bn}", url, ret])
                        nrows += 1
        stats_rows_per[mid] = nrows
        # stats consistency: set aces sum == match aces
        try:
            bs = m["base_stats"]
            for tn in ("team_1", "team_2"):
                tot = bs["match"][tn]["t_ace"]
                ss = sum(bs[k][tn]["t_ace"] for k in bs if k.startswith("set_"))
                chk["ace_checked"] += 1
                if tot != ss:
                    ace_issue.append((mid, tn, tot, ss))
        except KeyError:
            chk["no_base_stats"] += 1
    mw.close(); sw.close()
    print(f"  [{tag}] dropped after cutoff {dropped}; days feed matches {len(days)}; complete feeds {len(files)}; matches with zero stats rows "
          f"{sum(1 for v in stats_rows_per.values() if v == 0)}")
    print(f"  [{tag}] checks:", dict(chk))
    print(f"  [{tag}] completed matches whose games-won-by-set differs from totalSetsWon: {len(sets_issue)} {sets_issue[:12]}")
    print(f"  [{tag}] completed winner flag != winner by sets: {len(winner_issue)} {winner_issue[:12]}")
    print(f"  [{tag}] set-ace sum != match ace: {len(ace_issue)} {ace_issue[:6]}")
    print(f"  [{tag}] schedule-feed vs stats-feed set scores differ (after tiebreak null=0 normalisation): {len(tb_issue)} {tb_issue[:6]}; set-count differs {len(setcount_issue)} {setcount_issue[:6]}")
    byev = collections.defaultdict(collections.Counter)
    for (e, s), c in ev.items():
        byev[e][s] += c
    for e, c in sorted(byev.items()):
        print(f"  [{tag}] {e}: {sum(c.values())} {dict(c)}")


def rolandgarros():
    folder, tag, name = "rg_1210", "rolandgarros2026", "roland_garros"
    rec = load_receipts(folder)
    files = sorted(glob.glob(os.path.join(RAW, folder, "www.rolandgarros.com_en-us_matches_2026_S[MD][0-9][0-9][0-9].gz")) +
                   glob.glob(os.path.join(RAW, folder, "www.rolandgarros.com_en-us_matches_2026_S[MD][0-9][0-9][0-9].clean.gz")))
    mw, sw = Writer(f"{tag}_matches", MATCH_HDR), Writer(f"{tag}_match_stats", STAT_HDR)
    chk = collections.Counter(); dropped = 0; sets_issue = []; per = collections.Counter(); nostats = []; ev = collections.Counter()
    for f in files:
        bn = os.path.basename(f)
        o = nuxtjs.parse_nuxt(gzip.open(f).read().decode("utf-8", "replace"))
        d = o["data"][0]
        m = d["match"]; md = m["matchData"]
        ds = md.get("dateSchedule") or ""
        mdate = "%s-%s-%s" % (ds[:4], ds[4:6], ds[6:8]) if re.match(r"^\d{8}$", ds) else ""
        if mdate and mdate > CUTOFF:
            dropped += 1; continue
        url, ret = rec.get(bn, ("", ""))
        um = m.get("umpire") or {}
        row = {"tournament": name, "season": SEASON, "match_id": m["id"], "event_name": md.get("typeLabel"), "event_code": md.get("type"),
               "round_code": md.get("round"), "round_name": md.get("roundLabel"), "court_name": md.get("courtName"), "match_date": mdate,
               "epoch_ms": md.get("endTimestamp"), "duration_minutes": md.get("durationInMinutes"), "status": md.get("status"),
               "status_label": md.get("statusLabel"), "umpire": " ".join(x for x in (um.get("firstName"), um.get("lastName")) if x),
               "is_night_session": md.get("isNightSession"),
               "winner": "1" if m["teamA"].get("winner") else ("2" if m["teamB"].get("winner") else ""),
               "source_file": f"raw/{folder}/{bn}", "source_url": url, "retrieved_at": ret}
        pids = {}
        for i, t in ((1, "teamA"), (2, "teamB")):
            tm = m[t]; p = (tm.get("players") or [{}])[0]
            pids[i] = p.get("id")
            row.update({f"team{i}_player_id": p.get("id"), f"team{i}_first_name": p.get("firstName"), f"team{i}_last_name": p.get("lastName"),
                        f"team{i}_short_name": p.get("shortName"), f"team{i}_nation": p.get("country"), f"team{i}_sex": p.get("sex"),
                        f"team{i}_seed": tm.get("seed"), f"team{i}_entry_status": tm.get("entryStatus"), f"team{i}_ranking": p.get("ranking"),
                        f"team{i}_ranking_double": p.get("rankingDouble"), f"team{i}_won": tm.get("winner"), f"team{i}_end_cause": tm.get("endCause")})
        ta, tb = m["teamA"]["sets"], m["teamB"]["sets"]
        if len(ta) != len(tb):
            chk["set_count_differs"] += 1
        for n, (a, b) in enumerate(zip(ta, tb), 1):
            if n > 5:
                chk["sets_over_5"] += 1; break
            row[f"set{n}_t1_games"], row[f"set{n}_t1_tiebreak"] = a.get("score"), a.get("tieBreak")
            row[f"set{n}_t2_games"], row[f"set{n}_t2_tiebreak"] = b.get("score"), b.get("tieBreak")
            row[f"set{n}_match_tiebreak"] = a.get("isMatchTieBreak") or b.get("isMatchTieBreak")
        mw.write([cell(row.get(h)) for h in MATCH_HDR])
        ev[md.get("typeLabel")] += 1
        w1 = sum(1 for a, b in zip(ta, tb) if int(a["score"]) > int(b["score"])); w2 = sum(1 for a, b in zip(ta, tb) if int(b["score"]) > int(a["score"]))
        flagw1 = sum(1 for a in ta if a.get("winner")); flagw2 = sum(1 for b in tb if b.get("winner"))
        if (w1, w2) != (flagw1, flagw2):
            chk["games_vs_set_winner_flags_differ"] += 1; sets_issue.append((m["id"], w1, w2, flagw1, flagw2))
        endc = (m["teamA"].get("endCause"), m["teamB"].get("endCause"))
        if endc == ("", ""):
            chk["completed"] += 1
            if (w1 > w2) != bool(m["teamA"].get("winner")) or w1 == w2:
                chk["completed_winner_mismatch"] += 1
        else:
            chk["ended_early_" + "|".join(endc)] += 1
        ms = d.get("matchStatisticsSection") or {}
        n0 = 0
        for sec, sv in ms.items():
            if not isinstance(sv, dict):
                continue
            if sec == "matchStatistics":
                sc, sno, grp = "match", "", "statistics"
            elif re.match(r"^setStatistics(\d)$", sec):
                sc, sno, grp = "set", int(sec[-1]), "statistics"
            elif sec == "serviceStatistics":
                sc, sno, grp = "match", "", "service_statistics"
            else:
                continue
            for st, v in sv.items():
                if not isinstance(v, dict) or "teamAValue" not in v:
                    continue
                if BANNED.search(st):
                    chk["dropped_stat_" + st] += 1; continue
                for tn, key in ((1, "teamAValue"), (2, "teamBValue")):
                    sw.write([name, SEASON, m["id"], sc, sno, tn, pids[tn] or "", grp, snake(st), cell(v.get("label")), cell(v.get(key)), f"raw/{folder}/{bn}", url, ret])
                    n0 += 1
        per[m["id"]] = n0
        if n0 == 0:
            nostats.append(m["id"])
    mw.close(); sw.close()
    print(f"  [{tag}] pages {len(files)}; dropped after cutoff {dropped}; pages with zero stats rows {len(nostats)} {nostats}")
    print(f"  [{tag}] checks:", dict(chk), f"| set-winner-flag vs games mismatches: {sets_issue[:10]}")
    print(f"  [{tag}] events:", dict(ev))


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    want = sys.argv[1:] or ["usopen", "wimbledon", "rolandgarros"]
    if "usopen" in want:
        ibm_tournament("usopen2026", "usopen_1210", "www.usopen.org", "us_open")
    if "wimbledon" in want:
        ibm_tournament("wimbledon2026", "wimbledon_1210", "www.wimbledon.com", "wimbledon")
    if "rolandgarros" in want:
        rolandgarros()
