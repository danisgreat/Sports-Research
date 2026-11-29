<!-- MINI-LOG-FORMAT: mini-log-10 -->
# Prediction Mini Running Log — MINI20261129FROS7B21

## A. Authority snapshot
| Field | Value |
|---|---|
| Authority | PUBLISHED_MAIN_PINNED / 16b40c070761ae7425b74f174d4d18a386af47aa |
| Repository | danisgreat/Sports-Research / main read only |
| Method / control / scoring / selection | MDS-2026.11.23-v29.4 / CR-2026.11.23-R2 / SCV-2026.11.18-v20 / SEL-2026.10.22-v4 |
| Mode | LOCAL_MINI_STAGING / ONECHAT_V1 / DROP-SEAL-v1 |
| MINI_KEY / first local key | MINI20261129FROS7B21 / LOCAL-MINI20261129FROS7B21-G0001 |
| Writer / local lease | This research chat / 2026-11-29T00:56:37+11:00 to 2026-11-30T00:56:37+11:00 |
| Canonical assignment | NOT_ASSIGNED / PROMPT_4_IMPORT |
| Prior mini | MINI202611257E4F4FBD, ten requests after G0010 registration confirmed by workflow 46093782567; G0010 no numeric forecast issued; prior file unchanged (contains nine local cards) |
| Freeze status | NO |

Reading receipt: CURRENT_STATE release and active-mini excerpts, ml/one_chat_ops.py endpoint excerpts, research/prompts/2_START_LOCAL_MINI.md lease and namespace excerpts, ONECHAT_V1_SOCCER_v29.0.md full template, archived source restrictions excerpt, original source/parameter hash comparison. Earlier conversation authority retained; not a full independent repository audit. New namespace created for continued owner request; no writes to main or forecast-seals. No canonical ID assigned.

## B. Intake
| Event key | Contract request | Registration | Forecast | Seal |
|---|---|---|---|---|
| LOCAL-MINI20261129FROS7B21-G0001 | Frosinone vs Parma; FH O/U0.5; FT O/U2.5; corners O/U10.5 | SUCCESS 46151856011 | NUMERIC RESEARCH_ONLY | NOT_SEALED — publication tool blocked |

| LOCAL-MINI20261129FROS7B21-G0002 | Brooklyn @ Charlotte; BKN +6.5 / CHA -6.5; O/U212.5 | SUCCESS 46198515358 | NUMERIC | SEALED — 2026-11-29T09:53:24+11:00 |

<!-- BEGIN CARD LOCAL-MINI20261129FROS7B21-G0001 -->
# MINI20261129FROS7B21-G0001 — Frosinone vs Parma
Research only, NOT_SEALED. Analyst primary; goals REFERENCE_ARITHMETIC_UNCALIBRATED; corners independent uncalibrated analyst scenario.

Original request:
```text
Upcoming Soccer/Football Game: Frosinone vs Parma, Italy Serie A,
Estimated Game Time Start: 29 November 2026, 1:00 AM AEDT (can be delayed so continue the process as normal)

Combined First Half Goals: Over/Under 0.5 Goals;
Combined Total Goals: Over/Under 2.5 Goals;
Combined Total Corners: Over/Under 10.5 Corners;
```

Authority main 16b40c070761ae7425b74f174d4d18a386af47aa. Registration commit 25e597a88587b6b465b5e01503070198d32657bd, workflow 46151856011 completed success 2026-11-29T00:54:19+11:00. Research after registration readback; start second approximate, observations recorded at post-retrieval clock 2026-11-29T00:55:25+11:00 rather than precise per-page acquisition clocks. Fixture source https://www.frosinonecalcio.com/serie-a-enilive-2026-2027-anticipi-e-posticipi-dalla-13a-alla-19a-giornata/ confirms 28 Nov 15:00 CET = 29 Nov 01:00 AEDT. Sky pregame page showed scheduled kickoff without score. Eurosport match centre explicitly displayed Programmato, blank score and pregame lineups; headline 0-0 LIVE was a placeholder, no actual target play/outcome observed. Fixture discovery exposed incidental pre-registration historical data. Market and prediction search snippets ignored; source access rules not individually verified on every host. Card publication attempted but tool blocked; no final drop or seal confirmed. Do not backdate, overwrite or count as prospective.

Season FRO 12 games 25 GF 20 GA, 6-2-4; PAR 12 games 10 GF 22 GA, 2-2-8. Last5 FRO 12/11, PAR 6/9; last10 FRO 22/19, PAR 10/19. FRO home 16/6 n6 and PAR away 5/9 n5. First half over .5 FRO 11/12, PAR 7/12. Full total over 2.5 FRO 7/12, PAR 8/12. Corner averages FRO 7.2 won/5.9 conceded, PAR 3.2/6.8. Home FRO 6.2/6.0, away PAR 3/8. Season corner over 10.5 FRO 9/12, PAR 6/12, home/away 4/6 and 4/5. Rounded xG/xGA FRO 1.7/2.0 PAR .9/2.0, not opponent-adjusted. Sources https://scoutspecialist.com/en/serie-a/frosinone, https://scoutspecialist.com/en/serie-a/parma, https://statsnext.com/serie-a/matches/2026-11-28-frosinone-vs-parma-3db62adb. Evidence.csv retains each prior score. Rest 5 and 6 full days respectively. Exact last10 first half and corner samples, travel/weather and L20 not verified.

Confirmed XIs reported by Eurosport: FRO Palmisani; Oyono Calvani Monterisi Bracaglia; Calo Masini; Ghedjemis Schmid Kvernadze; Bobcek (4-2-3-1). PAR Daffara; Del Prato Troilo Ndiaye; Carboni Fabbian Nicolussi Caviglia Keita Cremaschi; Toure Elphege (3-5-2). Raimondo (8 goals) on bench, Birligea injured; PAR Romero injured. No measured player-specific effects. https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml; https://www.fotmob.com/matches/frosinone-vs-parma/3bs0pu.

Original kit and full params verified Git blobs 367cfefecafbd69b0384e0cec064da5105a4c503 and 3d0c406b25c6f09e946974effab87db3dbca18. K.soccer_tb1_means and K.run soccer_from_means PRIMARY exact Soccer/Serie A row, 1940 development matches, k2, home edge .13, rho0, first half share .4398. FRO lambda 1.930021428571, PAR 1.192878571429, total 3.1229. Original corners parameters missing; separate NB mean 11.55, size 20 assumed not fitted. No numeric availability adjustment. Supplemental 200000 draws seed 20261129: over FH .74642 FT .604035 corners .56791. Sensitivity last5 .78166958/.67170712, venue .74128486/.59322390, xG .75536969/.62040326, FRO -0.35 .70462851/.52406146, -0.6 .67029977/.46204748. Corners over at mean10 .41524040, at 12.5 .64661361, size20; at 11.55 size10 .54114285, size50 .58616663. No joint corners/goals probability. Separate repository verifier not executed. No settlement.

<!-- BEGIN KIT_RECEIPT soccer_from_means -->
kit_version: SR-KIT-v24.15
kit_sha256: 925aeecaa4fbae7fff0d91f30830cc953d00b165702bf303ba7e38102f8404f2
params_sha256: 199e3ad7f8f6653ea3480571967b70c7b3b3810916094d3e85da6d9af9ff0d06
phases_sha256: NOT_USED
engine: soccer_from_means
purpose: PRIMARY
parameter_basis: TB-1-MD constants (Serie A)
qualification: REFERENCE_ARITHMETIC_UNCALIBRATED
input.competition: Soccer/Serie A
input.lam_away: 1.192878571429
input.lam_home: 1.930021428571
input.lines: [{'label': 'first_half_total_OVER', 'family': 'first_half_total', 'side': 'OVER', 'line': 0.5}, {'label': 'first_half_total_UNDER', 'family': 'first_half_total', 'side': 'UNDER', 'line': 0.5}, {'label': 'total_OVER', 'family': 'total', 'side': 'OVER', 'line': 2.5}, {'label': 'total_UNDER', 'family': 'total', 'side': 'UNDER', 'line': 2.5}]
input.purpose: PRIMARY
rows:
label,family,side,line,w,p,l,final_p
first_half_total_OVER,first_half_total,OVER,0.5,0.7467685580,0.0000000000,0.2532314420,0.7467685580
first_half_total_UNDER,first_half_total,UNDER,0.5,0.2532314420,0.0000000000,0.7467685580,0.2532314420
total_OVER,total,OVER,2.5,0.6037736437,0.0000000000,0.3962263563,0.6037736437
total_UNDER,total,UNDER,2.5,0.3962263563,0.0000000000,0.6037736437,0.3962263563
<!-- END KIT_RECEIPT soccer_from_means -->

<!-- BEGIN ONECHAT_V1 MINI20261129FROS7B21-G0001 -->
format: ONECHAT_V1
card_key: MINI20261129FROS7B21-G0001
sport: Soccer
competition: Italy Serie A
home: Frosinone
away: Parma
scheduled_start: 2026-11-29T01:00:00+11:00
request_at: 2026-11-29T00:52:00+11:00
research_start_at: 2026-11-29T00:54:20+11:00
research_end_at: 2026-11-29T00:55:25+11:00
not_started_source: https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml
not_started_observed_at: 2026-11-29T00:55:25+11:00
outcome_exposure: NONE

PICKS
label,family,side,line,p,lean,centre,availability_basis,result_source
L1,PERIOD,OVER,0.5,0.7467685580,,1.37345142,UNMEASURED,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml
L1,PERIOD,UNDER,0.5,0.2532314420,,1.37345142,UNMEASURED,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml
L2,TOTAL,OVER,2.5,0.6037736437,,3.12290000,UNMEASURED,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml
L2,TOTAL,UNDER,2.5,0.3962263563,,3.12290000,UNMEASURED,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml
L3,CORNERS,OVER,10.5,0.5658008303,,11.55000000,UNMEASURED,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml
L3,CORNERS,UNDER,10.5,0.4341991697,,11.55000000,UNMEASURED,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml

FACTS
side,field,value,source,observed_at
HOME,season_games,12,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,season_score_for_pg,2.0833333333333335,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,season_score_against_pg,1.6666666666666667,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,last5_score_for_pg,2.4,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,last5_score_against_pg,2.2,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,last10_score_for_pg,2.2,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,last10_score_against_pg,1.9,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,last10_first_half_goals_pg,MISSING,exact window unavailable,
HOME,last10_corners_for_pg,MISSING,exact window unavailable,
HOME,last10_corners_against_pg,MISSING,exact window unavailable,
HOME,rest_days,5,https://scoutspecialist.com/en/serie-a/frosinone,2026-11-29T00:55:25+11:00
HOME,key_absences,Birligea injured; Raimondo on bench,https://www.fotmob.com/matches/frosinone-vs-parma/3bs0pu,2026-11-29T00:55:25+11:00
HOME,lineup_confirmed,YES,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml,2026-11-29T00:55:25+11:00
HOME,venue,Stadio Benito Stirpe,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml,2026-11-29T00:55:25+11:00
HOME,travel_km,MISSING,not independently measured or verified,
HOME,opponent_strength,MISSING,not independently measured or verified,
HOME,opponent_strength_method,MISSING,not independently measured or verified,
HOME,availability_effect,MISSING,not independently measured or verified,
HOME,adjustment_basis,MISSING,not independently measured or verified,
HOME,last20_score_for_pg,MISSING,exact window unavailable,
HOME,last20_score_against_pg,MISSING,exact window unavailable,
AWAY,season_games,12,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,season_score_for_pg,0.8333333333333334,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,season_score_against_pg,1.8333333333333333,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,last5_score_for_pg,1.2,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,last5_score_against_pg,1.8,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,last10_score_for_pg,1,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,last10_score_against_pg,1.9,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,last10_first_half_goals_pg,MISSING,exact window unavailable,
AWAY,last10_corners_for_pg,MISSING,exact window unavailable,
AWAY,last10_corners_against_pg,MISSING,exact window unavailable,
AWAY,rest_days,6,https://scoutspecialist.com/en/serie-a/parma,2026-11-29T00:55:25+11:00
AWAY,key_absences,Romero injured,https://www.fotmob.com/matches/frosinone-vs-parma/3bs0pu,2026-11-29T00:55:25+11:00
AWAY,lineup_confirmed,YES,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml,2026-11-29T00:55:25+11:00
AWAY,venue,Stadio Benito Stirpe,https://www.eurosport.it/calcio/serie-a/2026-2027/frosinone-parma_mtc21874317/live-commentary.shtml,2026-11-29T00:55:25+11:00
AWAY,travel_km,MISSING,not independently measured or verified,
AWAY,opponent_strength,MISSING,not independently measured or verified,
AWAY,opponent_strength_method,MISSING,not independently measured or verified,
AWAY,availability_effect,MISSING,not independently measured or verified,
AWAY,adjustment_basis,MISSING,not independently measured or verified,
AWAY,last20_score_for_pg,MISSING,exact window unavailable,
AWAY,last20_score_against_pg,MISSING,exact window unavailable,
<!-- END ONECHAT_V1 MINI20261129FROS7B21-G0001 -->

<!-- END CARD LOCAL-MINI20261129FROS7B21-G0001 -->

Owner clarification on G0001: include Frosinone vs Parma in overall descriptive prediction performance, separate from sealed prospective cohort; original probabilities unchanged. No settlement performed.

<!-- BEGIN CARD LOCAL-MINI20261129FROS7B21-G0002 -->
# MINI20261129FROS7B21-G0002 — Brooklyn Nets at Charlotte Hornets

Original request:
```text
Upcoming Basketball Game: BKN Nets @ CHA Hornets, NBA,
Estimated Game Time Start: 29 November 2026, 10:00 AM AEDT (can be delayed so continue the process as normal)

Nets +6.5
Hornets -6.5
Combined Total Points: Over/Under 212.5 Points
```
NBA:0022600298; Spectrum Center; scheduled 2026-11-29T10:00:00+11:00. Registration f5257bcc28b4bfa8d2af34497e17d3af29705f2c, workflow 46198515358 success at 09:49:40 AEDT. Research 09:49:51 to 09:51:34 AEDT; StatMuse exact event preview https://www.statmuse.com/nba/game/11-28-2026-bkn-at-cha-78859 showed pregame record and no target score. Clock after page retrieval, not precise per-page timestamp. No target outcome observed. Market snippets incidentally exposed, excluded from inputs. Source access registry read; freshness not independently checked. Complete pregame scores CHA 1715/1881 n17, BKN 1983/2145 n18, evidence.csv. Sources https://www.statmuse.com/nba/ask/charlotte-hornets-game-log-this-season and https://www.statmuse.com/nba/team/2026-27-brooklyn-nets-33/schedule/2027. NBA injury report https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-11-28_04_45PM.pdf shows CHA Knueppel and Schroder out, Allen probable, Kalkbrenner available; BKN Traore and Wagner out. BKN zero rest days and away back-to-back; CHA two full rest days. No confirmed starters or measured injury effect. Raw ORtg/DRtg/pace CHA 106.0/116.3/94.56 BKN 111.6/120.7/98.15. L20 and opponent-adjusted efficiency unavailable.

Original kit source and complete parameter blob verified against pinned main, exact NBA row executed with K.tb2_centre and K.run PRIMARY, 200000 supplementary final-grid draws seed20261129. Final mean total 214.1893770107771, margin 1.076329010183281, CHA107.63285301048019 BKN106.5565240002969, interval189–240. Rank BKN+6.5 0.6376897614681817; O212.5 0.5313840639405849; U212.5 0.4686159360594151; CHA-6.5 0.3623102385318183. REFERENCE_ARITHMETIC_UNCALIBRATED. L5 scenario reverses handicap, no robust strong direction. Sensitivity and MC in results.json. Separate verifier and preflight not run. No settlement.

Frozen drop: https://github.com/danisgreat/Sports-Research/blob/163f75aa9684dbd5587e71f6e8567baa5e79782e/drops/cards/MINI20261129FROS7B21-G0002.md ; blob 6f8159b9b52f9dcb12e6bd05f43981bd624fb6bc. Workflow 46198825438 — success; job 141146099551 explicitly reports SEALED, server time 2026-11-28T22:53:24Z (09:53:24 AEDT), 6m36s before scheduled start. Actual first play remains to be verified at settlement. No main or forecast-seals writes by assistant.

- evidence.csv: SHA256 d02e16c76d89ef85421071e36b8998a872cc7c963987a9d4b2aa8d782f0591ec
- run.py: SHA256 134abde95e15123e961012f14c9847ebf769bbb5f7ec894f6991a02074d1af1b
- receipt.txt: SHA256 6fc7a7fac88bd39dc056ce65e0bb0b2351a0ff045623f82cb6d08c9ce8263073
- results.json: SHA256 5a1f61ccbc3df92fd6db4f3b749468cb25f26e2ba204df0c952dc236fa794d3f

<!-- BEGIN KIT_RECEIPT points_from_centre -->
kit_version: SR-KIT-v24.15
kit_sha256: 925aeecaa4fbae7fff0d91f30830cc953d00b165702bf303ba7e38102f8404f2
params_sha256: 199e3ad7f8f6653ea3480571967b70c7b3b3810916094d3e85da6d9af9ff0d06
phases_sha256: NOT_USED
engine: points_from_centre
purpose: PRIMARY
parameter_basis: TB-1-MD constants (NBA)
qualification: REFERENCE_ARITHMETIC_UNCALIBRATED
input.competition: Basketball/NBA
input.lines: [{'label': 'CHA -6.5', 'family': 'handicap', 'side': 'HOME', 'line': -6.5}, {'label': 'BKN +6.5', 'family': 'handicap', 'side': 'AWAY', 'line': 6.5}, {'label': 'Over 212.5', 'family': 'total', 'side': 'OVER', 'line': 212.5}, {'label': 'Under 212.5', 'family': 'total', 'side': 'UNDER', 'line': 212.5}]
input.margin: 1.073157894737
input.purpose: PRIMARY
input.total: 213.549210526316
rows:
label,family,side,line,w,p,l,final_p
CHA -6.5,handicap,HOME,-6.5,0.3623102385,0.0000000000,0.6376897615,0.3623102385
BKN +6.5,handicap,AWAY,6.5,0.6376897615,0.0000000000,0.3623102385,0.6376897615
Over 212.5,total,OVER,212.5,0.5313840639,0.0000000000,0.4686159361,0.5313840639
Under 212.5,total,UNDER,212.5,0.4686159361,0.0000000000,0.5313840639,0.4686159361
<!-- END KIT_RECEIPT points_from_centre -->

<!-- END CARD LOCAL-MINI20261129FROS7B21-G0002 -->

# RUNNING FOOTER
<!-- BEGIN FOOTER -->
| Field | Value |
|---|---|
| Last / next local event key | LOCAL-MINI20261129FROS7B21-G0002 / LOCAL-MINI20261129FROS7B21-G0003 |
| Next prospective card key | MINI20261129FROS7B21-G0003 |
| New canonical IDs | NONE |
| New cards / numeric / qualitative / NO_FORECAST | 2 / 2 / 0 / 0 |
| Requests registered / cards sealed | 2 / 1 |
| Pending events | 2; actual first play and settlement not verified |
| Mini status / import status | ACTIVE / PENDING |
| GitHub writes | G0001 registration 25e597a88587b6b465b5e01503070198d32657bd; G0002 registration f5257bcc28b4bfa8d2af34497e17d3af29705f2c and card drop 163f75aa9684dbd5587e71f6e8567baa5e79782e |
<!-- END FOOTER -->
