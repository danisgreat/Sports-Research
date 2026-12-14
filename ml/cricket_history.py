"""Normalize completed T20 innings for history packs without assuming same-day availability."""

import csv
import hashlib
import json
from pathlib import Path

LEGACY = Path("research/bulk_history/cricket/v24.15/INNINGS.csv")
MODERN = LEGACY.parents[1] / "v30.1"
UPDATES = LEGACY.parents[1] / "slate"
ALIASES = {
    "big bash league": "BBL",
    "big bash": "BBL",
    "men's big bash league": "BBL",
    "women's big bash league": "WBBL",
    "international league t20": "ILT20",
    "international league t20 (ilt20)": "ILT20",
    "uae ilt20": "ILT20",
    "indian premier league": "IPL",
    "pakistan super league": "PSL",
    "caribbean premier league": "CPL",
    "bangladesh premier league": "BPL",
    "sa20": "SA20",
    "t20 blast": "T20 Blast",
    "women's premier league": "WPL",
    "major league cricket": "MLC",
    "lanka premier league": "LPL",
    "men's t20i": "Men's T20I",
    "women's t20i": "Women's T20I",
}


def resolve(label, competitions):
    """Only exact aliases, with format preserved when supplied."""
    prefix, sep, tail = label.strip().rpartition("/")
    if sep and prefix.casefold() not in {
        "cricket",
        "cricket t20",
        "cricket one-day format",
    }:
        return None
    key = ALIASES.get(tail.casefold(), tail).casefold()
    matches = [
        c
        for c in competitions
        if c.startswith(("Cricket/", "Cricket T20/", "Cricket One-Day Format/"))
        and c.partition("/")[2].casefold() == key
        and (
            not sep
            or prefix.casefold() == "cricket"
            or c.partition("/")[0].casefold() == prefix.casefold()
        )
    ]
    return matches[0] if len(matches) == 1 else None


def schedule(label, start):
    league = resolve(label, ["Cricket T20/BBL", "Cricket T20/ILT20"])
    if league == "Cricket T20/BBL" and "2026-12-12" <= start[:10] <= "2027-01-27":
        return "https://www.cricket.com.au/matches/series/CA%3A4691/kfc-bbl-16"
    if league == "Cricket T20/ILT20" and "2026-11-21" <= start[:10] <= "2026-12-21":
        return "https://www.ilt20.ae/"
    return ""


def files(root):
    folder = root / MODERN
    return [root / LEGACY, folder / "MATCHES.csv", folder / "INNINGS.csv"]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def combine(legacy, matches, innings):
    lookup = {}
    for m in matches:
        if m["format"] != "T20":
            continue
        if m["match_id"] in lookup:
            raise ValueError("Duplicate Cricsheet match")
        lookup[m["match_id"]] = m
    rows = [r for r in legacy if r.get("match_id") not in lookup]
    seen = set()
    for r in innings:
        if (
            r["format"] != "T20"
            or r["super_over"] != "N"
            or r["innings"] not in {"1", "2"}
        ):
            continue
        mid = r["match_id"]
        m = lookup.get(mid)
        if (
            not m
            or any(r[k] != m[k] for k in ("competition", "start_date", "season"))
            or ({r["batting_team"], r["bowling_team"]} != {m["team1"], m["team2"]})
        ):
            raise ValueError(f"Unmatched Cricsheet innings {mid}")
        key = (mid, r["innings"])
        if key in seen:
            raise ValueError(f"Duplicate Cricsheet innings {mid}")
        seen.add(key)
        if (
            m["end_date"] != r["start_date"]
            or m["result"] not in ("win", "tie")
            or r["balls_per_over"] != "6"
            or r["forfeited"] != "N"
            or r["p1_label"] != "overs 1-6"
            or not r["runs"]
        ):
            continue
        full = (
            m["scheduled_overs"] == "20"
            and not m["method"]
            and (
                r["innings"] == "2" or r["legal_balls"] == "120" or r["all_out"] == "Y"
            )
        )
        rows.append(
            dict(
                r,
                competition="Cricket T20/" + r["competition"].split("/", 1)[1],
                format_overs="20",
                venue=m["venue"],
                result_type=m["result"],
                reduced="N" if full else "Y",
                runs_at_over6=r["p1_runs"] if r["p1_legal_balls"] == "36" else "",
            )
        )
    return rows


def additions(root):
    return sorted((root / UPDATES).glob("*.json"))


def new_rows(existing, incoming):
    if any(not r.get("match_id") or not r.get("innings") for r in existing):
        raise ValueError("Missing historical match or innings identity")
    keys = {(r["match_id"], r["innings"]): r for r in existing}
    new = []
    for row in incoming:
        key = row["match_id"], row["innings"]
        if key in keys:
            if any(
                keys[key][k] != row[k]
                for k in (
                    "competition",
                    "start_date",
                    "batting_team",
                    "bowling_team",
                    "runs",
                    "legal_balls",
                    "wickets",
                )
            ):
                raise ValueError("Review changed Cricsheet record " + key[0])
        else:
            keys[key] = row
            new.append(row)
    return new


def history(root, reader=read):
    old, matches, innings = files(root)
    legacy = reader(old) if old.exists() else []
    if matches.exists() != innings.exists():
        raise ValueError("Incomplete v30.1 Cricsheet snapshot")
    if matches.exists():
        legacy = combine(legacy, read(matches), read(innings))
    for path in additions(root):
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != path.stem:
            raise ValueError("Changed slate supplement")
        legacy.extend(new_rows(legacy, json.loads(data)["innings"]))
    return legacy
