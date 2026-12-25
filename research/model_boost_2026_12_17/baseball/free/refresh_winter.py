"""The weekly refresh of the winter leagues is closed. Running this file prints why and stops with an error code; nothing is read or written.

Until 23 December 2026 it read results from MLB's Stats API. That service allows only individual, non-commercial, non-bulk use, and MLB's terms forbid automated
collection. Flashscore, the KBO's site and ESPN are closed to us too. So no permitted source of winter-league results is left, and the training cutoff set by the owner
(22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z) admits no later game anyway. If the owner supplies results from a permitted source and moves the cutoff: add them to
the training table (data/baseball/final_training/README.md) and run `python swarm_20261223/retrain.py final`."""
import sys

if __name__ == "__main__":
    sys.exit(__doc__)
