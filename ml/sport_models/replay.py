"""Replay actual supplied lines from the December 6 intake. No synthetic line substitution."""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import cricket as cr
from .engine import DEFAULT, distribution, fit, predict
from .forecast import effect, read, summarize

INTAKE = cr.ROOT / "research/one_chat/intake/2026-12-06-1"
LEAGUES = {
    "NBA": "Basketball/NBA",
    "NBA Cup group stage": "Basketball/NBA",
    "Australia NBL": "Basketball/NBL",
    "NCAAB": "Basketball/NCAA Division I Men",
    "NHL": "Ice Hockey/NHL",
    "NHL Regular Season": "Ice Hockey/NHL",
    "Swedish Hockey League": "Ice Hockey/SHL",
    "Finland SM Liiga": "Ice Hockey/Liiga",
    "Germany Bundesliga 1": "Soccer/Bundesliga",
    "English Premier League": "Soccer/Premier League",
}
ALIASES = {
    "Indiana Pacers": "IND",
    "Houston Rockets": "HOU",
    "Oklahoma City Thunder": "OKC",
    "Atlanta Hawks": "ATL",
    "New Orleans Pelicans": "NOP",
    "Detroit Pistons": "DET",
    "Los Angeles Lakers": "LAL",
    "Utah Jazz": "UTA",
    "Cleveland Cavaliers": "CLE",
    "Miami Heat": "MIA",
    "COL Avalanche": "COL",
    "MTL Canadiens": "MTL",
    "Montreal Canadiens": "MTL",
    "Tampa Bay Lightning": "TBL",
    "POR Trail Blazers": "POR",
    "SA Spurs": "SAS",
    "NY Knicks": "NYK",
    "MIA Heat": "MIA",
    "CHA Hornets": "CHA",
    "BKN Nets": "BKN",
    "PHI Flyers": "PHI",
    "NY Islanders": "NYI",
    "MIL Bucks": "MIL",
    "OKC Thunder": "OKC",
    "HOU Rockets": "HOU",
    "PHI 76ers": "PHI",
    "VAN Canucks": "VAN",
    "BUF Sabres": "BUF",
    "DAL Mavericks": "DAL",
    "CGY Flames": "CGY",
    "WAS Capitals": "WSH",
    "Djurgardens IF": "Djurgårdens IF",
    "Timra IK": "Timrå IK",
    "IF Bjorkloven": "IF Björklöven",
    "Lulea HF": "Luleå HF",
    "Augsburg": "FC Augsburg",
    "Cologne": "1. FC Köln",
    "Bayer Leverkusen": "Bayer 04 Leverkusen",
    "Borussia M'gladbach": "Borussia Mönchengladbach",
    "RB leipzig": "RB Leipzig",
    "Mainz": "1. FSV Mainz 05",
    "TSG Hoffenheim": "TSG 1899 Hoffenheim",
    "Union Berlin": "1. FC Union Berlin",
    "Hamburg": "Hamburger SV",
    "Assat": "Ässät",
    "Kalpa": "KalPa",
    "Man United": "Manchester United FC",
    "Coventry": "Coventry City FC",
}
# First-innings identities reconciled to local Cricsheet match IDs. The toss was often unverified.
MATCHES = {
    "20261118DA6D9F6251746B979F5895FA-G0013": "1543971",
    "20261120-495CEEB69E9540938CF6A7DAA7B546B4-G0007": "1543975",
    "MINI202611257E4F4FBD-G0003": "1543976",
    "MINI202611257E4F4FBD-G0008": "1528708",
    "202612019C4D7FA214524DB2-G0007": "1528710",
}


def supplied_scores(pool, query, probabilities, contracts, grades, signs):
    """Score the same supplied label pairs under both models, including pushes."""
    from itertools import combinations

    from ml.pair_lab.predict import signed

    original = pool.components(query)[0][0]
    available = {}
    for contract in contracts:
        key = contract["label"], contract["side"]
        if key not in signs or key[0] in available:
            continue
        try:
            driver, values = signed(pool.sport, contract, pool)
        except (TypeError, ValueError):
            continue
        outcome = int(np.sign(signs[key])) + 1
        if grades.get(key) != {("LOSS", "PUSH", "WIN")[outcome]}:
            continue
        available[key[0]] = (driver, np.sign(values).astype(int) + 1, outcome)
    loss = []
    for (left, a, actual_a), (right, b, actual_b) in combinations(available.values(), 2):
        if left == right:
            continue
        observed = np.eye(9)[3 * actual_a + actual_b]
        loss.append([
            float(np.sum((np.bincount(3 * a + b, weights=w, minlength=9) - observed) ** 2))
            for w in (original, probabilities)
        ])
    if not loss:
        return {"supplied_pairs": 0}
    baseline, challenger = np.mean(loss, axis=0)
    return {"supplied_pairs": len(loss), "release_brier": baseline, "conditional_brier": challenger}


def phase_history(folder):
    d, x, ok, _, y = cr.observations(cr.CUTOFF)
    method = read(folder, "t20_report.json")["chosen"]
    if method == "venue":
        x = np.column_stack([x, cr.context(d, y)[0][:, :5]])
    q = np.full_like(y, np.nan)
    for year in range(2023, 2027):
        before = ok & (d.date < str(year)).to_numpy()
        test = ok & d.date.str.startswith(str(year)).to_numpy()
        q[test] = predict(fit("cricket", x[before], y[before]), x[test])
    return d, np.column_stack([q, y])


def run(folder=DEFAULT, *, weighted=False, conditional=False, audit=None, recover=False):
    from . import weighting

    if audit is not None and not conditional:
        raise ValueError("A policy audit needs the conditional model")
    if weighted and conditional:
        raise ValueError("Select one replay model")
    if conditional:
        from ml.pair_lab import model
        from ml.pair_lab.conditional import ConditionalPool
        from ml.pair_lab.predict import t20_rows
        from ml.pair_lab.scenarios import weights_for

        coefficients = {s: weights_for(s, model(s, folder))
                        for s in ("basketball", "soccer", "ice_hockey", "cricket")}

    cards = pd.read_csv(INTAKE / "CARDS.csv")
    lines = pd.read_csv(INTAKE / "PICKS.csv", keep_default_na=False)
    facts = pd.read_csv(INTAKE / "FACTS.csv")
    outcomes = pd.concat([pd.read_csv(f) for f in (INTAKE.parent.parent / "outcomes").glob("*/OUTCOMES.csv")])
    history = {
        s: pd.read_csv(folder / (s + "_history.csv.gz")) for s in ("basketball", "soccer", "ice_hockey")
    }
    with threadpool_limits(1):
        cricket, paths = phase_history(folder)
    results = []
    for card in cards.itertuples(index=False):
        key = card.card_key
        record = {
            "card_key": key,
            "sport": card.sport,
            "status": "UNSUPPORTED_COMPETITION",
        }
        results.append(record)
        p = lines[lines.card_key.eq(key)].copy()
        s = card.sport.lower().replace(" ", "_")
        if s == "cricket":
            record["status"] = "NO_HISTORY_MATCH"
            if key not in MATCHES:
                continue
            ix = cricket.index[cricket.game_id.eq(MATCHES[key])].item()
            g = cricket.loc[ix]
            if g.date != card.scheduled_start[:10] or not np.isfinite(paths[ix]).all():
                continue
            f = facts[
                (facts.card_key == key)
                & (facts.field == "batting_first")
                & (facts.value == "YES")
                & (facts.status == "OBSERVED")
            ]
            record["toss"] = "observed" if len(f) == 1 else "conditional"
            # Reviewed period bindings for these five requests only.
            overs = p[p.side.eq("OVER")].set_index("label").line.astype(float)
            assert set(overs.index) == {"L1", "L2"}
            base = (cricket.competition == g.competition) & (cricket.date < "2026") & np.isfinite(paths[:, 0])
            if conditional:
                pool = ConditionalPool(s, paths[base])
                query = paths[ix, :4]
                probabilities = pool.predict(query, coefficients[s])
                contracts = t20_rows(overs["L2"], overs["L1"], ("L2", "L1"))
                early, full = (pool.values - [overs["L2"], overs["L1"]]).T
                directions = {"over": 1, "under": -1}
                joint = {
                    f"{a}/{b}": float(probabilities[(early * x > 0) & (full * y > 0)].sum())
                    for a, x in directions.items() for b, y in directions.items()
                }
                result = {"best_pair": max(joint, key=joint.get), "both_win_6_then_20": joint}
            elif weighted:
                if read(folder, "t20_report.json")["chosen"] != "form":
                    raise ValueError("Sampling fit is for the T20 form model only")
                result = weighting.t20_pair(
                    paths[base],
                    paths[ix, :4],
                    overs["L2"],
                    overs["L1"],
                    weighting.settings(s, cr.CUTOFF),
                )
            else:
                result = cr.pair(paths[base], paths[ix, :4], overs["L2"], overs["L1"])
            early, full = result["best_pair"].upper().split("/")
            choice = [("L2", early), ("L1", full)]
            prob = max(result["both_win_6_then_20"].values())
            signs = {
                (r.label, r.side): ((g.u if r.label == "L2" else g.v) - float(r.line))
                * (1 if r.side == "OVER" else -1)
                for r in p.itertuples()
            }
        else:
            if card.competition not in LEAGUES:
                continue
            comp = LEAGUES[card.competition]
            d = history[s]
            a, b = [ALIASES.get(k, k) for k in [card.home, card.away]]
            if recover and comp == "Basketball/NCAA Division I Men" and a == "USC Upstate":
                a = "South Carolina Upstate"
            day = datetime.fromisoformat(card.scheduled_start)
            if comp != "Basketball/NBL":
                day -= timedelta(hours=16 if comp.endswith(("/NBA", "/NHL", "Men")) else 10)
            m = d[(d.competition == comp) & (d.a == a) & (d.b == b) & (d.date == str(day.date()))]
            if len(m) != 1:
                record["status"] = "NO_UNIQUE_HISTORY_MATCH"
                continue
            g = m.iloc[0]
            old = d[(d.competition == comp) & (d.date < "2026")]
            if len(old) < 80:
                record["status"] = "INSUFFICIENT_HISTORY"
                continue
            archive = old[["pred_u", "pred_v", "u", "v", "y"]].to_numpy(float)
            if conditional:
                pool = ConditionalPool(s, archive)
                values = pool.paths
                query = [g.pred_u, g.pred_v]
                probabilities = pool.predict(query, coefficients[s])
                w = probabilities
            elif weighted:
                values, w = weighting.distribution(
                    s, archive, [g.pred_u, g.pred_v], weighting.settings(s, cr.CUTOFF)
                )
            else:
                values, w = distribution(s, archive, [g.pred_u, g.pred_v])
            p["period"] = np.where(p.family.eq("PERIOD") & (s == "soccer"), "FIRST_HALF", "")
            contracts = p.to_dict("records")
            result = summarize(s, values, w, contracts)
            if not result["best"]:
                record["status"] = "NO_PAIR"
                continue
            choice = [
                (result["rows"][i]["label"], result["rows"][i]["side"]) for i in result["best"]["indices"]
            ]
            prob = result["best"]["both_win"]
            signs = {}
            for r in contracts:
                try:
                    signs[r["label"], r["side"]] = effect(s, r, np.array([[g.u, g.v, g.y]]))[1][0]
                except ValueError:
                    continue
        record.update(event=g.game_id, model_pair=str(choice), p_both=prob)
        original = list(
            p.loc[p["rank"].isin(["1", "2"]), ["label", "side"]].itertuples(index=False, name=None)
        )
        grades = outcomes[outcomes.card_key.eq(key)].groupby(["label", "side"]).grade.agg(set).to_dict()
        if conditional:
            record.update(supplied_scores(pool, query, probabilities, contracts, grades, signs))

        def wins(pair, signs=signs, grades=grades):
            if len(pair) != 2 or len({x[0] for x in pair}) < 2:
                return None
            for k in pair:
                if k not in signs or grades.get(k) != (
                    {"WIN"} if signs[k] > 0 else {"LOSS"} if signs[k] < 0 else {"PUSH"}
                ):
                    return None
            return int(sum(signs[k] > 0 for k in pair))

        record["model_wins"] = wins(choice)
        if audit is not None:
            audit(card, g, pool, query, coefficients[s], contracts, grades, signs, record)
        record["original_wins"] = wins(original)
        record["status"] = "GRADED" if record["model_wins"] is not None else "GRADE_MISSING_OR_CONFLICT"
    return pd.DataFrame(results)
