# Player statistics by year (derived tables)

Built on 12 December 2026 at the owner's request: individual player statistics, year by year, for the players in the extracted leagues, calendar years 2021 to 9 December 2026.

**Method.** One row per player x competition x calendar year x team (a mid-year transfer gives two rows), with the source's own season label kept and, for basketball, hockey and baseball, a `stage` column (regular season, playoffs). Only counting statistics that the source records per game are summed, plus games played. Ratios, percentages, ratings, rankings, per-game averages, odds, prices, salaries and fantasy values are never summed or stored. Players are matched within one source only (by the source's own player id, or by name within team where the source has no id); there is no merging of the same person across sources, so a player in two sources has rows in both. Every table carries its source and, where a mirror is used, a `workaround` label. Matches dated after 2026-12-09 are excluded.

**Sports and folders.** `soccer/` (12 source tables), `basketball/` (9), `hockey/` and `baseball/` (one table per source), `american_football/`, `tennis/`, `afl/`, `rugby_league/`, `cricket/`, `rugby_union/`. Each folder has its own README (columns, rules, every discrepancy), `data/coverage_by_competition_year.csv`, check logs, and the builder and verifier scripts (rebuild: `python3 -I scripts/<build script>` then the verify script, from the raw-extract folders, which are not in git).

**Checks.** Summed player values were compared with team totals or final scores per competition-year; 20 random rows per table were recomputed independently from the game-level rows (all passed, with each folder's log stating the exact count); coverage per competition-year is listed. Differences are recorded as found, not smoothed.

**Coverage gaps.** Leagues with no per-player data are listed in each folder's coverage table (for example La Liga and Serie A before 2025 in soccer, B.League and FIBA in basketball, AHL, KHL and Czech Extraliga in hockey, CPBL in baseball, AFLW and VFL in AFL, UFL in American football). Some sources are partial and say so (Super League, CFL 2021-25 survivors only, Fox NFL 2022, FotMob from February 2025).

**Model values.** FotMob and StatsBomb expected-goals sums in the soccer tables are source-printed per-match values, flagged in the soccer README; they can be dropped.
