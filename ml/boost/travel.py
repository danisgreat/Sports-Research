"""Travel load from a team's last five locations: distance, time zones and altitude. Uses places and dates only.

`load(stops, site, day, home)` is the whole calculation. `stops` are the team's earlier game sites, oldest first, as (day, Place).
"""
from __future__ import annotations

import csv
import math
import re
import unicodedata
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

PLACES = Path(__file__).resolve().parents[2] / "research/model_boost_2026_12_17/travel/params/places.csv"
STOPS = 5  # locations looked back over
HOME_AFTER = 5  # a longer break than this many days: the team is taken to have gone home first
CLEAR_AFTER = 30  # a longer break than this clears the trail (off-season)
SAME_KM = 60.0  # closer than this counts as the same place
NAMES = ("km_last", "km_five", "km_per_day", "places", "away_run", "clock", "clock_east", "clock_home", "climb", "climb_recent", "drop")


class Place(NamedTuple):
    lat: float
    lon: float
    alt: float
    tz: str
    city: str = ""


def norm(text) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip().lower()


def km(a: Place, b: Place) -> float:
    p, q = math.radians(a.lat), math.radians(b.lat)
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b.lon - a.lon) / 2) ** 2
    return 12742.0 * math.asin(min(1.0, math.sqrt(h)))


@lru_cache(maxsize=200_000)
def offset(tz: str, day: int) -> float:
    """Hours ahead of UTC at midday on an ordinal day (summer time included)."""
    d = date.fromordinal(day)
    return datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc).astimezone(ZoneInfo(tz)).utcoffset().total_seconds() / 3600


def shift(a: Place, b: Place, day: int) -> float:
    """Hours the clock moves going from a to b; positive is eastward. Always the short way round."""
    return (offset(b.tz, day) - offset(a.tz, day) + 12) % 24 - 12


def load(stops, site: Place, day: int, home: Place) -> dict:
    """Travel load for one team at one game. Every stop must be before `day`."""
    past = []
    for d, p in stops:
        if d >= day:
            raise ValueError("a travel stop is on or after the game day")
        if past and d < past[-1][0]:
            raise ValueError("travel stops must be oldest first")
        if past and d - past[-1][0] > CLEAR_AFTER:
            past = []
        past.append((d, p))
    if past and day - past[-1][0] > CLEAR_AFTER:
        past = []
    past = past[-STOPS:]
    legs, here = [], past[0][1] if past else home
    for (d0, a), (d1, b) in zip(past, past[1:] + [(day, site)]):
        if d1 - d0 > HOME_AFTER and km(a, home) > SAME_KM:  # long enough to go home between games
            legs.append(km(a, home))
            a = home
        legs.append(km(a, b))
        here = a
    if not past:
        legs = [km(home, site)]
    run = 0
    for p in [site] + [p for _, p in reversed(past)]:
        if km(p, home) <= SAME_KM:
            break
        run += 1
    seen = []
    for p in [p for _, p in past] + [site]:
        if all(km(p, q) > SAME_KM for q in seen):
            seen.append(p)
    span = max(day - past[0][0], 1) if past else CLEAR_AFTER
    recent = sum(p.alt for _, p in past) / len(past) if past else home.alt
    moved = shift(here, site, day)
    return dict(km_last=legs[-1], km_five=sum(legs), km_per_day=sum(legs) / span, places=float(len(seen)), away_run=float(run), clock=abs(moved),
                clock_east=max(moved, 0.0), clock_home=abs(shift(home, site, day)), climb=max(site.alt - home.alt, 0.0),
                climb_recent=max(site.alt - recent, 0.0), drop=max(home.alt - site.alt, 0.0))


@lru_cache(maxsize=1)
def _table() -> dict:
    out: dict = {}
    with open(PLACES, encoding="utf8", newline="") as fh:
        for r in csv.DictReader(fh):
            out.setdefault((r["sport"], r["kind"], norm(r["key"])), []).append(
                (r["from"], r["to"], Place(float(r["lat"]), float(r["lon"]), float(r["alt_m"]), r["tz"], r["city"])))
    return out


def find(sport: str, kind: str, key, day: str = "") -> Place | None:
    """A team's base or a ground, on an ISO date (teams move). None when it is not in the table."""
    for a, z, p in _table().get((sport, kind, norm(key)), []):
        if not day or ((not a or day >= a) and (not z or day <= z)):
            return p
    return None


def words(name: str, x: dict) -> str:
    """One plain line about a team's trip."""
    out = [f"{name}: {x['km_last']:,.0f} km to this game, {x['km_five']:,.0f} km over the last {STOPS} locations"]
    if x["clock"] >= 1:
        out.append(f"{x['clock']:.0f} h time change {'east' if x['clock_east'] else 'west'}")
    if x["climb"] >= 300:
        out.append(f"{x['climb']:,.0f} m above home altitude")
    if x["drop"] >= 300:
        out.append(f"{x['drop']:,.0f} m below home altitude")
    return ", ".join(out)
