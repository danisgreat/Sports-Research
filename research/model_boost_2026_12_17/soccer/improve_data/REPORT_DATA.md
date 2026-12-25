# Soccer improvement round: DATA agent (18 December 2026)

## Verdict

**Two new inputs improve the best soccer model out of time; three do not.** The coefficients were fitted on
development games to 31 Dec 2022 and frozen. They were tested once on 1 Jan 2023 to 15 Dec 2026. The figures below are
log loss per line, with minus without, and the 95% game-bootstrap interval.

- **Starting XI attacking value (needs the Lineups line, about 60 minutes before kick-off).** This is the summed
  shrunk goals + assists per 90 of the named starters, minus the team's typical XI.
  - 90-minute goals: -0.00033 (-0.00059 to -0.00008) on 26,035 games. With the XI-regularity, goalkeeper-change and
    XI-change terms added, it is -0.00051 (-0.00082 to -0.00019).
  - First-half goals: -0.00026 (-0.00040 to -0.00012) on 22,190 games.
  - Corners: -0.00004 (-0.00007 to -0.00001) on 20,988 games.
  - The sign is negative in every test year, 2023 to 2026, in all three families.
  - It also adds to a price (over/under 2.5):
    - on top of the best model's early-price blend: -0.00046 (-0.00075 to -0.00018), 14,140 games;
    - on top of the de-margined close: -0.00012 (-0.00023 to -0.00001).
  - Early prices are posted before the teams are known, so this is the one new input that could carry an edge at
    bet time. No betting rule was built or tested here.
- **xG form against the model (needs no request line, but only about 19,000 games have it).** This is
  log(xG-based expected total from exponentially weighted team xG form) minus log(model mean).
  - 90-minute goals: -0.00092 (-0.00154 to -0.00030) on 9,422 games. Nearly all of them are from Aug 2024 on (FotMob),
    plus the Premier League.
  - First half: the xG term alone gives -0.00019 (-0.00063 to +0.00025), which is not significant. Combined with the
    XI term it gives -0.00096 (-0.00157 to -0.00032), on 9,267 games.
  - It adds nothing once a price is known: early price -0.00001, close -0.00007, both intervals across 0.
  - By year it is not stable: 2024 +0.00049, 2025 -0.00074, 2026 -0.00169.
- **No gain:**
  - Referees, now 106,279 games in 15+ countries (the best round had England and Scotland only): goals -0.00003,
    first half 0.00000, corners -0.00005, all intervals across 0.
  - Rest and congestion with the completed cup schedule: all three families within +-0.00003 of 0.
- **Size.** These gains are small next to the price (-0.0041), as expected for goal totals. Lineups are the only part
  that helps the priced model.
- **Multiple testing.** 31 variants were tried: 7 groups x 3 families, plus 10 checks on top of a price. The lineup
  results would survive a strict correction (z about 3 to 3.6). The xG result is weaker (z about 2.8).

## What was built

Every file was copied, unchanged, from the repository's bulk-statistics branch, with no new downloads. The only
exception is a 2-page Wikipedia probe. The copies came from origin/claude/dreamy-ramanujan-t028gt,
research/bulk_stats/soccer_r2/data/; the commit is in results/sources.csv. Each source table was joined to the model's
games table (gid) by date (within 1 day) and score, with team identities voted from co-occurrence (join_lib.py).

| Table (private, improve_data/tables/) | Games | Sources | Dates |
|---|---:|---|---|
| lineups.parquet (starters + bench; FotMob also lists unavailable players and injury type) | 37,197 | Transfermarkt CC0 mirror 33,012; FotMob 4,185 more | Jan 2021 - Dec 2026 |
| appearances.parquet (minutes, goals, assists; FotMob also has xG/xA) | 1.28 M player-games | TM, FotMob | 2021 - 2026 |
| xg.parquet | 21,117 | FotMob 10,742 (2024-25 on, 14 leagues); FBref mirror 10,365 (2017-18 to Oct 2022: big four, MLS, Brazil); PL feed | 2017 - 2026 |
| referees.parquet (canonical key country\|initial\|surname) | 126,038 (106,279 since 2013) | FBref mirror, TM, football-data.co.uk, FotMob, J.League, bundesliga.com, 11v11 | 2013 - 2026 |
| ht_extra.parquet (half-time score where the games table had none) | 12,526 | internationals from martj42 goal minutes 6,892; TM goal minutes 5,629 (Ukraine, Poland, Romania, Swiss, Czech, Serbia, Croatia, K League, Danish/Greek/Russian cups, UEFA club competitions) | 2005 - 2026 |
| corners_extra.parquet | 1,518 | J.League Data Site 1,117 (J1 2021-24); FotMob 323; Brasileirao 78 | 2021 - 2026 |
| sched_extra.parquet (team-games missing from the games table: cup ties, extra-time finals) | 6,393 team-games | TM | 2021 - 2026 |
| game_features.parquet (walk-forward features, features.FEATURES) | 209,470 | all of the above | |

Agreement checks are in results/checks.csv:
- Half-time scores derived from goal minutes (minute <= 45, so 45+x counts as first half) equal the games table's own
  half-time score on 99.99% of 28,365 TM games, 100% of 2,213 11v11 games and 100% of 319 internationals.
- Corners equal the games table on 97.8% of 10,421 FotMob games (99.9% within 1) and 96.2% of J.League and
  Brasileirao games.
- Matched games agree on the score 99.7-100%.
- Where 2+ sources name the referee, they agree on 95.0% of 34,695 games.
- FotMob xG equals the Premier League feed's on 744 games (r = 1.000).

Coverage by competition and year: results/coverage_by_comp_year.csv. Summary: results/coverage_summary.csv.

## For the MODEL agent

```python
import sys; sys.path.insert(0, ".../soccer/improve_data")
import features as F
GF = F.load_game_features()                 # gid + F.FEATURES, walk-forward (private table)
X = F.design(D, "ft")["lineups_att_only"]    # D = rows with F.FEATURES + "mean" (base model mean)
p2 = F.apply_logit(p, X, F.COEFS["ft"]["lineups_att_only"]["coefs"])
F.recommended("ft")                           # groups whose frozen test interval lies below 0
F.live_features(game, F.load_state())        # one request: info={"referee": .., "lineups": {"home": [...], "away": [...]}}
G = F.augmented_games()                       # games table with the extra half-time scores and corners (+ ht_src / c_src)
```

Live use reads only committed files: params/live_state.json.gz and params/live_players.csv.gz (622 KB). They hold
referee residual sums, team xG/goal form, typical-XI values and players' last-365-day minutes and goals+assists. A
request's Lineups names are matched to players by normalised name within the team. Live values use the
players' windows at the data end, not at the request date. So they only approximate the walk-forward values. In a check
on Tottenham v Arsenal (6 Dec 2026), the att term was +0.05 live vs +0.08 walk-forward for the home side, and +0.04 vs
-0.05 for the away side.

Tests: tests/test_features.py, 8 passed. They check pre-game-only use for the referee, xG and rest features, the
referee key and the design columns.

## Gaps still open (no permitted free source used here)

- **xG for Aug 2023 - May 2024 outside the Premier League, and for every lower division.**
  - FBref and Understat are RULES_UNKNOWN in research/source_routes and were not fetched.
  - The bulk round's FotMob plan (scripts/dl_fotmob_more_1212.py: 65 leagues, about 68,500 matches, about 67 hours
    at 6.5 s a page) would close most of this. It was not started here.
- **Lineups before 2021** (the TM mirror starts in Jan 2021), and in leagues outside TM/FotMob. The lineup
  coefficients therefore rest on 2021-2022 development games only.
- **FA Cup before 2019 and the EFL Trophy.**
  - Wikipedia carries both. Two pages were fetched as a probe (raw/wiki, receipts_wiki_probe.csv).
  - The round results are in wikitables, and no parser was built, because the completed-schedule congestion feature
    showed no gain on 30,000-52,000 test games.
- **Corners and half-time scores** are still missing for most non-European leagues (Argentina, Liga MX, K League
  corners, African and Asian leagues). Internationals now have half-time scores but still no corners.
- **J2 League** (1,926 games with half-time scores and corners) is not in the games table at all. The data is in
  repo_bulk/jleague_matches_1212.csv.gz if the model wants a new competition.
- **FotMob "unavailable" lists (the Out line).** They exist for 2024-25 on only, so no development-year coefficient
  can be fitted.

## Files

- Committed (this folder):
  - join_lib.py, build_tables.py, build_features.py, eval_features.py, coverage.py, features.py;
  - tests/;
  - params/ (live state);
  - results/: improve_compare.csv (every variant, including per-year breakdowns), feature_coefs.json, checks.csv,
    coverage_*.csv, sources.csv;
  - this report.
- Private (~/sports_private_data/model_boost_2026_12_17/soccer/improve_data/):
  - repo_bulk/: copies of the bulk tables, with SOURCE_COMMIT.txt;
  - tables/: everything above, plus match_* and team_map_* join tables and the checks_*.csv files;
  - raw/wiki/: the probe pages and their receipts.
- Rerun: `OMP_NUM_THREADS=1 python3 -I build_tables.py all && python3 -I build_features.py && python3 -I eval_features.py && python3 -I coverage.py`.
