# Tables built but not committed (size)

Nothing is held back now. The nine tables held back on 10 December 2026 (about 530 MB, at the owner's choice) were committed on 12 December 2026 at the owner's request, in two pushes (college football and hockey, then basketball). They can still be rebuilt by the scripts below.

| file | size | rebuild |
|---|---|---|
| american_football_r2/data/cfb_plays_part01.csv.gz | 82 MB | cd american_football_r2 && python3 -I scripts/extract_cfbfastr.py |
| american_football_r2/data/cfb_plays_part02.csv.gz | 38 MB | cd american_football_r2 && python3 -I scripts/extract_cfbfastr.py |
| ice_hockey_r2/data/nhl_plays_part01.csv.gz | 82 MB | cd ice_hockey_r2 && python3 -I scripts/extract_nhl_mirror.py |
| ice_hockey_r2/data/nhl_plays_part02.csv.gz | 50 MB | cd ice_hockey_r2 && python3 -I scripts/extract_nhl_mirror.py |
| basketball_r2/data/sdv_nba_plays_part01.csv.gz | 81 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_nba_plays_part02.csv.gz | 45 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_mbb_game_rosters.csv.gz | 59 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_ncaa_mbb_player_box.csv.gz | 49 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
| basketball_r2/data/sdv_mbb_player_box.csv.gz | 44 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py |
