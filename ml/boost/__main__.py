"""python -m ml.boost <request file> [--as-of YYYY-MM-DD] [--json]"""

import argparse
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

from ml.boost import predict_message


def prob_known(row):
    return row.get("p") not in (None, "")


def warnings(rows):
    """The parts of the models' notes that say a name or competition was guessed or not found. The line itself shows only the start of the note."""
    seen = []
    for r in rows:
        for part in re.split(r"; |, (?=matched )", re.sub(r"[\[\]]", "; ", str(r.get("basis") or ""))):
            if r.get("p") not in (None, "") and re.search(r"\bmatched\b|\bread as\b|unknown (?:team|home|away|in)|\bunknown\b.*prior|not in dat|not in the ratings|not modelled|not recogni[sz]ed|average side", part) and part.strip() not in seen:
                seen.append(part.strip())
    return seen


def main():
    ap = argparse.ArgumentParser(prog="python -m ml.boost")
    ap.add_argument(
        "request", help="text file in the owner's request format (one or many games)"
    )
    ap.add_argument(
        "--as-of",
        default=None,
        help="use only results before this date (research replay)",
    )
    ap.add_argument("--json", action="store_true")
    models = ap.add_mutually_exclusive_group()
    models.add_argument(
        "--reviewed",
        action="store_true",
        help="Retrained score and joint-outcome research model with sport-level calibration",
    )
    models.add_argument(
        "--trained",
        action="store_true",
        help="Multi-horizon ensemble and trained pair selector using private histories",
    )
    models.add_argument(
        "--refit",
        action="store_true",
        help="Research pair ranked by at least one win with joint probabilities and frozen 15 Dec 2026 history",
    )
    models.add_argument(
        "--free",
        action="store_true",
        help="Best score model per sport with no bookmaker input, and pairs corrected by the track record",
    )
    ap.add_argument("--raw-pairs", action="store_true", help="With --free, rank supported pairs by raw joint probabilities for research")
    ap.add_argument("--live", action="store_true", help="Cricket: fetch the toss, pitch report and line-ups first (nothing to paste)")
    ap.add_argument("--wait", action="store_true", help="With --live: keep checking until the toss is known or the game starts")
    ap.add_argument("--agent", default=None, help="With --live: name of the AI agent running this, as web sites know it")
    a = ap.parse_args()
    if a.raw_pairs and not a.free:
        ap.error("--raw-pairs requires --free")
    if a.as_of and (a.live or a.wait):
        ap.error("Historical replays cannot use current live data")
    text = Path(a.request).read_text(encoding="utf-8-sig")
    if a.live or a.wait:
        from ml.boost import cricket_live

        with redirect_stdout(sys.stderr if a.json else sys.stdout):
            text, found = cricket_live.fill(text, cricket_live.Reader(cricket_live.agent_name(a.agent)), wait=a.wait)
            for g in found:
                print("LIVE CHECK", g["request"])
                for line in cricket_live.report(g):
                    print("  ", line)
            cricket_live.save(Path(a.request), text, found)
    games = predict_message(
        text,
        as_of=a.as_of,
        refit=a.refit,
        trained=a.trained,
        reviewed=a.reviewed,
        free=a.free,
        raw_pairs=a.raw_pairs,
    )
    if not games:
        raise SystemExit(f"no game found in {a.request}: each game starts with a line like 'Upcoming Basketball Game: Team A @ Team B, NBA,'")
    if a.live or a.wait:
        checks = iter(found)
        for game in games:
            # The same request heading can occur twice. Consume checks in input order.
            if (game.get("game") or {}).get("sport") == "Cricket" or game.get("request") in {x["request"] for x in found}:
                check = next(checks, None)
                if not check or check["request"] != game["request"]:
                    raise ValueError("Live check does not match cricket request")
                game["live_check"] = {"completed_at": check["completed_at"], "late": check["started"],
                                      "toss_status": check["toss_status"]}
    if a.json:
        print(json.dumps(games, indent=1, default=str))
        return
    for g in games:
        print(g["request"])
        if g["error"]:
            print("   REFUSED:", g["error"])
            continue
        # The verdict comes first (REPORT-v1): a bet only where a rule passed its frozen test, otherwise "NO BET".
        bets = sorted({str(r.get("bet", "NO BET")) for r in g["rows"]})
        print(
            "   VERDICT:",
            "; ".join(b for b in bets if b.startswith("BET")) or "NO BET",
            "| watch: " + "; ".join(b for b in bets if b.startswith("WATCH"))
            if any(b.startswith("WATCH") for b in bets)
            else "",
        )
        missing = sorted({m for r in g["rows"] for m in (r.get("info_missing") or [])})
        if missing:
            print("   MISSING INFORMATION:", ", ".join(missing))
        print(
            "   MODEL:", g["model"], "| MANUAL CHECKS:", ", ".join(g["manual_checks"])
        )
        if g.get("pitch"):
            from ml.boost.cricket_reports import write_line

            print("   PITCH REPORT:", write_line(g["pitch"]), "| shown, not in the probability (REPORT_PREGAME.md)")
        for line in g.get("unread") or ():
            print("   NOT UNDERSTOOD, SO NOT USED:", line)
        for line in warnings(g["rows"]):
            print("   CHECK:", line)
        for line in g.get("travel") or ():
            print("   TRAVEL:", line)
        pair = g["joint_pair"]
        if g.get("pair_ranking") == "unavailable":
            print("   Record adjustment unavailable at this cutoff. Use --raw-pairs for a raw research comparison.")
        if pair and g.get("pair_ranking") == "raw":
            print("   RAW RESEARCH PAIR:", *pair["first"], "+", *pair["second"],
                  f"| at least one wins: {pair['p_either']:.4f} | both win: {pair['p_both']:.4f}")
        elif pair and g["model"] == "free":
            low, high = pair["record_range"]
            print(
                "   BEST PAIR:",
                *pair["first"],
                "+",
                *pair["second"],
                f"| at least one wins: {pair['record_either']:.2f} (range {low:.2f} to {high:.2f}; model alone {pair['p_either']:.2f};"
                f" coin flips with the same link {pair['coin_flip_either']:.2f}) | both win: {pair['record_both']:.2f}",
            )
        elif pair:
            print(
                "   JOINT RESEARCH PAIR:",
                *pair["first"],
                "+",
                *pair["second"],
                f"at least one win {pair['calibrated_either']:.3f}, both win {pair['calibrated_both']:.3f} (research calibration, n={pair['calibration_games']})",
            )
        for r in g["rows"]:
            push = (
                f"  push {float(r['p_push']):.3f}"
                if r.get("p_push") not in (None, "", 0, 0.0)
                else ""
            )
            line = r.get("line", "")
            record = f"  record {r['p_record']:.3f}{' if no push' if push else ''}" if r.get("p_record") is not None else "  not corrected" if g["model"] == "free" and prob_known(r) else ""
            prob = "  n/a" if r.get("p") in (None, "") else f"{float(r['p']):.3f}"
            print(
                f"   {r['label']} {r['family']:<10} {r['side']:<5} {line:>7}  p={prob}{push}{record}   {str(r.get('basis', ''))[:90]}"
            )
        print()


if __name__ == "__main__":
    main()
