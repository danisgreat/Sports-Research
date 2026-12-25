"""BOOST-v1 (owner order, 17 December 2026): one entry point to the per-sport models of research/model_boost_2026_12_17.

`python -m ml.boost <request.txt>` reads the owner's request format (one or many games, split on "Upcoming ..."), parses each
game with ml.one_chat_ops (the same parser `one-chat prepare` uses), and asks that sport's model for a probability for both
sides of every supplied line. Research only: nothing here registers, seals, ranks or changes a card.
"""

import contextlib
import importlib.util
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "research" / "model_boost_2026_12_17"
FOLDER = {
    "Basketball": "basketball",
    "Soccer": "soccer",
    "Cricket": "cricket",
    "Tennis": "tennis",
    "Ice Hockey": "ice_hockey",
    "Baseball": "baseball",
    "American Football": "american_football",
    "Rugby League": "rugby_league",
    "Rugby Union": "rugby_union",
    "Australian Rules": "australian_rules",
}
_loaded = {}


@contextlib.contextmanager
def _folder(path: Path):
    """Each sport folder has its own model.py, data.py ...: put that folder first on the path and keep each folder's
    modules apart, so one sport's `model` is never reused by another."""
    # A best/ or market/ model imports its sport's own predict.py, model.py ...: clear every module name of the whole
    # sport folder (and its subfolders), not only of the folder the file sits in.
    sport = path if path.parent == MODELS else path.parent
    dirs = [sport] + [d for d in sport.iterdir() if d.is_dir()]
    local = {p.stem for d in dirs for p in d.glob("*.py")} | {d.name for d in dirs}
    saved = {
        k: sys.modules.pop(k) for k in list(sys.modules) if k.split(".")[0] in local
    }
    own = _modules.setdefault(str(sport), {})
    sys.modules.update(own)
    previous_path = sys.path.copy()
    sys.path.insert(0, str(path))
    try:
        yield
    finally:
        sys.path[:] = previous_path
        for k in list(sys.modules):
            if k.split(".")[0] in local:
                own[k] = sys.modules.pop(k)
        sys.modules.update(saved)


_modules = {}


FILES = {"base": "predict.py", "free": "free/predict_free.py"}
# Ice hockey serves its free model through a wrapper that adds the leagues fitted on 23 December 2026.
FILE_FOR = {("ice_hockey", "free"): "free/predict_leagues.py"}


def model(sport: str, route: str = "base"):
    """The sport's predict module, loaded from its folder (each folder's predict.py finds its own params)."""
    folder = FOLDER.get(sport)
    if folder is None:
        raise KeyError(f"no model for {sport!r}")
    key = folder if route == "base" else f"{folder}/{route}"
    if key not in _loaded:
        # New candidate files must be chosen explicitly. A later market model
        # appearing on disk must never change the price-independent route.
        path = MODELS / folder / FILE_FOR.get((folder, route), FILES[route])
        if not path.is_file():
            raise FileNotFoundError(f"no {route} model file in {MODELS / folder}")
        spec = importlib.util.spec_from_file_location(f"boost_{folder}_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        with _folder(path.parent):
            spec.loader.exec_module(mod)
        _loaded[key] = mod
    return _loaded[key]


def _unread(game, prepared):
    """Information lines a model of this sport could use but that could not be understood, so a slip never passes silently."""
    from ml.boost.facts import facts

    sport, known = game["sport"], {**prepared, **facts(game)}
    gives = {
        "rest": ("home_last_played", "away_last_played", "home_rest_days", "away_rest_days"),
        "starting pitchers": ("home_starter", "away_starter") if sport == "Baseball" else (),
        "starters": ("home_starter", "away_starter") if sport == "Baseball" else (),
        "toss": ("toss_winner",) if sport == "Cricket" else (),
        "batting first": ("batting_first",) if sport == "Cricket" else (),
        "pitch": ("pitch",) if sport == "Cricket" else (),
        "pitch report": ("pitch",) if sport == "Cricket" else (),
        "format": ("scheduled_innings", "doubleheader") if sport == "Baseball" else (),
        "weather": ("temp_f", "wind_out_mph", "wind_in_mph", "roof_closed") if sport == "Baseball" else (),
        "surface": ("surface",) if sport == "Tennis" else (),
        "round": ("round",) if sport == "Tennis" else (),
        "best of": ("best_of",) if sport == "Tennis" else (),
        "ranking": ("home_rank", "away_rank") if sport == "Tennis" else (),
        "recent matches": ("home_matches_7d", "away_matches_7d") if sport == "Tennis" else (),
    }
    out = []
    for key, lines in (game.get("info") or {}).items():
        fields = gives.get(key, ())
        if fields and not any(known.get(f) is not None for f in fields):
            out += [f"{key.capitalize()}: {v}" for v in lines]
        elif key in ("qb", "qbs", "goalies", "out", "injuries", "lineups", "lineup", "weather") and not fields and key not in (known.get("info") or {}):
            out += [f"{key.capitalize()}: {v}" for v in lines]
    return out


def _still_to_check(game):
    """The sport's hand checks, less what the request already answers (cricket: the toss and the line-ups)."""
    from ml.boost.context import CHECKLIST
    from ml.boost.facts import facts

    checks = list(CHECKLIST[game["sport"]][1])
    if game["sport"] == "Cricket":
        known, info = facts(game), {k for k, v in (game.get("info") or {}).items() if v}
        done = {"toss", "batting first"} if known.get("toss_winner") or known.get("batting_first") else set()
        done |= {"lineups"} if info & {"lineups", "lineup"} else set()
        checks = [c for c in checks if c not in done] + ([] if known.get("pitch") else ["pitch report"])
    return checks


def _batting_order(rows, known):
    """The 17 Dec cricket model answers "if the named side bats first" and "if it chases". Serve the one that applies; the average before the toss."""
    first = known.get("batting_first")
    if not first and known.get("toss_winner"):
        won = known["toss_winner"]
        first = won if known["toss_decision"] == "bat" else "away" if won == "home" else "home"
    out = []
    for r in rows:
        if r.get("p") in (None, "") or "p_if_chasing" not in r:
            out.append(r)
            continue
        named = str(r.get("batting_side") or "")
        r = dict(r, p_if_first=r["p"], p_push_if_first=r.get("p_push", 0.0))
        if first and named:
            chases = named != first
            r["p"] = r["p_if_chasing"] if chases else r["p"]
            r["p_push"] = r.get("p_push_if_chasing", 0.0) if chases else r.get("p_push", 0.0)
            how = f"named side bats {'second' if chases else 'first'} (given)"
        else:
            r["p"], r["p_push"] = r["p_pre_toss"], 0.5 * (r.get("p_push", 0.0) + r.get("p_push_if_chasing", 0.0))
            how = "batting order unknown: average of batting first and chasing"
        r["basis"] = how + "; " + re.sub(r"^conditional on .*? batting first; ", "", str(r.get("basis", "")))
        out.append(r)
    return out


def predict_message(
    text: str,
    as_of: str | None = None,
    *,
    refit: bool = False,
    trained: bool = False,
    reviewed: bool = False,
    free: bool = False,
    raw_pairs: bool = False,
) -> list[dict]:
    """One result per game: the parsed game, and each contract row with p (or the refusal)."""
    from ml.boost import kinds, schedule
    from ml.boost.context import prepare
    from ml.boost.facts import facts
    from ml.one_chat_ops import contracts_for, parse_message, split_messages

    if raw_pairs and not free:
        raise ValueError("Raw pair ranking requires the free research model")
    if sum((reviewed, refit, trained, free)) > 1:
        raise ValueError("Choose one research model")
    out = []
    for msg in split_messages(text):
        head = msg.strip().splitlines()[0]
        try:
            game = parse_message(msg)
            prepared, missing, used = prepare(game)
            contracts = contracts_for(game, mark_supplied=True)
            competition, kind = kinds.mark(game["sport"], prepared.get("competition") or game["competition"], game["home"], game["away"])
            kinds.check(game["sport"], game["competition"], kind, "free" if free else "base")
            if free:
                prepared["competition"] = competition          # with the plain words "Women", "U19" or "Reserves" where the name lacks them
            # The owner writes AEDT; results are filed by the league's own date. One start time, in the league's zone, for every model.
            prepared["scheduled_start"] = schedule.local_start(prepared) or prepared["scheduled_start"]
            day = date.fromisoformat(prepared["scheduled_start"][:10])
            unread = _unread(game, prepared)
            prepared, travel = schedule.fill(prepared, as_of)
            if as_of is not None:
                day = min(day, date.fromisoformat(as_of))
            # Never use a post-event state to fill a historical request.
            replay = day.isoformat() if day <= date(2026, 12, 15) else None
            pair = None
            route = "base"
            if game["sport"] == "Cricket" and (any("SCHEDULED_50_OVERS" in str(c.get("endpoint")) for c in contracts) or facts(game).get("overs") == 50):
                prepared["overs"] = 50  # a competition name does not always say it is a one-day game
            elif game["sport"] == "Cricket" and all(c["family"] == "PERIOD" for c in contracts) and not re.search(r"t20|twenty|hundred|\d+[- ]over|league|bash|blast|smash", competition, re.I):
                missing.append("format (T20 assumed; write 'Format: 50 overs' for a one-day game)")
            if free:
                from ml.boost import pairs

                route = "free"
                known = facts(game)
                prepared = {**prepared, **known}
                used = used + [k for k in known if k not in used]
                mod = model(game["sport"], "free")
                with _folder(Path(mod.__file__).parent):
                    rows = mod.predict(prepared, contracts, as_of=replay)
                    shared = mod.joint(prepared, as_of=replay) if hasattr(mod, "joint") else None
                record_allowed = day >= date.fromisoformat(pairs.RECORD["use_from"])
                for row in rows:
                    if record_allowed and row.get("p") is not None and row["family"] != "WINNER":
                        row["p_record"] = float(pairs.shrink(row["p"] / max(1 - (row.get("p_push") or 0), 1e-9)))
                best = pairs.best_pair(prepared, rows, shared, count=len(rows) ** 2,
                                       raw=raw_pairs, allow_record=record_allowed)
                pair = best[0] if best and (raw_pairs or record_allowed) else None
            elif refit or trained or reviewed:
                from research.model_boost_2026_12_17.continuation.forecast import (
                    predict,
                )

                rows, pair = predict(
                    prepared, contracts, as_of, trained=trained, reviewed=reviewed
                )
                route = "reviewed" if reviewed else "trained" if trained else "refit"
                used = [k for k in used if k in {"surface", "best_of", "neutral"}]
            else:
                mod = model(game["sport"])
                with _folder(Path(mod.__file__).parent):
                    try:
                        rows = mod.predict(prepared, contracts, as_of=replay)
                    except (FileNotFoundError, ValueError) as exc:
                        if not replay or (
                            not isinstance(exc, FileNotFoundError)
                            and "private" not in str(exc)
                        ):
                            raise
                        try:
                            from research.model_boost_2026_12_17.continuation.forecast import (
                                predict,
                            )
                        except ImportError:
                            raise kinds.Refused(
                                "this game was played on or before 15 December 2026. Replaying it needs the private results tables and the "
                                "continuation folder, which are not in this copy. --free can replay basketball, NHL, MLB and rugby union without them"
                            ) from None

                        rows, pair = predict(prepared, contracts, as_of)
                        route = "refit_replay"
                        used = [
                            k for k in used if k in {"surface", "best_of", "neutral"}
                        ]
            if route == "base" and game["sport"] == "Cricket":
                rows = _batting_order(rows, facts(game))
                used = used + [k for k in ("batting_first", "toss_winner") if k in facts(game)]
            if route == "base":
                kinds.check(game["sport"], game["competition"], kind, route, rows)
            for row in rows:
                row["info_missing"] = sorted(
                    set(missing + list(row.get("info_missing", ())))
                )
            out.append(
                {
                    "request": head,
                    "game": game,
                    "rows": rows,
                    "error": "",
                    "model": route,
                    "joint_pair": pair,
                    **({"legal_pairs": best, "record_available": record_allowed,
                        "pair_ranking": "raw" if raw_pairs else "record" if record_allowed else "unavailable"} if free else {}),
                    "context_fields": used,
                    "manual_checks": _still_to_check(game),
                    "pitch": facts(game).get("pitch") if game["sport"] == "Cricket" else None,
                    "travel": travel,
                    "unread": unread,
                }
            )
        except Exception as exc:  # noqa: BLE001 - isolate errors per request
            out.append(
                {
                    "request": head,
                    "game": None,
                    "rows": [],
                    "error": str(exc) if isinstance(exc, kinds.Refused) else f"{type(exc).__name__}: {exc}",
                }
            )
    return out
