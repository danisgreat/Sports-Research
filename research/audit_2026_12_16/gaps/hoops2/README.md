# Additional basketball coverage

[Status](status.csv) reports 7,477 dated games across eight of ten targeted competitions. [Source receipts](receipts.csv) identify the Flashscore HTML results pages by SHA-256. Only the results embedded on the page were processed, so the archive overrepresents late-season matches and playoffs. The absence of a row does not indicate a cancelled game.

The parser requires a final result, four quarter scores and a non-tied final score. For overtime it also requires tied regulation and both overtime totals. The sums must reconcile on both sides. Games are deduplicated by provider identifier. This checks internal consistency only. Team labels are provider names and may vary by season.

The Champions League sample is confined to September qualification rounds 1 and 2. The January winners-stage play-ins, LKL All Stars and promotion or relegation fixtures are excluded. The international friendly sample excludes identified junior, university, mixed club and split-squad listings. Friendlies and Champions League qualifying fixtures use a neutral model assumption. Other games use provider side order. Dates use league time zones for domestic games, Mexico City time for LNBP and UTC for international fixtures. Calendar year supplies the grouping for historical team features. No player box data is in this feed.

Run `python -m research.audit_2026_12_16.gaps.hoops2.build` against the private cache in `~/sports_private_data/audit_20261216/gaps/hoops2`. The resulting matches.csv, boxes.csv and TEAM_GAME_FEATURES_BASKETBALL.csv are research inputs.

