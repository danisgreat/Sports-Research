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
| Batting first / Toss | cricket | `Batting first: MI Emirates` |
| Referee / Umpire | name | `Umpire: Pat Hoberg` |
| Rest | days of rest or travel notes | `Rest: Spurs 0 (back-to-back); Raptors 2` |
| Notes | anything else, ignored by the models | `Notes: heavy rain forecast` |
