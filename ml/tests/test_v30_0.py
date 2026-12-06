"""v30.0 (CR-2026.12.03-R1): KIT-v2 shape corrections with the v24.15 kit kept for its receipts, the per-game data pack
and frozen repository reference (DATA-PACK-v1, TEAM-CENTRE-v2), and RANK-v6."""
import csv
import hashlib
from pathlib import Path

import numpy as np
import pytest

from ml import data_pack as D
from ml import one_chat as O
from ml import rank_v6 as R6
from ml.kit import cli as KC
from ml.kit import sr_kit as K
from ml.kit.legacy import sr_kit_v24_15 as K2415
from ml.tests.test_one_chat import card, R

ROOT = Path(__file__).resolve().parents[2]
V30 = ROOT / "research/external/kit/v30.0/KIT_PARAMETERS_v30.0.csv"
V2415 = ROOT / "research/external/kit/v24.15/KIT_PARAMETERS_v24.15.csv"


# ---------------------------------------------------------------- KIT-v2
def test_the_v24_15_kit_is_kept_byte_for_byte_and_its_receipts_still_reproduce():
    assert K2415.KIT_VERSION == "SR-KIT-v24.15" and K.KIT_VERSION == "SR-KIT-v30.0"
    # The identity every sealed v24.15 receipt carries (memory: 925aeecaa4fb...).
    assert K2415.file_sha256().startswith("925aeecaa4fb")
    inputs = dict(competition="Basketball/NBA", total=224.0, margin=3.5,
                  lines=[dict(label="H", family="handicap", side="HOME", line=-2.5), dict(label="O", family="total", side="OVER", line=226.5)])
    result, text = K2415.run("points_from_centre", inputs, params_path=V2415)
    assert KC.verify(text) == []
    new, new_text = K.run("points_from_centre", inputs, params_path=V30)
    assert KC.verify(new_text) == []


def test_a_row_without_the_new_columns_prices_exactly_as_v24_15():
    lines = [dict(label="H", family="handicap", side="HOME", line=-4.5), dict(label="T", family="total", side="UNDER", line=221.5)]
    old = K2415.points_from_centre(K2415.row(K2415.load_params(V2415), "Basketball/NBA"), 220.0, 4.0, lines)
    new = K.points_from_centre(K.row(K.load_params(V30), "Basketball/NBA"), 220.0, 4.0, lines)
    assert [r["final_p"] for r in old["rows"]] == pytest.approx([r["final_p"] for r in new["rows"]], abs=1e-12)


def _store_nhl_ties():
    store = ROOT / "research/learning_store"
    comp = {e["event_uid"]: e["competition"] for e in csv.DictReader((store / "EVENTS.csv").open(encoding="utf-8"))}
    last = {}
    for r in csv.DictReader((store / "RESULTS.csv").open(encoding="utf-8")):
        if r["event_uid"] not in last or int(r["revision"]) > int(last[r["event_uid"]]["revision"]):
            last[r["event_uid"]] = r
    games = [(float(r["reg_hs"]), float(r["reg_as"])) for k, r in last.items()
             if comp.get(k) == "Ice Hockey/NHL" and r["status"] == "FINAL" and r["reg_hs"] != "" and r["reg_as"] != ""]
    return games


def test_hockey_regulation_ties_match_the_learning_store():
    games = _store_nhl_ties()
    observed = sum(h == a for h, a in games) / len(games)
    lh, la = np.mean([h for h, _ in games]), np.mean([a for _, a in games])
    draw = dict(label="D", family="regulation_winner", side="DRAW")
    old = K2415.hockey_from_means(K2415.row(K2415.load_params(V2415), "Ice Hockey/NHL"), lh, la, [draw])["rows"][0]["final_p"]
    new = K.hockey_from_means(K.row(K.load_params(V30), "Ice Hockey/NHL"), lh, la, [draw])["rows"][0]["final_p"]
    assert abs(new - observed) < 0.01 < abs(old - observed)
    # Every hockey row carries the sport-wide weight; other sports do not.
    rows = list(csv.DictReader(V30.open(encoding="utf-8")))
    assert {r["reg_tie_inflation"] for r in rows if r["sport"] == "Ice Hockey"} == {next(r["reg_tie_inflation"] for r in rows if r["competition"] == "Ice Hockey/NHL")}
    assert not any(r["reg_tie_inflation"] for r in rows if r["sport"] != "Ice Hockey")


def test_nfl_key_margins_take_their_measured_shares_and_separate_minus_2_5_from_minus_3_5():
    row = K.row(K.load_params(V30), "American Football/NFL")
    out = K.points_from_centre(row, 44.8, 2.0, [dict(label="a", family="handicap", side="HOME", line=-2.5),
                                                 dict(label="b", family="handicap", side="HOME", line=-3.5)])
    g = out["grid"]
    m = np.abs(g._hv()[:, None] - g._av()[None, :])
    assert g.p[m == 3].sum() == pytest.approx(0.142, abs=1e-9) and g.p[m == 7].sum() == pytest.approx(0.083, abs=1e-9)
    assert out["rows"][0]["final_p"] - out["rows"][1]["final_p"] > 0.06


def test_a_v30_parameter_file_is_refused_by_the_v24_15_kit_and_the_reverse():
    with pytest.raises(K2415.KitError):
        K2415.load_params(V30)
    with pytest.raises(K.KitError):
        K.load_params(V2415)


# ---------------------------------------------------------------- DATA-PACK-v1 / TEAM-CENTRE-v2
def test_competition_and_team_names_resolve_exactly_or_not_at_all():
    comps = ["Basketball/NBA", "Basketball/NBA G League", "Ice Hockey/NHL", "Soccer/Premier League", "Soccer/Serie A"]
    assert D.history_competition("Basketball", "NBA Cup group stage", comps) == "Basketball/NBA"
    assert D.history_competition("Basketball", "NBA G League", comps) == "Basketball/NBA G League"
    assert D.history_competition("Ice Hockey", "NHL Regular Season", comps) == "Ice Hockey/NHL"
    assert D.history_competition("Basketball", "NCAAB", comps) is None
    assert D.resolve_team("NY Knicks", "Basketball/NBA", ["New York Knicks", "Brooklyn Nets"]) == "New York Knicks"
    assert D.resolve_team("Arsenal", "Soccer/Premier League", ["Arsenal FC", "Chelsea FC"]) == "Arsenal FC"
    assert D.resolve_team("United", "Soccer/Premier League", ["Manchester United FC", "Newcastle United FC"]) is None


def _games(n, comp="Basketball/TEST"):
    from datetime import date, timedelta
    out = []
    for i in range(n):
        day = (date(2026, 11, 28) - timedelta(days=n - 1 - i)).isoformat()   # one game a day, the last on 28 November
        h, a = (("A", "B"), ("C", "D"), ("A", "C"), ("B", "D"))[i % 4]
        out.append(dict(competition=comp, date=day, home=h, away=a, hs=110.0 + (i % 7), as_=100.0 + (i % 5), endpoint="FULL_GAME_INCL_OT",
                        kind="MATCH", event_id=f"E{i}"))
    return out


CONTRACTS = [dict(label="L1", family="HANDICAP", side=s, line=x, period="FULL_GAME", endpoint="FULL_GAME_INCL_OT", action="STANDARD",
                  unit="POINTS", request_excerpt="x", baseline_p="", baseline_id="UNAVAILABLE:X") for s, x in (("HOME", "-4.5"), ("AWAY", "4.5"))]


def test_the_pack_uses_only_earlier_dates_and_freezes_a_reference():
    history = _games(120)
    game = dict(sport="Basketball", competition="TEST", home="A", away="B", scheduled_start="2026-11-29T19:00:00-05:00")
    first = D.build("K-G0001", game, CONTRACTS, history, D.load_params())
    later = history + [dict(history[0], date="2026-11-29", hs=500.0, event_id="SAME_DAY"), dict(history[0], date="2026-12-10", hs=500.0, event_id="LATER")]
    second = D.build("K-G0001", game, CONTRACTS, later, D.load_params())
    assert first["rows"] == second["rows"] and first["contracts"] == second["contracts"]
    ps = [float(c["baseline_p"]) for c in first["contracts"]]
    assert all(0 < p < 1 for p in ps) and sum(ps) == pytest.approx(1)
    assert all(c["baseline_id"].startswith("TEAM-CENTRE-v2+SR-KIT-v30.0|Basketball/TEST") for c in first["contracts"])
    facts = {(r["side"], r["field"]): r["value"] for r in first["rows"]}
    assert facts[("HOME", "last5_score_for_pg")] != "MISSING" and facts[("HOME", "back_to_back")] in ("YES", "NO")


def test_no_history_unresolved_team_and_stale_pack_are_stated_not_guessed():
    game = dict(sport="Basketball", competition="NCAAB", home="Illinois", away="Duke", scheduled_start="2026-11-29T19:00:00-05:00")
    none = D.build("K-G0001", game, CONTRACTS, _games(120), D.load_params())
    assert all(c["baseline_p"] == "" and c["baseline_id"] == "UNAVAILABLE:NO_HISTORY_FOR_COMPETITION" for c in none["contracts"])
    game = dict(game, competition="TEST", home="A", away="Zeta")
    missing = D.build("K-G0001", game, CONTRACTS, _games(120), D.load_params())
    assert all(c["baseline_id"] == "UNAVAILABLE:TEAM_NOT_RESOLVED" for c in missing["contracts"])
    game = dict(game, away="B", scheduled_start="2027-02-01T19:00:00-05:00")
    assert D.build("K-G0001", game, CONTRACTS, _games(120), D.load_params())["status"] == "STALE"


def test_team_centre_v2_points_form_is_additive_and_goal_form_is_average():
    prior = _games(120)
    pts = D.centre_v2(prior, "A", "B", "Basketball")
    goals = D.centre_v2([dict(r, hs=r["hs"] / 40, as_=r["as_"] / 40) for r in prior], "A", "B", "Ice Hockey")
    assert pts["form"] == "ADDITIVE_K10" and goals["form"] == "AVERAGE_K5"


# ---------------------------------------------------------------- RANK-v6
V6 = dict(request_at="2026-12-05T05:00:00+00:00", research_start_at="2026-12-05T05:05:00+00:00",
          research_end_at="2026-12-05T06:30:00+00:00", not_started_observed_at="2026-12-05T06:25:00+00:00",
          scheduled_start="2026-12-05T08:00:00+00:00")
FACTS = [f"{s},{f},10,https://example.org/team/{s},2026-12-05T05:30:00+00:00" for s in ("HOME", "AWAY") for f in O.required_facts("Basketball")]


def ranked(text, baselines=None, key="CHAT1-G0001"):
    m = O.BLOCK.search(text)
    meta, picks, facts = O.parse(m["body"])
    problems, derived = O.check(meta, picks, facts, key)
    assert not problems, problems
    return {r["label"]: r for r in O.rows_for(key, "GAME-X", derived, baselines=baselines) if r["favoured"] == "Y"}, derived


def test_the_rank_v6_table_is_pinned_and_built_from_the_record():
    raw = (ROOT / R6.TABLES).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == R6.TABLES_SHA256
    t = R6.load()
    assert t["constants"]["S_FREE"] == 0.74 and t["constants"]["S_ANCHORED"] == 0.40 and t["constants"]["MIN_Q"] == 0.58
    assert "American Football|*" in t["suspended"] and "Rugby League|*" in t["suspended"]
    assert t["anchors"]["Soccer|PERIOD|OVER|0.5"] == pytest.approx(0.7586)


def test_cards_before_the_cutoff_keep_their_own_ranker():
    from ml.tests.test_v29_5_rank import PICKS, FACTS_V5, V5
    _, derived = ranked(card(picks=PICKS, facts=FACTS_V5, **V5))
    assert O.rank_version(derived) == "RANK-v5"


def test_rank_v6_calibrates_floors_and_keeps_one_pick_per_driver():
    picks = [f"L1,HANDICAP,HOME,-3.5,0.66,,4.0,NONE,{R}", f"L1,HANDICAP,AWAY,3.5,0.34,,-4.0,NONE,{R}",
             f"L2,WINNER,HOME,,0.72,,4.0,NONE,{R}", f"L2,WINNER,AWAY,,0.28,,-4.0,NONE,{R}",
             f"L3,TOTAL,OVER,158.5,0.64,,162.0,NONE,{R}", f"L3,TOTAL,UNDER,158.5,0.36,,162.0,NONE,{R}",
             f"L4,TOTAL,OVER,150.5,0.59,,162.0,NONE,{R}", f"L4,TOTAL,UNDER,150.5,0.41,,162.0,NONE,{R}"]
    rows, derived = ranked(card(picks=picks, facts=FACTS, **V6))
    assert O.rank_version(derived) == "RANK-v6"
    q = {k: float(next(f for f in r["flags"].split(";") if f.startswith("CALIBRATED:")).split(":")[1]) for k, r in rows.items()}
    assert q["L2"] == pytest.approx(0.5 + 0.74 * 0.22) and q["L4"] == pytest.approx(0.5 + 0.74 * 0.09)
    assert rows["L2"]["rank"] == "1" and rows["L3"]["rank"] == "2"           # the winner, then the best total
    assert "SAME_DRIVER" in rows["L1"]["flags"] and rows["L1"]["rank"] == ""  # handicap shares the margin with the winner
    assert "BELOW_MIN_Q" in rows["L4"]["flags"] and rows["L4"]["rank"] == ""


def test_rank_v6_exclusions_thin_research_unmeasured_availability_and_departure():
    picks = [f"L1,TOTAL,OVER,158.5,0.70,,165.0,NONE,{R}", f"L1,TOTAL,UNDER,158.5,0.30,,165.0,NONE,{R}",
             f"L2,HANDICAP,HOME,-3.5,0.70,,6.0,UNMEASURED,{R}", f"L2,HANDICAP,AWAY,3.5,0.30,,-6.0,UNMEASURED,{R}"]
    rows, _ = ranked(card(picks=picks, facts=FACTS, **V6))
    assert rows["L1"]["rank"] == "1" and "UNMEASURED_AVAILABILITY_PRICED" in rows["L2"]["flags"] and rows["L2"]["rank"] == ""
    rows, _ = ranked(card(picks=picks, facts=FACTS, **V6), baselines={("L1", "OVER"): 0.55})
    assert "UNSUPPORTED_DEPARTURE" in rows["L1"]["flags"] and rows["L1"]["rank"] == ""
    thin = [f.replace(",10,https://example.org/team/HOME,2026-12-05T05:30:00+00:00", ",MISSING,not found,") if ",key_absences," in f and f.startswith("HOME") else f
            for f in FACTS]
    rows, _ = ranked(card(picks=picks, facts=thin, **V6))
    assert all("THIN_RESEARCH" in r["flags"] and r["rank"] == "" for r in rows.values())


def test_rank_v6_shrinks_an_anchored_line_toward_its_own_record():
    t = R6.load()
    q = R6.calibrated(0.80, "Soccer", "PERIOD", "OVER", "0.5", t)
    assert q == pytest.approx(0.7586 + 0.40 * (0.80 - 0.7586), abs=1e-4) and q >= t["constants"]["MIN_Q"]
    assert R6.calibrated(0.80, "Basketball", "TOTAL", "OVER", "212.5", t) == pytest.approx(0.5 + 0.74 * 0.30)


def test_the_hockey_reference_uses_regulation_scores_so_the_deciding_goal_counts_once():
    """Codex review of PR #21: final NHL scores already carry the overtime or shootout goal, which the kit adds again."""
    prior = [dict(r, hs=3.0, as_=3.0, reg_hs=2.5, reg_as=2.5) for r in _games(120, "Ice Hockey/TEST")]
    final = [dict(r, hs=3.0, as_=3.0) for r in _games(120, "Ice Hockey/TEST")]
    assert D.centre_v2(prior, "A", "B", "Ice Hockey")["total"] == pytest.approx(5.0)
    assert D.centre_v2(final, "A", "B", "Ice Hockey")["total"] == pytest.approx(6.0)
    # Points sports keep their final scores (basketball overtime is part of the score the centre should predict).
    assert D.centre_v2([dict(r, reg_hs=1.0, reg_as=1.0) for r in _games(120)], "A", "B", "Basketball")["total"] > 150



def test_country_named_league_requests_resolve_through_the_alias_table():
    """6 December 2026: the owner's requests say "Germany Bundesliga 1" and "English Premier League"; without the alias
    table every soccer card got no data pack. Listed names resolve; unlisted ones keep the first-words rule."""
    comps = ["Soccer/Bundesliga", "Soccer/2. Bundesliga", "Soccer/Premier League", "Ice Hockey/Liiga", "Basketball/NBL",
             "Basketball/NBA", "Ice Hockey/NHL"]
    assert D.history_competition("Soccer", "Germany Bundesliga 1", comps) == "Soccer/Bundesliga"
    assert D.history_competition("Soccer", "English Premier League", comps) == "Soccer/Premier League"
    assert D.history_competition("Ice Hockey", "Finland SM Liiga", comps) == "Ice Hockey/Liiga"
    assert D.history_competition("Basketball", "Australia NBL", comps) == "Basketball/NBL"
    assert D.history_competition("Soccer", "Germany Bundesliga 2", comps) is None          # not listed: never guessed
    assert D.history_competition("Soccer", "Germany Bundesliga 1", ["Soccer/2. Bundesliga"]) is None  # alias needs its history
    assert D.history_competition("Basketball", "Australia NBL", comps[:1]) is None
    assert D.history_competition("Ice Hockey", "NHL Regular Season", comps) == "Ice Hockey/NHL"
