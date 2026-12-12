"""Extra statsapi.mlb.com fields (12 Dec 2026), offline from raw/ (feed_live + schedule JSON). Existing tables are NOT modified; new side tables keyed by
(competition, season, game_pk[, at_bat_index]) like the existing games / plays tables. Every row carries source_url (raw file url of the feed or schedule).

  game_extra            one row per feed: status reason, delay minutes, resume dates, no-hitter / perfect-game flags, ABS-challenge, review and mound-visit counters,
                        venue field dimensions / roof / turf / capacity / coordinates / time zone, both teams' records at game time (as the feed states them), team division/league/sport/parent org
  game_boxscore_info    long format: boxscore game-level info[] (label/value), team info[] sections (BATTING / FIELDING / BASERUNNING lines as printed), team notes, pitching notes
  player_game_roster    boxscore players: jersey number, parent team, status, current-role flags, bench / bullpen / batters / pitchers list membership, all positions
  play_extra            per play: has_review, is_complete, play end time, matchup splits labels, runners on base after the play (post_on_*), review details
  play_runners          every runner movement of every play (start / end / out base, event, movement reason, responsible pitcher, earned flags, fielder credits)
  play_actions          non-pitch play events (substitutions, mound visits, game advisories, reviews, violations, injuries, base-running plays...)
  schedule_extra        from the schedule files: series position (gamesInSeries / seriesGameNumber), ifNecessary, isTie, description, rescheduled / resumed dates, status reason,
                        inningBreakLength, reverseHomeAwayStatus, recordSource, splitSquad, linescore note (e.g. 'One out when winning run scored.')
Values are stored as the source states them (booleans as True/False). No derived values. Skipped on purpose: seasonStats blocks, captivatingIndex (a model score),
hot/cold zone blocks, ballColor/trailColor (cosmetic), datacaster names, game GUID / links / media, phone / street address fields of venues, per-pitch extras
(12.7 M pitches; the existing pitches table already holds the physical measurements), probablePitchers (announcements).
Run: python3 -I scripts/build_statsapi_extra.py    (about 40-60 min; writes data/<table>.csv[.gz] or <table>_partNN.csv.gz, each file <= ~38 MB)"""
import csv, gzip, io, json, os, sys, glob, re, collections, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from dl_statsapi import COMPS, months, sched_url, feed_url

OUT = os.environ.get("EXTRA_OUT") or os.path.join(common.ROOT, "data")  # EXTRA_OUT / EXTRA_LIMIT are for test runs only
LIMIT = int(os.environ.get("EXTRA_LIMIT", "0"))
CUTOFF = "2026-12-09"
PART_BYTES = 36_000_000
PLAIN_LIMIT = 3_000_000
BANNED = re.compile(r"odds|spread|moneyline|betting|wager|fantasy|prediction|predicted|ticket|favou?rite|price|win_?prob|salary|market_value", re.I)


class W:
    def __init__(self, name, header):
        bad = [h for h in header if BANNED.search(h)]
        assert not bad, bad
        self.name, self.header, self.rows, self.parts = name, header, 0, []
        self._open()

    def _open(self):
        p = os.path.join(OUT, f".{self.name}.tmp{len(self.parts) + 1:02d}.csv.gz")
        self.raw = open(p, "wb")
        self.gz = gzip.GzipFile(fileobj=self.raw, mode="wb", compresslevel=6)
        self.txt = io.TextIOWrapper(self.gz, encoding="utf-8", newline="")
        self.w = csv.writer(self.txt)
        self.w.writerow(self.header)
        self.parts.append(p)

    def _close(self):
        self.txt.flush(); self.txt.detach(); self.gz.close(); self.raw.close()

    def row(self, d):
        self.w.writerow(["" if d.get(h) is None else d.get(h) for h in self.header])
        self.rows += 1
        if self.rows % 5000 == 0:
            self.txt.flush()
            if self.raw.tell() > PART_BYTES:
                self._close(); self._open()

    def close(self):
        self._close()
        for old in glob.glob(os.path.join(OUT, self.name + "_part*.csv.gz")) + [os.path.join(OUT, self.name + ".csv.gz"), os.path.join(OUT, self.name + ".csv")]:
            if os.path.exists(old):
                os.remove(old)
        if len(self.parts) == 1:
            p = self.parts[0]
            with gzip.open(p, "rb") as a:
                size = 0
                while True:
                    c = a.read(1 << 20)
                    if not c:
                        break
                    size += len(c)
            if size <= PLAIN_LIMIT:  # small: plain csv
                with gzip.open(p, "rt", encoding="utf-8", newline="") as a, open(os.path.join(OUT, self.name + ".csv"), "w", encoding="utf-8", newline="") as b:
                    b.write(a.read())
                os.remove(p)
                return
            os.replace(p, os.path.join(OUT, self.name + ".csv.gz"))
        else:
            for i, p in enumerate(self.parts, 1):
                os.replace(p, os.path.join(OUT, f"{self.name}_part{i:02d}.csv.gz"))


def pid(o):
    return (o or {}).get("id", "")


def b(x):
    return x


def team_meta(t, pre, d):
    rec = t.get("record", {}) or {}
    lr = rec.get("leagueRecord", {}) or {}
    d.update({pre + "division_id": (t.get("division") or {}).get("id"), pre + "division": (t.get("division") or {}).get("name"),
              pre + "league_id": (t.get("league") or {}).get("id"), pre + "league": (t.get("league") or {}).get("name"),
              pre + "sport_id": (t.get("sport") or {}).get("id"), pre + "sport": (t.get("sport") or {}).get("name"),
              pre + "parent_org_id": t.get("parentOrgId"), pre + "parent_org": t.get("parentOrgName"),
              pre + "rec_games_played": rec.get("gamesPlayed"), pre + "rec_wins": rec.get("wins"), pre + "rec_losses": rec.get("losses"),
              pre + "rec_winning_pct": rec.get("winningPercentage"), pre + "rec_league_wins": lr.get("wins"), pre + "rec_league_losses": lr.get("losses"),
              pre + "rec_league_ties": lr.get("ties"), pre + "rec_league_pct": lr.get("pct"),
              pre + "gb_division": rec.get("divisionGamesBack"), pre + "gb_league": rec.get("leagueGamesBack"), pre + "gb_sport": rec.get("sportGamesBack"),
              pre + "gb_conference": rec.get("conferenceGamesBack"), pre + "gb_wild_card": rec.get("wildCardGamesBack"), pre + "gb_spring_league": rec.get("springLeagueGamesBack"),
              pre + "division_leader": rec.get("divisionLeader")})


GE = ["competition", "season", "game_pk", "status_reason", "delay_minutes", "tiebreaker", "gameday_type", "calendar_event_id", "original_date", "time_local", "ampm",
      "resume_date", "resume_datetime", "resumed_from_date", "resumed_from_datetime", "no_hitter", "perfect_game", "away_team_no_hitter", "home_team_no_hitter",
      "away_team_perfect_game", "home_team_perfect_game", "abs_has_challenges", "abs_away_remaining", "abs_away_used_successful", "abs_away_used_failed",
      "abs_home_remaining", "abs_home_used_successful", "abs_home_used_failed", "review_has_challenges", "review_away_used", "review_away_remaining", "review_home_used",
      "review_home_remaining", "mound_visits_away_used", "mound_visits_away_remaining", "mound_visits_home_used", "mound_visits_home_remaining",
      "venue_capacity", "venue_turf", "venue_roof", "fence_left_line", "fence_left", "fence_left_center", "fence_center", "fence_right_center", "fence_right", "fence_right_line",
      "venue_latitude", "venue_longitude", "venue_elevation", "venue_azimuth_angle", "venue_country", "venue_time_zone_id", "venue_tz", "venue_utc_offset", "venue_utc_offset_at_game_time",
      "official_venue_id", "start_time_tbd", "status_code", "status_coded"]
for pre in ("away_", "home_"):
    GE += [pre + k for k in ("division_id", "division", "league_id", "league", "sport_id", "sport", "parent_org_id", "parent_org", "rec_games_played", "rec_wins", "rec_losses",
                             "rec_winning_pct", "rec_league_wins", "rec_league_losses", "rec_league_ties", "rec_league_pct", "gb_division", "gb_league", "gb_sport", "gb_conference",
                             "gb_wild_card", "gb_spring_league", "division_leader")]
GE += ["source_url"]
BI = ["competition", "season", "game_pk", "scope", "section", "seq", "kind", "label", "value", "source_url"]
PR = ["competition", "season", "game_pk", "side", "team_id", "player_id", "jersey_number", "parent_team_id", "position", "all_positions", "status_code", "status",
      "is_current_batter", "is_current_pitcher", "is_on_bench", "is_substitute", "in_batters_list", "in_bench_list", "in_bullpen_list", "in_pitchers_list", "batting_order_list_index",
      "source_url"]
PE = ["competition", "season", "game_pk", "at_bat_index", "has_review", "is_complete", "play_end_time", "split_batter", "split_pitcher", "split_men_on_base",
      "post_on_first_id", "post_on_second_id", "post_on_third_id", "review_type", "review_challenge_team_id", "review_is_overturned", "review_in_progress", "review_player_id",
      "additional_reviews", "action_index", "source_url"]
RU = ["competition", "season", "game_pk", "at_bat_index", "runner_seq", "runner_id", "start_base", "end_base", "out_base", "is_out", "out_number", "origin_base", "event",
      "event_type", "movement_reason", "play_index", "responsible_pitcher_id", "earned", "team_unearned", "rbi", "is_scoring_event", "credits", "source_url"]
PA = ["competition", "season", "game_pk", "at_bat_index", "event_index", "action_type", "event", "event_type", "description", "player_id", "replaced_player_id",
      "position", "base", "batting_order", "start_time", "end_time", "away_score", "home_score", "is_scoring_play", "is_out", "is_substitution",
      "is_base_running_play", "has_review", "injury_type", "umpire_id", "violation_type", "violation_description", "violation_player_id", "disengagement_num",
      "review_type", "review_challenge_team_id", "review_is_overturned", "review_player_id", "count_balls", "count_strikes", "count_outs", "source_url"]
SE = ["competition", "season", "game_pk", "game_type", "game_date_local", "series_description", "games_in_series", "series_game_number", "away_series_number", "home_series_number",
      "if_necessary", "if_necessary_description", "is_tie", "description", "reschedule_date", "reschedule_game_date", "rescheduled_from", "rescheduled_from_date", "resume_date",
      "resume_game_date", "resumed_from", "resumed_from_date", "status_reason", "inning_break_length", "reverse_home_away_status", "record_source", "away_split_squad",
      "home_split_squad", "away_is_winner", "home_is_winner", "linescore_note", "source_url"]

os.makedirs(OUT, exist_ok=True)
T = {n: W(n, h) for n, h in (("game_extra", GE), ("game_boxscore_info", BI), ("player_game_roster", PR), ("play_extra", PE), ("play_runners", RU), ("play_actions", PA),
                              ("schedule_extra", SE))}
errors = []
index = []
seen = set()
idx_seen = set()
sched_rows = 0
for comp, (sport, leagues) in sorted(COMPS.items(), key=lambda kv: kv[0] == "MLB"):
    for a, bb in months():
        u = sched_url(sport, leagues, a, bb, comp)
        if not common.have(u):
            continue
        for dd in json.loads(common.read_raw(u)).get("dates", []):
            for g in dd["games"]:
                key = (g["gamePk"], g.get("gameDate"), g["status"]["detailedState"])
                if key in seen:
                    continue
                seen.add(key)
                if (g.get("officialDate") or "") > CUTOFF:
                    continue
                tm = g["teams"]; ls = g.get("linescore", {}) or {}
                T["schedule_extra"].row(dict(competition=comp, season=g.get("season"), game_pk=g["gamePk"], game_type=g.get("gameType"), game_date_local=g.get("officialDate"),
                    series_description=g.get("seriesDescription"), games_in_series=g.get("gamesInSeries"), series_game_number=g.get("seriesGameNumber"),
                    away_series_number=tm["away"].get("seriesNumber"), home_series_number=tm["home"].get("seriesNumber"), if_necessary=g.get("ifNecessary"),
                    if_necessary_description=g.get("ifNecessaryDescription"), is_tie=g.get("isTie"), description=g.get("description"), reschedule_date=g.get("rescheduleDate"),
                    reschedule_game_date=g.get("rescheduleGameDate"), rescheduled_from=g.get("rescheduledFrom"), rescheduled_from_date=g.get("rescheduledFromDate"),
                    resume_date=g.get("resumeDate"), resume_game_date=g.get("resumeGameDate"), resumed_from=g.get("resumedFrom"), resumed_from_date=g.get("resumedFromDate"),
                    status_reason=g["status"].get("reason"), inning_break_length=g.get("inningBreakLength"), reverse_home_away_status=g.get("reverseHomeAwayStatus"),
                    record_source=g.get("recordSource"), away_split_squad=tm["away"].get("splitSquad"), home_split_squad=tm["home"].get("splitSquad"),
                    away_is_winner=tm["away"].get("isWinner"), home_is_winner=tm["home"].get("isWinner"), linescore_note=ls.get("note"), source_url=u))
                sched_rows += 1
                if g["status"]["detailedState"] not in ("Postponed", "Cancelled") and (comp, g.get("season"), g["gamePk"]) not in idx_seen:
                    # one feed per (competition, season, game_pk): the schedule lists some games twice (e.g. a game also shown under a second date); the
                    # existing games / plays tables keep those duplicates, these side tables do not (see README, 12 Dec 2026 section)
                    idx_seen.add((comp, g.get("season"), g["gamePk"]))
                    index.append((comp, g.get("season"), g["gamePk"]))
print("schedule_extra rows", sched_rows, "feed index", len(index), flush=True)


def fl(x):
    return "" if x is None else x


def one(comp, season, pk, u):
    d = json.loads(common.read_raw(u))
    g, l = d["gameData"], d["liveData"]
    bx = l["boxscore"]
    dtm, st, gi = g.get("datetime", {}), g.get("status", {}), g.get("gameInfo", {})
    fg, ab, rv, mv = g.get("flags", {}), g.get("absChallenges", {}), g.get("review", {}), g.get("moundVisits", {})
    ven, loc, fi = g.get("venue", {}), g.get("venue", {}).get("location", {}) or {}, g.get("venue", {}).get("fieldInfo", {}) or {}
    tz = ven.get("timeZone", {}) or {}
    dc = (loc.get("defaultCoordinates") or {})
    r = dict(competition=comp, season=season, game_pk=pk, status_reason=st.get("reason"), delay_minutes=gi.get("delayDurationMinutes"),
             tiebreaker=g.get("game", {}).get("tiebreaker"), gameday_type=g.get("game", {}).get("gamedayType"), calendar_event_id=g.get("game", {}).get("calendarEventID"),
             original_date=dtm.get("originalDate"), time_local=dtm.get("time"), ampm=dtm.get("ampm"), resume_date=dtm.get("resumeDate"), resume_datetime=dtm.get("resumeDateTime"),
             resumed_from_date=dtm.get("resumedFromDate"), resumed_from_datetime=dtm.get("resumedFromDateTime"), no_hitter=fg.get("noHitter"), perfect_game=fg.get("perfectGame"),
             away_team_no_hitter=fg.get("awayTeamNoHitter"), home_team_no_hitter=fg.get("homeTeamNoHitter"), away_team_perfect_game=fg.get("awayTeamPerfectGame"),
             home_team_perfect_game=fg.get("homeTeamPerfectGame"), abs_has_challenges=ab.get("hasChallenges"),
             abs_away_remaining=(ab.get("away") or {}).get("remaining"), abs_away_used_successful=(ab.get("away") or {}).get("usedSuccessful"), abs_away_used_failed=(ab.get("away") or {}).get("usedFailed"),
             abs_home_remaining=(ab.get("home") or {}).get("remaining"), abs_home_used_successful=(ab.get("home") or {}).get("usedSuccessful"), abs_home_used_failed=(ab.get("home") or {}).get("usedFailed"),
             review_has_challenges=rv.get("hasChallenges"), review_away_used=(rv.get("away") or {}).get("used"), review_away_remaining=(rv.get("away") or {}).get("remaining"),
             review_home_used=(rv.get("home") or {}).get("used"), review_home_remaining=(rv.get("home") or {}).get("remaining"),
             mound_visits_away_used=(mv.get("away") or {}).get("used"), mound_visits_away_remaining=(mv.get("away") or {}).get("remaining"),
             mound_visits_home_used=(mv.get("home") or {}).get("used"), mound_visits_home_remaining=(mv.get("home") or {}).get("remaining"),
             venue_capacity=fi.get("capacity"), venue_turf=fi.get("turfType"), venue_roof=fi.get("roofType"), fence_left_line=fi.get("leftLine"), fence_left=fi.get("left"),
             fence_left_center=fi.get("leftCenter"), fence_center=fi.get("center"), fence_right_center=fi.get("rightCenter"), fence_right=fi.get("right"), fence_right_line=fi.get("rightLine"),
             venue_latitude=dc.get("latitude"), venue_longitude=dc.get("longitude"), venue_elevation=loc.get("elevation"), venue_azimuth_angle=loc.get("azimuthAngle"),
             venue_country=loc.get("country"), venue_time_zone_id=tz.get("id"), venue_tz=tz.get("tz"), venue_utc_offset=tz.get("offset"), venue_utc_offset_at_game_time=tz.get("offsetAtGameTime"),
             official_venue_id=(g.get("officialVenue") or {}).get("id"), start_time_tbd=st.get("startTimeTBD"), status_code=st.get("statusCode"), status_coded=st.get("codedGameState"),
             source_url=u)
    for side in ("away", "home"):
        team_meta(g.get("teams", {}).get(side, {}) or {}, side + "_", r)
    out = [("game_extra", r)]
    # boxscore info
    seq = 0
    for x in bx.get("info", []) or []:
        seq += 1
        out.append(("game_boxscore_info", dict(competition=comp, season=season, game_pk=pk, scope="game", section="", seq=seq, kind="info", label=x.get("label"), value=x.get("value"), source_url=u)))
    for i, x in enumerate(bx.get("pitchingNotes", []) or [], 1):
        out.append(("game_boxscore_info", dict(competition=comp, season=season, game_pk=pk, scope="game", section="", seq=i, kind="pitching_note", label="", value=x, source_url=u)))
    for side in ("away", "home"):
        t = bx["teams"][side]
        tid = pid(t.get("team"))
        for sec in t.get("info", []) or []:
            for x in sec.get("fieldList", []) or []:
                seq += 1
                out.append(("game_boxscore_info", dict(competition=comp, season=season, game_pk=pk, scope=side, section=sec.get("title"), seq=seq, kind="field_list", label=x.get("label"),
                                                       value=x.get("value"), source_url=u)))
        for x in t.get("note", []) or []:
            seq += 1
            out.append(("game_boxscore_info", dict(competition=comp, season=season, game_pk=pk, scope=side, section="", seq=seq, kind="note", label=x.get("label"), value=x.get("value"), source_url=u)))
        bat, ben, bpn, pit = set(t.get("batters", [])), set(t.get("bench", [])), set(t.get("bullpen", [])), set(t.get("pitchers", []))
        bo = {p: i + 1 for i, p in enumerate(t.get("battingOrder", []))}
        for key, p in t.get("players", {}).items():
            person = p.get("person", {}); n = person.get("id")
            gs = p.get("gameStatus", {}) or {}
            out.append(("player_game_roster", dict(competition=comp, season=season, game_pk=pk, side=side, team_id=tid, player_id=n, jersey_number=p.get("jerseyNumber"),
                parent_team_id=p.get("parentTeamId"), position=(p.get("position") or {}).get("abbreviation"),
                all_positions=",".join(a.get("abbreviation", "") for a in p.get("allPositions", []) or []), status_code=(p.get("status") or {}).get("code"),
                status=(p.get("status") or {}).get("description"), is_current_batter=gs.get("isCurrentBatter"), is_current_pitcher=gs.get("isCurrentPitcher"),
                is_on_bench=gs.get("isOnBench"), is_substitute=gs.get("isSubstitute"), in_batters_list=n in bat, in_bench_list=n in ben, in_bullpen_list=n in bpn,
                in_pitchers_list=n in pit, batting_order_list_index=bo.get(n), source_url=u)))
    # plays
    for play in l["plays"]["allPlays"]:
        a = play.get("about", {}); m = play.get("matchup", {}); idx = a.get("atBatIndex", play.get("atBatIndex"))
        rd = play.get("reviewDetails") or {}
        ar = rd.get("additionalReviews") or []
        sp = m.get("splits") or {}
        out.append(("play_extra", dict(competition=comp, season=season, game_pk=pk, at_bat_index=idx, has_review=a.get("hasReview"), is_complete=a.get("isComplete"),
            play_end_time=play.get("playEndTime"), split_batter=sp.get("batter"), split_pitcher=sp.get("pitcher"), split_men_on_base=sp.get("menOnBase"),
            post_on_first_id=pid(m.get("postOnFirst")), post_on_second_id=pid(m.get("postOnSecond")), post_on_third_id=pid(m.get("postOnThird")),
            review_type=rd.get("reviewType"), review_challenge_team_id=rd.get("challengeTeamId"), review_is_overturned=rd.get("isOverturned"), review_in_progress=rd.get("inProgress"),
            review_player_id=pid(rd.get("player")), additional_reviews=";".join(f"{x.get('reviewType')}|{x.get('challengeTeamId')}|{x.get('isOverturned')}" for x in ar),
            action_index=",".join(str(x) for x in play.get("actionIndex", []) or []), source_url=u)))
        for i, rn in enumerate(play.get("runners", []) or [], 1):
            mv_, dt = rn.get("movement", {}) or {}, rn.get("details", {}) or {}
            out.append(("play_runners", dict(competition=comp, season=season, game_pk=pk, at_bat_index=idx, runner_seq=i, runner_id=pid(dt.get("runner")),
                start_base=mv_.get("start"), end_base=mv_.get("end"), out_base=mv_.get("outBase"), is_out=mv_.get("isOut"), out_number=mv_.get("outNumber"),
                origin_base=mv_.get("originBase"), event=dt.get("event"), event_type=dt.get("eventType"), movement_reason=dt.get("movementReason"), play_index=dt.get("playIndex"),
                responsible_pitcher_id=pid(dt.get("responsiblePitcher")), earned=dt.get("earned"), team_unearned=dt.get("teamUnearned"), rbi=dt.get("rbi"),
                is_scoring_event=dt.get("isScoringEvent"),
                credits=";".join(f"{c.get('credit')}|{(c.get('position') or {}).get('abbreviation')}|{pid(c.get('player'))}" for c in rn.get("credits", []) or []), source_url=u)))
        for e in play.get("playEvents", []) or []:
            if e.get("isPitch"):
                continue
            dd = e.get("details", {}) or {}
            rv_ = e.get("reviewDetails") or {}
            vi = dd.get("violation") or {}
            cc = e.get("count", {}) or {}
            out.append(("play_actions", dict(competition=comp, season=season, game_pk=pk, at_bat_index=idx, event_index=e.get("index"), action_type=e.get("type"), event=dd.get("event"),
                event_type=dd.get("eventType"), description=dd.get("description"), player_id=pid(e.get("player")), replaced_player_id=pid(e.get("replacedPlayer")),
                position=(e.get("position") or {}).get("abbreviation"), base=e.get("base"), batting_order=e.get("battingOrder"), start_time=e.get("startTime"), end_time=e.get("endTime"),
                away_score=dd.get("awayScore"), home_score=dd.get("homeScore"), is_scoring_play=dd.get("isScoringPlay"), is_out=dd.get("isOut"), is_substitution=e.get("isSubstitution"),
                is_base_running_play=e.get("isBaseRunningPlay"), has_review=dd.get("hasReview"), injury_type=e.get("injuryType"), umpire_id=pid(e.get("umpire")),
                violation_type=vi.get("type"), violation_description=vi.get("description"), violation_player_id=pid(vi.get("player")), disengagement_num=dd.get("disengagementNum"),
                review_type=rv_.get("reviewType"), review_challenge_team_id=rv_.get("challengeTeamId"), review_is_overturned=rv_.get("isOverturned"), review_player_id=pid(rv_.get("player")),
                count_balls=cc.get("balls"), count_strikes=cc.get("strikes"), count_outs=cc.get("outs"), source_url=u)))
    return out


t0 = time.time()
n = 0
for comp, season, pk in (index[::max(1, len(index) // LIMIT)][:LIMIT] if LIMIT else index):
    u = feed_url(pk)
    if not common.have(u):
        continue
    try:
        rows = one(comp, season, pk, u)
    except Exception as e:
        errors.append((comp, season, pk, repr(e)[:150]))
        continue
    for name, d in rows:
        T[name].row(d)
    n += 1
    if n % 2000 == 0:
        print(n, round(time.time() - t0), "s", {k: v.rows for k, v in T.items()}, flush=True)
for w in T.values():
    w.close()
with open(os.path.join(OUT, "build_extra_errors.csv"), "w", newline="") as f:
    wr = csv.writer(f); wr.writerow(["competition", "season", "game_pk", "error"]); wr.writerows(errors)
print("done feeds", n, "errors", len(errors), {k: v.rows for k, v in T.items()}, round(time.time() - t0), "s")
