"""Offline: futbol24 match pages (www.futbol24.com, server-rendered by the browser crawl; source_type=original) in raw/futbol24/match/**.html.gz
-> data/ tables. Each page embeds its data as the Nuxt payload (<script id="__NUXT_DATA__" type="application/json">, devalue-encoded JSON); this
script decodes that JSON with its own resolver (no page script is run) and reads only data.matchDetails.details. The site's betting-tips store in
the same payload is never read.
  f24_matches     one row per match (league, season, date, status, teams, FT score1 / HT score2 as shown, venue, weather, officials, coaches, formations)
  f24_events      match actions (goals, cards, substitutions, VAR, ... with minute + added-time correction, player, related player, side, running score)
  f24_lineups     starters and bench per side (jersey, position, field slot, nationality, substitution links with minute)
  f24_match_stats team statistics as published (code, name, home, away; includes the site's 'Expected Goals (xG)' as given)
  f24_sidelined   injured / suspended players listed on the match page
League / table / team-result pages are not tabled (the matches they list are the match pages above). Matches dated after 2026-12-09 are dropped.
Run: python3 -I scripts/extract_futbol24.py"""
import gzip, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, banned, s, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "futbol24", "match"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
PAY = re.compile(r'<script type="application/json" data-nuxt-data="nuxt-app"[^>]*>(.*?)</script>', re.S)
WRAP = ("ShallowReactive", "Reactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef", "NuxtError")


def devalue(arr):
    memo = {}

    def h(i):
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in WRAP:
                r = h(v[1]) if len(v) > 1 and isinstance(v[1], int) else None
                memo[i] = r
                return r
            if v and isinstance(v[0], str) and v[0] in ("Set", "Map"):
                r = [h(x) for x in v[1:] if isinstance(x, int)]
                memo[i] = r
                return r
            if v and isinstance(v[0], str) and v[0] == "Date":
                return v[1]
            out = []
            memo[i] = out
            out.extend(h(x) if isinstance(x, int) else x for x in v)
            return out
        if isinstance(v, dict):
            out = {}
            memo[i] = out
            for k, x in v.items():
                out[k] = h(x) if isinstance(x, int) else x
            return out
        return v

    return h


def g(o, *ks):
    for k in ks:
        if not isinstance(o, dict):
            return ""
        o = o.get(k)
    return "" if o is None else o


PROV = ["source_type", "source_url", "retrieved_at"]
MH = ["match_id", "match_slug", "category", "league", "league_short", "season", "subleague", "date", "status", "status_is_ended", "team1", "team1_slug",
      "team1_country", "team2", "team2_slug", "team2_country", "score1", "score2", "two_legs", "penalty", "penalty_shootout", "home_formation",
      "away_formation", "home_coach", "away_coach", "referee", "assistant_1", "assistant_2", "fourth_official", "var_officials", "venue_name",
      "venue_city", "venue_country", "venue_capacity", "venue_surface", "weather_type", "weather_description", "weather_temperature", "weather_wind_speed",
      "weather_wind_direction", "weather_humidity", "weather_clouds", "weather_pressure", "n_actions", "n_stats"] + PROV
EH = ["match_id", "seq", "kind", "status", "minute", "minute_correction", "type_id", "type", "type_is_score", "side", "player", "player_type",
      "related_player", "related_player_type", "score", "time_added"] + PROV
LH = ["match_id", "side", "role", "person", "jersey", "position", "field", "nationality", "position_name", "sub_player", "sub_minute",
      "sub_minute_correction", "sub_order"] + PROV
SH = ["match_id", "code", "name", "home", "away"] + PROV
DH = ["match_id", "side", "person", "nationality", "category", "reason", "start_date", "end_date", "games_missed", "completed"] + PROV
wm, we, wl, ws, wd = (TableWriter(DATA, "f24_matches", MH), TableWriter(DATA, "f24_events", EH), TableWriter(DATA, "f24_lineups", LH),
                      TableWriter(DATA, "f24_match_stats", SH), TableWriter(DATA, "f24_sidelined", DH))
seen, nopay, nodetail = set(), [], []
per = collections.Counter()
goal_mis, goal_chk = [], 0
stat_codes = collections.Counter()
for p in sorted(glob.glob(os.path.join(RAW, "**", "*.html.gz"), recursive=True)):
    rp = os.path.relpath(p, ROOT)
    url, ts = REC.get(rp, ("", ""))
    pv = ["original", url, ts]
    with gzip.open(p, "rt", encoding="utf-8", errors="replace") as f:
        t = f.read()
    m = PAY.search(t)
    if not m:
        nopay.append(rp); continue
    arr = json.loads(m.group(1))
    root = devalue(arr)(0)
    d = g(root, "data", "matchDetails", "details")
    if not isinstance(d, dict) or not d.get("match"):
        nodetail.append(rp); continue
    mt = d["match"]
    if (mt.get("date") or "")[:10] > CUTOFF:
        continue
    mid = d.get("id")
    if mid in seen:
        continue
    seen.add(mid)
    lg = d.get("league") or {}
    season = (lg.get("slug") or "").rstrip("/").split("/")[-1]
    refs = d.get("referees") or []
    rname = lambda code: "; ".join(g(r, "person", "name") for r in refs if g(r, "type", "code") == code)
    var = "; ".join(f"{g(r, 'type', 'name')}: {g(r, 'person', 'name')}" for r in refs if g(r, "type", "code") not in ("REFEREE", "REFEREE_TWO", "REFEREE_THREE", "REFEREE_FOUR"))
    co = d.get("coaches") or {}
    lu = d.get("lineups") or {}
    ve, we_ = d.get("venue") or {}, d.get("weather") or {}
    t1, t2 = mt.get("team1") or {}, mt.get("team2") or {}
    wm.write([mid, mt.get("slug"), g(d, "category", "name"), lg.get("name", ""), lg.get("name_short", ""), season, s(g(d, "subleague", "name")),
              mt.get("date"), g(d, "status", "name"), s(g(d, "status", "is_ended")), t1.get("name", ""), t1.get("slug", ""), g(t1, "country", "name"),
              t2.get("name", ""), t2.get("slug", ""), g(t2, "country", "name"), s(mt.get("score1")), s(mt.get("score2")), s(mt.get("two_legs")),
              s(mt.get("penalty")), json.dumps(d.get("penalty_shootout"), ensure_ascii=False) if d.get("penalty_shootout") else "",
              g(lu, "home", "formation"), g(lu, "away", "formation"), "; ".join(g(c, "person", "name") for c in co.get("home") or []),
              "; ".join(g(c, "person", "name") for c in co.get("away") or []), rname("REFEREE"), rname("REFEREE_TWO"), rname("REFEREE_THREE"),
              rname("REFEREE_FOUR"), var, s(ve.get("name")), s(ve.get("city_name")), s(ve.get("country_name")), s(ve.get("capacity")), s(ve.get("surface")),
              s(we_.get("type")), s(we_.get("description")), s(we_.get("temperature")), s(we_.get("wind_speed")), s(we_.get("wind_direction")),
              s(we_.get("humidity")), s(we_.get("clouds")), s(we_.get("pressure")), len(d.get("actions") or []), len(d.get("stats") or [])] + pv)
    per[(g(d, "category", "name"), lg.get("name", ""), season)] += 1
    goals = collections.Counter()
    for i, a in enumerate(d.get("actions") or [], 1):
        we.write([mid, i, a.get("kind"), g(a, "status", "name"), s(g(a, "minute", "value")), s(g(a, "minute", "correction")), s(g(a, "type", "id")),
                  g(a, "type", "name"), s(g(a, "type", "score")), s(a.get("host_guest")), g(a, "player", "name"), s(g(a, "player", "type")),
                  g(a, "related", "name") if isinstance(a.get("related"), dict) else s(a.get("related")),
                  s(g(a, "related", "type")) if isinstance(a.get("related"), dict) else "", s(a.get("score")), s(a.get("time_added"))] + pv)
        if a.get("kind") == "action" and g(a, "type", "score") is True and "shootout" not in str(g(a, "status", "name")).lower():
            goals[a.get("host_guest")] += 1
    for side in ("home", "away"):
        x = lu.get(side) or {}
        for role, key, subkey in (("starter", "lineups", "in"), ("bench", "bench", "out")):
            for pl in x.get(key) or []:
                subs = pl.get(subkey) or [None]
                for sb in subs:
                    sb = sb or {}
                    wl.write([mid, side, role, g(pl, "person", "name"), s(pl.get("jersey")), s(pl.get("position")), s(pl.get("field")), s(pl.get("nationality")),
                              s(pl.get("position_name")), g(sb, "person", "name"), s(g(sb, "minute", "value")), s(g(sb, "minute", "correction")),
                              s(sb.get("order"))] + pv)
        for sd in (d.get("sidelined") or {}).get(side) or []:
            wd.write([mid, side, g(sd, "person", "name"), s(sd.get("nationality")), s(sd.get("category")), s(sd.get("reason")), s(sd.get("start_date")),
                      s(sd.get("end_date")), s(sd.get("games_missed")), s(sd.get("completed"))] + pv)
    for st in d.get("stats") or []:
        if banned(st.get("code") or "") or banned(st.get("name") or ""):
            continue
        ws.write([mid, st.get("code"), st.get("name"), s(st.get("home")), s(st.get("away"))] + pv)
        stat_codes[st.get("code")] += 1
    sc = re.match(r"(\d+)-(\d+)", str(mt.get("score1") or ""))
    if sc and g(d, "status", "is_ended") is True and d.get("actions"):
        goal_chk += 1
        if (goals["host"], goals["guest"]) != (int(sc.group(1)), int(sc.group(2))):
            goal_mis.append((mid, mt.get("slug"), dict(goals), mt.get("score1")))
for w in (wm, we, wl, ws, wd):
    w.close()
print("pages without payload:", len(nopay), nopay[:3])
print("pages without match details:", len(nodetail), nodetail[:3])
print("CHECK matches per category / league / season:")
for k, v in sorted(per.items()):
    print("   ", k, v)
print(f"CHECK scoring actions vs score1: {goal_chk} ended matches with actions, {len(goal_mis)} differ", goal_mis[:5])
print("CHECK stat codes (matches carrying each):", dict(stat_codes.most_common()))
