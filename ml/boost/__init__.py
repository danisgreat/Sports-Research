"""BOOST-v1 (owner order, 17 December 2026): one entry point to the per-sport models of research/model_boost_2026_12_17.

`python -m ml.boost <request.txt>` reads the owner's request format (one or many games, split on "Upcoming ..."), parses each
game with ml.one_chat_ops (the same parser `one-chat prepare` uses), and asks that sport's model for a probability for both
sides of every supplied line. Research only: nothing here registers, seals, ranks or changes a card.
"""

import contextlib
import importlib.util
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


def model(sport: str):
    """The sport's predict module, loaded from its folder (each folder's predict.py finds its own params)."""
    folder = FOLDER.get(sport)
    if folder is None:
        raise KeyError(f"no model for {sport!r}")
    if folder not in _loaded:
        # New candidate files must be chosen explicitly. A later market model
        # appearing on disk must never change the price-independent route.
        path = MODELS / folder / "predict.py"
        if not path.is_file():
            raise FileNotFoundError(f"no model file in {MODELS / folder}")
        spec = importlib.util.spec_from_file_location(f"boost_{folder}_predict", path)
        mod = importlib.util.module_from_spec(spec)
        with _folder(path.parent):
            spec.loader.exec_module(mod)
        _loaded[folder] = mod
    return _loaded[folder]


def predict_message(
    text: str,
    as_of: str | None = None,
    *,
    refit: bool = False,
    trained: bool = False,
    reviewed: bool = False,
    specific: bool = False,
) -> list[dict]:
    """One result per game: the parsed game, and each contract row with p (or the refusal)."""
    from ml.boost.context import CHECKLIST, prepare
    from ml.one_chat_ops import contracts_for, parse_message, split_messages

    if (reviewed and (refit or trained)) or (
        specific and (refit or trained or reviewed)
    ):
        raise ValueError("Choose one research model")
    out = []
    for msg in split_messages(text):
        head = msg.strip().splitlines()[0]
        try:
            game = parse_message(msg)
            prepared, missing, used = prepare(game)
            contracts = contracts_for(game, mark_supplied=True)
            day = date.fromisoformat(game["scheduled_start"][:10])
            if as_of is not None:
                day = min(day, date.fromisoformat(as_of))
            # Never use a post-event state to fill a historical request.
            replay = day.isoformat() if day <= date(2026, 12, 15) else None
            pair = None
            route = "base"
            if refit or trained or reviewed or specific:
                from research.model_boost_2026_12_17.continuation.forecast import (
                    predict,
                )

                rows, pair = predict(
                    prepared,
                    contracts,
                    as_of,
                    trained=trained,
                    reviewed=reviewed,
                    specific=specific,
                )
                route = (
                    "specific"
                    if specific
                    else "reviewed"
                    if reviewed
                    else "trained"
                    if trained
                    else "refit"
                )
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
                        from research.model_boost_2026_12_17.continuation.forecast import (
                            predict,
                        )

                        rows, pair = predict(prepared, contracts, as_of)
                        route = "refit_replay"
                        used = [
                            k for k in used if k in {"surface", "best_of", "neutral"}
                        ]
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
                    "context_fields": used,
                    "manual_checks": list(CHECKLIST[game["sport"]][1]),
                }
            )
        except Exception as exc:  # noqa: BLE001 - isolate errors per request
            out.append(
                {
                    "request": head,
                    "game": None,
                    "rows": [],
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
    return out
