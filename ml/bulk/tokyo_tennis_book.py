"""Verify Olympic tennis draws and recover match facts from the official results book."""

from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from datetime import date

import pandas as pd

from .backfill_2021 import LOCAL, Capture, write_table
from .top20_2021 import DATA

OUT = LOCAL / "verification_2021/la84"
BOOK = "https://digital.la84.org/digital/api/collection/p17103coll8/id/96712/download"
CATALOGUE = "https://digital.la84.org/digital/collection/p17103coll8/id/96712"
EVENTS = {
    "MS": "Men's singles",
    "WS": "Women's singles",
    "MD": "Men's doubles",
    "WD": "Women's doubles",
    "XD": "Mixed doubles",
}
SCHEDULE_TYPES = {
    "TENMSINGLES": "MS",
    "TENWSINGLES": "WS",
    "TENMDOUBLES": "MD",
    "TENWDOUBLES": "WD",
    "TENXDOUBLES": "XD",
}
METRICS = {
    "Total aces": "aces",
    "Double faults": "double_faults",
    "Service winners": "service_winners",
    "1st serve": "first_serves_in_total",
    "Aces on 1st serve": "first_serve_aces",
    "Points won on 1st serve": "first_serve_points_won_played",
    "2nd Serve": "second_serves_in_total",
    "Aces on 2nd Serve": "second_serve_aces",
    "Points won on 2nd serve": "second_serve_points_won_played",
    "Total points won": "points_won",
    "Receiving points won": "return_points_won_played",
    "Break point conversions": "break_points_converted_opportunities",
    "Forehand winners": "forehand_winners",
    "Backhand winners": "backhand_winners",
    "Forced errors": "forced_errors",
    "Unforced errors": "unforced_errors",
    "Net points won": "net_points_won_played",
}
VALUE = re.compile(r"\d+(?:/\d+)?")
SCORE = re.compile(r"(?:\[?\d+-\d+(?:\(\d+\))?\]?\s*)+(?:RET|DEF)?|W/O")
DATE = re.compile(r"(?m)^\w{3} (\d{1,2} (?:JUL|AUG) 2021)[ \t]*$")
NAME_ALIASES = {
    "ashleigh": "ash",
    "illia": "ilya",
    "yelena": "elena",
    "yekaterina": "ekaterina",
    "anastasiya": "anastasia",
    "herasimau": "gerasimov",
    "yahor": "egor",
    "rublyov": "rublev",
    "yuliya": "yulia",
    "puetz": "putz",
    "alexander": "aleksandr",
    "kwon": "gwon",
}


def day(text):
    value = DATE.search(text)
    if value is None:
        return ""
    day_number, month, year = value[1].split()
    return date(int(year), {"JUL": 7, "AUG": 8}[month], int(day_number)).isoformat()


def tokens(value):
    value = unicodedata.normalize("NFKD", value.replace("Đ", "Dj").replace("đ", "dj"))
    value = "".join(c for c in value if not unicodedata.combining(c)).lower()
    value = re.sub(r"\([^)]*\)", " ", value)
    value = re.sub(r"\bsorribes tormo\b", "sorribes", value)
    value = re.sub(r"\bsuarez navarro\b", "suarez", value)
    value = re.sub(r"\bcarballes baena\b", "carballes", value)
    value = re.sub(r"\b(?:soonwoo|sun-u)\b", "sunwoo", value)
    return frozenset(
        NAME_ALIASES.get(word, word) for word in re.findall(r"[a-z]+", value)
    )


def same_players(source, target, doubles):
    observed = tokens(source)
    expected = tokens(target)
    if observed == expected:
        return True
    if doubles:
        # The official daily results use surnames only. Require evidence for both players.
        sides = target.split(" | ")
        return (
            len(sides) == 2
            and observed <= expected
            and all(observed & tokens(person) for person in sides)
        )
    return min(len(observed), len(expected)) >= 2 and (
        observed <= expected or expected <= observed
    )


def daily_results(text, page):
    event = court = ""
    block = []
    for line in map(str.strip, text.splitlines()):
        if line.startswith("Legend:"):
            break
        if line in EVENTS or re.fullmatch(r"(?:Centre Court|Court \d+)", line):
            if block:
                yield finish_daily(block, event, court, day(text), page)
                block = []
            if line in EVENTS:
                event = line
            else:
                court = line
        elif event:
            block.append(line)
            if SCORE.fullmatch(line):
                yield finish_daily(block, event, court, day(text), page)
                block = []


def finish_daily(block, event, court, date, page):
    if not block or not SCORE.fullmatch(block[-1]) or "d." not in block:
        return None
    divider = block.index("d.")
    a, b = " ".join(block[1:divider]), " ".join(block[divider + 1 : -1])
    country = re.compile(r"\(([A-Z]{3})\)$")
    codes = [country.search(name) for name in (a, b)]
    if not all(codes):
        return None
    return {
        "event": EVENTS[event],
        "date": date,
        "court": court,
        "daily_round": block[0],
        "daily_winner": a,
        "daily_opponent": b,
        "country_winner": codes[0][1],
        "country_opponent": codes[1][1],
        "score_winner": block[-1],
        "daily_page": page,
    }


def match_header(text, page_number, scorecard):
    umpire = re.search(r"(?m)^Chair Umpire[:\n]\s*(.+)$", text)
    suffix = "65" if scorecard else "73"
    report = re.search(rf"(?m)^(TEN[A-Z0-9-]+)_{suffix}[AB] ", text)
    if not umpire or not report:
        return None
    court = re.search(r"(?m)^(?:Centre Court|Court \d+)$", text)
    elapsed = re.search(r"Match duration: ([^\n]+)", text)
    label = "Feuille d'arbitrage" if scorecard else "Statistiques du match"
    head = text.split(label, 1)[-1].split("Match duration:", 1)[0]
    lines = [piece.strip() for piece in head.splitlines() if piece.strip()]
    sides = []
    names = []
    for piece in lines:
        if piece in {"W", "RET", "W/O", "DEF"} or re.match(r"^[\d\[]", piece):
            continue
        if re.fullmatch(r"[A-Z]{3}", piece) and names:
            sides.append((" | ".join(names), piece))
            names = []
        else:
            names.append(piece)
    if len(sides) != 2 or not court or not elapsed:
        return None
    event = EVENTS[SCHEDULE_TYPES[report[1].split("-")[0]]]
    return {
        "book_match_key": report[1],
        "event": event,
        "book_a": sides[0][0],
        "book_b": sides[1][0],
        "country_a": sides[0][1],
        "country_b": sides[1][1],
        "date": day(text),
        "court": court[0],
        "chair_umpire": umpire[1].strip(),
        "duration_as_reported": elapsed[1],
        "source_page": page_number,
    }


def match_metrics(page, text, page_number):
    match = match_header(text, page_number, False)
    if match is None:
        return None
    words = page.get_text("words")
    metric_values = {}
    for label, identifier in METRICS.items():
        hits = page.search_for(label, quads=False)
        # Both total columns are on the row of the metric label. Ignore nearby headings
        # and repeated tokens in the note or in longer metric labels.
        for hit in hits:
            center = (hit.y0 + hit.y1) / 2
            left = [
                w
                for w in words
                if abs((w[1] + w[3]) / 2 - center) < 2.5
                and w[2] < 244
                and VALUE.fullmatch(w[4])
            ]
            right = [
                w
                for w in words
                if abs((w[1] + w[3]) / 2 - center) < 2.5
                and w[0] > 360
                and VALUE.fullmatch(w[4])
            ]
            labels = sorted(
                (
                    w
                    for w in words
                    if abs((w[1] + w[3]) / 2 - center) < 2.5 and 244 < w[0] < 367
                ),
                key=lambda w: w[0],
            )
            if (
                " ".join(w[4] for w in labels).casefold() == label.casefold()
                and left
                and right
            ):
                metric_values[f"a_{identifier}"] = max(left, key=lambda w: w[0])[4]
                metric_values[f"b_{identifier}"] = max(right, key=lambda w: w[0])[4]
                break
    return {**match, **metric_values}


def match_archive(results, reference):
    rows = []
    for record in results:
        candidates = []
        for ref in reference.loc[reference.event.eq(record["event"])].itertuples(
            index=False
        ):
            countries = (record["country_winner"], record["country_opponent"])
            for side, opposite in (("a", "b"), ("b", "a")):
                if countries != (
                    getattr(ref, "country_" + side),
                    getattr(ref, "country_" + opposite),
                ):
                    continue
                doubles = "doubles" in ref.event
                if same_players(
                    record["daily_winner"], getattr(ref, "players_" + side), doubles
                ) and same_players(
                    record["daily_opponent"],
                    getattr(ref, "players_" + opposite),
                    doubles,
                ):
                    candidates.append((ref, side))
        item = {
            **record,
            "independent_match_id": "",
            "independent_source_url": "",
            "independent_score": "",
            "independent_date": "",
            "identity_status": "UNRESOLVED",
            "date_status": "UNRESOLVED",
        }
        if len(candidates) == 1:
            ref, side = candidates[0]
            pairs = [
                (int(a), int(b))
                for a, b in re.findall(r"(\d+)-(\d+)", record["score_winner"])
            ]
            if record["score_winner"] == "W/O":
                score_status = (
                    "WALKOVER_AGREES"
                    if not (ref.sets_a and ref.sets_b)
                    else "WALKOVER_DISAGREES"
                )
            elif "RET" in record["score_winner"] or "DEF" in record["score_winner"]:
                score_status = "RETIREMENT_OR_DEFAULT_REQUIRES_RULE_CHECK"
            else:
                score = (sum(a > b for a, b in pairs), sum(b > a for a, b in pairs))
                if side == "b":
                    score = score[::-1]
                score_status = (
                    "SET_COUNTS_AGREE"
                    if tuple(map(str, score)) == (ref.sets_a, ref.sets_b)
                    else "SET_COUNTS_DISAGREE"
                )
            item.update(
                independent_match_id=ref.match_id,
                independent_source_url=ref.source_match_url,
                independent_winner_side=side,
                independent_date=ref.match_date,
                independent_score=ref.score_reported,
                score_status=score_status,
                identity_status="PARTICIPANTS_AND_COUNTRIES_AGREE",
                date_status=(
                    "CONFIRMED"
                    if ref.match_date == record["date"]
                    else "CONFLICT"
                    if ref.match_date
                    else "RECOVERED"
                ),
            )
        rows.append(item)
    return pd.DataFrame(rows)


def link_book_records(detail, census):
    links = []
    for row in detail.itertuples(index=False):
        candidates = census.loc[census.event.eq(row.event) & census.court.eq(row.court)]
        if row.date:
            candidates = candidates.loc[candidates.date.eq(row.date)]
        doubles = "doubles" in row.event
        matched = [
            ref.Index
            for ref in candidates.itertuples()
            if any(
                (a, b) == (ref.country_winner, ref.country_opponent)
                and same_players(ref.daily_winner, left, doubles)
                and same_players(ref.daily_opponent, right, doubles)
                for left, right, a, b in (
                    (row.book_a, row.book_b, row.country_a, row.country_b),
                    (row.book_b, row.book_a, row.country_b, row.country_a),
                )
            )
        ]
        links.append(matched[0] if len(matched) == 1 else None)
    detail["official_result_id"] = (
        pd.Series(links).map(census.official_result_id).fillna("")
    )
    detail["date_from_official_daily_results"] = (
        pd.Series(links).map(census.date).fillna("")
    )
    return detail


def build(offline):
    import pymupdf

    body = Capture(OUT, offline).require(
        BOOK, "Tokyo Olympic tennis official results book"
    )
    reference = pd.read_csv(
        DATA / "olympic_tennis/tables/MATCHES.csv", dtype=str, keep_default_na=False
    )
    results, metrics, scorecards = [], [], []
    with pymupdf.open(stream=io.BytesIO(body), filetype="pdf") as book:
        for page in book:
            text = page.get_text()
            if "Daily Match Information - Results Summary" in text:
                results.extend(
                    row for row in daily_results(text, page.number + 1) if row
                )
            if "Match Statistics" in text:
                row = match_metrics(page, text, page.number + 1)
                if row:
                    metrics.append(row)
            if "Scorecard" in text and "Chair Umpire" in text:
                row = match_header(text, page.number + 1, True)
                if row:
                    scorecards.append(row)
    source = {
        "source_url": BOOK,
        "catalogue_url": CATALOGUE,
        "source_sha256": hashlib.sha256(body).hexdigest(),
    }
    census = match_archive(results, reference).assign(**source)
    detail = pd.DataFrame(metrics).assign(**source)
    if len(census) != len(reference) or not detail.book_match_key.is_unique:
        raise ValueError("Unexpected match census or duplicate match statistics")
    census["official_result_id"] = [
        f"Tokyo2020-TEN-{position:03}" for position in range(1, len(census) + 1)
    ]
    detail = link_book_records(detail, census)
    officials = link_book_records(pd.DataFrame(scorecards).assign(**source), census)
    for side in ("a", "b"):
        winner_cols = [
            f"{side}_{field}"
            for field in (
                "aces",
                "service_winners",
                "forehand_winners",
                "backhand_winners",
            )
        ]
        winners = detail[winner_cols].apply(pd.to_numeric, errors="coerce")
        detail[f"{side}_total_winners_derived"] = winners.sum(
            axis=1, min_count=len(winner_cols)
        ).astype("Int64")
    write_table(OUT, "OFFICIAL_DAILY_RESULTS", census)
    write_table(OUT, "OFFICIAL_MATCH_STATISTICS", detail)
    write_table(OUT, "OFFICIAL_SCORECARD_COVERAGE", officials)
    print(
        f"{len(census)} official results, {len(detail)} official stats records, {detail.official_result_id.ne('').sum()} linked"
    )
    print(census.date_status.value_counts().to_json())
    print(census.score_status.value_counts().to_json())
    print(
        f"{len(officials)} official scorecards, {officials.official_result_id.ne('').sum()} linked"
    )
    print(detail.filter(regex="^a_").notna().sum().to_json())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    build(parser.parse_args().offline)
