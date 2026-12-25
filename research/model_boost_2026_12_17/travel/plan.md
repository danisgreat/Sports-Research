# Travel load test: rules fixed on 22 December 2026, before any result was seen

Question: do distance over the last five locations, time zones and altitude improve the margin or total forecast, once rest is already counted?

**Inputs, for each team, from its earlier games only**
- distance: km from the last site to this one; km over the last five sites including this trip; km per day over that stretch; number of different
  places in the last five; games in a row away from home base
- clock: hours of time-zone shift from the last site (size, and eastward part); hours away from home-base time
- altitude: metres above home base (climb); metres above the average of the last five sites; metres below home base (drop)
- After more than 5 days off a team is assumed to have gone home first. A gap over 30 days clears the trail. Neutral games with no known site are skipped.

**Models compared** on residuals of each sport's saved walk-forward forecast, refitted each season on earlier seasons only:
- control: intercept + rest days (each side) + back-to-back (each side)
- travel: control + the inputs above (margin uses away minus home; totals use the sum). Ridge penalty chosen inside the training seasons.
- Three partial versions (distance only, clock only, altitude only) are reported but do not decide anything on their own.

**Decision for each competition and family**: keep only if squared error against the control falls, with a 95% interval (resampling whole dates) that excludes
zero, AND it also falls in both halves (through 2022, and 2023 on). Everything else stays off and is shown to the user as information only.
The number of tests run and the Bonferroni threshold are reported.

No bookmaker line or price is read anywhere in this folder. Games from 16 December 2026 are not used.
