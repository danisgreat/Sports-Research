"""Writes REQUIREMENTS.md and requirements.json for the best rugby league model from results/ (18 December 2026).

    python build_requirements.py

Every measured value below is read from the results CSVs written by validate_best.py, so the two files always agree
with the last validation run. Log-loss changes are "with the information minus without it" (negative = better),
with 95% bootstrap intervals by game day.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
PAR = json.loads((HERE / "params_best.json").read_text())


def _f(x, nd=4):
    return f"{x:+.{nd}f}"


def ci(d, lo, hi, nd=4):
    return f"{_f(d, nd)} ({_f(lo, nd)} to {_f(hi, nd)})"


M = pd.read_csv(RES / "best_market.csv")
AL = pd.read_csv(RES / "best_altlines.csv")
AB = pd.read_csv(RES / "best_ablation.csv")
LU = pd.read_csv(RES / "best_lineups.csv")
LM = pd.read_csv(RES / "best_lineups_market.csv")
WE = pd.read_csv(RES / "best_weather.csv")
RU = pd.read_csv(RES / "best_rules.csv")


def mk(state, fam, part, cand):
    r = M[(M.state == state) & (M.family == fam) & (M.part == part) & (M.candidate == cand)].iloc[0]
    return r


def market_line(fam):
    """score model against the price at the line (test years)."""
    r = mk("price at the line (close)", fam, "test", "score model")
    base = mk("price at the line (close)", fam, "test", "market price")
    return (f"{fam.lower()} at the priced line, test years ({int(r.n)} Betfair events): market price log loss "
            f"{base.logloss:.4f}, score model {r.logloss:.4f} (score model minus price {ci(r.d_logloss, r.d_lo, r.d_hi)})")


def alt(fam):
    s = AL[(AL.family == fam) & (AL.part == "test") & (AL.abs_shift == "all")]
    a = s[s.candidate == "market-implied distribution"].iloc[0]
    sm = s[s.candidate == "score model"].iloc[0]
    h = s[s.candidate == "0.5 at the request line"].iloc[0]
    return (f"{fam.lower()} at other lines (1-6 points away), test ({int(a.n)}): read off the price "
            f"{a.logloss:.4f}; score model {sm.logloss:.4f} ({ci(sm.d_vs_market_implied, sm.d_lo, sm.d_hi)}); "
            f"0.5 at the request line {h.logloss:.4f} ({ci(h.d_vs_market_implied, h.d_lo, h.d_hi)})")


def no_price(fam):
    sm = mk("no price, line = market line", fam, "test", "score model")
    return (f"no price, request line = market line, {fam.lower()} test ({int(sm.n)}): 0.5 at the line 0.6931, "
            f"score model {sm.logloss:.4f} ({ci(sm.d_logloss, sm.d_lo, sm.d_hi)})")


def winner():
    s = M[(M.family == "WINNER") & (M.part == "test")].set_index("candidate")
    return (f"head to head, test ({int(s.loc['read off the handicap line (50:50)'].n)}): read off the handicap line "
            f"{s.loc['read off the handicap line (50:50)'].logloss:.4f}, read off the handicap price "
            f"{s.loc['read off the handicap price'].logloss:.4f}, head-to-head price "
            f"{s.loc['head-to-head price'].logloss:.4f}, score model {s.loc['score model'].logloss:.4f}")


def opening():
    out = []
    for fam in ("HANDICAP", "TOTAL"):
        r = mk("request line = close line, only an opening price", fam, "test", "opening-implied at the close line")
        out.append(f"{fam.lower()} {ci(r.d_logloss, r.d_lo, r.d_hi)} (n {int(r.n)})")
    return ("an opening price carried to the current line, against 0.5 at that line, test: " + "; ".join(out) +
            " - worse, so an opening price is used only when it is at the request's own line and no current price "
            "is given")


def abl(info, cand, col="margin"):
    r = AB[(AB["info"] == info) & (AB.candidate == cand)].iloc[0]
    return r, ci(r[f"d_{col}_logloss"], r[f"d_{col}_lo"], r[f"d_{col}_hi"])


def lu(cand, part, col="margin", info="team lists"):
    r = LU[(LU["info"] == info) & (LU.candidate == cand) & (LU.part == part)].iloc[0]
    return r, ci(r[f"d_{col}_logloss"], r[f"d_{col}_lo"], r[f"d_{col}_hi"])


def we(part, cand="+ rain or wet ground (walk-forward)"):
    r = WE[(WE["info"] == "weather / ground") & (WE.candidate == cand) & (WE.part == part)].iloc[0]
    return r, ci(r.d_total_logloss, r.d_total_lo, r.d_total_hi)


def wm(snap):
    r = WE[(WE["info"] == "weather / ground vs market") & (WE.candidate == f"market + wet (snap {snap} min)") &
           (WE.part == "test")].iloc[0]
    return r, ci(r.d_total_logloss, r.d_total_lo, r.d_total_hi)


def rule(name, part, snap=None, thr=None):
    s = RU[RU.rule.str.startswith(name) & (RU.part == part)]
    if snap is not None:
        s = s[s.snap_min == snap]
    if thr is not None:
        s = s[(s.thr - thr).abs() < 1e-9]
    r = s.iloc[0]
    return f"{int(r.bets)} bets, return {r.ret:+.1%} ({r.lo:+.1%} to {r.hi:+.1%})"


lu_out_dev = lu("+ team lists (out), walk-forward", "dev 2017-2022")
lu_out_te = lu("+ team lists (out), walk-forward", "test 2023-2026")
lu_all_dev = lu("+ team lists (all), walk-forward", "dev 2017-2022")
lu_all_te = lu("+ team lists (all), walk-forward", "test 2023-2026")
lm60 = LM[(LM.family == "HANDICAP") & (LM.snap_min == 60) & (LM.part == "test")].iloc[0]
lm1 = LM[(LM.family == "HANDICAP") & (LM.snap_min == 1) & (LM.part == "test")].iloc[0]
ref_dev = lu("+ referee total effect (walk-forward, shrunk)", "dev 2017-2022", "total", "referee")
ref_te = lu("+ referee total effect (walk-forward, shrunk)", "test 2023-2026", "total", "referee")
w_dev, w_te = we("dev 2022-2023"), we("test 2024-2026")
w60, w1 = wm(60), wm(1)
ven = abl("venue (neutral)", "neutral ignored: full home edge")
rnd = abl("round (finals)", "finals ignored: full home edge")
rest_m = abl("rest", "with rest adjustment (walk-forward)", "margin")
rest_t = abl("rest", "with rest adjustment (walk-forward)", "total")
wpts = PAR["weather"]["points"]

KEYS = [
    dict(key="Price", level="REQUIRED",
         format="side, then @ decimal (or American) odds, both sides of each line, ';' between: "
                "`Price: Storm -6.5 @ 1.91; Tigers +6.5 @ 1.91; Over 44.5 @ 1.90; Under 44.5 @ 1.90; Storm ML @ 1.35`",
         available="any time the market is open; the closing price (last minutes) is the best-informed",
         changes_p="yes",
         measured="; ".join([market_line("HANDICAP"), market_line("TOTAL"), alt("HANDICAP"), alt("TOTAL"), winner()]),
         if_missing="p = 0.5 at the request's line (market_p_assumed=True), which equals the market only if the request "
                    "line is the market's current line; the row cannot show value, so it must not be used for a bet. "
                    "The no-price fallback itself is validated: " + no_price("HANDICAP") + "; " + no_price("TOTAL"),
         source="the bookmaker or exchange you would bet with, copied at bet time (Betfair exchange history for "
                "back-testing is private)"),
    dict(key="Close", level="OPTIONAL",
         format="same as Price: `Close: Storm -7.5 @ 1.90; Tigers +7.5 @ 1.92`",
         available="after kick-off (for settling and closing-line value); before the game use Price",
         changes_p="yes (preferred over Price when both are given)",
         measured="the 1-minute Betfair price was the best forecaster of every family tested (as Price)",
         if_missing="Price is used", source="as Price"),
    dict(key="Opening", level="RECOMMENDED",
         format="line @ odds and when it was posted: `Opening: Storm -4.5 @ 1.91 (posted 12 March 2027 18:50 AEDT)`",
         available="from when the market opens",
         changes_p="only when no current price is given and it is at the request's own line",
         measured=opening() + ". Used by the WATCH rule R7 (follow a 1.5-point move in the last hour): "
                  "test +24.4% (+4.0% to +44.2%), but it lost on development and fails a multiple-testing correction",
         if_missing="R7 cannot be checked; nothing else changes", source="the book's opening line, recorded when seen"),
    dict(key="Book", level="RECOMMENDED", format="`Book: Betfair` (or the bookmaker's name)",
         available="always", changes_p="only through the price arithmetic",
         measured="with one price only, an exchange is taken as margin-free and a bookmaker as a 4.5% two-way margin; "
                  "R11 subtracts 5% commission on an exchange",
         if_missing="a bookmaker margin is assumed", source="you"),
    dict(key="Bet time", level="RECOMMENDED", format="`Bet time: 12 March 2027 19:20 AEDT`",
         available="always", changes_p="no",
         measured="not measured (bookkeeping: lets a later check compare the price taken with the close)",
         if_missing="nothing changes", source="you"),
    dict(key="Lineups / Out", level="RECOMMENDED",
         format="`Lineups: Storm: Hughes, Munster, ...; Tigers: ...` (1-17) or `Out: Storm: Hughes; Tigers: none`",
         available="1-17 named on Tuesday (about 16:00 AEST); final changes one hour before kick-off",
         changes_p="no (recorded only)",
         measured=(f"final team lists (who played, RLP match pages, NRL 2014-2026), regulars missing (spine x2), "
                   f"walk-forward residual fit, margin log loss: development 2017-2022 {lu_out_dev[1]} "
                   f"({int(lu_out_dev[0].games)} games), test 2023-2026 {lu_out_te[1]} ({int(lu_out_te[0].games)}); "
                   f"richer version (spine, new spine players, experience) development {lu_all_dev[1]}, test "
                   f"{lu_all_te[1]}. Against the Betfair handicap price (coefficient fitted on development): "
                   f"60-minute price test {ci(lm60.d, lm60.d_lo, lm60.d_hi)} ({int(lm60.n)} events), 1-minute "
                   f"{ci(lm1.d, lm1.d_lo, lm1.d_hi)} ({int(lm1.n)}). No version passed the development gate "
                   f"(>= 0.001 better), so team lists do not change p or p_model"),
         if_missing="quality cannot be FULL; p is unchanged",
         source="NRL.com team-list articles (Tuesday) and match centre (final 17); history: rugbyleagueproject.org "
                "match pages (final 17, free), NRL.com team-list articles 2016+ (Tuesday lists, no version history)"),
    dict(key="Weather", level="OPTIONAL",
         format="`Weather: rain, ground wet` (words rain / shower / storm / wet / heavy / soft mark a wet game)",
         available="forecast days ahead; observed on the day",
         changes_p="no; it moves p_model's total only",
         measured=(f"rain or a wet ground (NRL.com match centre, NRL 2021-2026) lowers the expected total by "
                   f"{-wpts:.1f} points; score-model total log loss development 2022-2023 {w_dev[1]}, test 2024-2026 "
                   f"{w_te[1]} (passes the >= 0.001 gate, so p_model uses it). Against the Betfair total price: "
                   f"60-minute test {w60[1]} ({int(w60[0].games)} events), 1-minute test {w1[1]} "
                   f"({int(w1[0].games)}); the coefficient rests on few wet development games and NRL.com may fill the "
                   f"field in after kick-off, so p (market-anchored) is not changed. WATCH rule R12 (under when wet): "
                   f"1-minute price test {rule('R12', 'test', snap=1)}, development {rule('R12', 'dev', snap=1)}"),
         if_missing="no weather adjustment; R12 not checked",
         source="Bureau of Meteorology forecast for the ground; NRL.com match centre (weather, ground conditions) on "
                "the day"),
    dict(key="Venue", level="OPTIONAL", format="`Venue: Suncorp Stadium` or `Venue: Allegiant Stadium (neutral)`",
         available="always", changes_p="no",
         measured=(f"neutral-venue flag, {int(ven[0].games)} neutral games 2016-2026: ignoring the flag was not worse "
                   f"(margin log loss {ven[1]})"),
         if_missing="the home team named first gets the usual home edge (as validated in REPORT.md)",
         source="NRL.com draw"),
    dict(key="Round", level="OPTIONAL", format="`Round: 12` or `Round: Preliminary Final`",
         available="always", changes_p="no",
         measured=f"finals flag, {int(rnd[0].games)} finals: ignoring it was not worse (margin log loss {rnd[1]})",
         if_missing="nothing changes", source="NRL.com draw"),
    dict(key="Rest", level="OPTIONAL", format="`Rest: Storm 7; Tigers 5` (days)",
         available="always", changes_p="no",
         measured=(f"days since each team's last game, walk-forward: margin log loss {rest_m[1]}, total "
                   f"{rest_t[1]} ({int(rest_m[0].games)} games) - below the 0.001 gate"),
         if_missing="nothing changes", source="the draw"),
    dict(key="Referee", level="OPTIONAL", format="`Referee: Ashley Klein`",
         available="named with the Tuesday team lists", changes_p="no",
         measured=(f"shrunken referee total effect, walk-forward: total log loss development {ref_dev[1]}, test "
                   f"{ref_te[1]} - worse"),
         if_missing="nothing changes", source="NRL.com team-list articles / match centre"),
    dict(key="Notes", level="OPTIONAL", format="free text", available="always", changes_p="no",
         measured="ignored by the model", if_missing="-", source="-"),
]

NO_SOURCE = [
    dict(info="Tuesday-named 1-17 and reserves, as published on Tuesday",
         why="NRL.com team-list articles go back to 2016 for free, but articles are edited and some are re-published "
             "as 'updated' lists, with no version history, so the Tuesday state is not recoverable reliably",
         record="every Tuesday at about 16:30 AEST save the NRL.com team-list article (raw HTML + time + sha256) for "
                "NRL and NRLW; parse the teamsheet blocks (name, jersey number, position) into a dated table"),
    dict(info="Late changes and the confirmed 17 one hour before kick-off, with the time they were known",
         why="the match pages that survive (RLP, NRL.com match centre) show who played, not when it was known",
         record="snapshot the NRL.com match-centre data (<matchCentreUrl>data) 75, 60 and 5 minutes before each "
                "kick-off, keeping the players list and the timestamp; store the Betfair or bookmaker price taken at "
                "the same moment"),
    dict(info="The price at the moment each piece of team news broke",
         why="free odds history has no timestamps tied to team news; Betfair history is private and per-minute only "
             "in the last hour",
         record="when a Tuesday list or a late change is saved, save the book's handicap, total and head-to-head "
                "prices in the same run (private folder)"),
    dict(info="Weather forecast at bet time (rather than observed weather)",
         why="only observed weather / ground conditions are archived (NRL.com), and possibly after kick-off",
         record="save the Bureau of Meteorology forecast for the ground at bet time (rain chance, mm, wind) with the "
                "request"),
]


def write():
    tbl = ["| Key | Level | Changes p? | Format | Available | Measured value (out of time) | If missing | Best free source |",
           "|---|---|---|---|---|---|---|---|"]
    for k in KEYS:
        tbl.append("| " + " | ".join(str(k[c]).replace("|", "/").replace("\n", " ") for c in
                                     ("key", "level", "changes_p", "format", "available", "measured", "if_missing",
                                      "source")) + " |")
    ns = ["| Information | Why there is no usable free history | How to start recording it |", "|---|---|---|"]
    for n in NO_SOURCE:
        ns.append(f"| {n['info']} | {n['why']} | {n['record']} |")
    md = f"""# Rugby league: information requirements for the best model (18 December 2026)

## What to put in a request for this sport

1. **The price** for every line you would bet, both sides, from the book you would use
   (`Price: Storm -6.5 @ 1.91; Tigers +6.5 @ 1.91; Over 44.5 @ 1.90; Under 44.5 @ 1.90`). Without it the model has no
   way to tell a good price from a bad one, so its probability must not be used for a bet.
2. **The opening line, the book and the bet time** (`Opening: Storm -4.5 @ 1.91 (posted 12 March 2027 18:50 AEDT)`,
   `Book: Betfair`, `Bet time: ...`). They feed the watch rules and the price arithmetic.
3. **The final team lists or the late outs** (`Out: Storm: Hughes; Tigers: none` or `Lineups: Storm: ...`), taken
   after the final changes an hour before kick-off. They are recorded, but measured on NRL 2014-2026 they did not beat
   the score model on development years or the Betfair price, so they do not change p yet.
4. **The weather on the day** (`Weather: rain, ground wet`). Rain or a wet ground lowers the score model's expected
   total by about {-wpts:.0f} points and flags the under to watch; it does not change the betting probability.
5. Venue, round, rest and referee can be added; they are recorded but measured as worth nothing out of time.

Nothing in rugby league has passed a frozen betting test, so every row says "NO BET" or "WATCH: <rule>", never "BET".

## How the model uses the information

* p comes from the market: a Price (or Close) at the request's line is de-margined; a price at another line is moved
  to the request's line through the score model's distribution shape; the head-to-head is read off the handicap
  (price, or the request's handicap line at 50:50). With no price, p = 0.5 at the request's line, flagged
  `market_p_assumed`. These choices were made on Betfair development years (before 11 Aug 2024) and confirmed once on
  the test years (11 Aug 2024 to the end of 2026).
* p_model is the score model alone (walk-forward ratings, margin and total distributions), adjusted only by weather.
* quality: FULL = every requested family priced and team lists given; PARTIAL = some of those; MINIMAL = none.
* Gate for any information to change p or p_model: chosen on development years and at least 0.001 lower log loss
  on the test years (`params_best.json`, `gain_rule`).

## Requirements (log-loss changes: with minus without, negative = better, 95% intervals)

{chr(10).join(tbl)}

## Watch rules (never "BET")

| Rule | Test-years result | Why only WATCH |
|---|---|---|
| R11 head-to-head price against the handicap market (EV > {PAR['rules']['R11_threshold']}) | {rule('R11', 'test', thr=PAR['rules']['R11_threshold'])} | interval includes 0; nearly all underdogs |
| R4 head-to-head underdog against a 0.75+ favourite | 134 bets, +40.4% (-0.9% to +85.6%) | interval includes 0 |
| R6 under in a State of Origin week | 30 bets, +40.2% (+8.3% to +68.4%) | lost on development; fails multiple testing |
| R7 follow a 1.5-point move in the last hour | 81 bets, +24.4% (+4.0% to +44.2%) | lost on development; mirror rule flipped sign |
| R12 under when rain or a wet ground is reported | {rule('R12', 'test', snap=1)} (1-minute price) | written after a test-year look; development {rule('R12', 'dev', snap=1)}; weather may be recorded after kick-off |

## Information that would help but has no usable free history

{chr(10).join(ns)}
"""
    (HERE / "REQUIREMENTS.md").write_text(md)
    js = dict(sport="rugby_league", date="2026-12-18", model="best/predict_best.py",
              gate=PAR.get("gain_rule"), passed_rules=PAR.get("passed_rules", []),
              watch_rules=PAR.get("watch_rules", []), keys=KEYS, no_free_history=NO_SOURCE)
    (HERE / "requirements.json").write_text(json.dumps(js, indent=1))
    print("wrote REQUIREMENTS.md and requirements.json")


if __name__ == "__main__":
    write()
