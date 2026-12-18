"""Rebuild the separate round 8 evidence from local, privately retained inputs."""

import ast
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import date
from itertools import combinations
from pathlib import Path

from bs4 import BeautifulSoup

BASE = Path.home() / "sports_private_data/claude_20261218"
SRC = BASE / "round8/soccer_r7b"
EXTRA = BASE / "round8/coordinator_extra"
OLD = BASE / "recovery"
ZIP = BASE / "gap_fill_data"
REFERENCE = Path(__file__).resolve().parents[4] / "audit_2026_12_17/gap_fill/soccer_r7b"
SCOPE = "Soccer/Sikkim SFA A Division S-League"
COLS = [
    "scope",
    "sport",
    "season",
    "date",
    "home",
    "away",
    "home_score",
    "away_score",
    "neutral",
    "stage",
    "endpoint",
    "source_id",
    "source_ref",
]
NAMES = {
    "Royal United SKM": "Royal United Sikkim FC",
    "D'zongri": "Dzongri FC",
    "Boys Club": "Boys Club Gangtok",
    "Sikkim Boys Club": "Boys Club Gangtok",
    "Pakyong United": "Pakyong United FC",
    "Pakyong United SC": "Pakyong United FC",
    "Gangtok Himalayan": "Gangtok Himalayan SC",
    "Sikkim Police": "Sikkim Police FC",
    "Sikkim Aakraman": "Sikkim Aakraman FC",
    "Aakraman XI": "Sikkim Aakraman FC",
    "Sai Namchi": "SAI Namchi",
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(p, rows, fields=COLS):
    with p.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def game(day, a, b, x, y, source, ref):
    assert "2011-12-16" <= day <= "2026-12-14"
    date.fromisoformat(day)
    return dict(
        zip(
            COLS,
            [
                SCOPE,
                "Soccer",
                day[:4],
                day,
                NAMES.get(a, a),
                NAMES.get(b, b),
                str(int(x)),
                str(int(y)),
                "",
                "REG",
                "FT_90",
                source,
                ref,
            ],
            strict=True,
        )
    )


def fixtures():
    tree = ast.parse((REFERENCE / "normalize.py").read_text(encoding="utf8"))
    record = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MANUAL"
    )
    for tag, day, a, b, x, y, *_ in record:
        yield game(
            day,
            a,
            b,
            x,
            y,
            "prior_annotation",
            "soccer_r7b/normalize.py MANUAL " + tag + " | dated article observation, raw not refetched",
        )
    assert (
        digest(SRC / "search_observations.csv")
        == "8c22d002e50ee8c978604b9ea0b1d8d9f45d5bbe5b92c31422857b804267dfea"
    )
    assert digest(SRC / "sources.jsonl") == "818d746f66e14233227c3f252cc5ad9de6d7136635042bc289763e8e4aac9155"
    for r in read(SRC / "search_observations.csv"):
        assert (
            r["url"].startswith("https://www.matchendirect.fr/statistique/")
            and "2017-09-11" <= r["date"] <= "2017-09-25"
        )
        yield game(
            r["date"],
            r["home"],
            r["away"],
            r["home_score"],
            r["away_score"],
            "matchendirect_search",
            r["url"]
            + " | dated Other Competition Matches result via search | attribution by tournament dates and 8-club roster",
        )
    for line in (SRC / "sources.jsonl").read_text(encoding="utf8").splitlines():
        url, _, sha, _ = json.loads(line)
        if not url.startswith("https://statisticsports.com/") or "-at-2018-" not in url:
            continue
        p = SRC / "raw" / hashlib.sha256(url.encode()).hexdigest()
        assert digest(p) == sha
        soup = BeautifulSoup(p.read_bytes().decode(), "html.parser")
        day = url[-10:]
        m = re.fullmatch(r"(.+) (\d+)-(\d+) (.+) - India Sikkim S-League, .+", soup.title.text)
        assert m and "2018-07-21" <= day <= "2018-08-27"
        status = re.search(
            r"\b(\d+):\d\d\b.*?\b(\d+):\d\d\b.*?\b(\d+):\d\d\b.*?(\d+)'", " ".join(soup.stripped_strings)
        )
        if not status or status[2] != "90" or status[3] != "90" or int(status[4]) < 90:
            print("Incomplete clock, held", url)
            continue
        yield game(
            day,
            m[1],
            m[4],
            m[2],
            m[3],
            "statisticsports",
            url + " | 90:00 and terminal minute " + status[4] + " | listed order",
        )


def main():
    primary = read(OLD / "soccer_r7b/matches.csv")
    extra = read(OLD / "coordinator_extra/matches.csv")
    for n in ["soccer_r7b", "coordinator_extra"]:
        expected = next(
            r["recovered_sha256"] for r in read(OLD / "recovery.csv") if r["file"] == n + "/matches.csv"
        )
        assert digest(OLD / n / "matches.csv") == expected
    assert len(primary) == 3 and len(extra) == 12426
    prior_path = ZIP / "soccer_r6/matches.csv"
    assert digest(prior_path) == "a862d59a0d7a58b5a02d952c733c7e165f47aae62d7ff2f0e73f9b58315c9a0e"
    prior = read(prior_path)
    # The 2018 season shares a single source_id for downstream year-level selection.
    # Keep all contributing provider names and evidence in each row.
    games = {}
    for row in [*fixtures(), *prior]:
        g = row.copy()
        assert g["scope"] == SCOPE and g["home"] != g["away"]
        key = (g["season"], *sorted((g["home"], g["away"])))
        if g["season"] == "2018":
            g["source_ref"] = g["source_id"] + " | " + g["source_ref"]
            g["source_id"] = "sikkim_2018_reviewed"
        if key in games:
            assert g["season"] == "2018"
            assert all(g[k] == games[key][k] for k in COLS if k != "source_ref")
            games[key]["source_ref"] += " | independent: " + g["source_ref"]
        else:
            games[key] = g
    by_day = set()
    for g in sorted(games.values(), key=lambda r: (r["date"], r["home"])):
        for team in (g["home"], g["away"]):
            assert (team, g["date"]) not in by_day
            by_day.add((team, g["date"]))
        (extra if g["season"] == "2018" else primary).append(g)
    shared = ("scope", "date", "home", "away", "home_score", "away_score")
    overlaps = [g for g in extra if any(all(g[k] == p[k] for k in shared) for p in prior)]
    assert len(overlaps) == 2
    keep = [r for r in extra if "2011-12-16" <= r["date"] <= "2026-12-15" and r not in overlaps]
    assert len(extra) - len(keep) - len(overlaps) == 524
    rosters = {
        "2017": [
            "Boys Club Gangtok",
            "Royal United Sikkim FC",
            "Pakyong United FC",
            "State Sports Academy",
            "Sikkim Aakraman FC",
            "Gangtok Himalayan SC",
            "Sikkim Police FC",
            "Dzongri FC",
        ],
        "2018": [
            "Boys Club Gangtok",
            "United Sikkim FC",
            "Pakyong United FC",
            "State Sports Academy",
            "Sikkim Aakraman FC",
            "Sikkim Himalayan SC",
            "Unicorn FC",
            "SAI Namchi",
        ],
    }
    missing = []
    for year, teams in rosters.items():
        expected = {(year, a, b) for a, b in combinations(sorted(teams), 2)}
        found = {k for k in games if k[0] == year}
        assert found <= expected
        missing.extend(
            dict(zip(["season", "team_a", "team_b"], k, strict=True)) for k in sorted(expected - found)
        )
    assert len(missing) == 21
    write(SRC / "unresolved.csv", missing, ["season", "team_a", "team_b"])
    write(SRC / "matches.csv", primary)
    write(EXTRA / "matches.csv", extra)
    write(EXTRA / "within_window_new.csv", keep)
    for p in (SRC / "matches.csv", EXTRA / "matches.csv", EXTRA / "within_window_new.csv"):
        rows = read(p)
        print(
            p.parent.name,
            p.name,
            len(rows),
            digest(p),
            Counter(r["season"] for r in rows if r["scope"] == SCOPE),
        )
    print("Exact soccer_r6 overlaps", len(overlaps))


if __name__ == "__main__":
    main()
