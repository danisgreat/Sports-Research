"""python -m ml.boost <request file> [--as-of YYYY-MM-DD] [--json]"""

import argparse
import json
from pathlib import Path

from ml.boost import predict_message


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
        "--specific",
        action="store_true",
        help="Sport-specific joint model and supplied-menu calibration (research)",
    )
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
    a = ap.parse_args()
    games = predict_message(
        Path(a.request).read_text(encoding="utf-8-sig"),
        as_of=a.as_of,
        refit=a.refit,
        trained=a.trained,
        reviewed=a.reviewed,
        specific=a.specific,
    )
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
        if pair := g["joint_pair"]:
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
            prob = "  n/a" if r.get("p") in (None, "") else f"{float(r['p']):.3f}"
            print(
                f"   {r['label']} {r['family']:<10} {r['side']:<5} {line:>7}  p={prob}{push}   {str(r.get('basis', ''))[:90]}"
            )
        print()


if __name__ == "__main__":
    main()
