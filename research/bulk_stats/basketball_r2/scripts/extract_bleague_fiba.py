"""Flat raw-extract tables for the B.LEAGUE (www.bleague.jp) and FIBA event pages (www.fiba.basketball), source_type=original, 12 Dec 2026.
Reads only files already in ../raw (listed in ../RECEIPTS.csv); no network. Raw pages are untrusted data: they are parsed with regular
expressions / html.unescape / json only, never executed. Values as the pages print them (no computed fields). Nothing dated after 2026-12-09.

  bleague_games       one row per game on the day pages raw/bleague/schedule/<season>_<tier>_<MM>_<DD>.html.gz (tier 1/2/3 = B1/B2/B3, called
                      B.PREMIER / B.ONE / B.NEXT from 2026-27): date, round label, prefecture | arena, tip-off time, status, teams (club short names),
                      home/away score. The month pages (<season>_<tier>_<MM>) repeat the first day and are not read. Scores are blank until FINAL.
  bleague_game_detail one row per saved game_detail page (13 pages, 2026-27 openers): club standing text and season win/loss record (both as shown when the page was fetched, i.e. at retrieved_at, NOT at the game date), full venue, tip-off.
                      The page's season-average block (PPG etc.) and the game-leader / box-score widgets are drawn by scripts: not in the saved HTML.
  fiba_games          one row per FIBA game found in the games JSON embedded in raw/fiba/events/*_games and raw/fiba/history/*_games (Next.js flight
                      data): competition, round, teams, scores, venue, host city, spectators, status codes. Duplicate game ids across pages are collapsed.
Re-runnable: rewrites data/bleague_*.csv[.gz] and data/fiba_games.csv[.gz]. Run: cd basketball_r2 && python3 -I scripts/extract_bleague_fiba.py"""
import collections, glob, gzip, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
TIER = {"1": "B1 / B.PREMIER", "2": "B2 / B.ONE", "3": "B3 / B.NEXT"}
LI = re.compile(r'<li class="list-item"[^>]*id="(\d+)"[^>]*>(.*?)</li>', re.S)
DEC = json.JSONDecoder()


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def prov(path):
    rel = os.path.relpath(path, ROOT)
    url, ts = REC.get(rel, ("", ""))
    return [os.path.basename(path), url, ts]


def bleague_games(checks):
    rows = []
    seen = {}
    for p in sorted(glob.glob(os.path.join(RAW, "bleague", "schedule", "*.html.gz"))):
        m = re.fullmatch(r"(\d{4})_(\d)_(\d\d)_(\d\d)\.html\.gz", os.path.basename(p))
        if not m:
            continue                      # month pages (first day repeated) are not read
        y, tier, mon, day = int(m.group(1)), m.group(2), m.group(3), m.group(4)
        cal = y if mon in ("09", "10", "11", "12") else y + 1
        date = f"{cal}-{mon}-{day}"
        if date > CUTOFF:
            checks["day pages after cutoff"] += 1
            continue
        h = gzip.open(p).read().decode("utf-8", "replace")
        pv = prov(p)
        for key, b in LI.findall(h):
            home = re.search(r'<span class="team home">.*?<span class="team-name">(.*?)</span>', b, re.S)
            away = re.search(r'<span class="team away"><span class="team-name">(.*?)</span>', b, re.S)
            hs = re.search(r'class="number home-score[^"]*"><span>(.*?)</span>', b, re.S)
            as_ = re.search(r'class="number away-score[^"]*"><span>(.*?)</span>', b, re.S)
            ar = re.search(r'<div class="info-arena">(.*?)</div>', b, re.S)
            st = re.search(r'<div class="info-scorestate">(.*?)</div>', b, re.S)
            spans = [txt(x) for x in re.findall(r"<span[^>]*>(.*?)</span>", ar.group(1), re.S)] if ar else []
            rnd = spans[0] if len(spans) > 0 else ""
            venue = spans[1] if len(spans) > 1 else ""
            tip = spans[2] if len(spans) > 2 else ""
            pref, _, arena = venue.partition("|")
            r = [str(y) + "-" + str(y + 1)[2:], TIER[tier], date, key, rnd, pref.strip(), arena.strip(), tip, txt(st.group(1)) if st else "",
                 txt(home.group(1)) if home else "", txt(hs.group(1)) if hs else "", txt(as_.group(1)) if as_ else "", txt(away.group(1)) if away else ""] + pv
            if (tier, key) in seen:
                checks["duplicate (tier, schedule key) on day pages (kept first)"] += 1
                continue
            if any(k[1] == key for k in seen):
                checks["schedule keys listed under two tiers (both rows kept)"] += 1
            seen[(tier, key)] = r
            rows.append(r)
    return rows


def bleague_detail():
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW, "bleague", "game_detail", "*.html.gz"))):
        h = gzip.open(p).read().decode("utf-8", "replace")
        b = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
        lines = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", b)).split("\n") if l.strip()]
        t = " | ".join(lines)
        m = re.search(r"(\d{4})\.(\d\d)\.(\d\d) \| （.） \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (\d+) \| HOME \| (.*?) \| (\d\d:\d\d) TIP OFF \| "
                      r"(.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (\d+) \| AWAY \| 会場： \| (.*?) \|", t)
        rec = re.search(r"シーズン成績 \| (\d+) \| 勝 \| -(\d+) \| 敗 \| (\d+) \| 勝 \| -(\d+) \| 敗", t)
        if not m:
            continue
        key = os.path.basename(p).split(".")[0]
        pv = prov(p)
        rows.append([key, f"{m.group(1)}-{m.group(2)}-{m.group(3)}", m.group(4), m.group(5), m.group(6), m.group(7), m.group(10), m.group(11),
                     m.group(12), m.group(13), m.group(14), m.group(15), m.group(18), m.group(19)] +
                    ([rec.group(1), rec.group(2), rec.group(3), rec.group(4)] if rec else ["", "", "", ""]) + pv)
    return rows


FIBA_COLS = [("gameId", "game_id"), ("gameName", "game_name"), ("gameNumber", "game_number"), ("statusCode", "status_code"), ("gameDateTime", "game_date_time_local"),
             ("gameDateTimeUTC", "game_date_time_utc"), ("hasTimeGameDateTime", "has_time"), ("ianaTimeZone", "iana_time_zone"), ("utcOffset", "utc_offset"),
             ("isLive", "is_live"), ("isPostponed", "is_postponed"), ("isPlayedBehindClosedDoors", "played_behind_closed_doors"), ("currentPeriod", "current_period"),
             ("currentPeriodStatus", "current_period_status"), ("gameResultStatusCode", "game_result_status_code"), ("gameResultAdditionalInformation", "game_result_additional_information"),
             ("gameStatisticStatusCode", "game_statistic_status_code"), ("gamePlayByPlayStatusCode", "game_play_by_play_status_code"), ("statisticSystem", "statistic_system"),
             ("groupId", "group_id"), ("groupPairingCode", "group_pairing_code"), ("windowCode", "window_code"), ("windowName", "window_name"),
             ("teamAFrom", "team_a_from"), ("teamBFrom", "team_b_from"), ("hostCity", "host_city"), ("hostCountry", "host_country"), ("hostCountryCode", "host_country_code"),
             ("venueId", "venue_id"), ("venueName", "venue_name"), ("venueCapacity", "venue_capacity"), ("spectators", "spectators")]


def fiba_games(checks):
    rows, seen = [], {}
    files = sorted(glob.glob(os.path.join(RAW, "fiba", "events", "*.gz"))) + sorted(glob.glob(os.path.join(RAW, "fiba", "history", "*.gz")))
    for p in files:
        h = gzip.open(p).read().decode("utf-8", "replace")
        s = "".join(json.loads('"' + c + '"') for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', h, re.S))
        pv = prov(p)
        sub = "events" if "/events/" in p else "history"
        for m in re.finditer(r'"games":\[', s):
            try:
                arr, _ = DEC.raw_decode(s, m.end() - 1)
            except ValueError:
                continue
            if not (arr and isinstance(arr[0], dict) and "gameId" in arr[0]):
                continue
            for g in arr:
                if "gameDateTimeUTC" not in g:           # 4-key game reference stubs (nested team lists), not game records
                    checks["game reference stubs skipped"] += 1
                    continue
                gid = g.get("gameId")
                if gid in seen:
                    checks["duplicate game ids across pages (kept first)"] += 1
                    continue
                if str(g.get("gameDateTimeUTC") or "")[:10] > CUTOFF:
                    checks["games after cutoff dropped"] += 1
                    continue
                c, rd = g.get("competition") or {}, g.get("round") or {}
                ta, tb = g.get("teamA") or {}, g.get("teamB") or {}
                r = [c.get("competitionId"), c.get("officialName"), c.get("competitionCode"), c.get("season"), c.get("gender"), c.get("ageCategory"), c.get("fibaZone"),
                     c.get("start"), c.get("end"), c.get("status"), rd.get("roundId"), rd.get("roundName"), rd.get("roundCode"), rd.get("roundNumber"), rd.get("roundKind"),
                     rd.get("roundType"), rd.get("gameSystem"), ta.get("teamId"), ta.get("code"), ta.get("officialName"), g.get("teamAScore"),
                     tb.get("teamId"), tb.get("code"), tb.get("officialName"), g.get("teamBScore")] + [g.get(k) for k, _ in FIBA_COLS] + [sub] + pv
                r = ["" if v is None else ("TRUE" if v is True else ("FALSE" if v is False else v)) for v in r]
                seen[gid] = r
                rows.append(r)
    return rows


def main():
    checks = collections.Counter()
    bg = bleague_games(checks)
    bd = bleague_detail()
    fg = fiba_games(checks)
    PV = ["source_file", "source_url", "retrieved_at"]
    heads = {
        "bleague_games": ["season", "league_tier", "date", "schedule_key", "round_label", "prefecture", "arena", "tip_off_jst", "status", "home_team", "home_score",
                          "away_score", "away_team"] + PV,
        "bleague_game_detail": ["schedule_key", "date", "competition_name", "home_team_full_name", "home_team", "home_standing_text_at_retrieval", "home_score", "home_prefecture_arena",
                                "tip_off_jst", "away_team_full_name", "away_team", "away_standing_text_at_retrieval", "away_score", "venue_name", "home_season_wins_at_retrieval", "home_season_losses_at_retrieval",
                                "away_season_wins_at_retrieval", "away_season_losses_at_retrieval"] + PV,
        "fiba_games": ["competition_id", "competition_name", "competition_code", "competition_season", "gender", "age_category", "fiba_zone", "competition_start",
                       "competition_end", "competition_status", "round_id", "round_name", "round_code", "round_number", "round_kind", "round_type", "game_system",
                       "team_a_id", "team_a_code", "team_a_name", "team_a_score", "team_b_id", "team_b_code", "team_b_name", "team_b_score"] +
                      [n for _, n in FIBA_COLS] + ["page_set"] + PV,
    }
    for name, rows in (("bleague_games", bg), ("bleague_game_detail", bd), ("fiba_games", fg)):
        w = TableWriter(DATA, name, heads[name])
        for r in rows:
            assert len(r) == len(heads[name]), (name, len(r), len(heads[name]))
            w.write(r)
        w.close()
    # checks
    played = [r for r in bg if r[8].startswith("FINAL")]
    checks["bleague games"] = len(bg)
    checks["bleague FINAL with both scores"] = sum(1 for r in played if r[10].isdigit() and r[11].isdigit())
    checks["bleague FINAL rows"] = len(played)
    checks["bleague distinct schedule keys"] = len({r[3] for r in bg})
    checks["bleague rows with blank status"] = sum(1 for r in bg if not r[8])
    print("bleague_games", len(bg), "bleague_game_detail", len(bd), "fiba_games", len(fg))
    print("status values:", collections.Counter(r[8] for r in bg).most_common(8))
    print("games per season/tier:", sorted(collections.Counter((r[0], r[1]) for r in bg).items()))
    print("fiba games per competition season:", sorted(collections.Counter(str(r[3]) for r in fg).items())[-8:])
    print("checks:", dict(checks))


if __name__ == "__main__":
    main()
