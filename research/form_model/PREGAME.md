# Pregame research for two picks

**Decision per game** — Give two only when the joint forecast has enough support. Otherwise give one or pass. Record the reason even when there is no play. A request for a pair across different games needs a separate evaluation.

## From pasted request to evidence

1. Run `python -m ml.form_model plan research/form_model/example_requests.txt` or pass a new UTF-8 text file in the same format. The offline plan keeps the supplied lines, sides and periods and lists the facts and possible sources to check. A link in this plan is a lead. Open it, check its scope and read the actual evidence before crediting it.
2. Verify both sides, native event ID, competition, stage, stadium, home or neutral designation, local date and UTC start against the official fixture or draw. Check game status again immediately before freezing. For a delay, record the official new start or dated not-started status. If play began or pregame status is uncertain, stop. Archive a completed game separately. Never use a current recap to recreate pregame knowledge.
3. Preserve the original text. Confirm scoring period, overtime, shootout, retirement, shortened-game and push rules for each supplied line. If ambiguity matters, hold the affected line. Do not add a market. Do not use prices, previews with picks, or the supplied threshold to set the team's strength.
4. Start with the league, competition, event organiser or national federation. Then check each club's official announcements, official match centre, squad updates, suspension list and coach comments. Use credentialed local reporting for context and official meteorological services for weather at the venue and start hour. Check original publication time and updates in the source timezone. Two articles quoting the same press conference count as one source. Use only free sources permitted by the repository. Where a source fails, try an independent permitted alternative and retain the gap if it remains.
5. Capture a row for each observation in [the evidence template](evidence_template.csv). Keep **confirmed**, **projected**, **conflicting** and **unavailable** separate. Save the link, timestamp, supporting excerpt or permitted capture and a hash. Track superseded versions. Never convert a missing injury report into a healthy lineup. A fact used in a historical fit must have been observable before that prediction cutoff.
6. Collect the season, last 5, 10 and 20, strength of opposition, venue, rest, travel and schedule. Use possessions, innings, drives, sets or minutes as appropriate. Shrink small samples. Separate changes in roster or coaching from schedule changes. Check whether an absence is already reflected in recent form.
7. Recheck when the official lineup, toss, warmup or scratch report becomes available. If the request arrives close to the start, prioritise status, confirmed personnel and the facts most likely to change a side. Record a fresh cutoff for every change. Avoid any in-play information.

## What to measure

| Sport | Decisive research | Model needed for the supplied lines |
|---|---|---|
| Basketball | Starting five, rotation minutes, minutes caps, usage, replacement depth, possessions, efficiency, rebounding, travel | Simulate paired team scores at a common pace, with overtime when included. Check both spread and total in each outcome. |
| Soccer | XI, keeper, formation, substitutions, rest, first-half chances, set pieces, crosses, opponent corners allowed, weather | Separate scoring by half. Model corners conditional on game state. First-half and full-time goals overlap. |
| Cricket | Match format, confirmed XI, toss, batting first, batting positions, powerplay and death bowling, pitch, dew, rain | Model the same innings ball by ball. Six-over runs are part of the twenty-over total. Verify the named team bats first and the shortened-innings rules. |
| Tennis | Official order of play, surface, indoor status, serve and return by surface, workload, injury, retirement terms | Model points, games, tiebreaks and sets. The match winner can lose the games handicap. |
| Ice hockey | Starting goalies, scratches, lines, special teams, rest, travel | Separate regulation, OT and shootout. Both −0.5 sides can lose on a regulation tie. With a deciding goal they can be opposite sides of one winner market. Never flip a sign automatically. |
| Rugby league | Final team, spine, kicking, bench, field position, travel, weather | Model tries, conversions and other scoring jointly. Check golden point and neutral finals venue. |
| Rugby union | XV, replacements, kicker, set pieces, discipline, referee, wind | Separate 80 minutes from extra time and preserve draw outcomes. |
| American football | Starting QB, line, receivers and secondary, opponent strength, pace, wind, travel | Model drives and scoring increments including OT when required. In Away @ Home the second team hosts. |
| Baseball | Starting pitchers, expected innings, batting order, platoon matchups, bullpen workload, park, roof and wind | Model innings including home team batting rules and extras. Verify listed-pitcher and action rules. |
| Australian rules | Late outs, substitutes, ruck, midfield, inside-50 efficiency, ground, wind | Model scoring shots, conversion, venue and finals settlement. No fitted AFL winner or score model in this release. |

The table describes the research design. The [current build](README.md) fits historical winner, score and card models. It does not yet fit those detailed sport simulators or measure the effect of live news.

## Turning news into a number

For a questionable starter, identify the actual replacement and expected workload. Estimate the change using prior games or stints adjusted for opposition, role, teammates and rest. Compare with the lineup mix already represented in the model. Shrink small samples toward zero. A news headline alone has no numerical weight.

Run full, limited and out scenarios for a key player, plus plausible conditions. Record the spread and total direction and joint probability in each. Weight scenarios only when the weights have evidence. If a material uncertainty flips either pick or there is no reliable adjustment, hold it. Freeze earlier forecasts even when later news changes the answer.

## Testing the pair

- Grade each supplied line under its own rules on the same simulated or historical score. Estimate the fraction where **both** win. A push, void or missing outcome is not a win. Keep exact grades and unresolved counts. Never multiply marginal probabilities unless independence is justified.
- Compare eligible pairs, excluding opposing or duplicate sides. A single shared driver needs a validated joint model. The current card screen conservatively allows one pick per driver. It cannot select two cricket checkpoints from the same innings.
- For an operational interpretation of “almost always”, test a 90% both-win target. This is a proposed goal, not an observed rate. A 90% pair requires each individual leg to be at least 90%. Two independent 90% picks would both win only 81% of the time.
- Freeze the selection and abstention policy before testing future requests. Save the request, source snapshots, availability, exact model version, scenario weights, predictions, selected pair or reason for passing, and cutoff before first play. After settlement compare the frozen predictions on identical games. Report both-win rate among issued pairs, pairs issued per request, both wins per request, split, neither, pushes and unresolved. Show uncertainty by week and event and results by sport and type of line.
- Compare history alone, history plus confirmed lineups, then weather, then news. Retain a feature only if it improves future forecasts with adequate coverage. A policy that never selects a pair has no measured success rate. Deployment stays separate under ML-SEP-v1.
