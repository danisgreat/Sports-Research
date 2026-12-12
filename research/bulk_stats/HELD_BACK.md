# Tables built but not committed (size)

Built on 12 December 2026 in the twelfth round (extra fields). About 750 MB in 24 files, each file under 37 MB. Not committed so the repository does not grow by another 750 MB without the owner's say. Rebuild commands below (offline, from the raw folders, which are not in git).

| files | size | rebuild |
|---|---|---|
| basketball_r2/data/sdv_mbb_plays_part01..10.csv.gz (13.2 M plays) | 357 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py sdv_mbb_plays |
| basketball_r2/data/sdv_ncaa_mbb_plays_part01..06.csv.gz (17.9 M plays) | 196 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py sdv_ncaa_mbb_plays |
| basketball_r2/data/sdv_ncaa_mbb_shots_part01..02.csv.gz (4.3 M shots) | 49 MB | cd basketball_r2 && python3 -I scripts/extract_sdv.py sdv_ncaa_mbb_shots |
| soccer_r2/data/statsbomb_360_frames_part01..06.csv.gz (8.6 M rows) | 145 MB | cd soccer_r2 && python3 -I scripts/extract_statsbomb.py |

The earlier held-back tables (college football plays, NHL mirror plays, other sportsdataverse tables) were committed on 12 December 2026.
