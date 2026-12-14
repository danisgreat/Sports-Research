# Data gaps and sport model comparison · 12 December 2026

**Keep the published models as the default.** Changing the weights assigned to past games reduced average joint Brier error from 0.173566 to 0.173261 across 37,059 games. On supplied lines, both leading picks won on **10 of 32** gradable requests, down from **12 of 32**. Three basketball pairs changed direction. Of two previously successful pairs, one retained a single win and the other lost both. This is historical research with previously inspected results.

[Source coverage](coverage.csv) · [Feature availability](fields.csv) · [Fitted parameters](settings.csv) · [Sport scores](sports.csv) · [Group scores](competitions.csv) · [Weekly uncertainty](uncertainty.csv) · [New replay](replay.csv) · [Released replay](../replay.csv)

## What to collect next

These are gaps in the tables feeding these models. Separate collections can contain additional results or statistics. Verify identity, date, period, source eligibility and availability time before joining them. Counts do not measure completeness against an external fixture schedule.

| Sport | Scored rows | Usable history | Ready to fit | Priority |
|---|---:|---:|---:|---|
| Basketball | 57,645 | 50,895 | 46,838 | Recover 6,710 dates, especially Liga ACB, Turkish Super League and LBA. Both teams' estimated possessions are absent from all 2,168 usable EuroLeague games. Check minutes, late scratches and starter availability at forecast time. |
| American football | 12,347 | 12,347 | 10,800 | All 1,604 NFL games lack both-team yards per play and turnover margin in this feature set. Rushing and passing efficiency are much better covered. Capture play counts, giveaways and pregame QB status. |
| Ice hockey | 38,186 | 35,179 | 34,010 | Recover 2,585 dates and 350 regulation scores, including 320 PWHL results. KHL history stops on 20 March. Both-team expected-goal share occurs in 11,670 games, confined to NHL and Liiga. Track goalie confirmations separately. |
| Rugby league | 6,831 | 6,803 | 5,900 | Fill 129 games missing paired tries and other scoring fields, mostly Challenge Cup and Women's Super League. Reconcile private completion, metres and errors data before adding lagged features. |
| Rugby union | 6,150 | 3,943 | 2,886 | Replace round dates for 1,200 Pro D2 and 985 Top 14 results with verified match dates. Neither league qualifies for forecasting here. Preserve the 80-minute endpoint. |
| Australian rules | 4,994 | 4,994 | 4,458 | Both-team clearance differential is available in 1,280 games, all AFL. Inside-50 share is available in 1,692. Extend coverage to women's and state competitions using private inputs only. |
| Baseball | 20,315 | 20,224 | 19,925 | Reconcile 91 conflicting scores. Only MLB and NPB qualify for testing. The core features come from final scores. Add timestamped starter, bullpen workload and batting order data. |
| Soccer | 46,760 | 41,513 | 37,122 | Recover 5,246 missing half-time scores. All 452 undated games also lack half-time scores. Serie B, Ligue 2 and Segunda account for those missing dates. Add recent shot quality and corners separately. |
| Tennis | 84,445 | 77,344 | 67,758 | All scored completed rows lack an exact match date. 5,936 lack a linked participant. Recover dates, player IDs, durations and serve/return stats before using short-rest features. |
| T20 cricket | 7,533 | 6,981 | 5,112 | Record toss, batting order, XI and allocation at decision time. Four of five graded replays depend on conditional batting order. Keep chases, other formats and reduced allocations separate. |

The totals are 285,206 scored source rows, 260,223 retained history rows and 234,809 rows meeting prior-history requirements. Brazilian corners are a separate historical study, excluded from these totals. Its usable inputs end in December 2023. Nothing here supports an EPL corners forecast.

### How to read the counts

- Scored means paired scores in the respective input source. For soccer the source is played matches, for tennis completed matches, for Australian rules the private home rows and for cricket first-innings T20 rows with six-over and final runs. Source dates, field counts and eligibility filters can overlap. Missing fields are not automatically discarded games.
- History applies the published identity, endpoint and cutoff filters. Tennis uses tournament start plus 21 days for availability, so its latest date is a tournament start. Most other results become usable the following day. This convention cannot prove when records were actually published.
- Ready requires at least four prior observations per participant or role and 50 in the group. A tested group additionally needs 80 earlier projected records and a test sample. Tennis groups separate tour, surface and format.
- Field coverage counts finite measurements for both sides on history rows before lagging. The T20 roles share a single innings. These figures do not measure the availability of lineups, injury reports or other information before play.

## Results on the same games

Lower joint Brier is better. The score averages nine joint cumulative events at earlier score quartiles, with each game equally weighted. These thresholds are separate from supplied lines. The T20 baseline is the four-component form model. The aggregate includes all 90 groups. The alternative improved on the release in 46, tied in 14 and deteriorated in 30. It beat unweighted history in 83.

| Sport | 2026 games | Flat history | Released | Alternative |
|---|---:|---:|---:|---:|
| Australian rules | 845 | .150137 | .144149 | .144121 |
| American football | 1,848 | .171474 | .155711 | .154931 |
| Baseball | 3,339 | .182172 | .181713 | .181695 |
| Basketball | 7,273 | .162402 | .145380 | .145062 |
| T20 cricket | 1,151 | .200040 | .168021 | .164861 |
| Ice hockey | 3,888 | .205850 | .201642 | .201642 |
| Rugby league | 1,114 | .160822 | .154641 | .154104 |
| Rugby union | 493 | .161043 | .153443 | .152053 |
| Soccer | 3,774 | .225012 | .223067 | .223330 |
| Tennis | 13,334 | .181628 | .171846 | .171581 |

Basketball improved for NCAA men and WNBA but deteriorated for NBA, NBL and EuroLeague. Cricket improved most in internationals. BBL and PSL lost to flat history. The sport-level averages hide these differences.

**How stable were the differences?** The [weekly analysis](uncertainty.csv) subtracts the released score from the alternative score on each game. It resamples Monday-start weeks within sport 5,000 times, keeping the same games together for both models. Negative differences favour the alternative. The middle 95% of resampled differences stayed below zero for T20, American football, tennis and both rugby codes. Rugby league was close to zero at the upper end. Basketball, Australian rules and baseball spanned zero. Soccer stayed above zero and hockey chose the original settings. These intervals describe sensitivity within one historical year. They do not account for multiple comparisons, dependence across weeks, or future changes in coverage.

### Supplied-line replay

The intake has 44 requests. Of these, 32 have a graded candidate pair for both versions, six are unsupported, four lack a unique matched game and two have missing or conflicting grades. On the 20 with gradeable original picks too, both won on 5 original cards, 6 released model cards and 4 alternative cards. Excluding all four conditional cricket cases leaves 10/28 for the release and 8/28 for the alternative. No model pair reached the 90% screen in either version. All win counts describe leading pairs before abstention. The screen would have issued zero pairs. The replay covers basketball, ice hockey, soccer and cricket only.

## Reproduction

The inputs combine local history with the portable release at `38a0e5376`. Each sport refits its regression from data known at the start of each year. Team statistics advance as earlier results become available. The 2025 validation set of 41,505 games chooses a distance multiplier from 0.5, 1, 2 and 4 and fits a local weight from 0 to 0.95 by minimizing squared probability error. The rest of the probability mass uses uniform history. The released settings are 1 and 0.95. Each observed outcome stays intact, including all four T20 phases or the mirrored tennis result. The fitted parameters are fixed for the 2026 comparison. No 2026 outcomes determine the parameter search winner.

Use the following hypothetical examples with portable data. The experimental output leaves the default decisions intact. AFL requires the private model folder.

```powershell
python -m ml.sport_models pair basketball "Basketball/NBL" "Adelaide 36ers" "Tasmania JackJumpers" 2026-12-15 -2.5 181.5 --compare
python -m ml.sport_models t20 "Cricket/Men's T20I" Australia England 2026-12-15 --six 58.5 --twenty 192.5 --compare
```

To rebuild from the matching private snapshot and local v30.1 inputs, run from the repository root. The two modules write aggregate CSV files in this directory. The final command displays the replay.

```powershell
python -m ml.sport_models --folder "$HOME/sports_private_data/models/joint-2026-12-12" verify
python -m ml.sport_models.coverage
python -m ml.sport_models.weighting
python -m ml.sport_models --folder "$HOME/sports_private_data/models/joint-2026-12-12" replay --weighted
```

The release verification checks the original fitted files. The alternative parameters are separate in [settings.csv](settings.csv). The [tests](../../../ml/tests/test_sport_weighting.py) compare the reproduced control scores with all published 2026 groups. No live rankings, historical grades or source records changed.
