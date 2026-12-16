"""Research probabilities for pasted request blocks, all ten sports. Never fill a live card.

``python -m ml.sport_models.lines request.txt`` reads the usual "Upcoming <Sport> Game" blocks, finds each
competition and side in the fitted history, and prints the chance of every line and of every pair of lines.
It collects no evidence and checks no status: the research steps of a prediction log still come first. Names it
cannot match exactly are reported, never guessed, and ``--name "Man United=Manchester United"`` settles them.
"""

import argparse
import json
import re
from pathlib import Path

from threadpoolctl import threadpool_limits

from ml import baseline_compare, data_pack

from . import chase, ratings, requests, roll, shadow, t20_inputs
from .refresh import log

PREFIX = {"Australian Rules": "Australian Football"}
COMPETITIONS = {
    ("Soccer", "english premier league"): "Soccer/Premier League",
    ("Soccer", "epl"): "Soccer/Premier League",
    ("Ice Hockey", "finland sm liiga"): "Ice Hockey/Liiga",
    ("Ice Hockey", "sm liiga"): "Ice Hockey/Liiga",
    ("American Football", "ncaaf"): "American Football/NCAA FBS",
    ("American Football", "college football"): "American Football/NCAA FBS",
    ("Basketball", "ncaab"): "Basketball/NCAA Division I Men",
    ("Rugby League", "rugby league world cup"): "Rugby League/Internationals",
}
SIDES = {
    "Basketball/NCAA Division I Men": {"nc state": "North Carolina State"},
    "Soccer/Premier League": {
        "man united": "Manchester United", "man utd": "Manchester United", "man city": "Manchester City",
        "spurs": "Tottenham Hotspur", "wolves": "Wolverhampton Wanderers", "nottm forest": "Nottingham Forest",
    },
    # A bare school name that other schools' names also start with.
    "American Football/NCAA FBS": {
        "alabama": "Alabama Crimson Tide", "arizona": "Arizona Wildcats", "arkansas": "Arkansas Razorbacks",
        "colorado": "Colorado Buffaloes", "florida": "Florida Gators", "georgia": "Georgia Bulldogs",
        "illinois": "Illinois Fighting Illini", "indiana": "Indiana Hoosiers", "iowa": "Iowa Hawkeyes",
        "kansas": "Kansas Jayhawks", "kentucky": "Kentucky Wildcats", "michigan": "Michigan Wolverines",
        "missouri": "Missouri Tigers", "north carolina": "North Carolina Tar Heels", "ohio": "Ohio Bobcats",
        "oklahoma": "Oklahoma Sooners", "oregon": "Oregon Ducks", "south carolina": "South Carolina Gamecocks",
        "tennessee": "Tennessee Volunteers", "texas": "Texas Longhorns", "utah": "Utah Utes",
        "virginia": "Virginia Cavaliers", "washington": "Washington Huskies",
    },
}
TOURS = (("wta 125", "Tennis/WTA 125"), ("challenger", "Tennis/ATP Challenger Tour"), ("wta", "Tennis/WTA Tour"),
         ("atp", "Tennis/ATP Tour"))


class Unresolved(ValueError):
    pass


def competition(sport, label, groups, surface=None, best_of=3):
    """The fitted group a request's competition names."""
    text = " ".join(label.lower().replace("-", " ").split())
    if sport == "Tennis":
        tour = next((v for k, v in TOURS if k in text), None)
        if surface is None:
            raise Unresolved("give --surface Hard, Clay or Grass")
        group = f"{tour or 'Tennis/' + label}|{best_of}|{surface.capitalize()}"
        if group not in groups:
            group = f"Tennis/{label}|{best_of}|{surface.capitalize()}"
    else:
        fixed = [v for (s, k), v in COMPETITIONS.items() if s == sport and (text == k or text.startswith(k + " "))]
        group = fixed[0] if fixed else data_pack.history_competition(PREFIX.get(sport, sport), label, groups)
        # A shared prefix alone does not make EuroLeague Women the EuroLeague,
        # MLS NEXT Pro the MLS, or a qualifier a main-draw match.
        if group and re.search(r"\b(women\w*|femenil|next pro|g league|qualif\w*|pre ?season|u\d+)\b", text):
            if group.partition("/")[2].casefold() != label.casefold():
                group = None
        if group not in groups:
            group = f"{PREFIX.get(sport, sport)}/{label}"
    return group


def exact(name, teams):
    """The one stored name that is the same apart from accents, punctuation and capitals."""
    want = {ratings.fold(name), ratings.fold(name, True)}
    hits = [t for t in teams if want & {ratings.fold(t), ratings.fold(t, True)}]
    return hits[0] if len(hits) == 1 else None


def coded(name, group, teams):
    """NBA and NHL histories store short codes. The reviewed list gives the full name and its code."""
    league = data_pack.NBA_NHL_LEAGUES.get(group)
    if not league:
        return None
    full = baseline_compare.team(name, league)
    hits = [t for t in teams if t == full or baseline_compare.team(t, league) == full]
    return hits[0] if full and len(hits) == 1 else None


def participant(name, group, teams, names):
    chosen = names.get(name) or SIDES.get(group, {}).get(name.lower()) or name
    found = exact(chosen, teams) or coded(chosen, group, teams)
    if found is None and not group.startswith("Tennis/"):
        found = data_pack.resolve_team(chosen, group, teams)
    if found is None:
        word = chosen.lower().split()[-1]
        near = [t for t in sorted(teams) if word in t.lower()][:6]
        raise Unresolved(f"no fitted side for {name!r} in {group}" + (f"; similar: {', '.join(near)}" if near else ""))
    return found


def fitted(sport, group=None):
    """Groups of the current research fit and, once the group is known, the fit itself."""
    if sport == "cricket":
        if group is None:
            return {g for p in t20_inputs.load()["parts"].values() for g in p["archive"]}
    elif group is None:
        return set(ratings.load(sport)["archive"])
    return shadow.newest(sport, group)


def members(sport, blob, group):
    comp = group.split("|")[0]
    if sport == "cricket":
        return {k.split("/", 1)[1] for k in blob["state"]["teams"].get(comp, {})}
    keyed = "ATP" if "ATP" in comp else "WTA" if sport == "tennis" else comp
    return set(blob["state"]["teams"].get(keyed, {}))


def forecast(item, *, group=None, surface=None, best_of=3, order="unknown", names=None, neutral=False):
    """One parsed event. Returns the matched names, the assumptions and the shadow-style estimate."""
    g, names = item["game"], names or {}
    sport = g["sport"].lower().replace(" ", "_").replace("australian_rules", "afl")
    group = group or competition(g["sport"], g["competition"], fitted(sport), surface, best_of)
    blob, sha = fitted(sport, group)
    fallback = group not in blob["archive"]
    if fallback:
        if group.partition("/")[2].split("|")[0] != g["competition"]:
            raise Unresolved("Use the requested competition for the sport prior")
        home, away = g["home"], g["away"]
    else:
        home, away = (participant(g[k], group, members(sport, blob, group), names) for k in ("home", "away"))
    day = shadow.trial.stamp(g["scheduled_start"]).date()
    neutral = neutral or g["neutral"]
    # The parsed block stands in for the reviewed evidence of a frozen record. Nothing here is evidence.
    evidence = {"conditions": {"value": "FULL_20"}, "toss": {"value": shadow.PRE_TOSS}}
    evidence["surface"] = {"value": group.rsplit("|", 1)[-1]}
    ctx = {"group": group, "first": home, "second": away, "actual_home": "NEUTRAL" if neutral else "HOME",
           "format": "T20" if sport == "cricket" else group.split("|")[1] if sport == "tennis" else "",
           "evidence": evidence}
    reviewed, carried = ctx, None
    if sport == "cricket":
        _, reviewed = shadow.batting_order(item, ctx)
        if not fallback:
            blob, carried = roll.forward(blob, day)
    s, group, a, b, contracts, flag = log.identity(item, reviewed)
    out = shadow.estimate(blob, s, group, a, b, day, contracts, flag, item["contracts"],
                          order if sport == "cricket" else "first")
    assumed = []
    if sport == "cricket":
        assumed.append({"first": "bats first", "second": "bats second", "unknown": "batting order not known"}[order])
        assumed.append("full 20 overs")
    elif sport != "tennis":
        assumed.append("neutral venue" if neutral else f"home side {home}")
    return {"request": f"{g['home']} v {g['away']}", "group": group, "sides": [home, away], "assumed": assumed,
            "model_sha256": sha, "carried_forward": carried, "estimate": out}


def render(result):
    e, out = result["estimate"], []
    out += [f"## {result['sides'][0]} v {result['sides'][1]}", ""]
    if "reference_groups" in e:
        out += [f"**{e['method']}. {e['warning']}**", "Reference groups " + ", ".join(e["reference_groups"])]
    latest = e["last_group_game"] or e["reference_available_through"]
    out += [f"{result['group']}. Fit through {e['trained_through']}, latest history {latest}. "
            f"Assumed: {', '.join(result['assumed']) or 'nothing'}. Research only, decision PASS.", ""]
    out += ["| Line | Wins | Push |", "| --- | ---: | ---: |"]
    out += [f"| {r['name']} | {r['win']:.1%} | {r['push']:.1%} |" for r in e["sides"]]
    out += [f"| {r['name']} | not supported | {r['reason']} |" for r in e["unavailable"]]
    out += ["", "| Pair | Both win |", "| --- | ---: |"]
    named = {}
    for r in e["sides"]:
        named.setdefault(r["label"], []).append(r["name"])
    for row in e["distributions"]:
        for i in (2, 0):
            for j in (2, 0):
                pair = (named[label][1 - k // 2] for label, k in zip(row["labels"], (i, j)))
                out.append(f"| {' + '.join(pair)} | {row['mass'][i][j]:.1%} |")
    return "\n".join(out) + "\n"


def run(text, now=None, **options):
    """Every block in the text, in order. A block that cannot be priced says why and does not stop the rest."""
    results = []
    for item in requests.research_plan(text, now)["events"]:
        if "game" not in item:
            results.append({"error": item.get("error") or item.get("reason") or "block could not be read"})
            continue
        g = item["game"]
        try:
            results.append(forecast(item, **options))
        except (ValueError, OSError) as exc:
            results.append({"request": f"{g['home']} v {g['away']}, {g['competition']}", "error": str(exc)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("request", type=Path)
    parser.add_argument("--group", help="fitted competition, when the request's name is not matched")
    parser.add_argument("--surface", choices=("Hard", "Clay", "Grass"))
    parser.add_argument("--best-of", type=int, choices=(3, 5), default=3)
    parser.add_argument("--order", choices=chase.ORDERS, default="unknown", help="T20: when the named side bats")
    parser.add_argument("--neutral", action="store_true")
    parser.add_argument("--name", action="append", default=[], metavar="REQUEST=FITTED")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    names = dict(pair.split("=", 1) for pair in args.name)
    with threadpool_limits(1):
        results = run(args.request.read_text(encoding="utf-8-sig"), group=args.group, surface=args.surface,
                      best_of=args.best_of, order=args.order, names=names, neutral=args.neutral)
    if args.json:
        print(json.dumps(results, indent=2, allow_nan=False))
        return
    for r in results:
        print(render(r) if "estimate" in r else f"## {r.get('request', 'Block')}\n\nNot priced: {r['error']}\n")


if __name__ == "__main__":
    main()
