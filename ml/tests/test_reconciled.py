import json
from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from ml import cricket_history as ch
from ml import data_pack, history_pack, one_chat_ops
from ml.sport_models import corrected, shadow
from ml.sport_models import t20_scenarios as scenarios
from ml.sport_models.refresh.verify import NOW, examples, synthetic


def test_alias_scope_and_registration(tmp_path):
    competitions = ["Cricket T20/BBL", "Cricket T20/WBBL", "Cricket T20/ILT20"]
    for alias, comp in zip(
        ("Big Bash League", "Women's Big Bash League", "ILT20"),
        competitions,
        strict=True,
    ):
        assert data_pack.history_competition("Cricket", alias, competitions) == comp
        assert comp in one_chat_ops.kit_row_note("Cricket", alias)
    assert not ch.resolve("Cricket One-Day Format/BBL", competitions)
    assert not ch.resolve("Big Bash League", competitions[1:])
    assert not ch.resolve("BBL", ["Cricket T20/BBL", "Cricket/BBL"])
    assert not ch.schedule("BBL", "2022-12-18")
    assert "NOT_COVERED" in one_chat_ops.kit_row_note("Basketball", "NCAAB")
    text = (
        examples()
        .split("-----")[2]
        .replace("ILT20", "Big Bash League")
        .replace("MI Emirates", "Sydney Sixers")
        .replace("Dubai Capitals", "Perth Scorchers")
        .replace("Emirates", "Sixers")
    )
    request = tmp_path / "request.txt"
    request.write_text(text, encoding="utf8")
    output = tmp_path / "out"
    result = one_chat_ops.prepare(request, "TESTBBL", output)
    assert result["prepared"] == 1, (output / "PREPARE_REPORT.csv").read_text()
    # No request-time windows: the owner's standing rule is that requests are never asked for earlier.
    assert not (output / "RECHECK_WINDOWS.csv").exists()
    pack = (output / "TESTBBL-G0001" / "DATA_PACK.csv").read_text(encoding="utf8")
    assert "Cricket T20/BBL" in pack and "last5_bowl_six_over_n" in pack
    assert "reference_p_" not in pack


def test_legacy_and_modern():
    m = {
        "match_id": "1",
        "competition": "Cricket/BBL",
        "season": "2026",
        "start_date": "2026-12-01",
        "end_date": "2026-12-01",
        "format": "T20",
        "team1": "A",
        "team2": "B",
        "venue": "V",
        "method": "",
        "scheduled_overs": "20",
        "result": "win",
    }
    r = dict(
        m,
        batting_team="A",
        bowling_team="B",
        innings="1",
        p1_label="overs 1-6",
        p1_legal_balls="36",
        p1_runs="49",
        runs="152",
        wickets="5",
        balls_per_over="6",
        super_over="N",
        legal_balls="120",
        all_out="N",
        forfeited="N",
    )
    out = ch.combine([dict(r, runs="999")], [m], [r, dict(r, super_over="Y")])
    assert len(out) == 1 and out[0]["runs_at_over6"] == "49" and out[0]["runs"] == "152"
    assert ch.combine([], [dict(m, result="no result")], [r]) == []
    assert ch.combine([], [dict(m, method="D/L")], [r])[0]["reduced"] == "Y"
    with pytest.raises(ValueError):
        ch.combine([], [m], [r, r])
    with pytest.raises(ValueError):
        ch.combine([], [m], [dict(r, batting_team="C")])
    assert not ch.new_rows(out, out)
    with pytest.raises(ValueError):
        ch.new_rows(out, [dict(out[0], runs="999")])
    assert (
        history_pack.build("ILT20", "Dubai Capitals", "2026-12-01")[1][0]["date"]
        < "2026-12-01"
    )


def test_soccer_selection():
    row = {
        "status": "PLAYED",
        "ft_home": 0,
        "ft_away": 0,
        "ht_home": np.nan,
        "ht_away": np.nan,
    }
    data = pd.DataFrame(
        [
            dict(row, match_id="real"),
            dict(row, match_id="unknown", ft_home=1),
            dict(row, match_id="partial", ht_home=1),
            dict(row, match_id="admin", status="AWARDED"),
            *[dict(row, match_id=k, ht_home=0, ht_away=0) for k in corrected.FORFEITS],
        ]
    )
    x, n = corrected.soccer_rows(data)
    assert n == 1 and list(x.game_id) == ["real"] and x.u.item() == 0


def test_t20_solver():
    table = scenarios.phase_table("BBL", 1, 2026)
    scale = scenarios.solve(table, 167, 0.25)
    assert scenarios.expected_runs(table, scale, 0.25) == pytest.approx(167)
    with pytest.raises(ValueError):
        scenarios.solve(table, -1, 0.25)
    with pytest.raises(ValueError):
        scenarios.phase_table("unknown", 1, 2026)


def test_trial_mass_and_grade(tmp_path, monkeypatch):
    text = examples().split("-----")[0].strip()
    ctx = synthetic(examples())[0]
    ctx["event_id"] = "unit-test"
    for ev in ctx["evidence"].values():
        ev["source"] = "https://sport.test/fixture"
        if ev["value"] == "mock":
            ev["value"] = "test-confirmed"
    item = shadow.requests.research_plan(text, NOW)["events"][0]
    ctx["evidence"]["fixture"]["value"] = shadow.log.fixture(item, ctx)
    monkeypatch.setattr(shadow.trial, "utc", lambda: NOW)
    path = tmp_path / "private"
    with pytest.raises(ValueError, match="placeholder"):
        shadow.prepare(text, ctx, NOW)
    monkeypatch.setattr(shadow, "evidence_source", lambda row: None)
    blob = shadow.outcomes.load("basketball")
    monkeypatch.setattr(shadow, "model", lambda s, g: (blob, "test"))
    monkeypatch.setattr(shadow, "newest", lambda s, g: (blob, "test"))
    key = shadow.action(path, "freeze", (text, ctx))
    record = shadow.trial.get(path, "forecast", key)
    assert record["decision"] == "PASS"
    assert np.sum(record["forecast"]["distributions"][0]["mass"]) == pytest.approx(1)
    with pytest.raises(ValueError, match="already frozen"):
        shadow.action(path, "freeze", (text, ctx))
    start = shadow.trial.stamp(record["start"])
    now = start + timedelta(hours=4)
    monkeypatch.setattr(shadow.trial, "utc", lambda: now)
    src = {
        "source": "https://sport.test/result",
        "observed": now.isoformat(),
        "published": now.isoformat(),
    }
    grades = [
        {"label": c["label"], "side": c["side"], "grade": "VOID"}
        for c in record["contracts"]
    ]
    result = dict(
        src,
        event_id=ctx["event_id"],
        receipt=key,
        start_evidence=src,
        actual_start=start.isoformat(),
        grades=grades,
    )
    template = shadow.result_template(path, key)
    assert template["receipt"] == key and template["event_id"] == result["event_id"]
    assert template["grades"] == [dict(g, grade="") for g in grades]
    with pytest.raises(ValueError, match="fractional"):
        shadow.score(
            record, dict(result, grades=[dict(r, grade="PUSH") for r in grades]), now
        )
    choices = record["forecast"]["selected"]["pair"]
    winners = [
        dict(r, grade="WIN" if [r["label"], r["side"]] in choices else "LOSS")
        for r in grades
    ]
    scores = shadow.score(record, dict(result, grades=winners), now)
    assert scores["forecast"]["hit"] == 1
    graded = tmp_path / "graded"
    shadow.trial.save(graded, "forecast", record)
    shadow.action(graded, "settle", dict(result, grades=winners))
    report = shadow.monitor(graded)
    assert (
        report["paired_selected"]
        == report["paired_games"]
        == report["paired_weeks"]
        == 1
    )
    assert (
        report["paired_selected_brier_delta"] == report["paired_joint_brier_delta"] == 0
    )
    assert scores["forecast"]["brier"] == pytest.approx(
        (1 - record["forecast"]["selected"]["p"]) ** 2
    )
    with pytest.raises(ValueError):
        shadow.score(record, dict(result, actual_start=NOW.isoformat()), now)
    shadow.action(path, "settle", result)
    assert shadow.monitor(path)["forecast"]["graded"] == 0
    with pytest.raises(ValueError, match="Already settled"):
        shadow.action(path, "settle", result)
    (path / ("forecast-" + key + ".json")).write_text(json.dumps({}))
    with pytest.raises(ValueError, match="digest"):
        shadow.monitor(path)


def test_unverified_cannot_freeze():
    text = examples()
    with pytest.raises(ValueError):
        shadow.prepare(text.split("-----")[0].strip(), synthetic(text)[0], NOW)


def test_blocked_feed_writes_nothing(tmp_path, monkeypatch):
    from ml.pair_lab import nfl

    monkeypatch.setattr(nfl, "ROOT", tmp_path)

    def refuse(url, timeout):
        raise PermissionError("blocked")

    monkeypatch.setattr(nfl.source_access, "fetch_bytes", refuse)
    with pytest.raises(PermissionError, match="blocked"):
        nfl.weekly(download=True)
    assert not list(tmp_path.iterdir())


def test_portable_split_and_scoreless(tmp_path, monkeypatch):
    monkeypatch.setattr(corrected, "STORE", tmp_path)
    domestic, _ = shadow.model("cricket", "Cricket/BBL")
    international, _ = shadow.model("cricket", "Cricket/Men's T20I")
    assert set(domestic["archive"]).isdisjoint(international["archive"])
    assert domestic["weights"] != international["weights"]
    soccer, _ = shadow.model("soccer", "Soccer/Premier League")
    for group in soccer["archive"].values():
        assert any(row[3] == 0 for row in group["paths"])
