"""BOOST-v1 (owner order, 17 December 2026): one entry point to the per-sport models of research/model_boost_2026_12_17.

`python -m ml.boost <request.txt>` reads the owner's request format (one or many games, split on "Upcoming ..."), parses each
game with ml.one_chat_ops (the same parser `one-chat prepare` uses), and asks that sport's model for a probability for both
sides of every supplied line. Research only: nothing here registers, seals, ranks or changes a card.
"""

import contextlib
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "research" / "model_boost_2026_12_17"
FOLDER = {
    "Basketball": "basketball", "Soccer": "soccer", "Cricket": "cricket", "Tennis": "tennis", "Ice Hockey": "ice_hockey",
    "Baseball": "baseball", "American Football": "american_football", "Rugby League": "rugby_league",
    "Rugby Union": "rugby_union", "Australian Rules": "australian_rules",
}
_loaded = {}


@contextlib.contextmanager
def _folder(path: Path):
    """Each sport folder has its own model.py, data.py ...: put that folder first on the path and keep each folder's
    modules apart, so one sport's `model` is never reused by another."""
    local = {p.stem for p in path.glob("*.py")} | {p.name for p in path.iterdir() if p.is_dir()}
    saved = {k: sys.modules.pop(k) for k in list(sys.modules) if k.split(".")[0] in local}
    own = _modules.setdefault(str(path), {})
    sys.modules.update(own)
    sys.path.insert(0, str(path))
    try:
        yield
    finally:
        sys.path.remove(str(path))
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
        path = MODELS / folder / "predict.py"
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing")
        spec = importlib.util.spec_from_file_location(f"boost_{folder}_predict", path)
        mod = importlib.util.module_from_spec(spec)
        with _folder(path.parent):
            spec.loader.exec_module(mod)
        _loaded[folder] = mod
    return _loaded[folder]


def predict_message(text: str, as_of: str | None = None) -> list[dict]:
    """One result per game: the parsed game, and each contract row with p (or the refusal)."""
    from ml.one_chat_ops import PrepareError, contracts_for, parse_message, split_messages

    out = []
    for msg in split_messages(text):
        head = msg.strip().splitlines()[0]
        try:
            game = parse_message(msg)
            mod = model(game["sport"])
            with _folder(MODELS / FOLDER[game["sport"]]):
                rows = mod.predict(game, contracts_for(game), as_of=as_of)
            out.append(dict(request=head, game=game, rows=rows, error=""))
        except Exception as exc:  # one game's failure never stops the others; the reason is printed
            out.append(dict(request=head, game=None, rows=[], error=f"{type(exc).__name__}: {exc}"))
    return out
