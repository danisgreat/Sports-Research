"""The weekly refresh is closed. Running this file prints why and stops with an error code; nothing is read or written.

The owner set a training cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. No later result may enter the ratings, so there is nothing to roll forward. The refit
of 23 December 2026 (params/retrain_20261223.json) already holds every permitted result up to it. Flashscore and ESPN, which the first version of 23 December used, may not
be read; the permitted sources are nflverse's games.csv (NFL) and Wikipedia (college).
If the owner moves the cutoff: add the new rows to the training table, change CUTOFF and LAST_DAY in swarm_20261223/retrain.py and run `python swarm_20261223/retrain.py final`
(see data/american_football/final_training/README.md)."""
import sys

if __name__ == "__main__":
    sys.exit(__doc__)
