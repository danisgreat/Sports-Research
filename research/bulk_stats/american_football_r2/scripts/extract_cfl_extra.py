#!/usr/bin/env python3
"""Extra CFL tables from the already-saved stats.cfl.ca / cfl.ca pages (added 12 Dec 2026). No network, JSON/regex parse only.
Reads raw/cfl_stats_1210/ (566 player pages, 30 category list pages 2025+2026), raw/stats.cfl.ca.gz (home page) and
raw/cfl.ca_games_<id>.gz (95 game-tracker shells). Same __NUXT_DATA__ resolver as extract_cfl_2026.py (pure JSON, never executed).
New tables (extract_cfl_2026.py output is untouched). Values as recorded; names are the source field names in snake_case.
  cfl_player_seasons                  per player per season career lines (page game-log 'seasons[]', 2009-2026 as published, incl.
                                      the source's own percentage/average fields), every stat key the page carries
  cfl_player_transactions             roster transactions on player pages + home-transactions, one row per transaction_id
  cfl_player_postseason_participation per player per season per team: season_count, grey_cup_count, postseason_subtype_counts
  cfl_players_2026_extra              player-page fields not in cfl_players_2026: format, veterancy_by_year, created_at, revision,
                                      page 'paragraphs' (bio text as printed), genius ids, position category
  cfl_category_lists                  the 2025 and 2026 'all' list rows of each stats category page (defence, kickoffs, passing,
                                      punting, receiving, rushing); the other 9 category pages carry no rows in the saved HTML
  cfl_standings_2026                  home-standings: east, west and unified tables, every field as printed
  cfl_team_season_stats               home-team-stats: team season stat lines (about 150 source stat keys), every season object
  cfl_leaders_2026                    home-leaders (offence, defence, special_teams): category, rank, statValue, player, team
  cfl_games_2026_extra                game-shell fields not in cfl_games_2026: pregame_at_local, home_game_count, post_season object,
                                      home/away standing snapshots printed on the shell, fixture metadata
Image URLs, navigation/footer/branding, broadcasting/streaming lists and CMS sponsorship blocks are not stats and are skipped.
Rows dated after 2026-12-09 are dropped (none found). Run: cd american_football_r2 && python3 -I scripts/extract_cfl_extra.py"""
import glob, gzip, json, os, re, sys, collections, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract_common as ec  # noqa: E402
import extract_cfl_2026 as base  # noqa: E402  (nuxt_data / snake / rd helpers; import has no side effects)

ROOT = os.path.dirname(HERE)
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
PL = os.path.join(RAW, "cfl_stats_1210")
CUT = ec.CUTOFF
snake, nuxt_data, rd = base.snake, base.nuxt_data, base.rd
PROV = ["source_file", "source_url", "retrieved_at"]
SKIPPED = collections.Counter()


def val(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    return ec.s(v)


def union_table(name, fixed, rows, skip=()):
    """rows: list of dict with python keys already final; columns = fixed + sorted union of other keys + PROV."""
    other = []
    seen = set(fixed) | set(PROV) | set(skip)
    for r in rows:
        for k in r:
            if k not in seen:
                if ec.banned(k):
                    SKIPPED[k] += 1
                    continue
                seen.add(k); other.append(k)
    hdr = list(fixed) + other + PROV
    ec.write_table(DATA, name, hdr, [[val(r.get(h, "")) for h in hdr] for r in rows])
    return len(rows), len(hdr)


def main():
    t0 = time.time()
    prec = ec.load_receipts(PL)
    rrec = ec.load_receipts(ROOT)
    out = {}
    SEAS, TRX, PART, EXTRA = [], {}, [], []
    for f in sorted(glob.glob(os.path.join(PL, "stats.cfl.ca_stats_player_[0-9]*.gz"))):
        bn = os.path.basename(f)
        pid = int(re.search(r"player_(\d+)\.gz", bn).group(1))
        sf = "raw/cfl_stats_1210/" + bn
        url, ret = prec.get(sf, ("", ""))
        prov = {"source_file": sf, "source_url": url, "retrieved_at": ret}
        data = base.nuxt_data(rd(f))
        bio = [v for v in data.values() if isinstance(v, dict) and "firstname" in v and "birthdate" in v]
        gl = [v for v in data.values() if isinstance(v, dict) and "fixtures" in v]
        if len(bio) != 1 or len(gl) != 1:
            continue
        b, g = bio[0], gl[0]
        for s in g.get("seasons") or []:
            row = {"player_id": pid, "genius_record_id": g.get("ID")}
            for k, v in s.items():
                row[snake(k)] = v
            row.update(prov)
            SEAS.append(row)
        for v in data.values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "transaction_id" in v[0]:
                for t in v:
                    if (t.get("distributed_at") or t.get("accepted_at") or "")[:10] > CUT:
                        SKIPPED["transaction_after_cutoff"] += 1
                        continue
                    tid = t["transaction_id"]
                    if tid not in TRX:
                        TRX[tid] = dict(t, **prov)
            if isinstance(v, list) and v and isinstance(v[0], dict) and "season_year" in v[0] and "participation" in v[0]:
                for sp in v:
                    for p in sp.get("participation") or []:
                        r = {"player_id": pid, "season_id": sp.get("season_id"), "season_year": sp.get("season_year"),
                             "team_id": p.get("team_id"), "team_abbr": p.get("team_abbr"), "season_count": p.get("season_count"),
                             "grey_cup_count": p.get("grey_cup_count")}
                        for k, c in (p.get("postseason_subtype_counts") or {}).items():
                            r["postseason_" + k] = c
                        r.update(prov)
                        PART.append(r)
        paras = [v.get("paragraphs") for v in data.values() if isinstance(v, dict) and "paragraphs" in v]
        md = b.get("metadata") or {}
        EXTRA.append({"player_id": pid, "format": b.get("format"), "veterancy_by_year": b.get("veterancy_by_year"),
                      "created_at": md.get("created_at"), "revision": md.get("revision"), "paragraphs": paras[0] if paras else "",
                      "genius_player_record_id": g.get("ID"), "genius_record_team_id": g.get("team_id"),
                      "genius_record_team": g.get("team"), "genius_record_position": g.get("position"), **prov})
    out["cfl_player_seasons"] = union_table("cfl_player_seasons", ["player_id", "genius_record_id", "season_id", "season", "team_id",
                                                                    "team_abbreviation", "team_abbreviation_season"], SEAS)
    # home page
    home = base.nuxt_data(rd(os.path.join(RAW, "stats.cfl.ca.gz")))
    hurl, hret = rrec.get("raw/stats.cfl.ca.gz", ("", ""))
    hprov = {"source_file": "raw/stats.cfl.ca.gz", "source_url": hurl, "retrieved_at": hret}
    for t in home.get("home-transactions") or []:
        tid = t["transaction_id"]
        if tid in TRX:
            continue
        if (t.get("distributed_at") or "")[:10] > CUT:
            SKIPPED["transaction_after_cutoff"] += 1
            continue
        TRX[tid] = dict(t, **hprov)
    out["cfl_player_transactions"] = union_table("cfl_player_transactions", ["transaction_id", "description", "accepted_at", "distributed_at", "firstname", "lastname",
                                                                              "position", "nationality", "college", "team_abbr", "action", "resource_type", "player_id",
                                                                              "state_change", "previous_state", "notes"],
                                                 [TRX[k] for k in sorted(TRX)])
    out["cfl_player_postseason_participation"] = union_table("cfl_player_postseason_participation", ["player_id", "season_id", "season_year", "team_id", "team_abbr", "season_count", "grey_cup_count"], PART)
    out["cfl_players_2026_extra"] = union_table("cfl_players_2026_extra", ["player_id", "format", "veterancy_by_year", "created_at", "revision", "paragraphs",
                                                                           "genius_player_record_id", "genius_record_team_id", "genius_record_team", "genius_record_position"], EXTRA)
    # standings
    ST = []
    for div, dd in ((home.get("home-standings") or {}).get("data") or {}).get("divisions", {}).items():
        for t in dd.get("standings") or []:
            r = dict(t)
            r["division_slug"] = dd.get("division_slug")
            r.update(hprov)
            ST.append(r)
    out["cfl_standings_2026"] = union_table("cfl_standings_2026", ["season", "division_id", "division_name", "division_slug", "place", "place_override", "team_id", "abbreviation"], ST)
    # team season stats
    TS = []
    for t in home.get("home-team-stats") or []:
        for s in t.get("seasons") or []:
            r = {"team_id": t.get("team_id"), "team_name": t.get("name"), "region_label": t.get("region_label"), "abbreviation": t.get("abbreviation"),
                 "team_zone": t.get("team_zone"), "time_zone": t.get("time_zone"), "genius_team_record_id": t.get("ID")}
            for k, v in s.items():
                r["s_" + snake(k) if False else snake(k)] = v
            r.update(hprov)
            TS.append(r)
    out["cfl_team_season_stats"] = union_table("cfl_team_season_stats", ["season", "year", "season_id", "team_id", "team_name", "abbreviation", "region_label", "team_zone", "time_zone",
                                                                         "genius_team_record_id"], TS)
    # leaders
    LD = []
    ld = home.get("home-leaders") or {}
    for grp in ("offence", "defence", "special_teams"):
        for c in ld.get(grp) or []:
            for rk, p in enumerate(c.get("leaders") or [], 1):
                LD.append({"season": 2026, "group": grp, "category": c.get("category"), "rank": rk, "stat_value": p.get("statValue"),
                           "player_id": p.get("player_id"), "firstname": p.get("firstname"), "lastname": p.get("lastname"),
                           "position": p.get("position"), "jersey_number": p.get("jersey_number"), "team_id": p.get("team_id"), **hprov})
    out["cfl_leaders_2026"] = union_table("cfl_leaders_2026", ["season", "group", "category", "rank", "stat_value", "player_id", "firstname", "lastname", "position", "jersey_number", "team_id"], LD)
    # category lists
    CL = []
    for f in sorted(glob.glob(os.path.join(PL, "stats.cfl.ca_stats_players_*_20[0-9][0-9].gz"))):
        bn = os.path.basename(f)
        m = re.match(r"stats\.cfl\.ca_stats_players_(.+)_(\d{4})\.gz", bn)
        cat, season = m.group(1), int(m.group(2))
        sf = "raw/cfl_stats_1210/" + bn
        url, ret = prec.get(sf, ("", ""))
        data = base.nuxt_data(rd(f))
        for k, v in data.items():
            if k.startswith("player-stats-") and isinstance(v, list):
                for rk, p in enumerate(v, 1):
                    r = {"category_page": cat, "season": season, "row_no": rk}
                    for kk, vv in p.items():
                        if kk == "image_url":
                            continue
                        r[snake(kk)] = vv
                    r.update(source_file=sf, source_url=url, retrieved_at=ret)
                    CL.append(r)
    out["cfl_category_lists"] = union_table("cfl_category_lists", ["category_page", "season", "row_no", "player_id", "firstname", "lastname", "position", "team_id", "team"], CL)
    # game shells
    GX = []
    for f in sorted(glob.glob(os.path.join(RAW, "cfl.ca_games_[0-9]*.gz"))):
        bn = os.path.basename(f)
        gid = int(re.search(r"games_(\d+)\.gz", bn).group(1))
        sf = "raw/" + bn
        url, ret = rrec.get(sf, ("", ""))
        dd = base.nuxt_data(rd(f))
        tr = dd.get(f"page-game-tracker-{gid}-primary") or [v for k, v in dd.items() if k.startswith("page-game-tracker")][0]
        fx = tr.get("fixture") or {}
        if (fx.get("start_at") or "")[:10] > CUT:
            continue
        ps = fx.get("post_season") or {}
        md = fx.get("metadata") or {}
        r = {"game_id": fx.get("ID", gid), "game_year": tr.get("gameYear"), "pregame_at_local": fx.get("pregame_at_local"),
             "home_game_count": fx.get("home_game_count"), "season_game_count": fx.get("season_game_count"),
             "post_season_known": ps.get("known"), "post_season_id": ps.get("id"), "post_season_key": ps.get("key"),
             "post_season_label_key": ps.get("labelKey"), "post_season_bracket_slot": ps.get("bracketSlot"),
             "post_season_order": ps.get("order"), "post_season_week_position": ps.get("weekPosition"),
             "fixture_created_at": md.get("created_at"), "fixture_revision_at": md.get("revision_at"), "fixture_revision": md.get("revision")}
        for side in ("home", "away"):
            for k, v in (tr.get(side + "Standing") or {}).items():
                r[f"{side}_standing_{k}"] = v
        r.update(source_file=sf, source_url=url, retrieved_at=ret)
        GX.append(r)
    out["cfl_games_2026_extra"] = union_table("cfl_games_2026_extra", ["game_id", "game_year", "pregame_at_local", "home_game_count", "season_game_count", "post_season_known", "post_season_id",
                                                                       "post_season_key", "post_season_label_key", "post_season_bracket_slot", "post_season_order",
                                                                       "post_season_week_position", "fixture_created_at", "fixture_revision_at", "fixture_revision"], GX)
    for k, (n, c) in out.items():
        print(k, "rows", n, "cols", c)
    print("skipped by name/cutoff:", dict(SKIPPED))
    print("seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
