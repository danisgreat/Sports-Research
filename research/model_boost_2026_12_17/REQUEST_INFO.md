# Information a request can carry (REQ-v7, 18 December 2026)

For the [calibrated research pair](continuation/README.md), run `python -m ml.boost request.txt --refit` with the local histories installed. The first objective is at least one win across two supplied picks. The output also reports the chance of both winning.

Owner order, 18 December 2026: "build the best prediction model for each sport, and be able to set requirements for all
information to make the predictions". A request in the owner's format (see GAME_REQUEST_TEMPLATE.md and the examples in
ml/tests/test_req_v6_owner_formats.py) may add any of these lines, anywhere after the header. Each is "Key: value".
They never become contracts; `parse_message` puts them in `game["info"]` and each sport's best model reads what it uses.
Each sport's `best/REQUIREMENTS.md` says which keys it needs, which it uses if given, how much each one is worth (measured),
and what happens when one is missing.

| Key | Format | Example |
|---|---|---|
| Price | side, then `@` decimal odds or American odds; several separated by `;` | `Price: Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91` |
| Opening | the opening line/price and when it was posted | `Opening: Over 8.5 @ 1.95 (posted 4 April 2027 10:00 AEDT)` |
| Close | the closing line/price, if known | `Close: Over 9.0 @ 1.87` |
| Bet time | when the bet would be placed | `Bet time: 4 April 2027 18:30 AEDT` |
| Book | bookmaker or exchange | `Book: Pinnacle` |
| Starters / Starting pitchers / Goalies / QB | `Team = player`, `;` between teams | `Starting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet` |
| Out / Injuries | `Team: player, player`, `;` between teams | `Out: Spurs: Victor Wembanyama; Raptors: none` |
| Lineups | `Team: player, player, ...` | `Lineups: Man United: Onana, Dalot, ...` |
| Weather | temperature, wind and direction, rain | `Weather: 12C, wind 15 km/h out to centre` |
| Venue | ground, and `neutral` if so | `Venue: Marvel Stadium (neutral)` |
| Surface / Round / Best of | tennis | `Surface: hard indoor`; `Round: R16`; `Best of: 3` |
| Ranking / Recent matches | tennis: current official ranking, and matches played in the last 7 days | `Ranking: Sinner 1; Medvedev 12`; `Recent matches: Sinner 3; Medvedev 0` |
| Batting first / Toss | cricket | `Batting first: MI Emirates` or `Toss: MI Emirates won the toss and chose to bowl` |
| Pitch / City | cricket: shown on the card, not in the probability / the ground's city | `Pitch: Good for batting, average first innings score 167`; `City: Adelaide` |
| Format | baseball: doubleheader and scheduled innings | `Format: doubleheader, 7 innings` |
| Referee / Umpire | name | `Umpire: Pat Hoberg` |
| Rest | days off before this game, or the date last played | `Rest: Spurs 0 (back-to-back); Raptors 2` or `Rest: Spurs = 2026-12-21` |
| Notes | anything else, ignored by the models | `Notes: heavy rain forecast` |

## What the bookmaker-free route reads (22 December 2026)

`python -m ml.boost request.txt --free` reads the lines above through `ml/boost/context.py` and `ml/boost/facts.py`. Price, Opening, Close, Bet time, Book and Notes never reach a model.
Checked on one example request per sport:

- Cricket: `--live --wait` attempts to fetch the toss, pitch report, ground and line-ups when available; the wait path was tested only in simulation (CRICKET_TOSS_AND_PITCH.md).
- Cricket: with no toss the forecast averages both batting orders. In the example, over 160.5 was 49.9% before the toss, 53.7% batting first and 46.0% chasing.
- Baseball: in the example, over 8.5 was 44.9% with no weather, 55.5% at 32C with a 25 km/h wind blowing out, 39.7% at 5C with the wind blowing in, and 28.3% for a 7-inning game.
- Last game dates come from the schedule table when it is up to date (`python -m ml.boost.schedule RESULTS.csv`). A `Rest:` line overrides it.
- Accepted spellings: `Rest: Spurs 0, Raptors 2`, `Rest: Spurs back-to-back; Raptors 3 days off`, or dates. Temperatures need C or F (`18-24C` is read as 21C). Wind counts only when it blows `out` or `in`.
  Start times may end in `AEDT`, `UTC+11` or `GMT+05:30`. One-day cricket under a general name needs `Format: 50 overs`.

**What is refused or reported, so nothing slips through silently**

- Totals for part of a game ("First Half Combined Total", "First 5 Innings") are refused, except soccer's first-half goals and cricket's overs, which have their own models.
- A side or league with no past results on file gets no number from the `--free` models. Before 22 December some sports used an average side.
- Tennis players need full names. "Uchijima M." fits two active players, so it is refused and both are listed. A name with no past results is refused too, with the likely spelling when there is one.
- Women's, youth, reserve and special games (sevens, esports, masters, alumni) never get the senior men's results. Without results of their own they are refused.
- `NOT UNDERSTOOD, SO NOT USED` lists information lines the reader could not use. `CHECK` lists names and leagues the older models guessed. Read both before using a number.
