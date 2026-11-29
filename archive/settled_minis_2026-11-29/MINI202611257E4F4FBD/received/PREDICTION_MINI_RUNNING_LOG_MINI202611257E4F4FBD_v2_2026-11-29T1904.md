<!-- MINI-LOG-FORMAT: mini-log-10 -->
# Prediction Mini Running Log — MINI202611257E4F4FBD

## A. Authority snapshot
| Field | Value |
|---|---|
| Authority mode | PUBLISHED_MAIN_PINNED 16b40c070761ae7425b74f174d4d18a386af47aa; external research chat / ONE-CHAT-v3 |
| Repository / branch / read HEAD | danisgreat/Sports-Research / main / 16b40c070761ae7425b74f174d4d18a386af47aa |
| Relevant working differences | N/A — no repository working tree inspected or edited |
| Method / control / scoring / selection | MDS-2026.11.23-v29.4 / CR-2026.11.23-R2 / SCV-2026.11.18-v20 / SEL-2026.10.22-v4 |
| Prompt suite | P-2026.11.23-v29.4 |
| Active Combined Log | prediction logs/PREDICTION_LOG_COMBINED_11.md (CURRENT_STATE pointer) |
| Highest committed / next canonical ID | P-703 / P-704 (snapshot only; not reserved) |
| Outstanding local minis and keys | Repository active local mini NONE; other chats not inventoried; no carryovers supplied |
| MINI_KEY / first local event key | MINI202611257E4F4FBD / LOCAL-MINI202611257E4F4FBD-G0001 |
| First prospective card key | MINI202611257E4F4FBD-G0001 |
| New canonical ID / assignment stage | NOT_ASSIGNED / PROMPT_4_IMPORT |
| Issuing writer / lease start / lease expiry | This research chat / 2026-11-25T00:56:00+11:00 (session minute) / 2026-11-28T19:06:00+11:00 (same-chat renewal on continued owner request at 2026-11-27T19:06 AEDT; prior expiry 2026-11-27T12:36:10+11:00; no hand-over) |
| Lease hand-overs | NONE |
| Frozen for settlement | NO |
| Reading receipt / opened at | 2026-11-25 AEDT, session starting 00:56; exact per-file retrieval clocks not captured; see receipt below |
| Mode | LOCAL_MINI_STAGING / chat-owned ONECHAT_V1 / DROP-SEAL-v1 |

SPORTS_ONLY / MARKET_BLIND · RESEARCH_ONLY_NOT_CERTIFIED · CANONICAL_IMPORT_STATUS: PENDING

### Reading receipt
- Main HEAD: https://github.com/danisgreat/Sports-Research/commit/16b40c070761ae7425b74f174d4d18a386af47aa
- card-drops HEAD at setup: 5ac30150d9b5d275bfadae99abbdc9a63134bfe8 (read only)
- CURRENT_STATE.md: release, generated state and authority pointers; excerpt.
- CORE.md: operative ONECHAT authority and controls; excerpt.
- research/prompts/2_START_LOCAL_MINI.md: retrieved in full.
- drops/README.md: retrieved in full.
- research/external/ONE_CHAT_BRIEF_v29.2.md: retrieved in full.
- research/one_chat/RUNBOOK.md: retrieved excerpt including sections 1–7.
- CARD_AND_LOG_TEMPLATES.md: section 2 and beginning of section 3, pinned SHA.
- research/prompts/COMMON_OPERATING_PROTOCOL.md: excerpt, pinned SHA.
- research/external/EVALUATION_PLAN_v29.0.md: excerpt, pinned SHA.
- Initial unprefixed prompts/2_START_LOCAL_MINI.md returned 404; recovered using research/prompts/2_START_LOCAL_MINI.md.
- No sport-specific evidence, code execution, fixture research, repository-agent audit or full cross-chat duplicate inventory performed; no game supplied. Read sport template, source restrictions and kit before each forecast, as applicable.

## B. Local ID rules
Creating this mini consumes no canonical ID. One new event receives one stable LOCAL-MINI202611257E4F4FBD-G0001-style local key; canonical P-ID assignment happens only in prompt 4. Addenda/duplicates consume no local ordinal or canonical ID. Preserve local keys and issued source labels. Only an actual written/read-back new card advances the local footer. Return the complete updated .md after every game request. Only this issuing chat appends cards. Another writer must wait for lease expiry or recorded hand-over. Never append to a mini marked frozen.

### Prospective custody — ONE-CHAT-v3 / DROP-SEAL-v1
1. Preserve exact request, resolve official event identity and contract definitions, and check for duplicate events. Publish REQUEST.txt, EVENT.csv and CONTRACTS.csv atomically under drops/requests/<CARD_KEY>/ on card-drops. No forecast research until successful request registration is independently observed via the green seal-drops check.
2. Record offset-aware research start, research end, observed not-started source and time, outcome exposure, all required sport FACTS, and both sides of every contract (or UNPRICED). Follow STATS-ONLY-v2, source-access controls, and coherent line definitions. No odds, tips or market probabilities. Use actual kit receipts where applicable; do not invent executions.
3. Validate against original registered labels and all sides, source format, timestamps and coherence. If time permits, use drops/check/<CARD_KEY>.md and confirm CHECK_PASSED. Publish finished exact card under drops/cards/<CARD_KEY>.md before first play; verify workflow outcome and seal receipt. A drop or local file alone is not a seal. Never push directly to forecast-seals or main; do not overwrite prior drops or sealed cards. A refused unsealed card may be corrected in a new file before first play.
4. Preserve failures and unpriced rows. Do not backdate, settle or assign P-IDs in this research session. Prospective eligibility requires independent server seal before actual first play and later verified settlement under the registered plan.
5. Maximum ten games in this mini; keep separate intake and card keys. No automated settlement scheduled.

## C. Carryover and evidence queue
| ID | Event key | Queue | Original card / frozen pick table | Latest revision | Open field | Responsible actor | Next source + exact field | Due (ISO, tz) | Final-time basis | Last attempt | Scheduled automation |
|---|---|---|---|---|---|---|---|---|---|---|---|
NONE — no carryover supplied; other chat records not inventoried.

## D. Request intake
| Request key | Received (ISO, tz) | Event / alias as requested | Disposition | Card or addendum pointer, or no-card reason |
|---|---|---|---|---|

| MINI202611257E4F4FBD-G0001 | Exact receipt time not captured; before registration completion 2026-11-25T01:26:50+11:00 | Gulf Giants vs MI Emirates | BLOCKED — registered; outcome exposure; NO_FORECAST | LOCAL-MINI202611257E4F4FBD-G0001; [registration](https://github.com/danisgreat/Sports-Research/actions/runs/45414020653) |

| MINI202611257E4F4FBD-G0002 | 2026-11-25T12:51 AEDT (minute resolution) | Sam Houston State vs Washington State | CARD — registered; check passed; SEALED | LOCAL-MINI202611257E4F4FBD-G0002; [registration](https://github.com/danisgreat/Sports-Research/actions/runs/45528868979) |

| MINI202611257E4F4FBD-G0003 | 2026-11-25T19:03 AEDT (minute resolution) | Melbourne Renegades(W) vs Brisbane Heat(W) | CARD — registered; check passed; SEALED | LOCAL-MINI202611257E4F4FBD-G0003; [registration](https://github.com/danisgreat/Sports-Research/actions/runs/45573026770) |

| MINI202611257E4F4FBD-G0004 | 2026-11-26T10:58 AEDT (minute resolution) | CAR Hurricanes @ TB Lightning | CARD — registered; CHECK_PASSED; NOT_SEALED | LOCAL-MINI202611257E4F4FBD-G0004; [preflight](https://github.com/danisgreat/Sports-Research/actions/runs/45725591533) |
| MINI202611257E4F4FBD-G0005 | 2026-11-26T12:32 AEDT (minute resolution) | MTL Candiens @ COL Avalanche | CARD — registered; SEALED; timing admission pending | LOCAL-MINI202611257E4F4FBD-G0005; [seal](https://github.com/danisgreat/Sports-Research/actions/runs/45736756687) |

| MINI202611257E4F4FBD-G0006 | 2026-11-26T14:06 AEDT (minute resolution) | SA Spurs @ POR Trail Blazers | CARD — registered; SEALED; timing admission pending | LOCAL-MINI202611257E4F4FBD-G0006; [seal](https://github.com/danisgreat/Sports-Research/actions/runs/45747037827) |

| MINI202611257E4F4FBD-G0007 | 2026-11-27T10:57 AEDT (minute resolution) | MIA Heat @ NY Knicks | CARD — registered; SEALED; timing admission pending | LOCAL-MINI202611257E4F4FBD-G0007; [registration](https://github.com/danisgreat/Sports-Research/actions/runs/45914015800) |

| MINI202611257E4F4FBD-G0008 | 2026-11-27T19:06 AEDT (minute resolution) | Australia vs England 3rd T20I | CARD — registered; SEALED; timing admission pending | LOCAL-MINI202611257E4F4FBD-G0008; [registration](https://github.com/danisgreat/Sports-Research/actions/runs/45963215884) |

| MINI202611257E4F4FBD-G0009 | 2026-11-28T09:56 AEDT (minute resolution) | Western Kentucky vs Illinois | CARD — registered; SEALED; timing admission pending | LOCAL-MINI202611257E4F4FBD-G0009; [registration](https://github.com/danisgreat/Sports-Research/actions/runs/46079646847) |

# NEW LOCAL EVENT CARDS

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0001 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0001 · Cricket / ILT20 · Gulf Giants vs MI Emirates · 2026-11-24 Dubai

- **Status:** NO_FORECAST / OUTCOME_EXPOSURE / NOT_SEALED. Administrative retention only, not a prediction card eligible for prospective scoring.
- **Original request:** [REQUEST.txt](https://github.com/danisgreat/Sports-Research/blob/e6eb7a6e1fb925ce0514bb88771dff3339556d38/drops/requests/MINI202611257E4F4FBD-G0001/REQUEST.txt)
- **Event identity:** REQ:cricket:ilt20:gulf-giants:mi-emirates:2026-11-24T1430Z; derived identity as permitted by the plan; native official ID not verified before registration.
- **Schedule:** 2026-11-25T01:30:00+11:00 / 2026-11-24T18:30:00+04:00 / 2026-11-24T14:30:00Z. Official source: https://www.ilt20.ae/news/dp-world-ilt-20-season-5-desert-vipers-to-begin-title-defence-on-saturday-november-21-with-an-enthralling-clash-against-mi-emirates
- **Request drop commit:** e6eb7a6e1fb925ce0514bb88771dff3339556d38; all three files read back; registration workflow https://github.com/danisgreat/Sports-Research/actions/runs/45414020653 completed success at 2026-11-24T14:26:50Z. No forecast-seal push receipt; no direct write to main or forecast-seals.
- **Research start:** 2026-11-25T01:26:58+11:00 (after successful registration); **stop/save clock:** 2026-11-25T01:27:23+11:00 (observed after exposure; exact exposure instant not captured).
- **Outcome exposure:** search result for the exact fixture contained an apparent match result, inconsistent with other upcoming listings. Source https://www.sportsguff.com/scorecard/international-league-t20-2026-27/gulf-giants-vs-mi-emirates-5th-match ; not independently verified or used as a result. The official homepage also displayed apparently out-of-sequence season standings; not used. Official match-center rendered a loading state, not a verified not-started observation. Stop under ONE_CHAT_BRIEF_v29.2; no further modelling, outcome search, settlement or sealing.
- **Source access limitation:** official ILT20 robots.txt was inaccessible through web retrieval; official pages had already appeared in search and were opened before this access uncertainty was resolved. No numeric inputs adopted. Source access list dated 16 Nov was stale; blocked Cricbuzz/ESPNcricinfo results were not opened (incidental search snippets appeared).
- **Kit:** Cricket T20/ILT20 parameter row exists; no kit execution or simulation. No baseline frozen. No probabilities assigned.
- **Canonical ID:** NOT_ASSIGNED / PROMPT_4_IMPORT. No settlement performed. Retain registered request and report terminal NO_FORECAST disposition to repository operator; no permitted direct disposition write used by this chat.

| Label | Family | Side | Line | Probability |
|---|---|---|---:|---|
| L1 | TEAM_TOTAL | OVER | 174.5 | UNPRICED |
| L1 | TEAM_TOTAL | UNDER | 174.5 | UNPRICED |
| L2 | PERIOD | OVER | 51.5 | UNPRICED |
| L2 | PERIOD | UNDER | 51.5 | UNPRICED |

<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0001 -->

### Dated addendum — G0001 — 2026-11-25T01:29:29+11:00
- Owner clarified that play had not started. A new search returned listings reporting this fixture as upcoming/not started, including https://livescoretv.live/match/gulf-giants-vs-mi-emirates-2628053/ and https://sportsguff.com/scorecard/international-league-t20-2026-27/gulf-giants-vs-mi-emirates-5th-match . These listings are not independent official first-play evidence.
- The earlier apparent result could not be substantiated as belonging to this exact fixture. The original exposure report remains retained; clean inputs cannot be attested retrospectively. NO_FORECAST / NOT_SEALED unchanged for custody reasons, not a finding that the match had started. No numerical forecast, settlement or remote mutation performed.

### Research-only scenario addendum — G0001 — 2026-11-25 (AEDT)
- Repeated identical request; no new key or registration. Match listing at 01:31:37 AEDT showed MI Emirates elected to bat, 0/0, labelled live: https://www.cricketworld.com/match-predictions-international-league-t20-2026-5th-match-gulf-giants-vs-mi-emirates-november-24th/114505.htm . Only displayed match-state fields considered; exact first play not verified. Incidental search results included prediction-bearing and blocked-source snippets; no external predicted probabilities used. Original NO_FORECAST disposition remains for the registered prospective record.
- Illustrative nonqualified historical-input scenario, NOT a sealed forecast or ONECHAT_V1 card. League priors: ILT20 kit parameters n=133, innings mean 160.87 SD 30.25, powerplay mean 46.23 SD 11.85: https://github.com/danisgreat/Sports-Research/blob/main/research/external/kit/v24.15/KIT_PARAMETERS_v24.15.csv . Official prior match 21 Nov MI Emirates 174/8, powerplay 54/0: https://www.ilt20.ae/news/jordan-zahoor-star-as-mi-emirates-avenge-defeat-to-defending-champions-desert-vipers . Gulf Giants defended 168 against Sharjah: https://www.ilt20.ae/news/gulf-giants-beat-sharjah-warriorz-by-seven-runs-ilt20 . Not a complete L5/L10/L20 or availability audit; current XI and weather unverified.
- Executed 200000 Monte Carlo draws, NumPy default_rng seed 20261125; correlated normal league prior with assumed rho=0.55, 25% weight on single recent same-venue innings, 75% league prior; rounded and clipped to nonnegative, powerplay constrained to at most final total. Means before rounding/clipping 164.1525 and 48.1725; simulated means 163.98205 and 48.14803. Not repository kit execution, not validated calibration. Sensitivity recent-game weight 0/25/50%: full innings under 67.5475/63.5400/59.4350%; six-over under 67.2625/61.1075/54.7380%. Joint under 47.4580% in central scenario, assumption-sensitive.
- Scenario probabilities ONLY: L1 UNDER 0.6354, OVER 0.3646; L2 UNDER 0.611075, OVER 0.388925. No strong pick at 0.65 gate. No result search/settlement, remote write or seal performed in this addendum. No numeric forecast admitted to Track P; footer prospective counts unchanged.

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0002 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0002 · Basketball / NCAAB · Sam Houston at Washington State · 2026-11-24 PST

- Draft check commit 1a3274bb26460dc2ebcc39b250fa0493d75df7f6; [preflight workflow](https://github.com/danisgreat/Sports-Research/actions/runs/45529128964) CHECK_PASSED.
- Sealing drop commit 66f250488a2f98eca06d80fe09cc9abaa15b6b69; final workflow verification pending.
- Exact card Git blob 847366a3e34358b850c72ec3af958df3e29c3804; SHA-256 00b78298d0ac74841d1172bacdf43deee01ab093f79226876aa8acf6b163f20a.
- No canonical ID assigned; no settlement performed.

# MINI202611257E4F4FBD-G0002 — Sam Houston at Washington State
Research-only uncalibrated analyst primary; no strong pick. Main read authority 16b40c070761ae7425b74f174d4d18a386af47aa (session pin); request commit 24bc5f4009ab6d0f67480f915cd72ff28ab6a14d, registration workflow success 2026-11-25T12:52:59+11:00. Initial fixture discovery returned incidental historical sporting statistics before registration; numeric research and modelling performed after green registration. Request time is minute-resolution supplied context; research start recorded at first second after green check, source observations timestamped at the post-retrieval clock check, not separate per-page clocks.
FOX fixture showed scheduled 02:00 UTC and no score at the research clock; CBS tracker had a conflicting FINAL template label with empty score and no play, no outcome observed. https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306
No result or live score used. Incidental price-bearing fields rendered by search and sports pages were disregarded; no odds or predictions used in arithmetic. University schedule discovery only; robots retrieval failed for both university domains, no further direct opens. FOX and CBS public path robots checked. Source independence unknown.
Prior scores (team/opponent, chronological): WSU 61/76,71/83,71/72,123/87,79/63,74/78; SHSU 74/96,102/59,85/77,86/108,79/81,83/69. FOX last five and per-game season aggregates corroborate. https://www.cbssports.com/college-basketball/teams/WASHST/washington-state-cougars/schedule/ https://www.cbssports.com/college-basketball/teams/SAMHOU/sam-houston-bearkats/schedule/ https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306
Excluded Northwest (WA) and Howard Payne lower-division games from model centre. D1 season PF/PA WSU 71.2/74.4, SHSU 81.4/86.2; last three D1 WSU 74.6667/71, SHSU 82.6667/86. Equal offense/opposing defense average, 75% D1 season and 25% last three D1. Home edge 1.49 points from FAMILY_PRIOR:BASKETBALL_FIBA40, not NCAA calibrated. Regulation mean WSU 79.8533333 SHSU 76.8883333; margin SD 16, total SD 20 (above widened family floors 14.036 and 18.502). Custom NumPy Gaussian team scores, rounded nonnegative; repeated 5-minute overtime for ties, same covariance and means scaled by 1/8; N=200000 seed=20261125. Kit not executed, no frozen league baseline. Final mean WSU 80.14656, SHSU 77.11412, total 157.26068; P(WSU win)=0.574935; joint SHSU +6.5 and over 155.5=0.31287. Model scenario only, uncalibrated. Confirmed lineups, injury effect, opponent-adjusted ratings, pace, travel itinerary and full L10/L20 missing. No measured availability adjustments. No strong pick at 0.65 threshold. Sensitivity: season only SHSU cover 0.598755 and over 0.53022; 50% recent weight cover 0.566675 and over 0.53495; all opponents included cover 0.558225 and over 0.65471.
Registered endpoint FINAL_SCORE, action INCLUDE_OT explicitly includes overtime; alternative canonical parser spelling FULL_GAME_INCL_OT/STANDARD not used in request, semantics identical.
<!-- BEGIN ONECHAT_V1 MINI202611257E4F4FBD-G0002 -->
format: ONECHAT_V1
card_key: MINI202611257E4F4FBD-G0002
sport: Basketball
competition: NCAAB
home: Washington State
away: Sam Houston State
scheduled_start: 2026-11-25T13:00:00+11:00
request_at: 2026-11-25T12:51:00+11:00
research_start_at: 2026-11-25T12:53:00+11:00
research_end_at: 2026-11-25T12:53:44+11:00
not_started_source: https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306
not_started_observed_at: 2026-11-25T12:53:29+11:00
outcome_exposure: NONE

PICKS
label,family,side,line,p,lean,centre,availability_basis,result_source
L1,HANDICAP,AWAY,6.5,0.582735,,-3.03244,UNMEASURED,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306
L1,HANDICAP,HOME,-6.5,0.417265,,3.03244,UNMEASURED,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306
L2,TOTAL,OVER,155.5,0.532495,,157.26068,UNMEASURED,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306
L2,TOTAL,UNDER,155.5,0.467505,,157.26068,UNMEASURED,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306

FACTS
side,field,value,source,observed_at
HOME,season_games,6,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,season_score_for_pg,79.8,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,season_score_against_pg,76.5,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,last5_score_for_pg,83.6,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,last5_score_against_pg,76.6,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,last10_score_for_pg,MISSING,only six current season games verified,
HOME,last10_score_against_pg,MISSING,only six current season games verified,
HOME,rest_days,3,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,back_to_back,NO,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,key_absences,MISSING,no verified current injury report,
HOME,lineup_confirmed,MISSING,no confirmed starting five,
HOME,venue,Beasley Coliseum,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
HOME,travel_km,MISSING,actual itinerary not established,
HOME,opponent_strength,MISSING,no measured opponent rating,
HOME,opponent_strength_method,MISSING,division filter is analyst methodology not observed fact,
HOME,availability_effect,MISSING,no measured player effect,
HOME,adjustment_basis,MISSING,analyst model assumptions described above,
HOME,last20_score_for_pg,MISSING,only six current season games verified,
HOME,last20_score_against_pg,MISSING,only six current season games verified,
AWAY,season_games,6,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,season_score_for_pg,84.8,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,season_score_against_pg,81.7,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,last5_score_for_pg,87,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,last5_score_against_pg,78.8,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,last10_score_for_pg,MISSING,only six current season games verified,
AWAY,last10_score_against_pg,MISSING,only six current season games verified,
AWAY,rest_days,4,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,back_to_back,NO,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,key_absences,MISSING,no verified current injury report,
AWAY,lineup_confirmed,MISSING,no confirmed starting five,
AWAY,venue,Beasley Coliseum,https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306,2026-11-25T12:53:29+11:00
AWAY,travel_km,MISSING,actual itinerary not established,
AWAY,opponent_strength,MISSING,no measured opponent rating,
AWAY,opponent_strength_method,MISSING,division filter is analyst methodology not observed fact,
AWAY,availability_effect,MISSING,no measured player effect,
AWAY,adjustment_basis,MISSING,analyst model assumptions described above,
AWAY,last20_score_for_pg,MISSING,only six current season games verified,
AWAY,last20_score_against_pg,MISSING,only six current season games verified,
<!-- END ONECHAT_V1 MINI202611257E4F4FBD-G0002 -->

<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0002 -->

### G0002 sealing receipt (appended after issuance)
- SEALED on forecast-seals at server time 2026-11-25T01:56:09Z / 12:56:09 AEDT, 3 min 51 s before scheduled start. GitHub workflow completed success: https://github.com/danisgreat/Sports-Research/actions/runs/45529248994 . Actual first play remains to be independently verified at settlement; no settlement performed.
- Evidence CSV G0002_PRIOR_GAMES.csv SHA-256 d0c54ce661a99e43b936e11889459d609f25913667ca11709c642721bb3511d2. Local exact forecast bytes verified against Git blob.

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0003 -->
# MINI202611257E4F4FBD-G0003 — Melbourne Renegades(W) vs Brisbane Heat(W)
Analyst primary, uncalibrated. Forecast conditional on Brisbane batting first in an uninterrupted scheduled 20-over innings; toss and both XIs unverified. No strong pick. Request drop 1323e55a971098fb991edd019be276bf2dcfe9d1, registration workflow 45573026770 completed success at 19:04:47 AEDT. Research began after success at the clock check 19:04:51; official series explicitly listed Match 33 as Upcoming, observed at the clock check 19:05:45. Source observations use post-retrieval clock check rather than per-page time. No live/final result of this fixture observed. Initial fixture discovery before registration incidentally showed historical news snippets; game-specific evidence reopened after successful registration. Cricket Australia robots.txt allowed all paths. Source independence unknown. No market data used.
Evidence: Brisbane first innings 154 vs Sixers Oct 30 https://www.cricket.com.au/news/4601414 ; 178 vs Thunder Nov 1 https://www.cricket.com.au/news/4602353/wbbl12-match-report-sydney-thunder-brisbane-heat-heather-knight-grace-harris-laura-harris-phoebe-litchfield-georgia-redmayne-orla-prendergast ; 184 vs Adelaide Nov 5 https://www.cricket.com.au/news/4604748/match-report-adelaide-strikers-brisbane-heat-charli-knott-century-laura-wolvaardt-tahlia-mcgrath-grace-harris-yastika-bhatia ; 225 vs Thunder Nov 19 https://www.cricket.com.au/news/4611299 . Mean of verified four 185.25, not complete L5. Nov 22 chase 142 and six-over 46/1, excluded from first-innings mean: https://www.cricket.com.au/news/4612607/adelaide-strikers-brisbane-heat-wbbl12-womens-big-bash-league-highlights-report-scores-mcgrath-wolvaardt-mushangwe?tags=9037 . Nov 12 chased 166 at Junction Oval with seven balls left https://www.cricket.com.au/news/4608112/wbbl12-melbourne-stars-brisbane-heat-amy-jones-meg-lanning-t20-cricket . Renegades conceded 159 to Stars at Junction Oval Nov 22, match abandoned in chase https://www.cricket.com.au/news/4612671/melbourne-stars-renegades-derby-wbbl12-womens-big-bash-league-highlights-report-scores-jones-lanning-matthews-flintoff . Both chasing finals, Brisbane 4-4 NRR +0.595, Melbourne 3-4-1 NRR -0.38 https://www.cricket.com.au/news/4608476 . Jess Jonassen out for season, Harris/Knott strong opener pairing https://www.cricket.com.au/news/4609709 . No measured availability effect; no specific pitch/rain adjustment; no verified exact venue average or complete history/lineup. Weather search returned conflicting timing, no verified match-window rain probability.
Kit row Cricket T20/WBBL (353 historical games, first innings mean 153.49 SD 27.96, six-over mean 38.86 SD 10.07; sensitivity-only unvalidated). Explicit custom implementation of the published T20_WOMEN first-innings phase table and cricket_innings algorithm, not original kit file executed. N=200000 seed=20261125, run_scale=2.7 (analyst proposal), wicket_scale=1, lognormal innings shock SD 0.25. Raw simulated full innings mean 161.02737 SD 18.36211, six-over mean 47.265875 SD 9.571435. Raw margins too narrow and checkpoint mean too high relative to competition row; affine joint scenario transformation (not the original kit), round and clamp 0<=checkpoint<=total. Target total mean=(8*153.49+154+178+184+225)/12=164.0766667, checkpoint target=38.86*target total/153.49. Target widths 32 and 12 above historical SDs. Final mean total 164.07722, checkpoint 41.489865; correlation 0.6603828; 80% intervals 124–206 and 26–58. P(over 156.5)=0.596165; P(under 44.5)=0.601775; joint=0.25363. Sensitivity league-only over total .467325 under checkpoint .67697; exclude 225 over total .532205 under checkpoint .64033; higher weight over total .65906 under checkpoint .561425. No frozen league comparator in registered request. No market probabilities. Reproduction script hashes: G0003_sim.py a1cf508a5963b6ebc89a4eea70e423673ac0c199e9e857c5cdcfddd9e96e0f37; G0003_model.py 7321a0636b985caa99f6c024a1df52822cc708911f4166d57c5e447900781db7; G0003_model_receipt.jsonl a0992163460160c317b95e65862f334c20b803a1832680e57d0598d056ab95d6. No outcome/settlement performed.
<!-- BEGIN ONECHAT_V1 MINI202611257E4F4FBD-G0003 -->
format: ONECHAT_V1
card_key: MINI202611257E4F4FBD-G0003
sport: Cricket
competition: T20 BBL women
home: Melbourne Renegades(W)
away: Brisbane Heat(W)
scheduled_start: 2026-11-25T19:10:00+11:00
request_at: 2026-11-25T19:03:00+11:00
research_start_at: 2026-11-25T19:04:51+11:00
research_end_at: 2026-11-25T19:05:54+11:00
not_started_source: https://www.cricket.com.au/matches/series/CA:4687
not_started_observed_at: 2026-11-25T19:05:45+11:00
outcome_exposure: NONE

PICKS
label,family,side,line,p,lean,centre,availability_basis,result_source
L1,TEAM_TOTAL,OVER,156.5,0.596165,,164.07722,UNMEASURED,https://www.cricket.com.au/matches/CA%3A40653/melbourne-renegades-women-brisbane-heat-women-match-33
L1,TEAM_TOTAL,UNDER,156.5,0.403835,,164.07722,UNMEASURED,https://www.cricket.com.au/matches/CA%3A40653/melbourne-renegades-women-brisbane-heat-women-match-33
L2,PERIOD,OVER,44.5,0.398225,,41.489865,UNMEASURED,https://www.cricket.com.au/matches/CA%3A40653/melbourne-renegades-women-brisbane-heat-women-match-33
L2,PERIOD,UNDER,44.5,0.601775,,41.489865,UNMEASURED,https://www.cricket.com.au/matches/CA%3A40653/melbourne-renegades-women-brisbane-heat-women-match-33

FACTS
side,field,value,source,observed_at
HOME,venue_first_innings_avg,MISSING,exact venue aggregate unavailable,
HOME,last5_first_innings_avg,MISSING,complete five first innings not verified,
HOME,last5_powerplay_avg,MISSING,complete five powerplays not verified,
HOME,key_absences,MISSING,no verified match-specific absence report,
HOME,lineup_confirmed,MISSING,playing XI not displayed in retrieved match centre,
HOME,batting_first,MISSING,toss not verified,
HOME,rain_probability_pct,MISSING,match window probability not verified,
HOME,venue,Junction Oval,https://www.cricket.com.au/matches/series/CA:4687,2026-11-25T19:05:45+11:00
HOME,travel_km,MISSING,actual itinerary unknown,
HOME,opponent_strength,MISSING,no measured strength rating,
HOME,opponent_strength_method,MISSING,no verified adjustment measure,
HOME,availability_effect,MISSING,no measured player effect,
HOME,adjustment_basis,MISSING,analyst assumptions in narrative not observed facts,
HOME,last10_first_innings_avg,MISSING,complete ten first innings not verified,
HOME,last20_first_innings_avg,MISSING,complete twenty first innings not verified,
AWAY,venue_first_innings_avg,MISSING,exact venue aggregate unavailable,
AWAY,last5_first_innings_avg,MISSING,complete five first innings not verified,
AWAY,last5_powerplay_avg,MISSING,complete five powerplays not verified,
AWAY,key_absences,Jess Jonassen out of tournament,https://www.cricket.com.au/news/4609709,2026-11-25T19:05:45+11:00
AWAY,lineup_confirmed,MISSING,playing XI not displayed in retrieved match centre,
AWAY,batting_first,MISSING,toss not verified,
AWAY,rain_probability_pct,MISSING,match window probability not verified,
AWAY,venue,Junction Oval,https://www.cricket.com.au/matches/series/CA:4687,2026-11-25T19:05:45+11:00
AWAY,travel_km,MISSING,actual itinerary unknown,
AWAY,opponent_strength,MISSING,no measured strength rating,
AWAY,opponent_strength_method,MISSING,no verified adjustment measure,
AWAY,availability_effect,MISSING,no measured player effect,
AWAY,adjustment_basis,MISSING,analyst assumptions in narrative not observed facts,
AWAY,last10_first_innings_avg,MISSING,complete ten first innings not verified,
AWAY,last20_first_innings_avg,MISSING,complete twenty first innings not verified,
<!-- END ONECHAT_V1 MINI202611257E4F4FBD-G0003 -->

<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0003 -->

### G0003 sealing receipt (appended after issuance)
- SEALED on forecast-seals at server time 2026-11-25T08:08:16Z / 19:08:16 AEDT, 1 min 44 s before scheduled start. Workflow completed success: https://github.com/danisgreat/Sports-Research/actions/runs/45573569447 . Actual first play remains to be independently verified at settlement; no settlement performed.
- Local exact card verified against Git blob a02547de0cf51a77eaa5ae22916134fb47d729c0. Evidence CSV G0003_PRIOR_GAMES.csv SHA-256 0a894feff3ab02773bea1186460726a780659974b759f0a04fbc9ff831711c41.

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0004 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0004 · Ice Hockey / NHL · Carolina at Tampa Bay · 2026-11-25
- Reconciled from immutable GitHub preflight, not a newly issued forecast. [Full card](https://github.com/danisgreat/Sports-Research/blob/c50e4ab305d5897a6a444b0004414f2ec9b48526/drops/check/MINI202611257E4F4FBD-G0004.md), Git blob 934430d6cf01749e6ea667ce3bb8cdf7a59ecab8.
- Registration passed at 10:59:17 AEDT. Preflight workflow 45725591533 explicitly returned CHECK_PASSED at 11:01:27 AEDT. No final card drop was made; no prospective seal. Do not backfill a seal. No settlement performed.
- Frozen card probabilities: CAR winner 0.5397; TB winner 0.4603; over 6.5 0.502655; under 6.5 0.497345. Full card records evidence and limitations. The locally retained record is a pointer, not a byte-identical card copy.
<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0004 -->

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0005 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0005 · Ice Hockey / NHL · Montreal at Colorado · 2026-11-25
- NHL:2026020397. Official scheduled start 2026-11-26T12:30:00+11:00. Original request retained with 12:37 AM; interpretation 12:37 PM is an estimate only.
- Request commit ac5d0059c7d0ec038d9e93828c59f0ea9ee34271; registration workflow 45736509255 succeeded at 2026-11-26T12:33:54+11:00.
- [Full published forecast card](https://github.com/danisgreat/Sports-Research/blob/9791e60e736e90710e64ae3168e38c1109b14141/drops/cards/MINI202611257E4F4FBD-G0005.md), Git blob 06d70c5d21c14ba7863a06de6be5ae6b7f447f00. Local mini retains pointer rather than byte-identical full card.
- Model: 200,000 independent Poisson paths including OT/SO, seed 20261126; team score expectations COL 3.54703 MTL 2.929265, total 6.476295. Exact probabilities COL .600194908 and over .493490397. Model receipt/code retained locally. No strong selection. Custom implementation, not original kit execution. No calibrated probability claim.
- Contract probabilities: COL winner .59899; MTL winner .40101; over 6.5 .492255; under .507745. All conditional on registered full-game including OT/SO settlement.
- Source/status limitations: CBS tracker displayed a preview and empty period scores; official NHL game centre did not expose state. Actual first play not verified. Market fields incidentally surfaced but were not used; incomplete histories and unmeasured availability effects. Pre-registration fixture discovery also exposed incidental historical data; no clean pre-registration boundary claimed. Full limitations retained in remote card.
- Direct final drop instead of separate preflight given imminent estimated puck drop. [Workflow 45736756687](https://github.com/danisgreat/Sports-Research/actions/runs/45736756687) completed success and explicitly returned SEALED, server time 2026-11-26T01:36:03Z / 12:36:03 AEDT. This is 6 min 3 s after scheduled start and 57 s before interpreted user estimated start, not verified first play. Prospective admission pending actual first-play capture and other controls. No settlement performed.
- Local code SHA256 5b9ca03acc3f466679c0b6e124abe273f07dcaecb454f2a8addefbb676d9b2ce; receipt SHA256 d2b14c7d24a4c7978238f68852f4377233375a9c6249a61bc8c529f81f30b90f.
<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0005 -->

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0006 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0006 · Basketball / NBA · San Antonio at Portland · 2026-11-25
- NBA:0022600063. Official start 2026-11-26T14:00:00+11:00; user estimated 14:10. Request commit ef915b44e6a233d1315fa181f9ce42bb34a1c92e; registration workflow 45746815116 succeeded at 14:07:36 AEDT. Research began 14:07:41; official NBA scoreboard explicitly showed PREGAME at post-retrieval clock 14:08:36. CBS tracker conflicting FINAL label with empty scoreboard; actual first play unverified. No outcome observed; incidental market and prediction snippets not used as model inputs. Source path checks incomplete.
- [Full frozen card](https://github.com/danisgreat/Sports-Research/blob/e9052386f6ae8d7589ad6b88a79b3a863416b657/drops/cards/MINI202611257E4F4FBD-G0006.md), Git blob 6a91dda85e89bb89049efcbc41609f386510a0d1. Local mini retains pointer, not full byte-identical copy.
- Model 200,000 simulations, seed 20261126; custom TB-2-MD and rounded bivariate normal with OT. Original kit file not executed; uncalibrated. Mean SAS 113.021865 POR 109.458725 total 222.48059; SAS margin 3.56314. Contract probabilities SAS -3.5 .50913; POR +3.5 .49087; over 225.5 .436275; under .563725. No strong selection. Full histories, confirmed starting five, opponent-adjusted efficiency, pace, measured player impact not verified. Model code SHA256 dcd1e25aa3b95355bb805ebcf9be86cb3d547b9a11e6c40def2c670325160a35; receipt SHA256 2e69798ae4d1df40e24817de24ab7258aadd922d5db4c9b0922a5be6de004a4c.
- Final forecast drop pushed directly without preflight; workflow 45747037827 pending verification. No settlement.
<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0006 -->


### G0006 sealing receipt and original-kit audit (appended after issuance, 2026-11-26 AEDT)
- Workflow 45747037827 returned SEALED at 2026-11-26T03:09:44Z / 14:09:44 AEDT; actual first-play verification pending. https://github.com/danisgreat/Sports-Research/actions/runs/45747037827
- Post-issuance SENSITIVITY audit only; no outcome retrieved, no new forecast or settlement, no changes to frozen probabilities or sealed bytes. Pinned main commit 16b40c070761ae7425b74f174d4d18a386af47aa. Original sr_kit.py Git blob 367cfefecafbd69b0384e0cec064da5105a4c503 and full KIT_PARAMETERS_v24.15.csv Git blob 3d0c406b25c6f09e946974effab87db3dbdbca18 independently matched local bytes.
- SR-KIT-v24.15 tb2_centre and points_from_centre, NBA parameter row, same rounded pregame rates and no added availability adjustments. Regulation total 221.870263157895, home margin -3.543684210526; final mean SAS 113.036104 POR 109.482179 total 222.518282. Exact grid probabilities SAS -3.5 0.5084111986, POR +3.5 0.4915888014, over 225.5 0.4362384367, under 0.5637615633. Qualification REFERENCE_ARITHMETIC_UNCALIBRATED. Ranking unchanged. This does not establish predictive skill or change prospective scoring.
- Kit SHA-256 925aeecaa4fbae7fff0d91f30830cc953d00b165702bf303ba7e38102f8404f2; full parameters SHA-256 199e3ad7f8f6653ea3480571967b70c7b3b3810916094d3e85da6d9af9ff0d06; normalized KIT_RECEIPT SHA-256 f75493054c754bfec5eafc5c672a223ca38fb4041a77108afceb5e3154122e03. Receipt, JSON results, original kit and full parameter file retained in G0006_original_kit_audit.zip. Repository verifier command not executed; direct original kit execution verified locally.

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0007 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0007 · Basketball / NBA Cup · Miami at New York · 2026-11-27 EST
- NBA:0022600064. Official start 2026-11-28T11:00:00+11:00, corrected from user date Nov 27 AEDT; estimate 11:10 on Nov 28. Registration commit 5bb2cecd651692f3f2ac34625026cc0458bfb5bc; workflow 45914015800 succeeded 2026-11-27T10:59:24+11:00.
- Research 11:02:17–11:03:17 AEDT (post-retrieval clock observations); CBS schedule shows target as future at 11:02:54, official team game page confirms time. No target outcome observed. Incidental market fields not used; source access and exact observation clock limitations disclosed in remote card.
- [Frozen full card](https://github.com/danisgreat/Sports-Research/blob/37f4cb00ec0114f748911aa14c529ccdff34d6d2/drops/cards/MINI202611257E4F4FBD-G0007.md), Git blob 44e549139025aeb9782dfa1b2b3c191052cee7ff. Local pointer, not a byte-identical local card copy.
- Original unmodified SR-KIT-v24.15 and full parameter CSV verified against pinned Git blob hashes. Original TB2 centre and points_from_centre PRIMARY executed. Rounded season rates NYK 109.6/103.2 n18, MIA 119.7/118.9 n17, last5 NYK 108.8/101.0 and MIA 125.8/116.2, last10 NYK 109.3/101.6 and MIA 120.8/115.5. Both one full rest day. Official injury report 17:00 EST Nov26: Anunoby doubtful; Clarkson, Drummond, McBride questionable; Antetokounmpo and Wiggins probable. Starting fives unconfirmed; no measured injury adjustment; no full L20 or opponent-adjusted efficiency/pace verified.
- Exact grid P(NYK -3.5)=.5926657214, P(MIA +3.5)=.4073342786, P(over 223.5)=.4965070236, P(under)=.5034929764. Mean NYK 115.133831 MIA 108.361474 total 223.495306 margin 6.772357; uncalibrated. Supplemental 200000 draws from exact grid, seed 20261127. No strong selection. KIT_RECEIPT SHA256 551799ff9f1691e283d483e285851df4c7b1d23166d3d7ff249fa89fc5b3bd0e. Repository verifier command not executed. Original kit, complete parameters, script, prior game CSV, receipt and results in G0007_original_kit_audit.zip.
- Direct card drop (no separate preflight), [Workflow 45914521559](https://github.com/danisgreat/Sports-Research/actions/runs/45914521559) completed success and explicitly returned SEALED at server time 2026-11-27T00:04:33Z / 11:04:33 AEDT, 23 h 55 min 27 s before scheduled start. Actual first-play capture remains necessary for prospective admission. No settlement performed.
<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0007 -->

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0008 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0008 · Cricket / Men's T20I · Australia vs England · 2026-11-27
- CA:40182. Official scheduled start 2026-11-27T19:15:00+11:00. Registration commit f0af4e831a782569291be9ced705f8a076b0e688; workflow 45963215884 succeeded at 19:08:00 AEDT.
- Research 19:08:01–19:09:31 AEDT; start second estimated from workflow; official series page displayed Upcoming at post-retrieval clock 19:08:33. No target outcome observed. Incidental market/prediction snippets not used; source access and clock limits recorded in remote card.
- [Frozen full card](https://github.com/danisgreat/Sports-Research/blob/85a798ceec8ac6ef994042154cf856939b4505c7/drops/cards/MINI202611257E4F4FBD-G0008.md), Git blob 5579f08f00c4e83f06b0490eba9b2746a163deff; local pointer not byte-identical local card copy.
- England won toss and elected to bowl; confirmed XIs from CA. Owen and Stanlake replace Edwards and Shaw; Johnson calf niggle. Scattered showers and pregame covers; full-innings scenario, no numeric weather or injury adjustment. AUS prior 184/8 and 58/4 Nov24; 191/7 chase Nov21 with indexed 53/2 PP; 196/5 first innings Jun19. ICC indexed venue last-five T20 mean 196; composition not verified. CA prior 2026 scoring rate 8.2/over. Full L5/L10/L20 and measured availability effects missing.
- Primary uncalibrated joint-normal scenario with weighted centres 179.821 and 52.554, SD 48.32 and 14.85, assumed rho .5, 200000 trials seed 20261127. Means 179.94281 and 52.56008. Probabilities over192.5 .39714 under .60286; over58.5 .345355 under .654645. Joint both under .47089. No robust strong selection; conditional on full scheduled innings.
- Original unmodified SR-KIT-v24.15 and complete parameter file Git blob hashes verified. Original K.run cricket_innings SENSITIVITY executed: N200000 seed 20261127, run_scale1.8 wicket_scale1 scale_sd .25. Under192.5 .733335; under58.5 .67718; raw mean 178.49921 SD22.68745. Original phases excerpt of 20 relevant T20_MEN first-innings rows matches retrieved header+rows FNV1a32 1032794d; full phase file not materialized; excerpt SHA256 f79a79bbbac572e4382937324f00446701a5c12dac709148d78f8dd5aa6b8437. Original kit prohibits primary cricket admission. Separate repository verifier not run. Audit ZIP contains original source, full parameters, excerpt, execution script, results, receipt, evidence CSV.
- Direct final drop without separate preflight. [Workflow 45963612274](https://github.com/danisgreat/Sports-Research/actions/runs/45963612274) completed success and explicitly returned SEALED at server time 2026-11-27T08:10:54Z / 19:10:54 AEDT, 4 minutes 6 seconds before scheduled start. Actual first-play capture remains necessary for prospective admission. No settlement performed.
<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0008 -->

<!-- BEGIN CARD LOCAL-MINI202611257E4F4FBD-G0009 -->
## Card · LOCAL-MINI202611257E4F4FBD-G0009 · Basketball / NCAAB · Western Kentucky at Illinois · 2026-11-27 CST
- Official Illinois game ID 29439, State Farm Center, 2026-11-28T10:00:00+11:00 scheduled. User explicitly provided WKU -26.5 and Illinois +26.5, preserved literally. Incidental Fox market section showed opposite signs; not used as model inputs. Verify intended sign before interpretation. Registration commit c2e226702bba40935a14c9b79f05f627c56c3193; [workflow 46079646847](https://github.com/danisgreat/Sports-Research/actions/runs/46079646847) completed successfully at 09:57:36 AEDT.
- Research 09:57:37–09:58:27 AEDT; start second estimated after workflow readback; official WKU schedule and Fox fixture page showed scheduled game without target score at clock 09:57:50. No target outcome seen. Incidental historical information prior to registration and market fields during retrieval disclosed in frozen card; excluded from numeric inputs. Illinois robots unavailable; indexed official snippets and allowed Fox/WKU pages used.
- Illinois 6-1, season 764/498 points; WKU 5-2, 569/467; D1-only WKU n5 409/368. Last5 ILL 106.4/76.6, WKU 80.8/72.2. ILL three and WKU four full rest days. Mirkovic and Davis unavailable, Brown uncertain; lineups not confirmed, no quantified adjustment. Opponent-adjusted ratings, travel and full L10/L20 not verified.
- Original kit and complete parameters verified Git blobs 367cfefecafbd69b0384e0cec064da5105a4c503 and 3d0c406b25c6f09e946974effab87db3dbdbca18. Exact K.tb2_centre and K.run points_from_centre, uncalibrated family proxy (no NCAAB row); two non-D1 WKU games excluded. Regulation centre total 169.219841269841, margin 25.188412698413. Analyst uncertainty widths both 25, wider than default due to small sample, schedule mismatch and leverage of extreme margins. Final mean total169.4461166841, margin25.2134193883. Exact primary P(ILL+26.5)=.9806632886; P(WKU-26.5)=.0193367114; P(over175.5)=.4039927871; P(under)=.5960072129. Supplementary 200000 original-grid samples seed20261128; 80% total interval 137–202. Default kit .9998849006 Illinois cover and .6305256985 under; remove three Illinois blowouts and widen .9210327563/.6328932972. No guarantee of tail calibration. Separate verifier not executed.
- Evidence CSV SHA256 a18b1325ba06ab84b39ecba23d34f6ca5e7b663786622c5275547d10ee363d18; primary receipt SHA256 59b1362d8ada8dd94559d850a435aafed308fa061f055e0b968e2877e7bded1b; audit ZIP SHA256 08ff88af822fd94bcc7b82ba665779ff64bf032685320edf5c682e038bbd7dc8. [Frozen full card](https://github.com/danisgreat/Sports-Research/blob/ccf51816f810d82227c7688b6a1f535ec86b8cd8/drops/cards/MINI202611257E4F4FBD-G0009.md), Git blob 499f0d1e51726b70044104519bfee6b625bd11b5; local pointer, not byte-identical card. Direct drop without separate preflight. [Seal workflow 46079827977](https://github.com/danisgreat/Sports-Research/actions/runs/46079827977) completed successfully and explicitly returned SEALED at 2026-11-27T22:59:40Z / 2026-11-28T09:59:40+11:00, 20 seconds before scheduled start. Actual first-play capture remains necessary. No settlement performed.
<!-- END CARD LOCAL-MINI202611257E4F4FBD-G0009 -->


### G0007 revised-contract addendum — 2026-11-28T10:55:46+11:00
Original request (same fixture, not a new event):
```text
Upcoming Basketball Game: MIA Heat @ NY Knicks, NBA,
Estimated Game Time Start: 27 November 2026, 11:10 AM AEDT (can be delayed so continue the process as normal)

Knicks -2.5
Heat +2.5
Combined Total Points: Over/Under 221.5 Points
```
- Corrected scheduled start 2026-11-28T11:00:00+11:00. Same NBA:0022600064, original G0007 seal remains final. Local research-only reprice, not a new prospective card, no new registered contracts or settlement. Original kit and parameters matched pinned blobs; original probabilities reproduced within 1e-10 locally. Frozen centre unchanged; K.run purpose SENSITIVITY. Knicks -2.5 0.6201913788; Heat +2.5 0.3798086212; Over 221.5 0.5370768354; Under 221.5 0.4629231646. Supplementary 200000 original-grid samples, seed 20261127. Receipt normalized SHA256 aa0952f8bb835ec737e27570b8400fce8706ab89fb62826d823248027f28f6c0.
- Official NBA 18:00 EST Nov27 injury report https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-11-27_06_00PM.pdf page 1 inspected: Antetokounmpo and Wiggins available; Anunoby, Clarkson, Drummond, McBride out; Towns questionable. No independently measured effects or confirmed starting lineups. No quantitative adjustment to the frozen centre; hypothetical scenarios only. NYK -3 points: Knicks cover 0.542359, over 0.476809; MIA -3 points: Knicks cover 0.693409, over 0.475197; MIA +3 points: Knicks cover 0.542362, over 0.597763; NYK -6 points hypothetical: Knicks cover 0.462847, over 0.416863. No robust strong selection. NBA game preview displayed scheduled time without target score at retrieval; no first-play certification for this addendum. No market inputs; incidental search result titles contained market references.
- One-card-per-game rule: no new ordinal, no remote mutation, original sealed card unchanged, 9/10 unique games.

# RUNNING FOOTER
<!-- BEGIN FOOTER -->
| Field | Value |
|---|---|
| Last local event key / next local event key | LOCAL-MINI202611257E4F4FBD-G0009 / LOCAL-MINI202611257E4F4FBD-G0010 |
| Next prospective card key | MINI202611257E4F4FBD-G0010 |
| New canonical IDs assigned | NONE; assignment only in PROMPT_4_IMPORT |
| Repository next-ID snapshot | P-704 |
| New cards / numeric / qualitative / NO_FORECAST | 9 / 8 / 0 / 1 |
| Pending events / unresolved evidence records | 0 / 0 within this mini |
| Requests registered / cards sealed | 9 / 7 |
| Local mini status / import status | ACTIVE / PENDING |
| GitHub writes performed | YES — registration, preflight and card drop on card-drops; workflow sealed G0002, G0003, G0005 and G0006 on forecast-seals; G0004 preflight only; G0007 workflow sealed on forecast-seals; G0008 workflow sealed on forecast-seals; G0009 workflow sealed on forecast-seals |
<!-- END FOOTER -->
