"""Regenerate a frozen competition inventory. No network, model fitting or source edits."""

import configparser
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R = ROOT / "research"
BULK = R / "bulk_history"
PRIVATE = Path.home() / "sports_private_data"
START, END = "2011-12-16", "2026-12-15"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def write(name, data):
    with (HERE / name).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def inventory():
    mapping = configparser.ConfigParser()
    mapping.optionxform = str
    mapping.read(HERE / "reviewed.ini", encoding="utf-8-sig")
    labels = {}
    for sport in mapping.sections():
        for league, ranges in mapping[sport].items():
            for segment in ranges.split():
                ends = segment.split("-")
                for n in range(int(ends[0]), int(ends[-1]) + 1):
                    if n in labels:
                        raise ValueError(f"Duplicate mapping P-{n}")
                    labels[n] = sport + "/" + league
    if set(labels) != set(range(1, 717)) - {372, 490}:
        raise ValueError("Incomplete reviewed ledger")
    sources, refs, titles = [], defaultdict(list), {}
    for p in sorted((ROOT / "prediction logs").glob("PREDICTION_LOG_COMBINED*.md")):
        b = p.read_bytes()
        lines = b.decode("utf-8-sig").splitlines()
        sources.append(
            {
                "file": p.name,
                "lines": len(lines),
                "sha256": hashlib.sha256(b).hexdigest(),
            }
        )
        for i, line in enumerate(lines, 1):
            m = re.match(r"^## (?:Canonical retention )?P-(\d{3}) (?:—|-|·) (.*)", line)
            if m and int(m[1]) > 522:
                titles.setdefault(int(m[1]), (m[2], p.relative_to(ROOT).as_posix(), i))
            for n in set(re.findall(r"P-(\d{3})\b", line)):
                if p.name not in refs[int(n)]:
                    refs[int(n)].append(p.name)
    if len(sources) != 11:
        raise ValueError("Review combined log scope before extending this snapshot")
    write("combined_sources.csv", sources)
    out = []

    def add(key, kind, comp, title, path, line, mentions=""):
        out.append(
            {
                "record": key,
                "category": kind,
                "competition": comp,
                "title": title,
                "source": path,
                "line": line,
                "combined_files_mentioning_id": mentions,
            }
        )

    for i, row in enumerate(rows(R / "SETTLED_OUTCOMES_LEDGER.csv"), 1):
        if row["card_id"] != f"P-{i:03}":
            raise ValueError("Ledger order changed")
        titles[i] = (row["event"], "research/SETTLED_OUTCOMES_LEDGER.csv", i + 1)
    for n in range(597, 601):
        _, p, start = titles[n]
        text = (ROOT / p).read_text(encoding="utf8").splitlines()
        idx = next(i for i in range(start, start + 15) if text[i].startswith("## Card"))
        titles[n] = text[idx][3:], p, idx + 1
    titles[638] = ("Geelong Cats vs Carlton — AFL Finals", *titles[638][1:])
    for n in range(1, 717):
        kind = (
            "UNUSED"
            if n in (372, 490)
            else "RESERVED_PROVISIONAL"
            if 518 <= n <= 522
            else "REGISTER_OR_COMBINED"
        )
        add(f"P-{n:03}", kind, labels.get(n, ""), *titles[n], "|".join(refs[n]))
    aliases = {
        "NCAAB": "NCAA Division I Men",
        "NHL Regular Season": "NHL",
        "NBA Cup group stage": "NBA Cup",
        "Swedish Hockey League": "SHL",
        "Finland SM Liiga": "Liiga",
        "Japan B league Premier": "Japan B.LEAGUE Premier",
        "Australia NBL": "NBL",
        "Germany Bundesliga 1": "Bundesliga",
        "English Premier League": "Premier League",
        "T20 Big Bash Women": "WBBL",
        "T20 BBL women": "WBBL",
        "Weber WBBL 12": "WBBL",
    }
    aliases.update(
        {
            "NBL Regular Season": "NBL",
            "NBA Regular Season": "NBA",
            "Jastar Hokei Ligasy 2026-27": "Jastar Hokei Ligasy",
            "Italy Serie A": "Serie A",
        }
    )
    latest = {}
    for p in sorted((ROOT / "archive").rglob("EVENT.csv")):
        for i, row in enumerate(rows(p), 2):
            latest[p.parent.name] = p, i, row
    for p in sorted(R.glob("one_chat/intake/*/CARDS.csv")):
        for i, row in enumerate(rows(p), 2):
            latest[row["card_key"]] = p, i, row
    for key, (p, i, row) in sorted(latest.items()):
        raw = row["competition"]
        group = row["sport"] + "/" + aliases.get(raw, raw)
        if key == "MINI202611257E4F4FBD-G0007":
            group = "Basketball/NBA Cup"
        add(
            key,
            "INTAKE_OVERLAP_POSSIBLE",
            group,
            f"{raw} | {row['home']} v {row['away']}",
            p.relative_to(ROOT).as_posix(),
            i,
        )
    # Four parallel November draft indexes use the same reviewed slate order.
    for p in sorted((R / "active_minis").rglob("*.csv")):
        if p.name not in {
            "EVENT_INDEX.csv",
            "CARD_INVENTORY.csv",
            "PRE_AUDIT_CARD_INDEX_20261112D3C239297F.csv",
        }:
            continue
        for i, row in enumerate(rows(p), 2):
            key = (
                row.get("event_key")
                or row.get("event_id")
                or row.get("local_event_key")
                or row.get("local_key")
            )
            title = (
                row.get("fixture") or row.get("card_title") or row.get("event_title")
            )
            add(
                key,
                "DRAFT_OVERLAP",
                labels[647 + i],
                title,
                p.relative_to(ROOT).as_posix(),
                i,
            )
    seen = set()
    for p in sorted(R.glob("sport_models/game_logs/*.csv")):
        for i, row in enumerate(rows(p), 2):
            if row["event_id"] in seen:
                continue
            seen.add(row["event_id"])
            add(
                row["event_id"],
                "RESEARCH_LOG",
                row["competition"],
                f"{row['home']} v {row['away']}",
                p.relative_to(ROOT).as_posix(),
                i,
            )
    logs = HERE.parent / "logs"
    zip_scopes = {
        "Japan B.LEAGUE PREMIER": "Basketball/Japan B.LEAGUE Premier",
        "Korean Basketball League": "Basketball/KBL",
        "Japan J1 League": "Soccer/J1 League",
        "NCAAB": "Basketball/NCAA Division I Men",
        "NBA": "Basketball/NBA",
        "NHL": "Ice Hockey/NHL",
        "China NBL": "Basketball/China NBL",
        "WTA Limoges": "Tennis/WTA Limoges (date conflict)",
        "AHL": "Ice Hockey/AHL",
        "BBL": "Cricket/BBL",
        "ODI": "Cricket/Men's ODI",
    }
    p = logs / "games.csv"
    for i, row in enumerate(rows(p), 2):
        add(
            row["fixture_id"],
            "AUDIT_REQUEST",
            zip_scopes[row["competition"]],
            f"{row['home']} v {row['away']}",
            p.relative_to(ROOT).as_posix(),
            i,
        )
    p = logs / "supplemental_games.csv"
    for i, row in enumerate(rows(p), 2):
        add(
            row["fixture_id"],
            "AUDIT_REQUEST",
            zip_scopes[row["competition"]],
            f"{row['team_1']} v {row['team_2']}",
            p.relative_to(ROOT).as_posix(),
            i,
        )
    if len({x["record"] for x in out}) != len(out):
        raise ValueError("Repeated record key")
    corrections = []
    training = R / "card_training/2026-12-01-1/ROWS.csv"
    old = defaultdict(set)
    for row in rows(training):
        old[row["card"]].add(row["sport"])
    for item in out:
        if item["record"] not in old or item["category"] != "REGISTER_OR_COMBINED":
            continue
        sport = (
            item["competition"]
            .split("/")[0]
            .replace("Australian Football", "Australian Rules")
        )
        original = old[item["record"]]
        if original != {sport}:
            corrections.append(
                {
                    "card": item["record"],
                    "training_sport": "|".join(sorted(original)),
                    "reviewed_sport": sport,
                    "competition": item["competition"],
                    "title": item["title"],
                    "source": item["source"],
                    "line": item["line"],
                }
            )
    write("sport_review.csv", corrections)
    updates = {entry["card"]: entry["reviewed_sport"] for entry in corrections}
    corrected = []
    for entry in rows(training):
        if entry["card"] in updates:
            entry["sport"] = updates[entry["card"]]
        corrected.append(entry)
    write("reviewed_training_rows.csv", corrected)
    write("records.csv", out)
    return out


def baseline():
    groups = set()
    for p in sorted(R.glob("training_releases/models_2026_12_14/sport/*.csv")):
        for x in rows(p):
            if x.get("type") == "dict" and "/" in x["key"]:
                groups.add(x["key"].split("|")[0])
    private_model = PRIVATE / "models/research-20261214/afl.json"
    afl_groups = set(
        json.loads(private_model.read_text(encoding="utf8"))["state"]["teams"]
    )
    bulk = defaultdict(set)
    table = defaultdict(Counter)
    paths = sorted(BULK.glob("*/v30.1/GAMES.csv")) + sorted(
        BULK.glob("*/v30.1/MATCHES*.csv")
    )
    afl = PRIVATE / "afl/derived/AFL_TEAM_GAME.csv"
    if afl.exists():
        paths.append(afl)
    for p in paths:
        for row in rows(p):
            day = (
                row.get("end_date") or row.get("date") or row.get("match_date") or ""
            )[:10]
            if START <= day <= END and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                date.fromisoformat(day)
                code = row.get("game_id") or row.get("match_id")
                if code:
                    bulk[row["competition"]].add((day, code))
    for p in sorted((BULK / "derived/v30.1").glob("*.csv")):
        if "SEASON" in p.name or "FEATURES" in p.name:
            continue
        for row in rows(p):
            day = (
                row.get("date") or row.get("match_date") or row.get("start_date") or ""
            )
            if START <= day <= END and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                table[row["competition"]][p.stem] += 1
    private = defaultdict(set)
    files = [
        PRIVATE / "basketball/tables/GAMES.csv",
        PRIVATE / "missing_comps/tables/basketball_greek_games.csv",
    ]
    for p in files:
        for row in rows(p):
            day = row["date"]
            if (
                START <= day <= END
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)
                and row["game_id"]
            ):
                private[row["competition"]].add((day, row["game_id"]))
    return groups, bulk, table, afl_groups, private


def parent(c):
    sport, name = c.split("/", 1)
    if c == "Tennis/WTA Limoges (date conflict)":
        return ""
    if sport == "Tennis":
        if name.startswith(("ATP ", "US Open Men")) and "Challenger" not in name:
            return "Tennis/ATP Tour"
        if name.startswith(("WTA ", "US Open Women")) and name != "WTA 125":
            return "Tennis/WTA Tour"
    if name.endswith((" Preseason", " Qualifying", " Qualification")):
        return c.rsplit(" ", 1)[0]
    return {
        "Basketball/NBA Cup": "Basketball/NBA",
        "Cricket/Namibia T20I Tri-Series": "Cricket/Men's T20I",
        "Cricket/Women's T20 Asia Cup": "Cricket/Women's T20I",
        "Cricket/ODI Tri-Series": "Cricket/Men's ODI",
    }.get(c, "")


def main():
    records = inventory()
    groups, bulk, table, afl_groups, private = baseline()
    trends = defaultdict(set)
    for row in rows(
        PRIVATE / "history_2015_2021/annual_2015_2021/COMPETITION_YEAR_TRENDS.csv"
    ):
        sport = row["sport"].title().replace("Australian Rules", "Australian Football")
        key = sport + "/" + row["competition"]
        key = {
            "Baseball/LMB": "Baseball/Mexico LMB",
            "Soccer/1. Bundesliga": "Soccer/Bundesliga",
        }.get(key, key)
        if int(row["dated_fixtures"]) > 0:
            trends[key].add(row["year"])
    output = []
    for c in sorted({x["competition"] for x in records} - {""}):
        records_c = [x for x in records if x["competition"] == c]
        tally = Counter(x["category"] for x in records_c)
        games = bulk[c]
        years = (
            {day[:4] for day, _ in games}
            | trends[c]
            | {day[:4] for day, _ in private[c]}
        )
        output.append(
            {
                "competition": c,
                "register_or_combined": tally["REGISTER_OR_COMBINED"],
                "provisional": tally["RESERVED_PROVISIONAL"],
                "intake_overlap_possible": tally["INTAKE_OVERLAP_POSSIBLE"],
                "audit_requests": tally["AUDIT_REQUEST"],
                "draft_overlap": tally["DRAFT_OVERLAP"],
                "research_log": tally["RESEARCH_LOG"],
                "sport_release_group": int(c in groups),
                "private_afl_group": int(c in afl_groups),
                "private_basketball_keys": len(private[c]),
                "related_group": parent(c),
                "related_group_in_release": int(parent(c) in groups),
                "dated_fixture_keys": len(games),
                "first": min(games, default=("", ""))[0],
                "last": max(games, default=("", ""))[0],
                "yearly_trends_held": " ".join(sorted(trends[c])),
                "years_without_date_evidence": " ".join(
                    str(y) for y in range(2011, 2027) if str(y) not in years
                ),
                "dated_derived_rows": "|".join(
                    f"{k}={v}" for k, v in sorted(table[c].items())
                ),
                "references": "|".join(x["record"] for x in records_c),
            }
        )
    write("competition_gaps.csv", output)
    print(
        len(records),
        len(output),
        sum(x["sport_release_group"] for x in output),
        sum(bool(x["dated_fixture_keys"]) for x in output),
    )


if __name__ == "__main__":
    main()
