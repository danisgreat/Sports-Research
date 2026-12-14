"""Read back the 2021 backfill against its archived and live source evidence."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urldefrag, urlsplit

import pandas as pd
from bs4 import BeautifulSoup

from ml import source_access

from .backfill_2021 import LOCAL, Capture, atomic_write, write_table
from .reports_2021 import NHL_RECAP, OUTPUT

AUDIT_OUTPUT = LOCAL / "verification_2021"
NAMES = {
    "NBA": {"MIL": "milwaukee bucks", "PHX": "phoenix suns"},
    "WNBA": {
        "CHI": "chicago sky",
        "PHO": "phoenix mercury",
        "SEA": "seattle storm",
        "NYL": "new york liberty",
        "DAL": "dallas wings",
        "MIN": "minnesota lynx",
        "CON": "connecticut sun",
        "LVA": "las vegas aces",
    },
    "NHL": {
        "TBL": "lightning",
        "MTL": "canadiens",
        "FLA": "panthers",
        "CAR": "hurricanes",
        "NYI": "islanders",
    },
    "NFL": {"TB": "buccaneers", "KC": "chiefs"},
    "EuroLeague": {"BAR": "barcelona", "EFS": "anadolu efes"},
}
NATIONS = {
    "USA": ("usa", "united states", "american", "アメリカ"),
    "JPN": ("japan", "日本"),
    "DOM": ("dominican", "ドミニカ"),
    "KOR": ("korea", "韓国"),
    "MEX": ("mexico", "メキシコ"),
    "AUS": ("australia",),
    "FRA": ("france", "french"),
}


def fold(value):
    return "".join(
        char
        for char in unicodedata.normalize("NFKD", value).casefold()
        if not unicodedata.combining(char)
    )


def same_teams(text, fixture):
    aliases = NAMES.get(fixture["competition"], {})
    for team in (fixture["participant_a"], fixture["participant_b"]):
        label = aliases.get(team, team)
        options = NATIONS.get(team, (label, label.split()[-1]))
        if not any(
            re.search(rf"(?<!\w){re.escape(fold(name))}(?!\w)", text)
            or (any(ord(char) > 255 for char in name) and fold(name) in text)
            for name in options
        ):
            return False
    return True


def numeric_score(text, fixture):
    a, b = fixture["score_a"], fixture["score_b"]
    if not (a and b):
        return None
    scores = (int(float(a)), int(float(b)))
    if fixture["sport"] == "Tennis":
        return None
    return any(
        re.search(rf"(?<!\d){x}\s*[-–—:対－]\s*{y}(?!\d)", text)
        for x, y in (scores, scores[::-1])
    )


def report_evidence(soup, row, fixture, target, resolved):
    base, anchor = urldefrag(target)
    if row["lane"] == "j1_openfootball":
        editorial = soup.select_one(
            ".p-game-details-highlight__review-editorial-collapse .m-collapse__wrapper"
        )
        canonical = soup.select_one('link[rel="canonical"]')
        title = soup.select_one('meta[property="og:title"]')
        yy, mm, dd = (int(x) for x in row["date"].split("-"))
        date_label = f"{yy}年{mm}月{dd}日"
        if (
            resolved != base
            or canonical is None
            or canonical.get("href") != base
            or title is None
        ):
            return "PUBLISHER_IDENTITY_UNCONFIRMED"
        if date_label not in unicodedata.normalize("NFKC", title.get("content", "")):
            return "FIXTURE_DATE_UNCONFIRMED"
        if editorial is None or len(editorial.get_text(" ", strip=True)) < 120:
            return "NARRATIVE_UNCONFIRMED"
        return "VERIFIED_LIVE_FIXTURE_REPORT"

    if anchor and row["outlet"] == "AFL.com.au":
        article = soup.find("article", id=anchor)
        if article is None:
            candidates = soup.select("article.article--standard")
            for item in candidates:
                title = item.select_one(".article__heading")
                if title is not None and fold(title.get_text(" ", strip=True)) == fold(
                    row["headline"]
                ):
                    article = item
                    break
        body = article.select_one(".article__body") if article is not None else None
        if resolved != base or not soup.select_one(
            f'[data-match-id="{base.rsplit("/", 1)[-1]}"]'
        ):
            return "PUBLISHER_IDENTITY_UNCONFIRMED"
        if body is None:
            return "NARRATIVE_UNCONFIRMED"
        text = body.get_text(" ", strip=True)
        goals = [
            (
                fixture[f"goals_{side}"],
                fixture[f"behinds_{side}"],
                fixture[f"score_{side}"],
            )
            for side in ("a", "b")
        ]
        if len(text) >= 250 and all(
            all((g, b, s))
            and f"{int(float(g))}.{int(float(b))} ({int(float(s))})" in text
            for g, b, s in goals
        ):
            return (
                "VERIFIED_LIVE_FIXTURE_REPORT"
                if soup.find("article", id=anchor)
                else "VERIFIED_LIVE_UPDATED_ANCHOR"
            )
        return "NARRATIVE_PRESENT_SCORE_UNCONFIRMED"

    if base == NHL_RECAP:
        for item in soup.select("a[href*='/gamecenter/']"):
            native_id = re.search(r"/(\d{10})(?:#|$)", item["href"])
            if not native_id or native_id[1] != fixture["source_match_id"]:
                continue
            label = fold(item.get_text(" ", strip=True))
            scores = re.findall(r"([a-z]+) (\d+)(?:,|$)", label)
            score_map = {team: int(score) for team, score in scores}
            if (
                all(
                    score_map.get(NAMES["NHL"][fixture[f"participant_{side}"]])
                    == int(float(fixture[f"score_{side}"]))
                    for side in ("a", "b")
                )
                and row["date"].replace("-", "/") in item["href"]
            ):
                heading = item.find_parent("strong") or item
                narrative = []
                for sibling in heading.next_siblings:
                    if getattr(sibling, "name", "") == "strong" and sibling.select_one(
                        'a[href*="/gamecenter/"]'
                    ):
                        break
                    narrative.append(sibling.get_text(" ", strip=True))
                if len(" ".join(narrative).strip()) >= 80:
                    return "VERIFIED_LIVE_MATCH_SECTION"
        return "MATCH_SECTION_UNCONFIRMED"

    for node in soup.select("script, style, nav, footer, aside"):
        node.decompose()
    if row["outlet"] == "Blueseum":
        heading = soup.find("h2", string="Match Report")
        if (
            heading is not None
            and soup.find("h1")
            and urlsplit(resolved).path.rstrip("/") == urlsplit(base).path.rstrip("/")
        ):
            page = fold(soup.get_text(" ", strip=True))
            if (
                same_teams(page, fixture)
                and len(heading.parent.get_text(" ", strip=True)) > 200
            ):
                return "VERIFIED_LIVE_FIXTURE_REPORT"
    article = soup.select_one(
        "[itemprop='articleBody'], .article__body, .article-body, .story-body"
    ) or soup.find("article")
    text = fold((article or soup.find("main") or soup).get_text(" ", strip=True))
    if len(text) < 250:
        return "NARRATIVE_UNCONFIRMED"
    if not same_teams(text, fixture):
        return "NARRATIVE_PRESENT_PARTICIPANTS_UNCONFIRMED"
    same_score = numeric_score(text, fixture)
    if same_score:
        return "LIVE_TEAMS_AND_SCORE_MATCH"
    return (
        "LIVE_PARTICIPANTS_ONLY"
        if same_score is None
        else "NARRATIVE_PRESENT_SCORE_UNCONFIRMED"
    )


def report_checks(refresh_url=None):
    table_dir = OUTPUT / "tables"
    index = pd.read_csv(
        table_dir / "POST_MATCH_REPORT_LINKS.csv", dtype=str, keep_default_na=False
    )
    fixtures = pd.read_csv(
        table_dir / "FIXTURES.csv", dtype=str, keep_default_na=False
    ).set_index("match_key")
    rows = index.to_dict("records")
    hosts = {}
    for row in rows:
        target = urldefrag(row["report_url"])[0]
        hosts.setdefault(urlsplit(target).netloc, {}).setdefault(target, []).append(row)

    def check_origin(origin):
        receipts = AUDIT_OUTPUT / "report_checks"
        for ordinal, (target, entries) in enumerate(hosts[origin].items(), 1):
            path = receipts / f"{hashlib.sha256(target.encode()).hexdigest()}.json"
            if path.is_file() and target != refresh_url:
                continue
            observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                body, resolved = source_access.fetch(target, timeout=20)
            except (OSError, source_access.SourceAccessError) as exc:
                status = (
                    "ACCESS_POLICY_REFUSED"
                    if isinstance(exc, source_access.SourceAccessError)
                    else "HTTP_OR_TRANSPORT_ERROR"
                )
                result = [
                    {
                        **r,
                        "audit_status": status,
                        "detail": str(exc),
                        "rechecked_at_utc": observed,
                    }
                    for r in entries
                ]
            else:
                digest = hashlib.sha256(body).hexdigest()
                result = [
                    {
                        **r,
                        "audit_status": report_evidence(
                            BeautifulSoup(body, "html.parser"),
                            r,
                            fixtures.loc[r["match_key"]],
                            r["report_url"],
                            resolved,
                        ),
                        "resolved_url": resolved,
                        "live_sha256": digest,
                        "rechecked_at_utc": observed,
                    }
                    for r in entries
                ]
            atomic_write(path, json.dumps(result, ensure_ascii=False).encode())
            if ordinal % 50 == 0:
                print(f"{origin} {ordinal}/{len(hosts[origin])}", flush=True)
            time.sleep(1.2)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(check_origin, hosts))
    compile_reports()


def compile_reports():
    source = pd.read_csv(
        OUTPUT / "tables/POST_MATCH_REPORT_LINKS.csv", dtype=str, keep_default_na=False
    )
    readbacks = [
        row
        for path in (AUDIT_OUTPUT / "report_checks").glob("*.json")
        for row in json.loads(path.read_bytes())
    ]
    checked = pd.DataFrame(readbacks)
    keys = ["match_key", "report_url"]
    fields = [
        x
        for x in (
            "audit_status",
            "detail",
            "resolved_url",
            "live_sha256",
            "rechecked_at_utc",
        )
        if x in checked
    ]
    result = source.merge(
        checked[keys + fields], on=keys, how="left", validate="one_to_one"
    )
    result["audit_status"] = result.audit_status.fillna("PENDING")
    write_table(AUDIT_OUTPUT, "REPORT_RECHECK", result)
    print(result.audit_status.value_counts().to_json(indent=2))


def digest(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive_receipts():
    """Check every held source receipt from the pre-audit private backfill."""
    rows = []
    hashes = {}
    for directory in LOCAL.rglob("receipts"):
        if AUDIT_OUTPUT.is_relative_to(LOCAL) and directory.is_relative_to(
            AUDIT_OUTPUT
        ):
            continue
        for path in directory.glob("*.json"):
            receipt = json.loads(path.read_bytes())
            sha = receipt.get("sha256", "")
            url = receipt.get("url", "")
            body = directory.parent / "raw" / sha
            if not sha:
                status = "NO_BODY_CAPTURED"
            elif not body.is_file():
                status = "SOURCE_BODY_MISSING"
            else:
                if body not in hashes:
                    with body.open("rb") as stream:
                        hashes[body] = hashlib.file_digest(stream, "sha256").hexdigest()
                same_url = hashlib.sha256(url.encode()).hexdigest() == path.stem
                same_length = (
                    "bytes" not in receipt or receipt["bytes"] == body.stat().st_size
                )
                status = (
                    "HELD_BODY_MATCH"
                    if hashes[body] == sha and same_url and same_length
                    else "RECEIPT_MISMATCH"
                )
            rows.append(
                {
                    "lane": directory.parent.relative_to(LOCAL).as_posix(),
                    "source_url": url,
                    "source_sha256": sha,
                    "status": status,
                    "original_observed": receipt.get("observed_utc", ""),
                }
            )
    write_table(AUDIT_OUTPUT, "HELD_SOURCE_RECEIPTS", pd.DataFrame(rows))
    print(
        pd.Series([x["status"] for x in rows]).value_counts().to_json(indent=2),
        flush=True,
    )


def source_replay(use_live=False):
    from . import backfill_2021, top20_2021

    results = []
    changed = {}
    root = AUDIT_OUTPUT / ("live_replay" if use_live else "replay")
    if use_live:
        for path in (AUDIT_OUTPUT / "source_checks").glob("*.json"):
            row = json.loads(path.read_bytes())
            if row["audit_status"] == "BODY_CHANGED":
                changed.setdefault(row["lane"], {})[row["url"]] = row
    for group, catalog in (("base", backfill_2021.LANES), ("top20", top20_2021.LANES)):
        for lane, builder in catalog.items():
            src = (LOCAL / lane) if group == "base" else (LOCAL / "top20" / lane)
            held = src / "tables"
            if not held.is_dir():
                continue
            relative = src.relative_to(LOCAL).as_posix()
            overrides = changed.get(relative, {})
            if use_live and not overrides:
                continue
            out = root / group / lane / "tables"
            cache = Capture(src, True)
            if lane == "npb" or use_live:
                # Isolate any cache-local checkpoints from production.
                isolated = Capture(out.parent, True)

                def comparison_get(
                    url,
                    dataset,
                    cache=cache,
                    overrides=overrides,
                    lane=lane,
                    isolated=isolated,
                ):
                    if url not in overrides:
                        body = cache.get(url, dataset)
                    else:
                        row = overrides[url]
                        live = Capture(
                            AUDIT_OUTPUT / "online" / row["live_cache_host"], True
                        )
                        body = live.require(url, dataset)
                    if body and lane == "cricket":
                        digest = hashlib.sha256(body).hexdigest()
                        path = isolated.folder / "raw" / digest
                        if not path.exists():
                            atomic_write(path, body)
                    return body

                isolated.get = comparison_get
                build_cache = isolated
            else:
                build_cache = cache
            try:
                builder(build_cache, out)
            except (ValueError, OSError, KeyError) as exc:
                results.append(
                    {
                        "group": group,
                        "lane": lane,
                        "status": "REPLAY_FAILED",
                        "detail": str(exc),
                    }
                )
            else:
                for source in sorted(held.glob("*.csv*")):
                    target = out / source.name
                    expect = digest(source)
                    actual = digest(target) if target.is_file() else ""
                    status = (
                        "MATCH"
                        if expect == actual
                        else "CHANGED_CONTENT"
                        if actual
                        else "NOT_REBUILT"
                    )
                    results.append(
                        {
                            "group": group,
                            "lane": lane,
                            "file": source.name,
                            "status": status,
                            "held_sha256": expect,
                            "replayed_sha256": actual,
                        }
                    )
            write_table(
                AUDIT_OUTPUT,
                "NORMALIZED_LIVE_REPLAY" if use_live else "NORMALIZED_REPLAY",
                pd.DataFrame(results),
            )
            print(f"Compared {group}/{lane}", flush=True)


def compile_source_recheck():
    rows = [
        json.loads(path.read_bytes())
        for path in (AUDIT_OUTPUT / "source_checks").glob("*.json")
    ]
    result = pd.DataFrame(rows).sort_values(["lane", "url"])
    write_table(AUDIT_OUTPUT, "ONLINE_SOURCE_RECHECK", result)
    print(result.audit_status.value_counts().to_json(indent=2))


def derived_replay():
    from . import enrich_2021 as enriched

    fixtures = enriched.get_fixtures(LOCAL)
    match = enriched.match_metrics(LOCAL, fixtures)
    tables = {
        "MATCH_METRICS": match,
        "CRICKET_INNINGS_METRICS": enriched.cricket_metrics(LOCAL, fixtures),
        "BASKETBALL_SHOOTING_METRICS": enriched.shooting_metrics(LOCAL, fixtures),
        "OLYMPIC_TENNIS_METRICS": enriched.tennis_metrics(LOCAL, fixtures),
        "STAT_SUMMARIES": enriched.stat_summaries(fixtures, match),
        **enriched.additional_metrics(LOCAL, fixtures),
    }
    results = []
    for name, table in tables.items():
        actual = hashlib.sha256(
            table.to_csv(index=False, lineterminator="\n").encode()
        ).hexdigest()
        held = digest(OUTPUT / "tables" / f"{name}.csv")
        results.append(
            {
                "table": name,
                "rows": len(table),
                "status": "MATCH" if actual == held else "CHANGED_CONTENT",
                "held_sha256": held,
                "replayed_sha256": actual,
            }
        )
    write_table(AUDIT_OUTPUT, "DERIVED_REPLAY", pd.DataFrame(results))
    print(
        pd.DataFrame(results)[["table", "rows", "status"]].to_string(index=False),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = {
        "reports": report_checks,
        "report-summary": compile_reports,
        "receipts": archive_receipts,
        "source-replay": source_replay,
        "live-source-replay": lambda: source_replay(use_live=True),
        "source-summary": compile_source_recheck,
        "derived-replay": derived_replay,
    }
    parser.add_argument("action", choices=tuple(actions))
    parser.add_argument("--refresh-report-url")
    args = parser.parse_args()
    if args.action == "reports":
        report_checks(args.refresh_report_url)
    else:
        actions[args.action]()
