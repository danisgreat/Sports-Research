"""12 Dec 2026 COPY for the legacy ACB ids (2020-21 .. 2023-24) found by scripts/dl_acb_legacy_1212.py in raw/acb_legacy_1212; output tables acb_legacy_* (new files; acb_* untouched).
Original docstring: Flat raw-extract tables for Liga ACB from live.acb.com server-rendered game pages (source_type=original), 10 Dec 2026.
Each saved page embeds the match header and full box score as JSON in the Next.js flight payload (self.__next_f.push);
this script decodes that payload text with json (no code from the page is executed). Reads only ../raw; no network.
Values as recorded (snake_case names); no derived fields. Re-runnable: rewrites data/acb_*.csv[.gz].
Run: python3 -I scripts/extract_acb.py"""
import csv, glob, gzip, json, os, re, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "acb_legacy_1212"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
PUSH = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', re.S)
DEC = json.JSONDecoder()


def load_receipts():
    rec = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "raw", "acb_legacy_1212", "RECEIPTS.csv"), newline="", encoding="utf-8")):
        if r["http_status"] == "200" and r["raw_path"]:
            rec[r["raw_path"]] = (r["url"], r["retrieved_at"])
    return rec


def write_table(name, header, rows, limit=38 * 1024 * 1024):
    os.makedirs(DATA, exist_ok=True)
    if "retrieved_at" in header:  # provenance: source_type column right after retrieved_at (live.acb.com = original publisher)
        ix = header.index("retrieved_at") + 1
        header = header[:ix] + ["source_type"] + header[ix:]
        rows = [list(r[:ix]) + ["original"] + list(r[ix:]) for r in rows]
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


def flight(html):
    return "".join(json.loads('"' + p + '"') for p in PUSH.findall(html))


def obj_after(text, key):
    i = text.find(key)
    if i < 0:
        return None
    return DEC.raw_decode(text, i + len(key))[0]


def season_of(start):
    y, m = int(start[:4]), int(start[5:7])
    a = y if m >= 7 else y - 1
    return f"{a}-{str(a + 1)[2:]}"


STATS = ["points", "freeThrowsMade", "freeThrowsAttempted", "twoPointersMade", "twoPointersAttempted", "threePointersMade",
         "threePointersAttempted", "assists", "offRebounds", "defRebounds", "totalRebounds", "steals", "turnovers", "blocks",
         "receivedBlocks", "dunks", "personalFouls", "foulsDrawn", "plusMinus", "rating"]


def snake(k):
    return re.sub(r"([A-Z])", r"_\1", k).lower()


def main():
    rec = load_receipts()
    files = sorted(glob.glob(os.path.join(RAW, "live.acb.com_es_partidos_*_estadisticas.clean.gz")))
    G, P, T = [], [], []
    PP, TP = [], []   # extra (12 Dec 2026): per-period (quarter / overtime) player and team box lines
    pchecks = collections.Counter(); pbad = []
    seen = {}
    skipped = collections.Counter()
    fails = []
    checks = collections.Counter(); bad = []
    for f in files:
        rel = "raw/acb_legacy_1212/" + os.path.basename(f)
        url, ts = rec.get(rel, ("", ""))
        html = gzip.open(f).read().decode("utf-8", "replace")
        t = re.search(r"<title>(.*?)</title>", html, re.S)
        if not t or "no encontrado" in t.group(1):
            skipped["not found page"] += 1; continue
        try:
            fl = flight(html)
            h = obj_after(fl, '"initialMatchHeader":')
            st = obj_after(fl, '{"initialStatistics":')
        except Exception as e:
            fails.append((os.path.basename(f), type(e).__name__)); continue
        if not h:
            fails.append((os.path.basename(f), "no match header")); continue
        mid = h["matchId"]
        if mid in seen:
            skipped["duplicate page for match id"] += 1; continue
        if h.get("status") != "FINALIZED":
            skipped["status " + str(h.get("status"))] += 1; continue
        if h["start"][:10] > CUTOFF:
            skipped["after cutoff"] += 1; continue
        if not st or not st.get("teamBoxscores"):
            fails.append((os.path.basename(f), "no box score")); continue
        seen[mid] = f
        hm, aw = h["teams"]["home"], h["teams"]["away"]
        qs = {q["quarter"]: q for q in h.get("quarterScores") or []}
        qcols = []
        for n in range(1, 8):
            q = qs.get(n, {})
            qcols += [q.get("home"), q.get("away")]
        G.append([mid, h.get("competitionId"), hm.get("editionId"), season_of(h["start"]), h["start"], h.get("status"), h.get("currentQuarter"),
                  hm["id"], hm.get("clubId"), hm.get("fullName"), hm.get("shortName"), hm.get("abbreviatedName"), h.get("currentHomeScore"),
                  aw["id"], aw.get("clubId"), aw.get("fullName"), aw.get("shortName"), aw.get("abbreviatedName"), h.get("currentAwayScore")] + qcols +
                 [st.get("arena"), st.get("attendance"), " | ".join(st.get("referees") or [])] +
                 [" | ".join(x.get("headCoach") or "" for x in st["teamBoxscores"][:1]), " | ".join(x.get("headCoach") or "" for x in st["teamBoxscores"][1:2]),
                  os.path.basename(f), url, ts] +
                 [h.get("currentHomeBonus"), h.get("currentAwayBonus"),
                  " | ".join(c.get("name") or "" for c in (h.get("broadcastChannels") or {}).get("primary") or []),
                  " | ".join(c.get("name") or "" for c in (h.get("broadcastChannels") or {}).get("secondary") or [])])
        if len(qs) > 7:
            bad.append((mid, "more than 3 overtimes"))
        for tbx in st["teamBoxscores"]:
            team = tbx["team"]
            side = "home" if team["id"] == hm["id"] else ("away" if team["id"] == aw["id"] else "")
            full = [p for p in tbx["statsByPeriods"] if p.get("quarter") == 0]
            if not full:
                fails.append((os.path.basename(f), "no full-game period")); continue
            s = full[0]["stats"]
            psum = 0
            for pl in s["players"]:
                pp = pl["player"]
                P.append([mid, team["id"], team.get("abbreviatedName"), side, pp.get("id"), pp.get("shirtNumber"), pp.get("firstInitialAndLastName"),
                          pp.get("firstName"), pp.get("lastName"), pp.get("nickname"), pp.get("gameRole"), int(bool(pl.get("isStarted"))), pl.get("playTime")] +
                         [pl.get(k) for k in STATS] + [os.path.basename(f), url, ts])
                psum += pl.get("points") or 0
            for kind in ("team", "total"):
                d = s.get(kind) or {}
                T.append([mid, team["id"], team.get("clubId"), team.get("fullName"), team.get("abbreviatedName"), side, kind, tbx.get("headCoach"),
                          " | ".join(tbx.get("assistantCoaches") or [])] + [d.get(k) for k in STATS] + [os.path.basename(f), url, ts])
            # extra: every non-zero period of statsByPeriods (quarter 1-4, overtimes 5-7); quarter 0 is the full game (tabled above)
            perpts = collections.defaultdict(int)
            for per in tbx["statsByPeriods"]:
                q = per.get("quarter")
                if q == 0:
                    continue
                ps = per["stats"]; ppsum = 0
                for pl in ps["players"]:
                    pp = pl["player"]
                    PP.append([mid, team["id"], team.get("abbreviatedName"), side, q, pp.get("id"), pp.get("shirtNumber"), pp.get("firstInitialAndLastName"),
                               pp.get("firstName"), pp.get("lastName"), int(bool(pl.get("isStarted"))), pl.get("playTime")] +
                              [pl.get(k) for k in STATS] + [os.path.basename(f), url, ts])
                    ppsum += pl.get("points") or 0
                for kind in ("team", "total"):
                    d = ps.get(kind) or {}
                    TP.append([mid, team["id"], team.get("abbreviatedName"), side, q, kind] + [d.get(k) for k in STATS] + [os.path.basename(f), url, ts])
                qt = (ps.get("total") or {}).get("points")
                pchecks["team_period_rows"] += 1
                if ppsum + ((ps.get("team") or {}).get("points") or 0) == qt: pchecks["period_player_pts_plus_team_row_eq_period_total"] += 1
                else: pbad.append((mid, side, q, "player sum", ppsum, "period total", qt))
                if qt == (qs.get(q) or {}).get(side): pchecks["period_total_eq_header_quarter_score"] += 1
                else: pbad.append((mid, side, q, "period total", qt, "header quarter", (qs.get(q) or {}).get(side)))
                perpts[q] = qt
            if perpts:
                pchecks["team_games_with_periods"] += 1
                if sum(perpts.values()) == (s.get("total") or {}).get("points"): pchecks["sum_of_period_totals_eq_full_game_points"] += 1
                else: pbad.append((mid, side, "sum of periods", sum(perpts.values()), "full game", (s.get("total") or {}).get("points")))
            tot = (s.get("total") or {}).get("points")
            score = h.get("currentHomeScore") if side == "home" else h.get("currentAwayScore")
            checks["team_sides"] += 1
            if psum + ((s.get("team") or {}).get("points") or 0) == tot: checks["player_pts_sum_eq_box_total"] += 1
            else: bad.append((mid, side, "player sum", psum, "total", tot))
            if tot == score: checks["box_total_eq_header_score"] += 1
            else: bad.append((mid, side, "box total", tot, "score", score))
            qsum = sum((q.get(side) or 0) for q in qs.values())
            if qsum == score: checks["quarter_sum_eq_score"] += 1
            else: bad.append((mid, side, "quarter sum", qsum, "score", score))
    qh = []
    for n in range(1, 8):
        lab = f"q{n}" if n <= 4 else f"ot{n - 4}"
        qh += [f"home_{lab}", f"away_{lab}"]
    prov = ["source_file", "source_url", "retrieved_at"]
    gh = ["match_id", "competition_id", "edition_id", "season", "start_utc", "status", "last_quarter",
          "home_team_id", "home_club_id", "home_team_name", "home_team_short_name", "home_team_abbr", "home_score",
          "away_team_id", "away_club_id", "away_team_name", "away_team_short_name", "away_team_abbr", "away_score"] + qh + \
         ["arena", "attendance", "referees", "home_head_coach", "away_head_coach"] + prov + \
         ["current_home_bonus", "current_away_bonus", "broadcast_channels_primary", "broadcast_channels_secondary"]
    pph = ["match_id", "team_id", "team_abbr", "home_away", "period", "player_id", "shirt_number", "player_name_short", "first_name", "last_name", "is_started_in_period",
           "play_time"] + [snake(k) for k in STATS] + prov
    tph = ["match_id", "team_id", "team_abbr", "home_away", "period", "row_kind"] + [snake(k) for k in STATS] + prov
    ph = ["match_id", "team_id", "team_abbr", "home_away", "player_id", "shirt_number", "player_name_short", "first_name", "last_name", "nickname",
          "game_role", "is_starter", "play_time"] + [snake(k) for k in STATS] + prov
    th = ["match_id", "team_id", "club_id", "team_name", "team_abbr", "home_away", "row_kind", "head_coach", "assistant_coaches"] + [snake(k) for k in STATS] + prov
    G.sort(key=lambda r: r[0]); P.sort(key=lambda r: (r[0], r[3] != "home")); T.sort(key=lambda r: (r[0], r[5] != "home"))
    PP.sort(key=lambda r: (r[0], r[3] != "home", r[4])); TP.sort(key=lambda r: (r[0], r[3] != "home", r[4]))
    out = {"acb_legacy_player_box_by_period": write_table("acb_legacy_player_box_by_period", pph, PP), "acb_legacy_team_box_by_period": write_table("acb_legacy_team_box_by_period", tph, TP),
           "acb_legacy_games": write_table("acb_legacy_games", gh, G), "acb_legacy_player_box": write_table("acb_legacy_player_box", ph, P), "acb_legacy_team_box": write_table("acb_legacy_team_box", th, T)}
    print("pages", len(files), "games", len(G), "player rows", len(P), "team rows", len(T))
    print("files:", {k: [os.path.basename(x) for x in v] for k, v in out.items()})
    print("skipped:", dict(skipped))
    per = collections.Counter((r[3], r[1]) for r in G)
    print("games per (season, competition_id):", sorted(per.items()))
    for s in sorted({r[3] for r in G}):
        ds = sorted(r[4] for r in G if r[3] == s); print("  ", s, ds[0], ds[-1])
    print("extra rows: player_box_by_period", len(PP), "team_box_by_period", len(TP))
    print("period checks:", dict(pchecks), "period mismatches", len(pbad), pbad[:20])
    print("checks:", dict(checks)); print("mismatches", len(bad), bad[:20]); print("parse failures", len(fails), fails[:20])


if __name__ == "__main__":
    main()
