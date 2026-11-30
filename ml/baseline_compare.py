"""BASELINE-CMP-v1 (v29.9, 1 December 2026): card probabilities against a stronger sporting-data baseline.

The baseline for each settled NBA or NHL card is the repository's team-strength centre (TEAM-CENTRE-v1: last 20
exact-competition games, shrunk to the league's earlier mean, own attack with opponent defence). It uses only games
dated before the game's local (US Eastern) date in the learning store. The centre is turned into a probability for
every line of the card by the same kit arithmetic the cards use (points_from_centre for the NBA, hockey_from_means for
the NHL). The comparison is per row and per card: Brier of the card's p and of the baseline's p on the same graded
rows, with a card-level paired difference.

This is a historical study. The store's 2026-27 results were captured after the games (1 December 2026), so the
baseline is what that recipe would have said from public results at the time, not a prospectively issued forecast. It
is never applied to a card (ML-SEP-v1).

    python -m ml baseline-compare --intake <intake> --outcomes <OUTCOMES.csv>... --out <new folder>
"""
from __future__ import annotations

import argparse
import csv
import math
import random
from datetime import timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

from ml import one_chat as O
from ml import team_strength as TS
from ml.kit import sr_kit as K

EASTERN = ZoneInfo("America/New_York")
NBA = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls",
       "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors",
       "GS": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers",
       "MEM": "Memphis Grizzlies", "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans",
       "NO": "New Orleans Pelicans", "NYK": "New York Knicks", "NY": "New York Knicks", "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic",
       "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs",
       "SA": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"}
NHL_FIX = {"TB": "TBL", "NJ": "NJD", "SJ": "SJS", "LA": "LAK", "WAS": "WSH", "MON": "MTL"}
NHL = set("ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SEA SJS STL TBL TOR UTA VAN VGK WPG WSH".split())
NHL_NAMES = {"Ducks": "ANA", "Bruins": "BOS", "Sabres": "BUF", "Hurricanes": "CAR", "Blue Jackets": "CBJ", "Flames": "CGY",
             "Blackhawks": "CHI", "Avalanche": "COL", "Stars": "DAL", "Red Wings": "DET", "Oilers": "EDM", "Panthers": "FLA",
             "Kings": "LAK", "Wild": "MIN", "Canadiens": "MTL", "Candiens": "MTL", "Devils": "NJD", "Predators": "NSH",
             "Islanders": "NYI", "Rangers": "NYR", "Senators": "OTT", "Flyers": "PHI", "Penguins": "PIT", "Kraken": "SEA",
             "Sharks": "SJS", "Blues": "STL", "Lightning": "TBL", "Maple Leafs": "TOR", "Mammoth": "UTA", "Canucks": "VAN",
             "Golden Knights": "VGK", "Jets": "WPG", "Capitals": "WSH"}
LEAGUES = {"NBA": ("Basketball/NBA", "points_from_centre"), "NHL": ("Ice Hockey/NHL", "hockey_from_means")}
FIELDS = ("card_key", "competition", "home", "away", "local_date", "label", "family", "side", "line", "grade", "card_p",
          "baseline_p", "card_brier", "baseline_brier", "centre_home", "centre_away", "history_home_n", "history_away_n")


def eastern_date(scheduled: str) -> str:
    """The US Eastern calendar date of a scheduled start: the date the store files NBA/NHL games under."""
    return O.T.clock(scheduled, "scheduled_start").astimezone(EASTERN).date().isoformat()


def league_of(card: dict) -> str | None:
    comp = card["competition"].upper()
    if card["sport"] == "Basketball" and comp.startswith("NBA"):
        return "NBA"
    if card["sport"] == "Ice Hockey" and comp.startswith("NHL"):
        return "NHL"
    return None


def team(name: str, league: str) -> str | None:
    """A card's team string ("POR Trail Blazers", "NY Knicks", "Philadelphia 76ers") -> the store's name."""
    words = name.replace("(", " ").split()
    if league == "NBA":
        if name in NBA.values():
            return name
        for w in words:
            if w.upper() in NBA:
                return NBA[w.upper()]
        hits = [v for v in NBA.values() if v.split()[-1].lower() == words[-1].lower()]
        return hits[0] if len(set(hits)) == 1 else None
    for w in words:
        code = NHL_FIX.get(w.upper(), w.upper())
        if code in NHL:
            return code
    for nick, code in NHL_NAMES.items():
        if name.endswith(nick):
            return code
    return None


def kit_lines(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        fam = {"HANDICAP": "handicap", "TOTAL": "total", "WINNER": "winner"}.get(r["family"])
        if fam is None or r["p"] in ("", "UNPRICED"):
            continue
        ln = dict(label=f"{r['label']}|{r['side']}", family=fam, side=r["side"])
        if fam != "winner":
            ln["line"] = float(r["line"])
        out.append(ln)
    return out


def compare(intakes, outcomes, out) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    cards, picks = {}, []
    for folder in intakes:
        cards.update({c["card_key"]: c for c in O.read_csv(Path(folder) / "CARDS.csv") if c["status"] == "ADMITTED"})
        picks += O.read_csv(Path(folder) / "PICKS.csv")
    grades = {}
    for path in outcomes:
        for g in O.read_csv(path):
            grades[(g["card_key"], g["label"], g["side"].upper())] = g["grade"]
    history, _ = TS.history()
    rows, skipped = [], []
    for key, card in sorted(cards.items()):
        league = league_of(card)
        if not league:
            continue
        comp, engine = LEAGUES[league]
        home, away = team(card["home"], league), team(card["away"], league)
        if not home or not away:
            skipped.append((key, "TEAM_NOT_RESOLVED"))
            continue
        # The store dates NBA/NHL games by their US Eastern scoreboard date: convert to that zone before taking the date,
        # or an evening game's own result (Australian next-day date) would enter its own baseline (review fix, v29.9).
        local = eastern_date(card["scheduled_start"])
        try:
            c = TS.centre(history, comp, home, away, f"{local}T00:00:00+00:00")
        except ValueError as exc:
            skipped.append((key, str(exc)))
            continue
        mine = [r for r in picks if r["card_key"] == key]
        lines = kit_lines(mine)
        if not lines:
            continue
        inputs = dict(competition=comp, lines=lines, purpose="SENSITIVITY")
        if engine == "points_from_centre":
            inputs.update(total=c["total"], margin=c["margin"])
        else:
            inputs.update(lam_home=c["mean_home"], lam_away=c["mean_away"])
        from ml.kit import cli as KC
        result, _ = K.run(engine, inputs, params_path=KC.KIT_DIR / f"KIT_PARAMETERS_{KC.VERSION}.csv")
        base = {r["label"]: r["final_p"] if "final_p" in r else r["p"] for r in result["rows"]}
        for r in mine:
            g = grades.get((key, r["label"], r["side"].upper()))
            lab = f"{r['label']}|{r['side']}"
            if g not in ("WIN", "LOSS") or lab not in base or r["p"] in ("", "UNPRICED"):
                continue
            y, p, b = (1.0 if g == "WIN" else 0.0), float(r["p"]), float(base[lab])
            rows.append(dict(card_key=key, competition=comp, home=home, away=away, local_date=local, label=r["label"],
                             family=r["family"], side=r["side"], line=r["line"], grade=g, card_p=round(p, 6), baseline_p=round(b, 6),
                             card_brier=round((p - y) ** 2, 6), baseline_brier=round((b - y) ** 2, 6),
                             centre_home=round(c["mean_home"], 3), centre_away=round(c["mean_away"], 3),
                             history_home_n=c["home_n"], history_away_n=c["away_n"]))
    with (out / "ROWS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    by_card = {}
    for r in rows:
        by_card.setdefault(r["card_key"], []).append(r)
    diffs = [sum(r["card_brier"] for r in rs) / len(rs) - sum(r["baseline_brier"] for r in rs) / len(rs) for rs in by_card.values()]
    rng, boot = random.Random(20261201), []
    for _ in range(10000 if diffs else 0):
        s = [rng.choice(diffs) for _ in diffs]
        boot.append(sum(s) / len(s))
    boot.sort()
    summary = dict(rule="BASELINE-CMP-v1", baseline="TEAM-CENTRE-v1 + kit (historical study, post-game capture)", cards=len(by_card),
                   rows=len(rows), card_brier=round(sum(r["card_brier"] for r in rows) / len(rows), 4) if rows else "",
                   baseline_brier=round(sum(r["baseline_brier"] for r in rows) / len(rows), 4) if rows else "",
                   card_minus_baseline_mean=round(sum(diffs) / len(diffs), 4) if diffs else "",
                   lo_95=round(boot[int(0.025 * len(boot))], 4) if boot else "", hi_95=round(boot[int(0.975 * len(boot)) - 1], 4) if boot else "",
                   skipped=";".join(f"{k}:{why}" for k, why in skipped))
    with (out / "SUMMARY.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, tuple(summary), lineterminator="\n")
        w.writeheader()
        w.writerow(summary)
    return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--intake", nargs="+", required=True, type=Path)
    p.add_argument("--outcomes", nargs="+", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args(argv)
    print(compare(args.intake, args.outcomes, args.out))
