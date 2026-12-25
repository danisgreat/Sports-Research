"""Cricket probabilities for the owner's request format (research only; never fills a live card by itself).

    from predict import predict
    rows = predict(game, contracts)            # game/contracts from ml.one_chat_ops.parse_message / contracts_for

    python research/model_boost_2026_12_17/cricket/predict.py request.txt [--as-of 2026-12-13] [--venue "..."]

Families: TEAM_TOTAL (named side's innings at 20 / 50 overs or all out) and PERIOD (runs at the end of over n of
that innings; The Hundred: n sets of five balls, 25 balls = 5). "p" is the probability that the side wins
CONDITIONAL ON THE NAMED SIDE BATTING FIRST (the batting order is unknown before the toss). Each row also carries
"p_if_chasing" (named side bats second; the full-innings case uses the chase simulation) and "p_pre_toss"
(the average of the two, a coin-toss batting order). Integer lines: "p_push" is separate and p excludes it.

Runs from committed files only (params/model_params.json, params/state.json: ratings as of 15 Dec 2026).
as_of earlier than 16 Dec 2026 needs the private tables (data.py) and rebuilds a leak-free state and model from
rows dated before as_of only.
"""
from __future__ import annotations

import json
import math
import re
import sys
import zlib
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402

CUTOFF = date(2026, 12, 15)
COMP_ALIASES = [
    (r"\bilt20\b|international league t20", "ILT20"), (r"\bipl\b|indian premier", "IPL"),
    (r"\bwpl\b|women'?s premier league", "WPL"), (r"\bwbbl\b|women'?s big bash", "WBBL"),
    (r"\bbbl\b|big bash", "BBL"), (r"\bpsl\b|pakistan super", "PSL"), (r"\bwcpl\b|women'?s caribbean", "WCPL"),
    (r"\bcpl\b|caribbean premier", "CPL"), (r"\bsa20\b", "SA20"), (r"hundred.*women|women.*hundred", "Hundred Women"),
    (r"hundred", "Hundred Men"), (r"blast.*women|women.*blast", "Blast Women"), (r"blast", "T20 Blast"),
    (r"\bmlc\b|major league cricket", "MLC"), (r"\bbpl\b|bangladesh premier", "BPL"), (r"\blpl\b|lanka premier", "LPL"),
    (r"super smash.*women|women.*super smash", "Super Smash Women"), (r"super smash", "Super Smash"),
    (r"\bsmat\b|mushtaq ali", "SMAT"), (r"csa t20|t20 challenge", "CSA T20 Challenge"),
    (r"\bnpl\b|nepal premier", "NPL"), (r"charlotte edwards", "Charlotte Edwards Cup"),
    (r"marsh cup|one-day cup \(aus|australia.*one-day", "Aus One-Day Cup"),
    (r"one-day cup|royal london|metro bank", "Eng One-Day Cup"), (r"heyhoe flint", "RHF Trophy"),
]
# Whole words only: "tour" used to be found inside "tournament", which made a domestic tournament an international (fixed 23 Dec 2026).
INTL = re.compile(r"t20i|t20 international|\bodis?\b|one[- ]day international|world cup|asia cup|\btri[- ]?(?:nations?|series)\b|\bicc\b|"
                  r"champions trophy|\bqualifiers?\b|\btour\b|\bseries\b|\bbilateral\b|\binternationals?\b", re.I)
# A men's competition asked for with women's sides is the women's competition of that name; None = no such results on file.
WOMENS = {"BBL": "WBBL", "IPL": "WPL", "CPL": "WCPL", "Hundred Men": "Hundred Women", "T20 Blast": "Blast Women", "Super Smash": "Super Smash Women",
          "Eng One-Day Cup": "ODM ECB Women's One-Day Cup"}
WOMENS_ONLY = set(WOMENS.values()) | {"Charlotte Edwards Cup", "RHF Trophy"}
# Competitions held under cricsheet's long names, asked for in short: (pattern, 20-over name, 50-over name).
LONG_NAMES = [
    (r"\binter[- ]?provincial\b", "T20 Cricket Ireland Inter-Provincial Twenty20 Trophy", "ODM Cricket Ireland Inter-Provincial Limited Over Cup"),
    (r"\bmajor clubs?\b", "T20 Major Clubs T20 Tournament", "ODM Major Clubs Limited Over Tournament"),
    (r"european t20 premier", "T20 European T20 Premier League", None),
]


@lru_cache(maxsize=1)
def committed():
    params = json.loads((HERE / "params" / "model_params.json").read_text())
    state = json.loads((HERE / "params" / "state.json").read_text())
    return params, state


def resolve_comp(game: dict, n_overs: int, state: dict):
    name = game.get("competition", "")
    low = name.lower()
    teams = f"{game.get('home', '')} {game.get('away', '')}".lower()
    female = bool(re.search(r"\bwomen|\bwbbl\b|\bwpl\b|\bwcpl\b|\bfemale", low + " " + teams))
    fmt = "ODI" if n_overs == 50 else "T20"
    for pat, key in COMP_ALIASES:
        if re.search(pat, low):
            if key.startswith("Hundred"):
                fmt = "HUN"
            if key in ("WBBL", "WPL", "WCPL", "Hundred Women", "Blast Women", "Super Smash Women"):
                female = True
            if key in ("Aus One-Day Cup", "Eng One-Day Cup", "RHF Trophy"):
                fmt = "ODI"
            if key in WOMENS_ONLY:
                female = True
            if female and key not in WOMENS_ONLY:                # until 23 Dec 2026 the women's One-Day Cup got the men's scoring level
                if key not in WOMENS:
                    return name, fmt, "female", False, f"competition {name!r} not in the history; the Women's {fmt} family level is the prior"
                key = WOMENS[key]
            return key, fmt, "female" if female else "male", False, f"competition {key}"
    if not female:
        for pat, t20, odm in LONG_NAMES:
            key = odm if n_overs == 50 else t20
            if key and re.search(pat, low):
                return key, fmt, "male", False, f"competition {key}"
    sex = "Women's" if female else "Men's"
    if INTL.search(low) or not low:
        key = f"{sex} {'ODI' if fmt == 'ODI' else 'T20I'}"
        return key, fmt, "female" if female else "male", True, f"competition read as {key}"
    # Unknown league: the format+gender family level stands in.
    return name, fmt, "female" if female else "male", False, (
        f"competition {name!r} not in the history; the {sex} {fmt} family level is the prior")


def _norm(s: str) -> list[str]:
    s = re.sub(r"\b(women|womens|men|mens|w|xi)\b|\(.*?\)", " ", s.lower())
    return re.findall(r"[a-z0-9]+", s)


def resolve_team(name: str, fmt: str, gender: str, state: dict):
    """Exact / renamed / word-subset match against the teams the state knows in this format and gender."""
    fmtc = "T20" if fmt == "HUN" else fmt
    known = {k.split("|")[0] for k in state["team"] if k.endswith(f"|{fmtc}|{gender}")}
    canon = M.canon(name.strip())
    if canon in known:
        return canon, ""
    words = _norm(name)
    exact = [k for k in known if _norm(k) == words]
    if len(exact) == 1:
        return exact[0], ""
    sub = [k for k in known if words and all(w in _norm(k) for w in words)]
    if len(sub) == 1:
        return sub[0], f"{name!r} read as {sub[0]!r}"
    return name.strip(), f"team {name!r} unknown in this format; competition-level prior for that side"


def named_side(row: dict, game: dict) -> str:
    """The side a contract's line names (same rule as ml.one_chat_ops._side)."""
    m = re.search(r"^(?P<team>.+?)\s+1st Innings", row.get("request_excerpt", ""), re.I)
    words = re.findall(r"[a-z0-9]+", (m["team"] if m else "").lower())
    hits = [s for s in ("home", "away") if words and all(w in re.findall(r"[a-z0-9]+", game[s].lower()) for w in words)]
    if len(hits) == 1:
        return game[hits[0]]
    tag = re.sub(r"^FIRST_INNINGS_|_OVER_\d+$", "", row.get("period", "")).replace("_", " ").lower()
    hits = [s for s in ("home", "away") if tag and all(w in game[s].lower() for w in tag.split())]
    if len(hits) == 1:
        return game[hits[0]]
    raise ValueError(f"cannot tell which side {row.get('request_excerpt')!r} names")


def period_key(fmt: str, n: int, targets: dict):
    if fmt == "ODI":
        key = f"ODI_o{n}"
        if key in targets:
            return key, n, ""
        near = min((int(k.split("_o")[1]) for k in targets if k.startswith("ODI_o")), key=lambda k: abs(k - n))
        return f"ODI_o{near}", near, f"over {n} not modelled; over {near} scaled by {n}/{near}"
    if fmt == "HUN":
        return "T20_p", 5, "" if n == 5 else f"Hundred early runs are modelled at 25 balls; {n} sets of five scaled"
    if n == 6:
        return "T20_p", 6, ""
    key = f"T20_o{n}"
    if key in targets:
        return key, n, ""
    near = min((int(k.split("_o")[1]) for k in targets if k.startswith("T20_o")), key=lambda k: abs(k - n))
    return f"T20_o{near}", near, f"over {n} not modelled; over {near} scaled by {n}/{near}"


def _leakfree(as_of: date):
    """State from rows dated before as_of and the walk-forward models of as_of's year (private files)."""
    import pandas as pd

    from validate import PRIV
    inn = pd.read_parquet(PRIV / "innings.parquet")
    pl = pd.read_parquet(PRIV / "players.parquet")
    inn = inn[inn.date < pd.Timestamp(as_of)]
    _, state, _ = M.build_table(inn, pl[pl.date < pd.Timestamp(as_of)])
    params, _ = committed()
    dists = json.loads((PRIV / "wf_dists.json").read_text())
    targets = {}
    for key in params["targets"]:
        f = PRIV / "wf_models" / f"{key}_{as_of.year}.json"
        if not f.exists():
            raise FileNotFoundError(f"no walk-forward model for {key} in {as_of.year}")
        m = json.loads(f.read_text())[params["chosen"][key]]
        m["dist"] = dists[key][str(as_of.year)]
        targets[key] = m
    return {"targets": targets, "chase": params["chase"]}, json.loads(json.dumps(state)), \
        str(inn.date.max().date())


def predict(game: dict, contracts: list[dict], as_of: str | None = None, venue: str = "", city: str = "",
            draws: int = 20000) -> list[dict]:
    when = date.fromisoformat(str(game.get("scheduled_start", ""))[:10]) if game.get("scheduled_start") else None
    notes = []
    if as_of and date.fromisoformat(as_of) <= CUTOFF + timedelta(days=1):
        params, state, through = _leakfree(date.fromisoformat(as_of))
        notes.append(f"state rebuilt from innings before {as_of} (last {through}); {as_of[:4]} walk-forward model")
    else:
        params, state = committed()
        through = str(CUTOFF)
        if when and when <= CUTOFF:
            notes.append("warning: committed ratings run to 15 Dec 2026, after this game; pass as_of for a replay")
    targets = params["targets"]
    day = (when or CUTOFF + timedelta(days=1)).toordinal()
    out = []
    for row in contracts:
        r = dict(row)
        if r["family"] not in ("TEAM_TOTAL", "PERIOD"):
            r.update(p=None, basis=f"family {r['family']} is not modelled for cricket")
            out.append(r)
            continue
        n_total = 50 if "50_OVERS" in r.get("endpoint", "") or game.get("overs") == 50 or re.search(r"\bodi\b|one[- ]day|50[- ]over", str(game.get("competition", "")), re.I) else 20
        if r["family"] == "PERIOD":
            n = int(re.search(r"OVER_(\d+)", r["period"]).group(1))
        comp, fmt, gender, intl, cnote = resolve_comp(game, n_total, state)
        named = named_side(r, game)
        other = game["away"] if named == game["home"] else game["home"]
        bat, n1 = resolve_team(named, fmt, gender, state)
        bowl, n2 = resolve_team(other, fmt, gender, state)
        g = dict(fmt=fmt, gender=gender, comp=comp, bat=bat, bowl=bowl, venue=venue or game.get("venue", ""),
                 city=city or game.get("city", ""), day=day, intl=intl)
        x1 = np.array(M.features(state, g) + [0.0], float)
        x2 = x1.copy()
        x2[-1] = 1.0
        g_rev = dict(g, bat=bowl, bowl=bat)
        xr = np.array(M.features(state, g_rev) + [0.0], float)
        line = float(r["line"])
        if r["family"] == "TEAM_TOTAL":
            key = "ODI_total" if fmt == "ODI" else "T20_total"
            m = targets[key]
            ncol = len(m["cols"])
            mu1 = float(M.predict_mean(m, x1[None, :ncol])[0])
            po, pu = M.prob_over(m["dist"], [mu1], line)
            po, pu = float(po[0]), float(pu[0])
            # named side chases: simulate against the other side's first innings
            mu_t = float(M.predict_mean(m, xr[None, :ncol])[0])
            import simulate as S
            ch = params["chase"]["ODI" if fmt == "ODI" else "T20"]
            # the same draws for both sides of one line (seeded by the game and the line, reproducible)
            rng = np.random.default_rng(zlib.crc32(f"{game.get('home')}|{game.get('away')}|{through}|{bat}|{line}".encode()))
            sims = S.chase_draws(np.array([mu_t]), np.array([mu1]), m["dist"], ch["shift"], ch["rho"],
                                 np.asarray(ch["overshoot"]), draws, rng)[0]
            co, cu = float((sims > line).mean()), float((sims == line).mean())
            desc = (f"{bat} first innings mean {mu1:.1f} if batting first; chasing: median {np.median(sims):.0f}"
                    f" (other side batting first mean {mu_t:.1f})")
        else:
            key, nk, snote = period_key(fmt, n, targets)
            m = targets[key]
            ncol = len(m["cols"])
            scale = n / nk if nk != n else 1.0
            mu1 = float(M.predict_mean(m, x1[None, :ncol])[0]) * scale
            mu2 = float(M.predict_mean(m, x2[None, :ncol])[0]) * scale
            po, pu = M.prob_over(m["dist"], [mu1], line)
            co, cu = M.prob_over(m["dist"], [mu2], line)
            po, pu, co, cu = float(po[0]), float(pu[0]), float(co[0]), float(cu[0])
            unit = "balls" if fmt == "HUN" else "overs"
            desc = f"{bat} runs after {n * 5 if fmt == 'HUN' else n} {unit}: mean {mu1:.1f} batting first, {mu2:.1f} chasing"
            if snote:
                notes.append(snote)
        if r["side"] == "OVER":
            p, pc = po, co
        else:
            p, pc = 1 - po - pu, 1 - co - cu
        integer = line == int(line)
        r.update(batting_side="home" if named == game["home"] else "away", p=round(p, 4), p_push=round(pu, 4) if integer else 0.0, p_if_chasing=round(pc, 4),
                 p_push_if_chasing=round(cu, 4) if integer else 0.0, p_pre_toss=round(0.5 * (p + pc), 4),
                 basis="; ".join(x for x in [f"conditional on {bat} batting first", desc, cnote, n1, n2,
                                              f"ratings through {through}", *notes] if x))
        out.append(r)
    return out


def main(argv=None):
    import argparse

    sys.path.insert(0, str(HERE.parents[2]))
    from ml.one_chat_ops import contracts_for, parse_message, split_messages
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--as-of")
    ap.add_argument("--venue", default="")
    a = ap.parse_args(argv)
    text = Path(a.request).read_text(encoding="utf8")
    for msg in split_messages(text):
        game = parse_message(msg)
        if game["sport"] != "Cricket":
            continue
        for r in predict(game, contracts_for(game), a.as_of, venue=a.venue):
            print(f"{r['label']} {r['side']:5} {r['line']:>6}  p={r['p']}  chasing={r['p_if_chasing']}  "
                  f"pre-toss={r['p_pre_toss']}  | {r['basis']}")


if __name__ == "__main__":
    main()
