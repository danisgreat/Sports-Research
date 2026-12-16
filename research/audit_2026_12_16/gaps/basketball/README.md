# Basketball gap recovery

[Status](status.csv) tracks all 19 requested gaps. Nine yielded 1,479 dated finals from 20 September 2014 through 30 November 2026. These are partial samples. No schedule completeness is assumed. The other ten had no eligible boxes in the captured pages, missing pages or rate limits. The German All-Star game was excluded.

[Captured pages](receipts.csv) lists source URLs and SHA-256 hashes. The secondary source is English Wikipedia and its contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The existing basketball template reader extracts team names, quarter scores, final scores and reported leaders. Every retained final reconciles to four quarters plus overtime. If regulation was tied and no overtime split was printed, overtime points are inferred from the published final. This arithmetic check does not independently verify a provider result.

The first and second listed teams populate home and away. A neutral model assumption disables a venue advantage for all rows because venue status was not verified. Team names and country codes follow the source. The 2022 Asian Games basketball event took place in 2023. Undated grids, inconsistent quarter totals, ties, forfeits, invalid scores and duplicate team pairs on a competition date are excluded.

Run `python -m research.audit_2026_12_16.gaps.basketball.build` to rebuild from the private page cache in `~/sports_private_data/audit_20261216/gaps/basketball`. That directory contains matches.csv, boxes.csv and 2,958 team rows in TEAM_GAME_FEATURES_BASKETBALL.csv from the established feature generator. Published leader snippets do not establish complete player lines or minutes, so player usage was left unavailable.

## Reported game leaders

Run `python -m research.audit_2026_12_16.gaps.basketball.leaders` for the [separate player summary](leader_coverage.csv). The script checks each page hash and matches each box uniquely by URL, score pair and the entire leader text. It verifies that matches.csv remains unchanged.

The private leader_observations.csv contains 9,791 named observations across all 1,479 games, including shared leads. The player_game_leaders.csv table groups them into 7,949 game, side and player labels. Of those, 7,910 have one matching Wikipedia target within that box and side. Names and page links do not establish verified identities across games. Only reported scoring leaders have a points-to-team-score ratio. Empty cells mean unobserved. Every observation is postgame, and coverage is biased toward leaders.

The 245 incomplete, ambiguous or unnamed entries are preserved in leader_exceptions.csv. The observation table flags ten published assists entries of 14 or more for source review. The threshold is a screening choice. Source values were preserved, and a flag by itself does not establish an error. Neither leaderboard table should be used as a full roster or a complete player box score.
