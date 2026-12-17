# 17 December 2026 gap fill

Owner request, 17 December 2026: research and clear the data gaps left by the [16 December audit](../audit_2026_12_16/README.md).
The starting list is that audit's [combined coverage file](../audit_2026_12_16/settlement/coverage.csv): 164 of 173 competition
scopes had at least one calendar year (2011 to 2026) with no dated match evidence, 2,019 competition-years in all.

[Coverage after](gap_fill/coverage_after.csv) · [Rows by competition and year](gap_fill/coverage_by_year.csv) · [Every remaining year with its reason](gap_fill/gaps_after.csv) · [Checks](gap_fill/checks.csv) · [Fit results](gap_fill/results/metrics.csv) · [Joint simulation](gap_fill/results/joint_simulation.csv)

## Result

| | Competition-years |
|---|---:|
| Missing at the start | 2,019 |
| Now have dated rows | 1,065 |
| Nothing to fill: competition not played that year, or the year's games fall outside the window | 482 |
| Rows exist only from a source still held apart (see below) | 17 |
| Still open, each with a reason | 455 |

609,989 dated match rows were admitted across 120 scopes. Competitions with no dated year at all fell from 80 to 20.
Rows are source records, one per source: where two sources cover a competition-year the same game appears once per source.
Do not sum rows into a unique-game count. Many filled years are partial (play-offs only, or a source that starts or
stops mid-season); each folder's NOTES.md says which.

Still open by sport: basketball 194, soccer 152, ice hockey 78, tennis 16, baseball 8, rugby union 7. The largest
groups are European and Asian domestic basketball leagues whose published results carry no dates, lower-division and
youth soccer with no permitted dated source, and minor ice hockey leagues.

## Sources and rules

Original sources were asked first (Cricsheet, the MLB Stats API, npb.jp, the NHL web API, the EuroLeague API,
liiga.fi, hokej.cz, RSSSF, Squiggle, AFL Tables, Rugby League Project). Wikipedia is labelled `secondary`. Datasets
published by third parties on GitHub are labelled `workaround`. By row count: workaround 349,486, original 169,107,
secondary 32,048, plus 59,348 ESPN rows admitted by the owner's decision below. Each folder's `sources.csv` gives the provider, file, hash, retrieval time and licence label.
No price, odds, spread or closing line is kept: two raw files carried such columns and the normalisers read only
date, teams and score. Raw downloads and the normalised rows stay outside Git in
`~/sports_private_data/audit_20261217/gap_fill`; [manifest.csv](gap_fill/manifest.csv) holds their hashes.

**site.api.espn.com: 59,348 rows admitted after an accuracy check, 5,151 still held.** The session's instructions to
the second pass named that feed as a lead. The repository's own [access audit](../source_routes/SOURCE_ACCESS_AUDIT.csv)
records it as `RULES_UNKNOWN` (its robots file answers 403), which the source rules treat as a refusal, so all 64,499
rows fetched from it were first held apart. Asked whether to admit them, the owner answered on 17 December 2026:
"If the stats are good and accurate then include them." [held_check.py](gap_fill/held_check.py) compared each held row
with admitted rows of the same competition from other sources (date within one day, both sides matched by name):
49,521 rows had a counterpart and 49,342 agreed on the score (99.6%); 179 differed; 14,978 had no counterpart.
A competition's rows are admitted when at least 30 were compared and at least 98.5% agreed
([held_admitted.csv](gap_fill/held_admitted.csv)): 31 competition groups pass, the lowest at 98.7% (UEFA Europa League
qualifying). Inside those, 9,893 rows with no counterpart are admitted on the competition's measured rate, not on a
check of the row itself. Twelve groups stay held because fewer than 30 rows, or none, could be compared: men's club
friendlies, UEFA Women's Champions League qualifying, Liga MX Femenil, ATP Shanghai, US Open men's qualifying, and
small sets for La Liga (one of nine rows wrong), 2. Bundesliga, the Intercontinental Cup, the Women's Europa Cup,
the Leagues Cup, ATP Almaty and WTA Singapore. Seventeen competition-years have rows only there. This decision admits
rows already fetched; it does not change the access audit or add the host to any source list.

**No fitting on NHL API rows.** The NHL site's robots file says `ai-train=no`. Its 2013 to 2026 preseason rows count as
coverage and are excluded from every fit here.

Licence labels the owner should look at before any redistribution: `open_matchday` (non-commercial with attribution),
the football-data mirror (upstream asks personal non-commercial use), the Sackmann tennis files (CC BY-NC-SA),
TennisMyLife, and several small personal repositories with no licence stated.

## Checks

Every admitted row passed: date inside 2011-12-16 to 2026-12-15, numeric non-negative scores, a scope name from the
coverage file, two different named sides, no duplicate within a source. Cross-checks between sources are in each
folder's `crosscheck*.csv`; disagreements are in `conflicts.csv` and no row was altered to settle one. Examples:
soccer leagues, 132,470 first-pass rows compared with RSSSF or Wikipedia, 271 disagreements; cricket, all 216 mirror rows
equal to Cricsheet itself. Known weak spots are listed in the NOTES.md files: Wikipedia-only rows (ice hockey about
1% error in a 252-game sample; Uzbekistan Pro Liga 6% against RSSSF), 796 basketball rows and some cup rows whose year
is read from the season page because the box prints day and month only, and tennis rows that carry a tournament
start date instead of the match date.

## Fits and simulation

[train.py](gap_fill/train.py) runs the repository's own design (`ml.sport_models.engine.design`, no box-score fields) and
two-year half-life ridge on these rows only, one source per competition-year, refit each 1 January from 2014 and
tested on the following year. Margin error was lower than the competition-average reference in all nine sport lanes;
total error was lower in eight (rugby union totals were worse on 532 games).

The joint test asks whether both margin and total beat the previous year's rounded-down mean plus 0.5. Each forecast
is combined with the previous year's out-of-sample residual pairs by Monte Carlo: 1,000,133,596 draws over 234,388
held-out games. Lower Brier is better.

| Lane | Games | Fit | Previous-year rate |
|---|---:|---:|---:|
| American football | 8,494 | 0.1565 | 0.1808 |
| Basketball | 35,684 | 0.1657 | 0.1908 |
| Soccer | 47,673 | 0.1783 | 0.1874 |
| Baseball | 27,206 | 0.1727 | 0.1758 |
| Ice hockey | 9,742 | 0.1939 | 0.1984 |
| Tennis | 105,133 | 0.1623 | 0.1628 |
| Rugby union | 456 | 0.1861 | 0.1851 |

The exact value over all residual pairs is in the same file; the draws add sampling noise and no information, and
were run because the owner asked for them. This is a historical diagnostic on synthetic thresholds with no prices
and no issued lines. It shows the new rows are usable as training history. It does not show an advantage on
supplied lines, and it changes no production model, release, routing or prior: FREEZE-v2 holds, and the production
fits need the private snapshot of the earlier audits, which was not on this machine. Folding these rows into the
production training set is a separate step for a machine that holds that snapshot.

## Reproduce

From the repository root, with `research/requirements.txt` installed: run each folder's `capture.py` then
`normalize.py`, then `python -m research.audit_2026_12_17.gap_fill.merge`, `.close` and `.train`. `held_admitted.csv` comes from
`.held_check` run on a merge made without it
(`GAPFILL_DRAWS` sets the draw target). First-pass folders are named by sport group; `_r2` and `_r3` are later
passes that used original sources and left earlier folders untouched.
