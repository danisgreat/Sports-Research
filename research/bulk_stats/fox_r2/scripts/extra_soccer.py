"""Fox Sports soccer: extra fields that build.py does not table (12 Dec 2026). Offline: reads state/index.csv + state/ext/soccer/*.json.gz (decoded Fox box
pages, untrusted data, only json-parsed) and writes NEW tables next to the existing data/soccer/*.csv (which are not touched):
  soccer_games_extra            per game: shoot-out score (header penaltyScore), isLoser flags, long team names, game notes, standings link, formationsAvailable flag
  soccer_formation_players      per player of each team's formation grid: formation column / order, shirt number, card alt text, goals text, sub info
  soccer_plays_extra            per play-by-play row (same game_id + seq numbering as events.csv): play id, running team scores, score-change flags, time of play
  soccer_key_plays_extra        per key play (same order as key_plays.csv): id, left / right emphasised flags
Competition and season are derived exactly as build.py does (URL slug prefix, date). Values as recorded; nothing derived. Matches dated after 2026-12-09 dropped.
Gzip over 3 MB; parts < 35 MB. Checks are written to data/soccer/_extra_soccer_checks_1212.csv and printed. Run: cd fox_r2 && python3 -I scripts/extra_soccer.py"""
import os, sys, re, csv, gzip, json, glob, io, collections, time
T0 = time.time()
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ST = B + "/state"; OUT = B + "/data/soccer"
CUTOFF = "2026-12-09"
SOCCER_PREFIX = [("premier-league", "Premier League"), ("bundesliga", "Bundesliga"), ("la-liga", "La Liga"), ("serie-a", "Serie A"),
                 ("uefa-champions-league", "UEFA Champions League"), ("champions-league", "UEFA Champions League"), ("mls", "MLS"), ("liga-mx", "Liga MX")]
BANNED = re.compile(r"odds|spread|moneyline|over_?under|betting|wager|fantasy|prediction|ticket|favou?rite|price|win_?prob|bookmaker|recommend", re.I)
PART_LIMIT, PLAIN_LIMIT = 35_000_000, 3_000_000
SOURCE = "Fox Sports (www.foxsports.com)"


def season_of(comp, date):
    y, m = int(date[:4]), int(date[5:7])
    if comp == "MLS":
        return date[:4]
    s = y if m >= 7 else y - 1
    return f"{s}-{str(s + 1)[2:]}"


class Table:
    """Streams rows into gzip parts (< PART_LIMIT); small single-part tables are written as plain CSV (<= 3 MB)."""
    def __init__(self, name, header):
        assert not [h for h in header if BANNED.search(h)], header
        self.name, self.header, self.rows, self.parts = name, header, 0, []
        for p in glob.glob(f"{OUT}/{name}.csv*") + glob.glob(f"{OUT}/{name}_part*.csv.gz"):
            os.remove(p)
        self._open()

    def _open(self):
        p = f"{OUT}/.{self.name}.tmp{len(self.parts) + 1:02d}.csv.gz"
        self.raw = open(p, "wb"); self.gz = gzip.GzipFile(fileobj=self.raw, mode="wb", compresslevel=6)
        self.txt = io.TextIOWrapper(self.gz, encoding="utf-8", newline=""); self.w = csv.writer(self.txt); self.w.writerow(self.header)
        self.parts.append(p)

    def _close(self):
        self.txt.flush(); self.txt.detach(); self.gz.close(); self.raw.close()

    def write(self, row):
        self.w.writerow(row); self.rows += 1
        if self.rows % 5000 == 0:
            self.txt.flush()
            if self.raw.tell() > PART_LIMIT:
                self._close(); self._open()

    def close(self):
        self._close()
        outs = []
        if len(self.parts) == 1:
            p = self.parts[0]
            data = gzip.open(p, "rb").read()
            if len(data) <= PLAIN_LIMIT:
                dst = f"{OUT}/{self.name}.csv"; open(dst, "wb").write(data); os.remove(p)
            else:
                dst = f"{OUT}/{self.name}.csv.gz"; os.replace(p, dst)
            outs.append(dst)
        else:
            for i, p in enumerate(self.parts, 1):
                dst = f"{OUT}/{self.name}_part{i:02d}.csv.gz"; os.replace(p, dst); outs.append(dst)
        print(f"  {self.name}: {self.rows} rows -> {', '.join(os.path.basename(o) for o in outs)} ({sum(os.path.getsize(o) for o in outs) / 1e6:.2f} MB)", flush=True)
        return outs


def s(v):
    if v is None: return ""
    if isinstance(v, bool): return "TRUE" if v else "FALSE"
    return v


idx = [r for r in csv.DictReader(open(ST + "/index.csv")) if r["sport"] == "soccer" and r["raw_path"]]
BASE = ["competition", "season", "game_id"]
PROV = ["source", "source_file", "source_url", "retrieved_at"]
tg = Table("soccer_games_extra", BASE + ["date", "home_penalty_score", "away_penalty_score", "home_is_loser", "away_is_loser", "home_long_name", "away_long_name",
                                         "home_name_stacked", "away_name_stacked", "game_notes", "standings_link", "formations_available"] + PROV)
tf = Table("soccer_formation_players", BASE + ["date", "team", "side", "formation", "column_index", "order_in_column", "player", "shirt_number", "player_url",
                                               "player_uri", "card_alt_text", "goals_text", "sub_info"] + PROV)
tp = Table("soccer_plays_extra", BASE + ["seq", "section_title", "group_title", "play_id", "time_of_play", "period_of_play", "left_team_abbr", "left_team_score",
                                         "right_team_abbr", "right_team_score", "left_team_score_change", "right_team_score_change", "play_team"] + PROV)
tk = Table("soccer_key_plays_extra", BASE + ["key_play_order", "key_play_id", "timestamp", "left_emphasized", "right_emphasized"] + PROV)
checks = []
cnt = collections.Counter()
games_n = 0
seen = set()
ev_ref = {}      # game -> list of (seq, description, clock) from the existing events.csv for the cross-check
kp_ref = collections.defaultdict(list)
lu_ref = collections.defaultdict(set)
games_ref = {}
for r in csv.DictReader(open(OUT + "/events.csv", newline="", encoding="utf-8")):
    ev_ref.setdefault(r["game_id"], []).append((r["seq"], r["description"], r["clock"]))
for r in csv.DictReader(open(OUT + "/key_plays.csv", newline="", encoding="utf-8")):
    kp_ref[r["game_id"]].append((r["timestamp"], r["description"]))
for r in csv.DictReader(open(OUT + "/lineups.csv", newline="", encoding="utf-8")):
    if r["role"].upper().startswith("START"):
        lu_ref[(r["game_id"], r["side"])].add(r["player_uri"])
for r in csv.DictReader(open(OUT + "/games.csv", newline="", encoding="utf-8")):
    games_ref[r["game_id"]] = r
pen_checked = pen_tied = pen_loser_ok = 0
sc_checked = sc_equal = 0
sc_diff = []
fm_checked = fm_equal = 0
kp_checked = kp_equal = 0
ev_checked = ev_equal = 0
for r in idx:
    gid = r["id"]
    p = f"{ST}/ext/soccer/{gid}.json.gz"
    if gid in seen or not os.path.exists(p):
        continue
    seen.add(gid)
    e = json.loads(gzip.decompress(open(p, "rb").read()))
    if "_error" in e:
        cnt["ext_file_with__error_skipped"] += 1; continue
    date = r["slug_date"]
    if date > CUTOFF:
        cnt["dropped_after_cutoff"] += 1; continue
    h = e.get("header") or {}; L = h.get("leftTeam") or {}; R = h.get("rightTeam") or {}
    slug = re.sub(r"-game-boxscore-\d+$", "", r["canonical"].split("/")[-1])
    comp = next((n for pre, n in SOCCER_PREFIX if slug.startswith(pre + "-")), "OTHER:" + slug.split("-vs-")[0])
    season = season_of(comp, date)
    base = [comp, season, gid]
    pv = [SOURCE, f"state/ext/soccer/{gid}.json.gz", "https://www.foxsports.com" + r["canonical"], r["fetched_at"]]
    games_n += 1
    g0 = games_ref.get(gid)
    if g0 is None or (g0["competition"], g0["season"]) != (comp, season):
        cnt["competition_season_differs_from_games_csv"] += 1
    L_t = (L.get("entityLink") or {}).get("title", ""); R_t = (R.get("entityLink") or {}).get("title", "")
    # build.py maps the LEFT team to home and the RIGHT team to away for soccer
    tg.write(base + [date, s(L.get("penaltyScore")), s(R.get("penaltyScore")), s(L.get("isLoser")), s(R.get("isLoser")), L.get("longName", ""), R.get("longName", ""),
                     L.get("stackedNameBottom", ""), R.get("stackedNameBottom", ""), s(h.get("gameNotes")), s(e.get("standingsLink")), s(e.get("formationsAvailable"))] + pv)
    if "penaltyScore" in L or "penaltyScore" in R:
        pen_checked += 1
        if L.get("score") == R.get("score"):
            pen_tied += 1
        lp, rp = L.get("penaltyScore"), R.get("penaltyScore")
        if isinstance(lp, int) and isinstance(rp, int) and ((lp > rp) == bool(R.get("isLoser"))) and ((rp > lp) == bool(L.get("isLoser"))):
            pen_loser_ok += 1
    # formation grid
    for tm in ((e.get("soccerFormations") or {}).get("teams") or []):
        tu = (tm.get("entityLink") or {}).get("contentUri", "")
        side = "home" if tu and tu == L.get("contentUri") else ("away" if tu and tu == R.get("contentUri") else "")
        tname = (tm.get("entityLink") or {}).get("title", "")
        grid_uris = set()
        for ci, col in enumerate(tm.get("lineupColumns") or [], 1):
            for oi, pl in enumerate(col.get("players") or [], 1):
                el = pl.get("entityLink") or {}
                grid_uris.add(el.get("contentUri"))
                tf.write(base + [date, tname, side, tm.get("description", ""), ci, oi, pl.get("name", ""), s(pl.get("number")), el.get("webUrl", ""), el.get("contentUri", ""),
                                 (pl.get("cards") or {}).get("altText", ""), (pl.get("goals") or {}).get("text", ""), s(pl.get("subInfo"))] + pv)
                cnt["formation_player_rows"] += 1
        if side and (gid, side) in lu_ref:
            fm_checked += 1
            if grid_uris == lu_ref[(gid, side)]:
                fm_equal += 1
    # plays (same seq numbering as build.py)
    seq = 0
    last_change = None   # plays are listed newest first: the first play flagged as a score change carries the latest running score
    for sec in ((e.get("pbp") or {}).get("sections") or []):
        for grp in sec.get("groups") or []:
            for pl in grp.get("plays") or []:
                seq += 1
                if last_change is None and (pl.get("leftTeamScoreChange") or pl.get("rightTeamScoreChange")):
                    last_change = (pl.get("leftTeamScore"), pl.get("rightTeamScore"))
                tp.write(base + [seq, sec.get("title", ""), grp.get("title", ""), pl.get("id", ""), pl.get("timeOfPlay", ""), pl.get("periodOfPlay", ""),
                                 pl.get("leftTeamAbbr", ""), s(pl.get("leftTeamScore")), pl.get("rightTeamAbbr", ""), s(pl.get("rightTeamScore")),
                                 s(pl.get("leftTeamScoreChange")), s(pl.get("rightTeamScoreChange")), (pl.get("entityLink") or {}).get("title", "")] + pv)
    if seq and g0 is not None and g0.get("home_score", "") != "":
        sc_checked += 1
        if str(last_change if last_change is None else last_change[0]) == str(g0["home_score"]) and str(last_change[1]) == str(g0["away_score"]) or (last_change is None and g0["home_score"] == "0" == g0["away_score"]):
            sc_equal += 1
        else:
            sc_diff.append(gid)
    refl = ev_ref.get(gid, [])
    ev_checked += 1
    mine = []
    seq2 = 0
    for sec in ((e.get("pbp") or {}).get("sections") or []):
        for grp in sec.get("groups") or []:
            for pl in grp.get("plays") or []:
                seq2 += 1; mine.append((str(seq2), pl.get("playDescription", ""), pl.get("timeOfPlay", "")))
    if mine == refl:
        ev_equal += 1
    else:
        cnt["plays_differ_from_events_csv_games"] += 1
    # key plays
    kl = ((e.get("keyPlays") or {}).get("keyPlaysList") or [])
    for i, k in enumerate(kl, 1):
        tk.write(base + [i, k.get("id", ""), k.get("timestamp", ""), s(k.get("leftEmphasized")), s(k.get("rightEmphasized"))] + pv)
    kp_checked += 1
    if [(k.get("timestamp", ""), k.get("description", "")) for k in kl] == kp_ref.get(gid, []):
        kp_equal += 1
for t in (tg, tf, tp, tk):
    t.close()
checks += [("games_written", games_n, "soccer games with decoded page on or before cutoff"),
           ("games_in_games_csv", len(games_ref), ""),
           ("competition_season_differs_from_games_csv", cnt["competition_season_differs_from_games_csv"], ""),
           ("penalty_score_games", pen_checked, f"of which score level after extra time {pen_tied}; isLoser flag matches lower penalty score {pen_loser_ok}"),
           ("play_rows_equal_events_csv_per_game", f"{ev_equal} of {ev_checked} games", "(seq, description, clock identical to data/soccer/events.csv)"),
           ("key_play_rows_equal_key_plays_csv_per_game", f"{kp_equal} of {kp_checked} games", "(timestamp, description in the same order)"),
           ("formation_grid_players_equal_lineups_starters", f"{fm_equal} of {fm_checked} team-matches", "player_uri sets of formation grid vs STARTERS in lineups.csv"),
           ("latest_running_score_in_plays_equals_games_csv_score", f"{sc_equal} of {sc_checked} games with plays", "games that differ (as recorded): " + ",".join(sc_diff)),
           ("formation_player_rows", cnt["formation_player_rows"], ""), ("dropped_after_cutoff", cnt["dropped_after_cutoff"], ""),
           ("ext_file_with__error_skipped", cnt["ext_file_with__error_skipped"], "")]
with open(OUT + "/_extra_soccer_checks_1212.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["check", "value", "detail"]); w.writerows(checks)
for c in checks:
    print("CHECK", *c)
print(f"runtime {time.time() - T0:.0f} s")
