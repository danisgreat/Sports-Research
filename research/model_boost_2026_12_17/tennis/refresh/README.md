# Weekly tennis refresh

One command adds new results, serve counts, rankings and players to `free/params`. The fitted parameters are not touched. Run it once a
week from the repository root:

    python research/model_boost_2026_12_17/tennis/refresh/refresh_free.py --dry-run     # look first
    python research/model_boost_2026_12_17/tennis/refresh/refresh_free.py               # write

**Where the shipped files stop.** Training, ratings and saved states end at the owner's cut-off, 22 December 2026, 12:00 AM AEDT
(2026-12-21 13:00 UTC). The lists give days, not times, so the last playing day used is 20 December. A refresh adds later results to the
rating state only, and from then on every forecast says "results known by the refresh of <date>".

**What it covers.** ATP, ATP Challenger and WTA events, from TennisMyLife's year files.

**What it does not cover.** ITF events, WTA 125 events, qualifying outside those files, and team cups. No source whose terms allow
automated use is known. These results stay as shipped, and forecasts of such events name the gap. ITF players' ratings therefore get older every week.

* **Flashscore must not come back.** The first version of this tool read its pages every week. Its terms of use
  (https://www.flashscore.com/terms-of-use/) forbid scraping and automated requests without consent.
* **TennisMyLife's terms** (https://stats.tennismylife.org/tennis-match-database, read 23 December 2026): "Personal, educational and
  non-commercial research use only". Commercial use needs their written permission, and the raw files may not be passed on. If those
  terms change, stop using the command.
* If TennisMyLife refuses or cannot be reached, the command says so, changes nothing and ends with exit code 2.
* Exit code 1: one file was cut off, had other columns or was shorter than last time. It is left out as a whole, and the last complete day of its
  events stays where it was.
* The files give a tournament's start, not the playing day. A result counts as known on the day it was fetched, at the latest 21 days after the
  start (the training rule).
* The facts of the place (games per set at a tournament, a player's own record there, home country) are not moved by the refresh. They fade over
  two and four years, so a few weeks matter little; the next refit brings them up to date.
* Running it twice adds nothing. Two names are one player only with proof (`free/identity.py`, `free/names_checked.csv`).
* Files go through `tools/polite_fetch.py` only (robots.txt, one at a time).

Tests: `python -m pytest -q research/model_boost_2026_12_17/tennis/refresh/tests`

Full rebuild (needs the private table): `free/checks/table_free.py onekey END RESULTS.csv WIKI_PAGES list=CSV ...`, `free/train_free.py feats exact`,
`free/gbm_free.py exact`, `free/train_free.py folds C5 exact 2026`, `free/live_free.py C5 exact` (`state` at the end keeps the fitted parameters). The exact commands and
their order are in the README of `final_training/`.
