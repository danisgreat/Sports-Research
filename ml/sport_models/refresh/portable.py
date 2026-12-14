"""Verify published model tables without reading any private source files."""

from ml import model_snapshot
from ml.pair_lab.history import LANES
from . import ROOT
from .fit import NAMES

FOLDER = ROOT / "research/training_releases/models_2026_12_14/sport"
PUBLIC = set(LANES) - {"afl"}


def read(sport):
    if sport not in PUBLIC:
        raise ValueError("This fit requires local private data")
    blob = model_snapshot.read(FOLDER, sport)
    if "inputs" in blob or blob["sport"] != sport or tuple(blob["components"]) != NAMES:
        raise ValueError("Unexpected published fit")
    return blob


def verify():
    if set(model_snapshot.inventory(FOLDER)) != PUBLIC:
        raise ValueError("Incomplete portable model inventory")
    for sport in PUBLIC:
        read(sport)
    return model_snapshot.verify(FOLDER)


if __name__ == "__main__":
    print(verify())
