"""Competition and sport references for requests outside a fitted league."""

import hashlib
import json
from datetime import date

import numpy as np
import pytest

from ml.sport_models import lines, prior, shadow
from ml.sport_models.refresh.verify import NOW, examples, synthetic


def test_similar_competition_is_not_an_exact_fit():
    groups = {"Basketball/EuroLeague", "Basketball/NBA"}
    for name in ("EuroLeague Women", "NBA G League", "NBA Preseason"):
        assert lines.competition("Basketball", name, groups) == "Basketball/" + name


def test_hockey_shorthand_preserves_supplied_sides():
    text = """Upcoming Ice Hockey Game: LAV Rocket vs TOR Marlies, AHL,
Estimated Game Time Start: 16 December 2026, 10:00 AM AEDT
(including OT)
Rocket -0.5/ML
Marlies -0.5/ML
Combined Total: Over/Under 5.5 Goals"""
    item = shadow.requests.research_plan(text, NOW)["events"][0]
    assert item["request"] == text and "shootout" in item["warning"]
    assert [r["request_excerpt"] for r in item["contracts"][:2]] == ["Rocket -0.5/ML", "Marlies -0.5/ML"]
    assert all(r["family"] == "WINNER" for r in item["contracts"][:2])


def table(root, path, rows):
    file = root / path
    file.parent.mkdir(parents=True)
    file.write_text(rows, encoding="utf-8")
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    (root / "SHA256.json").write_text(json.dumps({path: digest}))
    return file


def test_verified_local_paths_take_precedence(tmp_path, monkeypatch):
    monkeypatch.setattr(prior, "TABLES", tmp_path)
    text = examples().split("-----")[0].strip().replace("Australia NBL", "Japan B League Premier")
    text = text.replace("36ers -2.5", "(Including OT)\n36ers -2.5")
    item = shadow.requests.research_plan(text, NOW)["events"][0]
    assert item["request"] == text
    assert {c["endpoint"] for c in item["contracts"]} == {"FULL_GAME_INCL_OT"}
    rows = "competition,date,game_id,home_pts,away_pts\n" + "".join(
        f"Basketball/B.LEAGUE PREMIER,2026-12-15,{i},90,{80 + i % 20}\n" for i in range(100)
    )
    rows += "Basketball/B.LEAGUE PREMIER,2026-12-16,new,101,82\nBasketball/B1 League,2026-12-13,old,95,70\n"
    file = table(tmp_path, "basketball/GAMES.csv", rows)
    (result,) = lines.run(text, NOW)
    e = result["estimate"]
    assert e["reference_groups"] == {"Basketball/B.LEAGUE PREMIER": 95}
    assert "COMPETITION_PRIOR" in lines.render(result) and e["decision"] == "PASS"
    assert np.sum(e["distributions"][0]["mass"]) == pytest.approx(1)
    file.write_text(rows + "tamper")
    with pytest.raises(ValueError, match="digest"):
        prior.local_history("Basketball/Japan B League Premier", "basketball", date(2026, 12, 18))


def test_j1_only_complete_regulation_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(prior, "TABLES", tmp_path)
    rows = "competition,date,match_id,status,went_extra_time,ft_home,ft_away,ht_home,ht_away\n" + "".join(
        f"Soccer/J1 League,2026-12-13,{i},PLAYED,N,2,1,1,0\n" for i in range(80)
    )
    rows += "Soccer/J1 League,2026-12-13,81,PLAYED,N,1,1,,\nSoccer/J1 League,2026-12-13,82,PLAYED,Y,1,1,0,1\n"
    table(tmp_path, "soccer/MATCHES.csv", rows)
    info, pool, w = prior.local_history("Soccer/Japan J-League", "soccer", date(2026, 12, 16))
    assert info["reference_groups"] == {"Soccer/J1 League": 80}
    assert w @ pool.values == pytest.approx([1, 3])


def test_unseen_group_preserves_identity_and_cutoff(monkeypatch, tmp_path):
    monkeypatch.setattr(prior, "TABLES", tmp_path / "absent")
    text = examples().replace("Australia NBL", "New League")
    ctx = synthetic(text)[0]
    ctx.update(group="Basketball/New League", event_id="unit-test")
    block = text.split("-----")[0].strip()
    item = shadow.requests.research_plan(block, NOW)["events"][0]
    for ev in ctx["evidence"].values():
        ev["source"] = "https://sport.test/fixture"
        if ev["value"] == "mock":
            ev["value"] = "test-confirmed"
    ctx["evidence"]["fixture"]["value"] = shadow.log.fixture(item, ctx)
    with pytest.raises(ValueError, match="placeholder"):
        shadow.prepare(block, ctx, NOW)
    monkeypatch.setattr(shadow, "evidence_source", lambda row: None)
    record = shadow.prepare(block, ctx, NOW)
    out = record["forecast"]
    assert out["method"] == "SPORT_PRIOR" and "previous" not in record
    assert out["group"] == ctx["group"] and out["last_group_game"] is None
    assert "Basketball/WNBA" not in out["reference_groups"]
    assert np.sum(out["distributions"][0]["mass"]) == pytest.approx(1)
    earlier = block.replace("18 December", "12 December")
    assert "backdated" in lines.run(earlier, NOW)[0]["error"]


def test_unseen_t20_keeps_stopped_chase():
    block = examples().split("-----")[2].strip().replace("ILT20", "New T20 League")
    (result,) = lines.run(block, NOW)
    out = result["estimate"]
    assert out["batting_order"] == "unknown" and out["method"] == "SPORT_PRIOR"
    assert all(not key.endswith("T20I") for key in out["reference_groups"])
    assert np.sum(out["distributions"][0]["mass"]) == pytest.approx(1)


def test_j1_three_correlated_markets(tmp_path, monkeypatch):
    monkeypatch.setattr(prior,"TABLES",tmp_path)
    rows="competition,date,match_id,status,went_extra_time,ft_home,ft_away,ht_home,ht_away,corners_home,corners_away\n"
    for i in range(80):
        rows+=f"Soccer/J1 League,2026-12-13,{i},PLAYED,N,{3*(i%2)},0,{i%2},0,{12*(i%2)},0\n"
    rows+="Soccer/J1 League,2026-12-13,81,PLAYED,N,0,0,0,0,,\n"
    table(tmp_path,"soccer/MATCHES.csv",rows)
    text="""Upcoming Soccer/Football Game: Gamba Osaka vs Kashiwa Reysol, Japan J-League,
Estimated Game Time Start: 16 December 2026, 9:00 PM AEDT
Combined First Half Goals: Over/Under 0.5 Goals;
Combined Total Goals: Over/Under 2.5 Goals;
Combined Total Corners: Over/Under 10.5 Corners;"""
    result,=lines.run(text,NOW)
    est=result["estimate"]
    assert est["history_games"] == 80
    assert len(est["sides"])==6 and not est["unavailable"]
    assert len(est["distributions"])==len(est["pairs"])==3
    for pair in est["distributions"]:
        assert np.allclose(pair["mass"],np.diag([0.5,0,0.5]))
