"""Prepare research from pasted game requests. No network, registration, sealing or issuance."""

import re
from datetime import datetime, timezone

from ml import one_chat, one_chat_ops, source_ladder

CHECKS = {
    "Basketball": "Starting five, minutes limits, usage and replacement rotations, pace, shooting and rebounding per possession.",
    "Soccer": "Confirmed XI, keeper, formation, set pieces, opponent-adjusted chances, first-half scoring and corners separately.",
    "Cricket": "Match format, XI, toss and batting order, powerplay attack, death bowling, pitch, dew, rain and shortened innings.",
    "Tennis": "Order of play, surface, indoor status, serve and return points, fatigue, withdrawals and retirement rules.",
    "Ice Hockey": "Confirmed goalies, scratches, special teams, travel and rest. Verify whether OT and shootout count on each line.",
    "Rugby League": "Final side, spine and bench changes, kicking, field position, travel, weather and golden-point rules.",
    "Rugby Union": "Final XV and bench, kicker, set pieces, discipline, referee, wind and 80-minute settlement.",
    "American Football": "Starting QB, offensive line, secondary, availability, pace, opponent-adjusted efficiency, wind and OT rules.",
    "Baseball": "Confirmed pitchers, batting order, handedness, bullpen use, park, roof, wind, weather and action rules.",
    "Australian Rules": "Final teams and late outs, substitutes, ruck, midfield, inside-50 efficiency, ground, wind and finals rules.",
}


def plan(text, now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Need a timezone-aware research cutoff")
    text = re.sub(r"\\(?=[\r\n-]|$)", "", text)
    messages = one_chat_ops.split_messages(text)
    if not messages:
        raise ValueError("Expected Upcoming ... Game or Match")
    items = []
    for message in messages:
        item = {"request": message, "picks": []}
        items.append(item)
        try:
            game = one_chat_ops.parse_message(message)
            rows = one_chat_ops.contracts_for(game)
        except one_chat_ops.PrepareError as error:
            item.update(status="CHECK_INPUT", reason=str(error))
            continue
        sport = game["sport"]
        past = datetime.fromisoformat(game["scheduled_start"]) <= now
        status = "START_PASSED_VERIFY_DELAY_OR_ARCHIVE" if past else "VERIFY_FIXTURE_AND_PREGAME_STATUS"
        scope = game["competition"]
        if sport == "American Football" and scope.upper() == "NCAAF":
            scope = "NCAA Football"
        by_need = source_ladder.ladders(sport, scope, game=game)
        sources = {
            need: [
                {
                    "source": r["source"],
                    "url": r["url"],
                    "scope": r["listed_for"],
                    "tier": r["tier"],
                    "note": r["note"],
                }
                for r in choices
                if r["tier"] != source_ladder.TIERS[6]
            ]
            for need, choices in by_need.items()
        }
        item.update(
            status=status,
            game=game,
            contracts=rows,
            sport_checks=CHECKS[sport],
            required_per_side=one_chat.required_facts(sport),
            candidate_sources_unchecked=sources,
        )
        if sport == "Ice Hockey":
            item["warning"] = (
                "Confirm endpoint for each supplied side. Two -0.5 lines can be opposing winner "
                "sides with OT/SO. In regulation both lose on a tie. Never change either sign. "
                "The score archive is regulation only."
            )
        elif sport in {"Cricket", "Tennis", "Australian Rules"}:
            item["warning"] = (
                "No fitted score distribution here for these lines. Do not substitute a match winner."
            )
        elif sport == "Soccer":
            item["warning"] = "Full-time scores cannot price first-half goals or corners."
    return {"as_of": now.isoformat(), "mode": "OFFLINE_RESEARCH_PLAN", "events": items}
