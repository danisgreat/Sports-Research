#!/usr/bin/env python3
"""Extra NFL game-level fields from the saved sportsdataverse/nfl-raw JSON (added 12 Dec 2026). Offline; JSON parse only.
Same file set, game_id derivation and 2026-12-09 cutoff as extract_nfl_raw.py. Existing nfl_* tables are untouched.
New tables:
  nfl_games_extra      last-play state printed in each game's 'summary' (clock, down, distance, yard_line, is_red_zone, is_goal_to_go,
                       offset, quarter, per-team has_possession/timeouts as printed), driveChart.offset, hideCategory, extensions
                       (message text), venue and team ids/names as printed. All values as recorded.
  nfl_game_broadcast   broadcastInfo as printed (territory, home/away network channels, streaming networks, audio networks,
                       international watch options), long form: one row per item. Game metadata, not a statistic.
Team logo URLs, replays/taggedVideos (always empty) and standings (always null) are not written.
Run: cd american_football_r2 && python3 -I scripts/extract_nfl_extra.py"""
import csv, gzip, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract_common import TableWriter, load_receipts, banned, s, CUTOFF  # noqa: E402

ROOT = os.path.dirname(HERE)
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
WK = {}
with open(os.path.join(ROOT, "WORKAROUND_FILES.csv"), newline="") as f:
    for r in csv.DictReader(f):
        WK[r["raw_path"]] = r
PROV = ["source_file", "source_url", "retrieved_at"]


def prov(rp):
    url, ts = REC.get(rp, ("", ""))
    w = WK.get(rp, {})
    return [rp, url or w.get("mirror_url", ""), ts or w.get("retrieved_at", "")]


def j(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")) if isinstance(v, (list, dict)) else s(v)


X_HDR = ["game_id", "season", "week", "summary_phase", "summary_quarter", "summary_clock", "summary_down", "summary_distance", "summary_yard_line",
         "summary_is_red_zone", "summary_is_goal_to_go", "summary_offset", "drive_chart_offset", "hide_category", "extensions_json",
         "home_team_uuid", "home_team_full_name", "away_team_uuid", "away_team_full_name", "home_has_possession", "away_has_possession",
         "home_timeouts_remaining", "home_timeouts_used", "away_timeouts_remaining", "away_timeouts_used", "summary_game_uuid",
         "summary_start_time", "summary_attendance", "venue_id", "venue_name", "venue_city", "venue_country", "external_ids_json"] + PROV
B_HDR = ["game_id", "season", "week", "item_type", "item_no", "territory", "network", "networks", "stream_type", "audience", "languages",
         "country_code", "broadcasters"] + PROV
for h in X_HDR + B_HDR:
    assert not banned(h), h


def main():
    t0 = time.time()
    files = sorted(f for f in os.listdir(RAW) if f.startswith("raw.githubusercontent.com_sportsdataverse_nfl-raw_main_nfl_raw_"))
    wx = TableWriter(DATA, "nfl_games_extra", X_HDR)
    wb = TableWriter(DATA, "nfl_game_broadcast", B_HDR)
    dropped = 0
    for fn in files:
        rp = "raw/" + fn
        gid = fn.split("_nfl_raw_")[1][5:].replace(".json.gz", "")
        with gzip.open(os.path.join(RAW, fn)) as fh:
            d = json.load(fh)
        if (d.get("date") or "") > CUTOFF:
            dropped += 1
            continue
        p = prov(rp)
        sm = d.get("summary") or {}
        ht, at = sm.get("homeTeam") or {}, sm.get("awayTeam") or {}
        ven = d.get("venue") or {}
        base = [gid, d.get("season"), d.get("week")]
        wx.write([s(v) if not isinstance(v, (list, dict)) else j(v) for v in base + [
            sm.get("phase"), sm.get("quarter"), sm.get("clock"), sm.get("down"), sm.get("distance"), sm.get("yardLine"),
            sm.get("isRedZone"), sm.get("isGoalToGo"), sm.get("offset"), (d.get("driveChart") or {}).get("offset"), d.get("hideCategory"),
            d.get("extensions") if d.get("extensions") else "", (d.get("homeTeam") or {}).get("id"), (d.get("homeTeam") or {}).get("fullName"),
            (d.get("awayTeam") or {}).get("id"), (d.get("awayTeam") or {}).get("fullName"), ht.get("hasPossession"), at.get("hasPossession"),
            (ht.get("timeouts") or {}).get("remaining"), (ht.get("timeouts") or {}).get("used"), (at.get("timeouts") or {}).get("remaining"),
            (at.get("timeouts") or {}).get("used"), sm.get("gameId"), sm.get("startTime"), sm.get("attendance"), ven.get("id"), ven.get("name"),
            ven.get("city"), ven.get("country"), d.get("externalIds")]] + p)
        bi = d.get("broadcastInfo") or {}
        terr = bi.get("territory")
        n = 0

        def row(item, **kw):
            nonlocal n
            n += 1
            r = {"item_type": item, "item_no": n, "territory": terr}
            r.update(kw)
            wb.write([s(v) if not isinstance(v, (list, dict)) else j(v) for v in base + [r.get(c, "") for c in B_HDR[3:13]]] + p)
        for c in bi.get("homeNetworkChannels") or []:
            row("home_network_channel", network=c)
        for c in bi.get("awayNetworkChannels") or []:
            row("away_network_channel", network=c)
        for st in bi.get("streamingNetworks") or []:
            row("streaming_network", network=st.get("hostNetwork"), networks=st.get("networks"), stream_type=st.get("streamType"))
        for a in bi.get("audioNetworks") or []:
            row("audio_network", audience=a.get("audience"), languages=a.get("languages"))
        for w in bi.get("internationalWatchOptions") or []:
            row("international_watch_option", country_code=w.get("countryCode"), broadcasters=w.get("broadcasters"))
        if not any(bi.get(k) for k in ("homeNetworkChannels", "awayNetworkChannels", "streamingNetworks", "audioNetworks", "internationalWatchOptions")):
            row("territory_only")
    wx.close()
    wb.close()
    print("nfl_games_extra rows", wx.rows, "nfl_game_broadcast rows", wb.rows, "dropped after cutoff", dropped, "seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
