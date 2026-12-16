"""Research-only reference frequencies for competitions without fitted history."""

import csv
import hashlib
import io
import json
import re
from datetime import date
from types import SimpleNamespace

import numpy as np

from . import ratings
from .data import PRIVATE
from .refresh.fit import Paths

TABLES = PRIVATE / "audit_20261216/tables"
END = date(2026, 12, 15)
LEAGUES = {
    "Basketball/KBL": {"kbl", "korea kbl", "korean basketball league"},
    "Basketball/B.LEAGUE PREMIER": {"b league premier", "japan b league premier"},
    "Basketball/B.LEAGUE ONE": {"b league one", "japan b league one"},
    "Basketball/B1 League": {"b1 league", "japan b1 league"},
    "Soccer/J1 League": {"j1 league", "japan j league", "japan j1 league", "japan meiji yasuda j1 league",
                         "meiji yasuda j1 league"},
}


def womens_group(group):
    return bool(ratings.WOMEN.search(group) or re.search(r"\b(NWSL|WCPL|Femenil|ITF W\d+)\b", group, re.I))


def score(value):
    if not re.fullmatch(r"[0-9]+(?:\.0+)?", value):
        raise ValueError("Expected a nonnegative whole score")
    return int(value.split(".")[0])


def local_history(group, sport, day, *, need_corners=False):
    """Take only complete, dated, observed paths from a verified local competition table."""
    prefix, _, label = group.partition("/")
    label = re.split(r"\s+20\d\d(?:[/-]\d+)?\b", label.casefold())[0]
    label = " ".join(re.findall(r"\w+", label))
    target = next((k for k, aliases in LEAGUES.items() if k.startswith(prefix + "/") and label in aliases), None)
    if not target or not TABLES.is_dir() or day <= END:
        return None
    name = "basketball/GAMES.csv" if sport == "basketball" else "soccer/MATCHES.csv"
    if not (TABLES / "SHA256.json").exists():
        if (TABLES / name).exists():
            raise ValueError("Missing local competition manifest")
        return None
    manifest = json.loads((TABLES / "SHA256.json").read_text(encoding="utf-8-sig"))
    if name not in manifest and not (TABLES / name).exists():
        return None
    if not (TABLES / name).is_file():
        raise ValueError("Missing verified local competition file")
    raw = (TABLES / name).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != manifest.get(name):
        raise ValueError("Local competition table digest mismatch")
    paths, dates, seen, corners = [], [], set(), []
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if r["competition"] != target or not r["date"]:
            continue
        played = date.fromisoformat(r["date"])
        if not date(2011, 12, 16) <= played <= END:
            continue
        if sport == "soccer":
            if r["status"] != "PLAYED" or r["went_extra_time"] == "Y":
                continue
            if not all(r[k] for k in ("ht_home", "ht_away", "ft_home", "ft_away")):
                continue
            if need_corners and not (r.get("corners_home") and r.get("corners_away")):
                continue
            key = r["match_id"]
            a, b, h, v = (score(r[k]) for k in ("ft_home", "ft_away", "ht_home", "ht_away"))
            if not (0 <= h <= a and 0 <= v <= b):
                raise ValueError("Inconsistent half-time score")
            u = h + v
            if r.get("corners_home") and r.get("corners_away"):
                corners.append(score(r["corners_home"]) + score(r["corners_away"]))
        else:
            if not r["home_pts"] or not r["away_pts"]:
                continue
            key = r["game_id"]
            a, b = score(r["home_pts"]), score(r["away_pts"])
            if a == b or min(a, b) <= 0:
                continue
            u = a - b
        if not key or key in seen:
            raise ValueError("Missing or repeated local game identifier")
        seen.add(key)
        dates.append(played.toordinal())
        paths.append([u, a + b, 0.5 if a == b else float(a > b)])
    if len(paths) < 80:
        return None
    arr = np.asarray(paths)
    pool = SimpleNamespace(sport=sport, paths=arr, values=arr[:, :2], effective=lambda w: float(1 / (w @ w)))
    if len(corners) == len(paths):
        pool.corners = np.asarray(corners)
    weights = np.exp2((np.asarray(dates) - END.toordinal()) / 365.25)
    last = str(date.fromordinal(max(dates)))
    info = dict(
        method="COMPETITION_PRIOR", reference_groups={target: len(paths)}, reference_sha256=digest,
        last_group_game=last, reference_available_through=last, trained_through=str(END),
        warning="Unvalidated competition frequencies without participant or venue adjustments.",
    )
    return info, pool, weights / weights.sum()


def reference(blob, sport, group, first, second, day, *, need_corners=False):
    """Weight competitions equally, with the existing one-year half-life within each.

    Use intact observed outcomes. Do not attach another league's coefficients,
    team identities or validation record to the requested competition.
    """
    cutoff = date.fromisoformat(blob["through"])
    if day <= cutoff:
        raise ValueError("Refusing backdated prediction from a later fit")
    if first == second or not first.strip() or not second.strip():
        raise ValueError("Need distinct participants")
    prefix = "Australian Football" if sport == "afl" else sport.replace("_", " ").title()
    if not group.startswith(prefix + "/") or not group.partition("/")[2].strip():
        raise ValueError("Need the requested competition in its own sport")
    archive = blob["archive"]
    if group in archive:
        raise ValueError("Use exact history where available")
    local = local_history(group, sport, day, need_corners=need_corners)
    if need_corners and not local:
        local = local_history(group, sport, day)
    if local:
        info, pool, w = local
        info.update(status="RESEARCH_ONLY", date=str(day), group=group, first=first, second=second, last_games=[])
        return info, pool, w
    candidates = [k for k in sorted(archive) if k.startswith(prefix + "/")]
    if sport == "tennis":
        _, best, surface = group.split("|")
        if best not in {"3", "5"} or surface not in {"Clay", "Hard", "Grass"}:
            raise ValueError("Confirm tennis format and surface")
        candidates = [k for k in candidates if k.endswith(f"|{best}|{surface}")]
    if sport == "cricket":
        candidates = [k for k in candidates if k.endswith("T20I") == group.endswith("T20I")]
    if not candidates:
        raise ValueError("No compatible sport and format paths")
    women = womens_group(group)
    matched = [k for k in candidates if womens_group(k) == women]
    paths, known, weights, sources = [], [], [], {}
    for key in matched or candidates:
        held = archive[key]
        dates = held["known"]
        if not dates or len(dates) != len(held["paths"]) or max(dates) > cutoff.toordinal():
            raise ValueError("Invalid reference history or cutoff")
        paths.extend(held["paths"])
        known.extend(dates)
        recency = np.exp2((np.asarray(dates) - cutoff.toordinal()) / 365.25)
        weights.extend(recency / recency.sum())
        sources[key] = len(dates)
    pool = Paths(sport, paths, known, day.toordinal())
    w = np.tile(weights, 2 if sport == "tennis" else 1)
    w /= w.sum()
    info = dict(
        status="RESEARCH_ONLY", date=str(day), group=group, first=first, second=second,
        trained_through=str(cutoff), last_games=[], last_group_game=None,
        reference_available_through=str(date.fromordinal(max(known))),
        method="SPORT_PRIOR", reference_groups=sources,
        warning="No competition fit. Unvalidated reference frequencies without participant or venue adjustments."
        + ("" if matched else " No matching gender category in the reference archive."),
    )
    return info, pool, w
