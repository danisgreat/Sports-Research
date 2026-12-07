# Basketball report links (tag: basketball), 6 Dec 2026
Files: data/links_basketball.csv, data/games_basketball.csv (status found / no_report_found / not_attempted), COVERAGE_basketball.csv,
data/verification_basketball.csv, data/done_games_basketball.txt, scripts/build_frame_basketball.py, add_basketball.py, finalize_basketball.py, nbl_news_fetch.py, raw/nbl_news_meta.csv.
Resume: rows with status not_attempted in games_basketball.csv; skip ids in done_games_basketball.txt; append with `python3 scripts/add_basketball.py` (pipe lines gid|rank|outlet|headline|url|pubdate|flag), then run scripts/finalize_basketball.py.
Grid-only leagues (France, Italy, Spain, Turkey) have no game date in the source table (wiki_grid_results.csv has only grid_no); ids are synthetic: grid_<competition>_2026-27_<grid_no>_<home>_<away>.
