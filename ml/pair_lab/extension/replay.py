"""Outcome-exposed six-request replay. No changes to an original grade or forecast."""

from itertools import combinations

import numpy as np
import pandas as pd

from . import DATA, ROOT, save

IDS = {
    "GAME-B9CC4ED3812A": ("JP", "506605", "2026-11-18", "千葉J", "秋田"),
    "GAME-44ACC5FE4173": (
        "AHL",
        "1029340",
        "2026-11-18",
        "syracuse-crunch",
        "rochester-americans",
    ),
    "GAME-18B5EC66AA93": (
        "IL",
        "2026-11-20 Hapoel Altshuler Shaham Beer Sheva/Dimona",
        "2026-11-20",
        "Hapoel Altshuler Shaham Beer Sheva/Dimona",
        "Ironi Hai Motors Ness Ziona",
    ),
    "GAME-7FA7561E0000": (
        "AHL",
        "1029430",
        "2026-12-02",
        "utica-comets",
        "hamilton-hammers",
    ),
    "GAME-22575E83DE72": (
        "AHL",
        "1029426",
        "2026-12-02",
        "grand-rapids-griffins",
        "manitoba-moose",
    ),
    "GAME-A41EADEE204F": ("LV", "35893", "2026-12-05", "PUN", "PRI"),
}


def model(history, home, away, hockey, n=50000, seed=331):
    rng = np.random.default_rng(seed)
    means = history[["x", "y"]].mean().to_numpy()
    level = means.mean()

    def team(name):
        t = pd.concat(
            [
                history[history.home.eq(name)][["x", "y"]],
                history[history.away.eq(name)][["y", "x"]].rename(
                    columns={"y": "x", "x": "y"}
                ),
            ]
        )
        if len(t) < 3:
            raise ValueError("Insufficient team history")
        return len(t), (t.sum().to_numpy() + 8 * level) / (len(t) + 8)

    na, (fa, da) = team(home)
    nb, (fb, db) = team(away)
    expected = means * np.array([fa * db, fb * da]) / level**2
    if hockey:
        # The feed only guarantees finals, so draw directly from a no-tie score law.
        sim = rng.poisson(expected, (n, 2))
    else:
        cov = history[["x", "y"]].cov().to_numpy()
        sim = np.rint(rng.multivariate_normal(expected, cov, n)).astype(int).clip(min=0)
    # Conditional on a decisive full-game outcome, with no invented OT period.
    for _ in range(30):
        tie = sim[:, 0] == sim[:, 1]
        if not tie.any():
            return sim, na, nb
        sim[tie] = (
            rng.poisson(expected, (tie.sum(), 2))
            if hockey
            else np.rint(rng.multivariate_normal(expected, cov, tie.sum()))
            .astype(int)
            .clip(min=0)
        )
    raise ValueError("Unresolved draw")


def score(p, xy):
    a, b = xy.T
    if p.family == "TOTAL":
        return (a + b - p.line) * (1 if p.side == "OVER" else -1)
    if p.family not in ["HANDICAP", "WINNER"]:
        raise ValueError(p.family)
    return (a - b) * (1 if p.side == "HOME" else -1) + (
        p.line if p.family == "HANDICAP" else 0
    )


def main():
    root = ROOT / "research/one_chat"
    intake = root / "intake/2026-12-06-1"
    old = pd.read_csv(ROOT / "research/sport_models/decision_2026_12_13/requests.csv")
    games = old[old.status.eq("UNSUPPORTED_COMPETITION")].merge(
        pd.read_csv(intake / "CARDS.csv"), on="card_key", validate="1:1"
    )
    if set(games.game_id) != set(IDS):
        raise ValueError("Request identities changed")
    picks = pd.read_csv(intake / "PICKS.csv")
    grades = pd.concat(
        [pd.read_csv(f) for f in sorted((root / "outcomes").glob("*/OUTCOMES.csv"))]
    )
    table = pd.read_csv(DATA / "replay_schedules.csv.gz", dtype={"event": str})
    lines = []
    pairs = []
    summaries = []
    for item in games.itertuples():
        league, event, day, home, away = IDS[item.game_id]
        fixture = table[table.league.eq(league) & table.event.eq(event)]
        if len(fixture) != 1:
            raise ValueError(item.game_id)
        r = fixture.iloc[0]
        if (r.date, r.home, r.away) != (day, home, away):
            raise ValueError("Event mismatch")
        zone = {
            "JP": "Asia/Tokyo",
            "IL": "Asia/Jerusalem",
            "AHL": "America/New_York",
            "LV": "Europe/Vilnius",
        }[league]
        if str(pd.Timestamp(item.scheduled_start).tz_convert(zone).date()) != day:
            raise ValueError("Wrong local date")
        d = table[table.league.eq(league) & table.date.lt(day)]
        sim, na, nb = model(d, home, away, league in {"AHL", "LV"})
        row = {
            "card_key": item.card_key,
            "competition": item.competition,
            "day": day,
            "home": item.home,
            "away": item.away,
            "event": event,
            "x": r.x,
            "y": r.y,
            "prior": len(d),
            "home_games": na,
            "away_games": nb,
            "through": d.date.max(),
            "expected_home": sim[:, 0].mean(),
            "expected_away": sim[:, 1].mean(),
            "source": r.source,
        }
        summaries.append(row)
        parts = []
        for p in picks[picks.card_key.eq(item.card_key)].itertuples():
            vals = score(p, sim)
            val = score(p, np.array([[r.x, r.y]]))[0]
            grade = "PUSH" if val == 0 else "WIN" if val > 0 else "LOSS"
            g = grades[
                grades.card_key.eq(p.card_key)
                & grades.label.eq(p.label)
                & grades.side.eq(p.side)
            ]
            if len(g) > 1 or len(g) and g.iloc[0].grade != grade:
                raise ValueError(f"Conflicting archived grade {item.game_id} {p.label}")
            lines.append(
                {
                    "card_key": item.card_key,
                    "label": p.label,
                    "family": p.family,
                    "side": p.side,
                    "line": p.line,
                    "archived_p": p.p,
                    "p_win": (vals > 0).mean(),
                    "p_push": (vals == 0).mean(),
                    "grade": grade,
                    "archived_grade": len(g) == 1,
                }
            )
            parts.append((p.label, p.side, vals > 0, grade == "WIN"))
        for (l, a, x, hit1), (m, b, y, hit2) in combinations(parts, 2):
            if l == m:
                continue
            pairs.append(
                {
                    "card_key": item.card_key,
                    "first": l + " " + a,
                    "second": m + " " + b,
                    "p_both": (x & y).mean(),
                    "both": int(hit1 and hit2),
                    "same_simulated_set": np.array_equal(x, y),
                    "opposite_simulated_set": np.array_equal(x, ~y),
                }
            )
    save("replayed", pd.DataFrame(summaries))
    save("replayed_sides", pd.DataFrame(lines))
    save("replayed_pairs", pd.DataFrame(pairs))
    print(len(summaries), len(lines), len(pairs))


if __name__ == "__main__":
    main()
