"""Offline extractor: bundesliga.com (official DFL site) saved match pages (raw/bundesliga_1212, transformed JSON: matchday json + lineup json)
-> data/bundesliga_matches_1212.csv.gz, bundesliga_lineups_1212.csv.gz, bundesliga_events_1212.csv.gz.
Finished matches (FINAL_WHISTLE) with kick-off <= 2026-12-09 only. Events: goal (scorer, source-printed xG, running score), cards, substitutions,
VAR reviews; editorial commentary/stats blurbs are not stored. Shot speed / distance fields are not stored. source_type=original."""
import csv, glob, gzip, json, os, re
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
RAW = D + "/raw/bundesliga_1212"; CUT = "2026-12-09"
rec = {r["raw_path"]: (r["url"], r["retrieved_at"]) for r in csv.DictReader(open(RAW + "/RECEIPTS.csv", newline="")) if r["http_status"] == "200"}
M, L, E, seen = [], [], [], set()
for f in sorted(glob.glob(RAW + "/*liveticker.clean.gz")):
    rp = os.path.relpath(f, D); url, ra = rec.get(rp, ("", ""))
    mm = re.search(r"/en/(\w+)/matchday/(\d{4}-\d{4})/(\d+)/", url)
    comp, season, md = (mm.groups() if mm else ("", "", ""))
    d = json.load(gzip.open(f)); mday = lineup = None
    for e in d["entries"]:
        b = e.get("b") or {}
        if "home" in b and "away" in b: lineup = b
        else: mday = b
    if not mday: continue
    for mid, m in mday.items():
        if m.get("matchStatus") != "FINAL_WHISTLE" or m["kickOff"][:10] > CUT or mid in seen: continue
        seen.add(mid); t = m["teams"]; sc = m["score"]
        M.append(dict(dfl_match_id=mid, competition=comp, season=season, matchday=m.get("matchday"), kickoff_utc=m["kickOff"], home_team=t["home"]["nameFull"], away_team=t["away"]["nameFull"],
                      home_goals=sc["home"]["fulltime"], away_goals=sc["away"]["fulltime"], ht_home=sc["home"].get("halftime"), ht_away=sc["away"].get("halftime"),
                      referee=(m.get("referee") or {}).get("displayName", ""), stadium=m.get("stadiumName", ""),
                      home_formation=(lineup or {}).get("home", {}).get("startingEleven", {}).get("tacticalFormationName", ""), away_formation=(lineup or {}).get("away", {}).get("startingEleven", {}).get("tacticalFormationName", ""),
                      home_coach="; ".join(p["name"] for p in (lineup or {}).get("home", {}).get("coaches", {}).get("persons", [])), away_coach="; ".join(p["name"] for p in (lineup or {}).get("away", {}).get("coaches", {}).get("persons", [])),
                      source_url=url, retrieved_at=ra, source_type="original", provider="bundesliga.com (DFL)"))
        subs_in, subs_out = {}, {}
        for k, v in sorted((m.get("liveBlogEntries") or {}).items(), key=lambda kv: kv[1].get("order", 0)):
            et = v.get("entryType"); dt = v.get("detail") or {}; pt = v.get("playtime") or {}
            if et in ("stats", "freetext", "image", "video", "embed") or et.startswith(("start_", "end_")) or et == "finalWhistle": continue
            name = (dt.get("scorer") or dt.get("person") or dt.get("in") or {}).get("name", ""); rel = (dt.get("out") or {}).get("name", "")
            row = dict(dfl_match_id=mid, competition=comp, season=season, side=v.get("side", ""), event=et, minute=pt.get("minute"), stoppage=pt.get("injuryTime"), match_section=v.get("matchSection", ""),
                       player=name, related_player=rel, score_home=(dt.get("score") or {}).get("home"), score_away=(dt.get("score") or {}).get("away"),
                       source_printed_xg=dt.get("xG", "") if et == "goal" else "", var_decision=dt.get("decision", "") if et == "videoAssistant" else "", var_review=dt.get("review", "") if et == "videoAssistant" else "",
                       source_url=url, retrieved_at=ra, source_type="original")
            E.append(row)
            if et == "sub": subs_in[(v["side"], name)] = (pt.get("minute"), pt.get("injuryTime")); subs_out[(v["side"], rel)] = (pt.get("minute"), pt.get("injuryTime"))
        for side in ("home", "away"):
            lu = (lineup or {}).get(side, {})
            for status, key in (("starter", "startingEleven"), ("bench", "bench")):
                for p in lu.get(key, {}).get("persons", []):
                    i, o = subs_in.get((side, p["name"])), subs_out.get((side, p["name"]))
                    L.append(dict(dfl_match_id=mid, competition=comp, season=season, side=side, team=t[side]["nameFull"], status=status, player=p["name"], dfl_player_id=p.get("dflDatalibraryObjectId", ""),
                                  role=p.get("role", ""), shirt_number=p.get("shirtNumber", ""), sub_in_minute=i[0] if i else "", sub_in_stoppage=i[1] if i else "", sub_out_minute=o[0] if o else "", sub_out_stoppage=o[1] if o else "",
                                  source_url=url, retrieved_at=ra, source_type="original"))
def wr(name, rows):
    if not rows: print(name, 0); return
    cols = list(dict.fromkeys(k for r in rows for k in r)); p = f"{D}/data/{name}.csv.gz"
    with gzip.open(p, "wt", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    print(name, len(rows), os.path.getsize(p))
wr("bundesliga_matches_1212", M); wr("bundesliga_lineups_1212", L); wr("bundesliga_events_1212", E)
