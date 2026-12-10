# Tables built but not committed (size)

Held back on 10 December 2026 at the owner's choice (commit all but the biggest). They exist on the build container and are rebuilt by the scripts named.

| file | size | rebuild |
|---|---|---|
| american_football_r2/data/cfb_plays_part01.csv.gz | 82 MB | cd american_football_r2 && python3 -I scripts/extract_cfbfastr.py |
| american_football_r2/data/cfb_plays_part02.csv.gz | 39 MB | cd american_football_r2 && python3 -I scripts/extract_cfbfastr.py |
| ice_hockey_r2/data/nhl_plays_part01.csv.gz | 82 MB | cd ice_hockey_r2 && python3 -I scripts/extract_nhl_mirror.py |
| ice_hockey_r2/data/nhl_plays_part02.csv.gz | 50 MB | cd ice_hockey_r2 && python3 -I scripts/extract_nhl_mirror.py |
| basketball_r2/data/sdv_nba_plays_part01.csv.gz | 82 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_nba_plays_part02.csv.gz | 46 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_mbb_game_rosters.csv.gz | 60 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_ncaa_mbb_player_box.csv.gz | 49 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_mbb_player_box.csv.gz | 44 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
