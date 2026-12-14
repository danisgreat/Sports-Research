"""Offline challengers for paired outcomes. No writes to live records."""

import hashlib
import json

from ml.sport_models import engine
from ml.sport_models.data import ROOT
from ml.sport_models.forecast import read

RELEASE = ROOT / "research/pair_lab/2026-12-12"
DEFAULT = engine.DEFAULT
try:
    from ml.model_snapshot import SPORT as DEFAULT
except ModuleNotFoundError as exc:
    if exc.name != "ml.model_snapshot":
        raise


def model(sport, folder):
    return read(folder, "t20_phases.json" if sport == "cricket" else sport + ".json")


def fingerprint(blob):
    payload = json.dumps(blob, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()
