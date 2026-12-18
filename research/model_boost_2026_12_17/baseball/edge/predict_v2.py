"""Baseball predictions v2 = the 17 Dec model (../predict.py) x a pre-game conditions factor for MLB.

    from predict_v2 import predict
    rows = predict(game, contracts, as_of=None)

Same signature and output as ../predict.py. For MLB games the two regulation run means are multiplied by
exp(b0 + x.b), a Poisson GLM fitted on 2011-2025 MLB runs (walk-forward residual of the 17 Dec model; see
REPORT_EDGE.md). Every input is OPTIONAL; a missing input takes its 2011-2025 average, so with no extra keys v2
equals v1 up to a ~1% level shift. Optional `game` keys (all pre-game knowable):
    temp_f             forecast temperature at first pitch, Fahrenheit (ignored when roof closed)
    wind_out_mph       wind speed blowing OUT toward the outfield (to centre 1.0, to left/right 0.7 weight)
    wind_in_mph        wind speed blowing IN from the outfield (same weighting)
    roof_closed        True for a dome or a closed retractable roof
    night              True for a night game
    umpire_effect_runs home-plate umpire's shrunk runs-per-game above expectation (0 if unknown)
    home_bullpen_outs_3d / away_bullpen_outs_3d   relief outs recorded by that team in the previous 3 days
    home_bullpen_outs_1d / away_bullpen_outs_1d   relief outs yesterday
    home_bullpen_b2b / away_bullpen_b2b           relievers who pitched on each of the previous two days
Bookmaker lines are never an input. Other competitions are passed through unchanged.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import model  # noqa: E402
import predict as P1  # noqa: E402

PARAMS = json.loads((HERE / "params_v2.json").read_text(encoding="utf8"))


def _f(game, key, default):
    v = game.get(key)
    try:
        return float(v) if v is not None and str(v).strip() != "" else default
    except (TypeError, ValueError):
        return default


def factor(game: dict, side: str):
    """Multiplier on the batting side's mean ('h' home batting, 'a' away batting) and a note."""
    m, b = PARAMS["means"], PARAMS["coef"]
    opp = "away" if side == "h" else "home"
    dome = 1.0 if str(game.get("roof_closed", "")).lower() in ("1", "true", "yes") else (
        0.0 if game.get("roof_closed") is not None else m["dome"])
    temp = (_f(game, "temp_f", 72 + 10 * m["temp"]) - 72) / 10
    if dome == 1.0:
        temp, wo, wi = 0.0, 0.0, 0.0
    else:
        wo = _f(game, "wind_out_mph", 10 * m["wind_out"]) / 10
        wi = _f(game, "wind_in_mph", 10 * m["wind_in"]) / 10
    night = 1.0 if str(game.get("night", "")).lower() in ("1", "true", "yes") else (
        0.0 if game.get("night") is not None else m["night"])
    x = {"temp": temp, "wind_out": wo, "wind_in": wi, "dome": dome, "night": night,
         "ump": _f(game, "umpire_effect_runs", 0.0) / 8.8,
         "opp_pen3": _f(game, f"{opp}_bullpen_outs_3d", 27 * m["opp_pen3"]) / 27,
         "opp_pen1": _f(game, f"{opp}_bullpen_outs_1d", 27 * m["opp_pen1"]) / 27,
         "opp_b2b": _f(game, f"{opp}_bullpen_b2b", 3 * m["opp_b2b"]) / 3}
    eta = b["intercept"] + sum(b[k] * v for k, v in x.items())
    return math.exp(eta)


def joint(game, as_of=None):
    comp, lh, la, dd, notes = P1.means(game, as_of)
    note = "v2 conditions factor: none (not MLB)"
    if comp == "MLB":
        fh, fa = factor(game, "h"), factor(game, "a")
        lh, la = lh * fh, la * fa
        given = [k for k in ("temp_f", "wind_out_mph", "wind_in_mph", "roof_closed", "night", "umpire_effect_runs",
                             "home_bullpen_outs_3d", "away_bullpen_outs_3d") if game.get(k) is not None]
        note = f"v2 conditions factor home x{fh:.3f} away x{fa:.3f} (inputs: {', '.join(given) or 'averages only'})"
    dp = model.DistParams(size=float(dd["size"]) if dd["size"] is not None else np.inf, s2=dd["s2"],
                          tie_keep=dd["tie_keep"], x_home=dd["x_home"], x_beta=dd.get("x_beta", 0.9),
                          extras=np.asarray(dd["extras"]),
                          w_margin=None if dd.get("w_margin") is None else np.asarray(dd["w_margin"]),
                          w_total=None if dd.get("w_total") is None else np.asarray(dd["w_total"]))
    J = model.joint_final(np.array([lh]), np.array([la]), dp)[0]
    return comp, lh, la, J, notes + [note]


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    orig = P1.joint
    try:
        P1.joint = joint  # reuse v1's contract pricing with the v2 joint distribution
        return P1.predict(game, contracts, as_of)
    finally:
        P1.joint = orig
