"""Prospective WATCH ledger for NBA and MLB full-game totals. Paper only.

Run "python -m ml.boost.opening_log open game.json" before play. Follow with
"close quote.json" after the start and "settle final.json" or "void void.json".
Closing quotes are optional and may be entered after settlement. Use "summary"
to audit the full file. All commands take --path and --expected-head. Keep each
receipt outside the file to detect rewrites or truncation. See --help for fields.

Use official league game IDs, a stable versioned model/rule name, aware ISO times,
decimal prices and maximum stake in the named currency. Each paper entry risks
one currency unit. An opening is the observed available side at the original line
and price. The model supplies its probability separately, without bookmaker prices.
The forecast cutoff is the newest allowed input time. Evidence hashes refer to
externally retained captures and forecast artifacts. The clock, evidence contents,
true opening/closing status and absence of price features need external verification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from ml.file_lock import exclusive

DEFAULT = Path.home() / "sports_private_data/boost/opening_watch.jsonl"
GENESIS = "0" * 64
FIELDS = {
    "open": "league game_id home away start model forecast_as_of forecast_at forecast_sha256 probability "
    "bookmaker side line price quoted_at observed_at max_stake currency evidence_sha256",
    "close": "opening_sha256 actual_start bookmaker side line price quoted_at evidence_sha256",
    "settle": "opening_sha256 actual_start final_at home_score away_score evidence_sha256",
    "void": "opening_sha256 void_at reason evidence_sha256",
}


def _now():
    return datetime.now(timezone.utc)


def _check(test, message):
    if not test:
        raise ValueError(message)


def _time(value):
    _check(isinstance(value, str) and "T" in value, "Expected an ISO timestamp")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    _check(t.utcoffset() is not None, "Timestamp requires an offset")
    return t.astimezone(timezone.utc)


def _number(value):
    return type(value) in (float, int) and math.isfinite(value)


def _encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _hash(obj):
    return hashlib.sha256(_encode(obj)).hexdigest()


def _validate(kind, data, now):
    _check(
        kind in FIELDS and type(data) is dict and set(data) == set(FIELDS[kind].split()),
        f"Expected fields for {kind}: {FIELDS.get(kind)}",
    )
    for key, value in data.items():
        if key.endswith("_sha256"):
            _check(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), f"Invalid {key}")
        elif key.endswith("_at") or key in ("forecast_as_of", "actual_start"):
            _check(_time(value) <= now, f"Future {key}")
        elif key.endswith("_score"):
            _check(type(value) is int and value >= 0, f"Invalid {key}")
        elif key in ("line", "price", "max_stake", "probability"):
            _check(_number(value), f"Invalid {key}")
        else:
            _check(
                isinstance(value, str) and value.strip() == value and value and value.isprintable(),
                f"Missing or invalid {key}",
            )
    if kind in ("open", "close"):
        _check(
            data["side"] in ("OVER", "UNDER") and data["line"] > 0 and data["line"] * 2 % 1 == 0,
            "Use OVER/UNDER and a positive whole or half total",
        )
        _check(data["price"] > 1, "Expected decimal odds above one")
    if kind == "open":
        _check(
            data["league"] in ("NBA", "MLB") and data["home"].casefold() != data["away"].casefold(),
            "Invalid league or participants",
        )
        _check(
            re.fullmatch("[A-Z]{3}", data["currency"]) and data["max_stake"] >= 1,
            "One paper unit must be available in the quoted currency",
        )
        _check(0 <= data["probability"] <= 1, "Invalid probability")
        as_of, forecast, quoted, observed, start = map(
            _time, [data[k] for k in ("forecast_as_of", "forecast_at", "quoted_at", "observed_at", "start")]
        )
        _check(
            as_of <= quoted <= observed <= now < start and as_of <= forecast <= observed,
            "Require pregame issue, inputs through posting only and a quote observed after forecast",
        )
        _check(
            data["forecast_sha256"] != data["evidence_sha256"],
            "Separate forecast and quote evidence required",
        )


class _Ledger:
    def __init__(self):
        self.head = GENESIS
        self.last = None
        self.games = {}
        self.identities = set()

    def add(self, event):
        _check(
            set(event) == {"action", "logged_at", "previous", "data"} and event["previous"] == self.head,
            "Invalid event or broken chain",
        )
        kind, data, now = event["action"], event["data"], _time(event["logged_at"])
        _check(self.last is None or now >= self.last, "Clock moved backwards")
        _validate(kind, data, now)
        digest = _hash(event)
        if kind == "open":
            official = data["league"], data["game_id"].casefold()
            fixture = (
                data["league"],
                _time(data["start"]),
                frozenset(data[k].casefold() for k in ("home", "away")),
            )
            _check(self.identities.isdisjoint((official, fixture)), "Duplicate game")
            self.identities.update((official, fixture))
            self.games[digest] = {"open": data, "issued": now}
        else:
            game = self.games.get(data["opening_sha256"])
            _check(game is not None, "Unknown opening receipt")
            _check(
                kind not in game and "void" not in game and (kind == "close" or "settle" not in game),
                "Duplicate or conflicting event",
            )
            opening = game["open"]
            if kind == "void":
                _check(_time(data["void_at"]) >= game["issued"], "Void predates entry")
            else:
                actual = _time(data["actual_start"])
                _check(
                    game["issued"] < actual == game.get("start", actual),
                    "Late opening or conflicting actual start",
                )
                game["start"] = actual
                if kind == "close":
                    _check(all(data[k] == opening[k] for k in ("bookmaker", "side")), "Wrong book or side")
                    _check(
                        _time(opening["quoted_at"]) <= _time(data["quoted_at"]) < actual,
                        "Close must follow posting and precede play",
                    )
                else:
                    _check(actual < _time(data["final_at"]), "Final must follow play")
                    _check(
                        opening["league"] != "NBA" or data["home_score"] != data["away_score"],
                        "NBA full game includes overtime",
                    )
            game[kind] = data
        self.last, self.head = now, digest


def _read(path, expected_head):
    ledger = _Ledger()
    if path.exists():
        with path.open("rb") as stream:
            for line in stream:
                row = json.loads(line)
                _check(
                    set(row) == {"event", "sha256"} and _encode(row) + b"\n" == line,
                    "Noncanonical or incomplete entry",
                )
                ledger.add(row["event"])
                _check(row["sha256"] == ledger.head, "Receipt mismatch")
    _check(expected_head is None or ledger.head == expected_head, "Unexpected ledger head")
    return ledger


def append(action, data, *, path=DEFAULT, expected_head=None):
    """Append one event. The head returned by open is its permanent opening_sha256."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with exclusive(path):
        ledger = _read(path, expected_head)
        event = {"action": action, "logged_at": _now().isoformat(), "previous": ledger.head, "data": data}
        ledger.add(event)
        raw = _encode({"event": event, "sha256": ledger.head}) + b"\n"
        with path.open("ab", buffering=0) as stream:
            if action == "open":
                _check(_now() < _time(data["start"]), "Start passed before write")
            _check(stream.write(raw) == len(raw), "Incomplete write")
            os.fsync(stream.fileno())
        _read(path, ledger.head)
        return {"status": "WATCH", "action": action, "head": ledger.head, "logged_at": event["logged_at"]}


def _wilson(wins, n):
    if not n:
        return None
    z = 1.959964
    center = (wins + z**2 / 2) / (n + z**2)
    width = z * math.sqrt(wins * (n - wins) / n + z**2 / 4) / (n + z**2)
    return [max(0, center - width), min(1, center + width)]


def _stats(games):
    grades = Counter()
    profit = defaultdict(list)
    moves = []
    delays = []
    for game in games:
        o = game["open"]
        sign = 1 if o["side"] == "OVER" else -1
        delays.append((game["issued"] - _time(o["observed_at"])).total_seconds())
        if "close" in game:
            moves.append(sign * (game["close"]["line"] - o["line"]))
        if "settle" not in game:
            grades["void" if "void" in game else "pending"] += 1
            continue
        s = game["settle"]
        gap = sign * (s["home_score"] + s["away_score"] - o["line"])
        grades["wins" if gap > 0 else "losses" if gap < 0 else "pushes"] += 1
        profit[game["start"].date()].append(o["price"] - 1 if gap > 0 else -1 if gap < 0 else 0)
    decisive = grades["wins"] + grades["losses"]
    settled = decisive + grades["pushes"]
    net = math.fsum(x for xs in profit.values() for x in xs)
    roi = net / settled if settled else None
    # Approximate sandwich interval clustered by UTC start day. No precision claim with zero variation.
    interval = None
    days = len(profit)
    if days > 1:
        variance = sum((sum(xs) - len(xs) * roi) ** 2 for xs in profit.values()) * days / (days - 1)
        if variance > 1e-20:
            half = 1.959964 * math.sqrt(variance) / settled
            interval = [max(-1, roi - half), roi + half]
    return {
        "entries": len(games),
        "pending": grades["pending"],
        "void": grades["void"],
        "wins": grades["wins"],
        "losses": grades["losses"],
        "pushes": grades["pushes"],
        "settled": settled,
        "utc_days": days,
        "profit_units": net,
        "roi": roi,
        "roi_approx_95_day_clustered": interval,
        "win_rate": grades["wins"] / decisive if decisive else None,
        "win_rate_wilson_95": _wilson(grades["wins"], decisive),
        "missing_close": len(games) - len(moves),
        "mean_favorable_points": mean(moves) if moves else None,
        "max_observation_to_log_seconds": max(delays),
        "remaining_to_300_settled": max(0, 300 - settled),
    }


def summary(*, path=DEFAULT, expected_head=None):
    """Win rate excludes pushes. ROI includes refunded pushes, excludes pending and void."""
    path = Path(path)
    with exclusive(path):
        ledger = _read(path, expected_head)
    groups = defaultdict(list)
    for game in ledger.games.values():
        groups[tuple(game["open"][k] for k in ("league", "model", "currency"))].append(game)
    return {
        "status": "WATCH",
        "head": ledger.head,
        "games": len(ledger.games),
        "groups": [
            {"league": league, "model": model, "currency": currency, **_stats(games)}
            for (league, model, currency), games in sorted(groups.items())
        ],
    }


def _unique(pairs):
    obj = dict(pairs)
    _check(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(f"{k}: {v}" for k, v in FIELDS.items()),
    )
    ap.add_argument("action", choices=[*FIELDS, "summary"])
    ap.add_argument("input", type=Path, nargs="?")
    ap.add_argument("--path", type=Path, default=DEFAULT)
    ap.add_argument("--expected-head")
    args = ap.parse_args()
    if args.action == "summary":
        if args.input:
            ap.error("summary takes no input file")
        result = summary(path=args.path, expected_head=args.expected_head)
    else:
        if not args.input:
            ap.error("Expected a JSON input file")
        data = json.loads(args.input.read_bytes(), object_pairs_hook=_unique)
        result = append(args.action, data, path=args.path, expected_head=args.expected_head)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
