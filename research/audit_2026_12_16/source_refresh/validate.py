"""Match archived contracts to the expanded endpoints and grade predictions afterward."""

import io
import json
import re
from collections import Counter
from functools import lru_cache

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ..improve import joint
from ..improve.train import HERE as OLD
from ..improve.validate_revised import calibrated, select, summarize
from .capture import HERE, PRIVATE, get, read_json
from .forecast import forecast
from .normalize import BEL, CHN, DEN, FRA, KBO, WNBA

SCORE_GROUPS = {BEL, CHN, DEN, FRA, KBO, WNBA}
KEY = ["card", "label", "side"]
GRADES = {"WIN", "LOSS", "PUSH"}


@lru_cache(None)
def actual(name):
    return pd.read_parquet(PRIVATE / f"{name}.parquet")


def wnba_fixture(card):
    a, b = ["PHX" if t == "PHO" else t for t in (card.a, card.b)]
    d = actual("wnba")
    hit = d[d.date.eq(card.date) & d.a.eq(a) & d.b.eq(b)]
    return hit.iloc[0] if len(hit) == 1 else None


def grade(x, side, threshold):
    value = (x - threshold) * (1 if side == "OVER" else -1)
    return "WIN" if value > 0 else "LOSS" if value < 0 else "PUSH"


def expansion():
    ledger = pd.read_csv(OLD / "ledger.csv", keep_default_na=False)
    raw = pd.read_csv(OLD.parent / "actual/history/lines.csv", keep_default_na=False)
    rows = []
    checks = []
    cards = ledger[ledger.group.eq(WNBA) | ledger.card.isin(["P-124", "P-620"])]
    for g in cards.itertuples(index=False):
        if g.status in {"NO_ACTION", "TIMING_HOLD", "NO_CONTRACT"}:
            continue
        lines = raw[raw.card.eq(g.card) & raw.view.eq(g.view)]
        game = wnba_fixture(g) if g.group == WNBA else None
        if g.card == "P-620":
            d = actual("test")
            hit = d[d.date.eq(g.date) & d.a.eq(g.a) & d.b.eq(g.b)]
            if len(hit) == 1:
                game = hit.iloc[0]
        if g.card == "P-124":
            game = pd.Series(
                {"game_id": "ITF-M15-MAANSHAN8-2026-08-28-QF-FERGUSON-JIANG"}
            )
        if game is None:
            continue
        for r in lines.itertuples(index=False):
            t = r.contract.split(" [")[0].strip()
            direction = r.direction
            threshold = float(r.line) if r.line else None
            if g.card == "P-124":
                if t == "Chase Ferguson — Match Winner":
                    metric, value, direction, threshold = "MATCH", 1.0, "OVER", 0.5
                elif t == "Fumin Jiang +5.5 Games":
                    metric, value, direction, threshold = "MARGIN", -3.0, "AWAY", 5.5
                else:
                    continue
            elif direction not in {"OVER", "UNDER"} or threshold is None:
                continue
            elif g.group == WNBA:
                if re.fullmatch(
                    r"(?:combined )?(?:Q1|1st quarter|first quarter)\s+(?:over|under)\s+[\d.]+(?: points)?",
                    t,
                    flags=re.IGNORECASE,
                ):
                    metric = "Q1"
                    value = game.q1_home + game.q1_away
                elif re.fullmatch(
                    r"(?:combined )?(?:1H|H1|1st half|first half)\s+(?:over|under)\s+[\d.]+(?: points)?",
                    t,
                    flags=re.IGNORECASE,
                ):
                    metric = "HALF"
                    value = game.ht_home + game.ht_away
                else:
                    continue
            elif re.fullmatch(
                r"SA 5-over (?:under|over) [\d.]+", t, flags=re.IGNORECASE
            ):
                metric, value = "FIVE", game.five
            elif re.fullmatch(
                r"SA 1st inns (?:under|over) [\d.]+", t, flags=re.IGNORECASE
            ):
                metric, value = "TOTAL", game.total
            else:
                continue
            if metric == "MARGIN":
                value = value if direction == "HOME" else -value
                computed = grade(value, "OVER", -threshold)
            else:
                computed = grade(value, direction, threshold)
            same = computed == r.grade
            checks.append(
                {
                    "card": g.card,
                    "line": t,
                    "label": r.row_id,
                    "game_id": game.game_id,
                    "observed_value": value,
                    "recorded": r.grade,
                    "source_grade": computed,
                    "admitted": same,
                }
            )
            if same:
                rows.append(
                    {
                        "card": g.card,
                        "cohort": "HISTORICAL",
                        "lane": g.lane,
                        "group": g.group,
                        "a": g.a,
                        "b": g.b,
                        "date": g.date,
                        "label": r.row_id,
                        "metric": metric,
                        "side": direction,
                        "line": threshold,
                        "contract": t,
                    }
                )
    p = pd.DataFrame(checks)
    p.to_csv(HERE / "added_line_checks.csv", index=False)
    print(
        "New contract checks",
        p.groupby(["card", "admitted"]).size().to_dict(),
        flush=True,
    )
    return pd.DataFrame(rows)


def fixture_checks():
    independent = pd.read_html(io.BytesIO(get("wnba_independent.html")))[0]
    labels = dict(
        Toronto="TOR",
        Washington="WAS",
        Portland="PDX",
        Indiana="IND",
        Connecticut="CON",
        Atlanta="ATL",
        Minnesota="MIN",
        **{"Golden State": "GSV"},
    )
    other = independent.rename(columns={"Home PTS": "pf", "Away PTS": "pa"})
    other["date"] = pd.to_datetime(
        "2026 " + other.Date, format="%Y %b %d", errors="coerce"
    ).dt.strftime("%Y-%m-%d")
    other["a"], other["b"] = other.Home.map(labels), other.Away.map(labels)
    basin = actual("wnba")
    rows = []
    for iso in ("2026-07-31", "2026-08-06", "2026-08-13", "2026-08-19"):
        sb = read_json(f"espn_{iso}.json")
        assert int(sb["leagues"][0]["season"]["year"]) == 2026
        for r in basin[basin.date.eq(iso)].itertuples():
            did = str(r.game_id).split(":")[1]
            match = [
                e
                for e in sb["events"]
                if e["id"] == did and e["status"]["type"]["completed"]
            ]
            if len(match) != 1:
                continue
            sides = {
                c["homeAway"]: c for c in match[0]["competitions"][0]["competitors"]
            }
            verified = []
            for side, expected in [
                ("home", (r.pf, r.q1_home, r.ht_home)),
                ("away", (r.pa, r.q1_away, r.ht_away)),
            ]:
                c = sides[side]
                q = [int(v["value"]) for v in c["linescores"][:2]]
                verified.append(expected == (int(c["score"]), q[0], sum(q)))
            b = other[other.date.eq(iso) & other.a.eq(r.a) & other.b.eq(r.b)]
            eq = (
                bool(b.pf.eq(r.pf).any() and b.pa.eq(r.pa).any())
                if not b.empty
                else None
            )
            rows.append(
                {
                    "game": r.game_id,
                    "date": iso,
                    "a": r.a,
                    "b": r.b,
                    "espn_quarters_match": all(verified),
                    "independent_final_matches": eq,
                }
            )
    pd.DataFrame(rows).to_csv(HERE / "wnba_corroboration.csv", index=False)
    print(
        "WNBA corroboration",
        Counter(
            (r["espn_quarters_match"], r["independent_final_matches"]) for r in rows
        ),
        flush=True,
    )


def verify_joins():
    d = pd.read_csv(OLD / "resolved.csv", keep_default_na=False)
    history = actual("kbo")
    rows = []
    for g in d[d.group.eq(KBO)].itertuples(index=False):
        same = history[history.date.eq(g.date) & history.a.eq(g.a) & history.b.eq(g.b)]
        reverse = history[
            history.date.eq(g.date) & history.a.eq(g.b) & history.b.eq(g.a)
        ]
        ids = " ".join(same.game_id.astype(str))
        result = (
            "UNIQUE"
            if len(same) == 1
            else "MULTIPLE"
            if len(same) > 1
            else "ORDER_CONFLICT"
            if len(reverse)
            else "DATE_OR_FIXTURE_MISSING"
        )
        rows.append(
            {
                "card": g.card,
                "date": g.date,
                "a": g.a,
                "b": g.b,
                "lookup": result,
                "game_id": ids,
                "archive_key": g.game_id,
            }
        )
    pd.DataFrame(rows).to_csv(HERE / "kbo_fixture_links.csv", index=False)


def forecast_rows(old, lines):
    baseline = pd.read_csv(OLD / "graded_candidates.csv")
    seen = set(baseline.card)
    duplicate_register = pd.read_csv(OLD.parent / "actual/overlap.csv").register
    candidate = lines[~lines.card.isin(duplicate_register)].drop_duplicates(KEY)
    groups = pd.concat(
        [old[old.card.isin(seen | set(candidate.card))][candidate.columns], candidate]
    )
    groups = groups.drop_duplicates(KEY)
    changed = groups[
        groups.group.isin(SCORE_GROUPS) | groups.card.isin(["P-124", "P-620"])
    ]
    variants = []
    for i, (card, q) in enumerate(changed.groupby("card", sort=False)):
        r = q.iloc[0]
        sides = q[["label", "metric", "side", "line", "contract"]].itertuples(
            index=False, name=None
        )
        _a, b = forecast(card, r.cohort, r.lane, r.group, r.a, r.b, r.date, list(sides))
        variants.extend(b)
        if i % 40 == 0:
            print("changed cards replayed", i, flush=True)
    frozen = baseline[~baseline.card.isin(changed.card)].drop(
        columns=[
            "grade1",
            "grade2",
            "both",
            "decisive",
            "settled",
            "available",
            "adjusted",
            "shift",
            "sum",
        ]
    )
    new = pd.concat([frozen, pd.DataFrame(variants)], ignore_index=True)
    assert not new.duplicated(["card", "label1", "side1", "label2", "side2"]).any()
    assert seen <= set(new.card), seen - set(new.card)
    new.to_csv(HERE / "candidates.csv", index=False)
    return new


def run():
    fixture_checks()
    verify_joins()
    old = pd.read_csv(OLD / "sides.csv")
    new = forecast_rows(old, expansion())
    d = joint.grades(new)
    d["available"] = (
        pd.to_datetime(d.date)
        + pd.to_timedelta(
            np.select(
                [d.lane.eq("tennis"), d.group.eq("Cricket/Men's Test")],
                [21, 7],
                default=3,
            ),
            unit="D",
        )
    ).dt.strftime("%Y-%m-%d")
    d, specs = calibrated(d)
    (HERE / "joint.json").write_text(json.dumps(specs, indent=2, sort_keys=True))
    picked = select(d)
    picked.to_csv(HERE / "top_two.csv", index=False)
    prior = pd.read_csv(OLD / "top_two.csv")
    common = picked[picked.card.isin(prior.card)]
    report = summarize(prior, common)
    report.to_csv(HERE / "comparison.csv", index=False)
    new_cards = picked[~picked.card.isin(prior.card)]
    new_cards.to_csv(HERE / "new_pairs.csv", index=False)
    print(report.to_string(index=False))
    print(
        "Expanded",
        len(picked),
        int(picked.decisive.sum()),
        int(picked.both.sum()),
        "new",
        len(new_cards),
        int(new_cards.decisive.sum()),
        int(new_cards.both.sum()),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
