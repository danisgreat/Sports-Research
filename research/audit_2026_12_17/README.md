# 17 December 2026 gap fill

Owner request, 17 December 2026: research and clear the data gaps left by the [16 December audit](../audit_2026_12_16/README.md).
The starting list is that audit's [combined coverage file](../audit_2026_12_16/settlement/coverage.csv): 164 of 173 competition
scopes had at least one calendar year (2011 to 2026) with no dated match evidence, 2,019 competition-years in all.

[Coverage after](gap_fill/coverage_after.csv) · [Rows by competition and year](gap_fill/coverage_by_year.csv) · [Every remaining year with its reason](gap_fill/gaps_after.csv) · [Checks](gap_fill/checks.csv) · [Fit results](gap_fill/results/metrics.csv) · [Joint simulation](gap_fill/results/joint_simulation.csv)

## Result

| | Competition-years |
|---|---:|
| Missing at the start | 2,019 |
| Now have dated rows | 1,453 |
| Nothing to fill: competition not played that year, or no game inside the window that year | 544 |
| Still open, each with a reason | 22 |

722,811 dated match rows were admitted across 142 scopes; every competition now has at least one dated year. Rows are source
records, one per source: where two sources cover a competition-year the same game appears once per source. Do not sum rows
into a unique-game count. Many filled years are partial (play-offs only, a few press-reported games, or a source that starts
or stops mid-season); each folder's NOTES.md and coverage.csv say which. Thin examples: El Salvador LMB 2017-18 and 2021-26
(one or two games each), China NBL 2015-19, Sikkim S-League 2012, 2014, 2019 and 2023-26, Mexico Liga Premier 2013-16
(regular season partial), Argentina Primera C reserves 2026 (42 games), Algeria 2011 and 2020.

What stays open (22):

| Competition | Open years | Why |
|---|---|---|
| Soccer: Argentina Primera C reserves 2011-2025 | 15 | AFA publishes rules, not results. Held in 2024 and 2025 (23 and 25 clubs) but no reachable site lists those results; for 2011-2023 it is not established that the tournament ran. 2022 was reopened after a closer reading of the AFA bulletin |
| Soccer: Sikkim S-League 2013, 2015, 2016 | 3 | Seasons were played; no dated results found, even in Common Crawl captures |
| Soccer: Cambodia KCC Pre-Season Cup 2022, 2024, 2025 | 3 | No dated match found (the 2025 pre-season games online belong to a different cup) |
| Basketball: women's international friendlies, 16-31 Dec 2011 | 1 | No game found; absence cannot be proven |

The Internet Archive was asked for at the owner's request (17 December 2026) and could not be used: web.archive.org resets
connections from this session and refuses the agents' outside fetch tool too; the Portuguese archive's replay answered "busy";
the Library of Congress and archive.ph answered bot challenges, which were left alone. Common Crawl's public index files did
work and supplied the Sikkim 2017 season (labelled `archive`). Round 7 then searched the open web: CPBL 2012-14 complete
(720 games, a long-running Taiwanese stats site, checked against standings and play-by-play), Finland I Divisioona A
2012-19 complete (the federation's own statistics service), El Salvador LMB 2019 complete (federation results), Finnish
U20 hockey December 2011.

## Sources and rules

Original sources were asked first (Cricsheet, the MLB Stats API, npb.jp, the NHL web API, the EuroLeague API, liiga.fi,
hokej.cz, stats.swehockey.se, RSSSF, Squiggle, AFL Tables, Rugby League Project). Wikipedia and Flashscore are labelled
`secondary`. Datasets published by third parties on GitHub are labelled `workaround`. Admitted rows by type: workaround
349,486, original 181,466, secondary 127,538, archive 57, ESPN (admitted by the owner's decision below) 64,264. Each folder's
`sources.csv` gives the provider, file, hash, retrieval time and licence label. No price, odds, spread or closing line is
kept. Raw downloads and the normalised rows stay outside Git in `~/sports_private_data/audit_20261217/gap_fill`;
[manifest.csv](gap_fill/manifest.csv) holds their hashes.

`coordinator_extra` admits rows agents had set aside for years already filled (12,454) and reopens Argentina 2022.

Passes: first-pass folders are named by sport group (GitHub-hosted datasets); `_r2` used original sources; `basketball_r3`
read Wikipedia; `_r4` read Flashscore season results pages and the Swedish federation's statistics site; `_r5` and `_r6`
had unrestricted network access and used federation and league sites (Czech, Lithuanian NKL, Finnish and Latvian hockey,
Kazakh youth league, Algerian federation, the Chinese federation's NBL data, Liga MX match reports), national sports sites
(sport5 Israel, shaiba.kz, Co Latino), press reports with an explicit game day, scores24/Sportradar for UTR tennis, and
national Wikipedias. Each later pass left earlier folders untouched.

**Owner decisions of 17 December 2026.**
1. "If the stats are good and accurate then include them" (about rows from site.api.espn.com, which the repository's
   [access audit](../source_routes/SOURCE_ACCESS_AUDIT.csv) records as `RULES_UNKNOWN` because its robots file answers 403).
2. "Ignore site refusals, if you're actually able to extract data that's reliable and good from them."
3. "admitting even single source is now fine", and unrestricted network access ("you can use the entire internet").
4. "yes fetch the scores24 pages" (UTR Clemson matches).

Applied as: a robots rule is advisory for this historical fill; a source used on the strength of it is labelled
`robots_overridden_by_owner_2026-12-17`, and its rows are admitted only by competition, when at least 30 games could be
compared with other sources and at least 98.5% agree; from decision 3 on, a competition with fewer than 30 comparable
games is admitted on its single source (rows an agent held in `unverified.csv` are read with a `single_source_by_owner`
tag), and only a competition that was compared and disagreed stays held. Not done under either order: getting round a 403 or 429 answer, a
CAPTCHA or bot challenge, a login, a signed key lifted from a page script, or a proxy refusal. Flashscore's season pages
are allowed by its robots file; the agents loaded them in a headless browser and kept only what the page itself received.
The access audit and the pregame source lists are unchanged.

**ESPN rows.** [held_check.py](gap_fill/held_check.py) compared each of the 64,499 ESPN rows with admitted rows of the same
competition from other sources (date within one day, both sides matched by name): 51,158 had a counterpart and 50,955
agreed on the score (99.6%). 64,264 rows are admitted ([held_admitted.csv](gap_fill/held_admitted.csv)). 235 rows stay held:
UEFA Women's Champions League qualifying (90.5% of 42 agree) and the Women's Europa Cup (95.8% of 96); both years are
filled from Flashscore anyway.

**No fitting on NHL API rows.** The NHL site's robots file says `ai-train=no`. Its preseason rows count as coverage and
are excluded from every fit here.

Licence labels the owner should look at before any redistribution: `open_matchday` (non-commercial with attribution),
the football-data mirror (upstream asks personal non-commercial use), the Sackmann tennis files (CC BY-NC-SA),
TennisMyLife, Flashscore and ESPN (site terms), and several small personal repositories with no licence stated.

## Checks

Every admitted row passed: date inside 2011-12-16 to 2026-12-15, numeric non-negative scores, a scope name from the
coverage file, two different named sides, no duplicate within a source. Cross-checks are in each folder's
`crosscheck*.csv`; disagreements are in `conflicts.csv` and no row was altered to settle one. Measured agreement, by pass:
- Soccer leagues, first pass against RSSSF and Wikipedia: 132,470 compared, 271 disagree.
- Cricket mirrors against Cricsheet itself: 216 of 216.
- Flashscore basketball against earlier rows and Wikipedia: 7,675 of 7,718 (99.4%).
- Flashscore and swehockey against liiga.fi, swehockey and each other: 2,860 hockey games, all but one agreeing on score.
- Flashscore soccer against RSSSF and Wikipedia: 4,967 of 5,019 (99.0%); CPBL against two other sources: 377 of 377.

Later passes: Czech women's league and NKL from the federations' own sites; Kazakh youth league against shaiba.kz 71 of
71; Finnish U20 federation data against Flashscore 445 of 446; Israel U19 sport5 against one.co.il 144 of 144; Liga MX
reports against Wikipedia 228 of 233; UTR rows against Sportradar StatsHub 125 of 125 (same upstream). Rows taken from
press reports need the game day stated in the text, and the agents kept the quoted phrase in `source_ref`.

Known weak spots, listed in the NOTES.md files: competitions resting on one source with no game-level comparison
(Denmark, Finland U20, Kazakhstan and Latvia hockey; Lithuania NKL, Finland I Divisioona A, Czech women's league and
women's friendlies in basketball, admitted on Flashscore's measured rate elsewhere); Wikipedia-only rows (about 1% error
in a 252-game hockey sample; Uzbekistan 6% against RSSSF); years read from a season page where the box prints day and
month only; tennis rows carrying the tournament start date; Flashscore using present-day club names for old seasons;
club friendlies 2016-2026 partial (Flashscore stopped returning older blocks). Mexico LNBP rows use the Mexico City date,
because the UTC date put evening games on the next day.

## Fits and simulation

[train.py](gap_fill/train.py) runs the repository's own design (`ml.sport_models.engine.design`, no box-score fields) and
two-year half-life ridge on these rows only, one source per competition-year, refit each 1 January from 2014 and tested on
the following year. Margin error was lower than the competition-average reference in all nine sport lanes; total error was
lower in eight (rugby union totals were worse on 871 games).

The joint test asks whether both margin and total beat the previous year's rounded-down mean plus 0.5. Each forecast is
combined with the previous year's out-of-sample residual pairs by Monte Carlo: 1,000,278,496 draws over 288,764 held-out
games. Lower Brier is better.

| Lane | Games | Fit | Previous-year rate |
|---|---:|---:|---:|
| American football | 8,494 | 0.1567 | 0.1808 |
| Basketball | 57,319 | 0.1688 | 0.1923 |
| Ice hockey | 23,062 | 0.1784 | 0.1929 |
| Soccer | 65,617 | 0.1782 | 0.1882 |
| Baseball | 28,418 | 0.1734 | 0.1766 |
| Tennis | 105,133 | 0.1623 | 0.1628 |
| Rugby union | 721 | 0.1810 | 0.1802 |

The exact value over all residual pairs is in the same file; the draws add sampling noise and no information, and were run
because the owner asked for them. This is a historical diagnostic on synthetic thresholds with no prices and no issued
lines. It shows the new rows are usable as training history. It does not show an advantage on supplied lines, and it
changes no production model, release, routing or prior: FREEZE-v2 holds, and the production fits need the private
snapshot of the earlier audits, which was not on this machine.

## Reproduce

From the repository root, with `research/requirements.txt` installed: run each folder's `capture.py` (and its browser
script where present) then `normalize.py`; then `python -m research.audit_2026_12_17.gap_fill.merge` without
`held_admitted.csv`, `.held_check`, rebuild `held_admitted.csv` with the gate above, `.merge` again, `.close` and `.train`
(`GAPFILL_DRAWS` sets the draw target).
