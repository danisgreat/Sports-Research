from __future__ import annotations

import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from lxml import html

from ml import source_access

BASE = Path(__file__).resolve().parent
AUDIT = BASE.parents[1]
ROOT = AUDIT.parents[1]
STORE = Path.home() / "sports_private_data/audit_20261216/actual/market"
ORIGINAL = ROOT.parent / "one_chat_captures/2026-12-17-zip-scores"
HOST = "https://www.scoresandodds.com"


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def read(meta, path):
    b = (path / meta["sha256"]).read_bytes()
    if hashlib.sha256(b).hexdigest() != meta["sha256"]:
        raise ValueError("Capture changed")
    return html.fromstring(b)


def capture(path, name=None):
    STORE.mkdir(parents=True, exist_ok=True)
    dest = STORE / ((name or hashlib.sha256(path.encode()).hexdigest()) + ".json")
    u = HOST + path
    if not dest.exists():
        data, final = source_access.fetch(u, timeout=25)
        if final != u:
            raise ValueError("Unexpected redirect")
        sha = hashlib.sha256(data).hexdigest()
        (STORE / sha).write_bytes(data)
        dest.write_text(
            json.dumps(
                {
                    "source": u,
                    "sha256": sha,
                    "final_url": final,
                    "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                }
            )
        )
    info = json.loads(dest.read_bytes())
    if info["source"] != u or info["final_url"] != u:
        raise ValueError("URL mismatch")
    return info


def events():
    docs = {}
    for r in load(AUDIT / "logs/approved_score_checks.csv"):
        info = r
        store = ORIGINAL
        if r["fixture_id"].startswith("NHL"):
            day = 14 if r["fixture_id"].endswith("0534") else 15
            info = capture(f"/nhl?date=2026-12-{day}", f"nhl{day}")
            store = STORE
        if info["source"] not in docs:
            docs[info["source"]] = read(info, store)
        hits = []
        for card in docs[info["source"]].xpath('//div[@class="event-card"]'):
            names = card.xpath('.//span[@class="team-name"]/a/@aria-label')
            scores = [
                x.text_content().strip()
                for x in card.xpath('.//td[contains(@class,"event-card-score")]')
            ]
            if (
                len(names) == 2
                and all(
                    r[k].lower().endswith(n.lower())
                    for k, n in zip(("away", "home"), names, strict=True)
                )
                and scores == [r["away_score"], r["home_score"]]
            ):
                (url,) = card.xpath(
                    './/div[contains(@data-endpoint,"/details")]/@data-endpoint'
                )
                hits.append(
                    {
                        "fixture_id": r["fixture_id"],
                        "path": url,
                        "away": names[0],
                        "home": names[1],
                        "scheduled": card.xpath(
                            './/span[@data-role="localtime"]/@data-value'
                        )[0],
                    }
                )
        if len(hits) != 1:
            print("unresolved", r["fixture_id"], flush=True)
        else:
            yield hits[0]


def collect():
    rows = list(events())
    print(len(rows), flush=True)
    with ThreadPoolExecutor(3) as pool:
        for r, meta in zip(
            rows, pool.map(capture, [x["path"] for x in rows]), strict=True
        ):
            print(r["fixture_id"], meta["sha256"], flush=True)


def txt(cell):
    return " ".join(cell.text_content().split())


def unpack(cell, family, side):
    if family == "moneyline":
        raw = txt(cell)
        line = ""
    else:
        raw = cell.xpath('.//small[@class="data-odds"]')
        val = cell.xpath('.//span[@class="data-value"]')
        if not raw or not val:
            return
        raw = txt(raw[0])
        val = txt(val[0])
        if family == "total":
            if val[:1] not in ("o", "u"):
                return
            side = "OVER" if val.startswith("o") else "UNDER"
            val = val[1:]
        try:
            line = float(val)
        except ValueError:
            return
    if raw.lower() == "even":
        raw = "+100"
    if not re.fullmatch(r"[+-]\d+", raw) or abs(int(raw)) < 100:
        return
    return {"family": family, "side": side, "line": line, "price": int(raw)}


def implied(price):
    return 100 / (100 + price) if price > 0 else abs(price) / (100 + abs(price))


def extract():
    offers = []
    receipts = []
    for e in events():
        meta = capture(e["path"])
        d = read(meta, STORE)
        receipts.append(dict(**e, **meta))
        base = {
            "fixture_id": e["fixture_id"],
            "scheduled": e["scheduled"],
            "source": meta["source"],
            "sha256": meta["sha256"],
        }
        event = e["path"].split("/")[3]
        for family in ("spread", "total", "moneyline"):
            body = d.xpath('//tbody[@id="odds-table-' + family + "--" + event + '"]')[0]
            books = body.xpath("../thead/tr/th//img/@alt")
            for side, tr in zip(("away", "home"), body.xpath("./tr"), strict=True):
                cells = tr.xpath('./td[contains(@class,"game-odds")]')
                if len(cells) != len(books):
                    continue
                for book, cell in zip(books, cells, strict=True):
                    if book.lower() == "kalshi":
                        continue
                    item = unpack(cell, family, side.upper())
                    if item:
                        offers.append(
                            dict(
                                **base,
                                **item,
                                book=book,
                                timing="UNTIMED_COMPARISON",
                                timestamp="",
                            )
                        )
        table = d.xpath('//div[@class="frozen"]/table')[0]
        headers = [txt(h) for h in table.xpath("./thead/tr/th")]
        abbrev = [h[:-3] for h in headers if h.endswith(" ML")]
        assert len(abbrev) == 2
        entries = []
        for row in table.xpath("./tbody/tr"):
            tds = row.xpath("./td")
            stamp = tds[0].get("data-value")
            if not stamp or datetime.fromisoformat(stamp) >= datetime.fromisoformat(
                e["scheduled"]
            ):
                continue
            entries.append((stamp, tds))
        entries.sort(key=lambda t: t[0])
        for i, (stamp, tds) in enumerate(entries):
            timing = (
                "FIRST_RECORDED"
                if i == 0
                else "LAST_PRE_SCHEDULE"
                if i == len(entries) - 1
                else "INTERMEDIATE"
            )
            for h, td in zip(headers[1:], tds[1:], strict=True):
                if h.endswith(" ML"):
                    item = unpack(
                        td, "moneyline", ("AWAY", "HOME")[abbrev.index(h[:-3])]
                    )
                elif h == "Total":
                    item = unpack(td, "total", "")
                elif h in ("Puckline", "Spread"):
                    team = (td.text or "").strip()
                    if team not in abbrev:
                        continue
                    item = unpack(td, "spread", ("AWAY", "HOME")[abbrev.index(team)])
                else:
                    continue
                if item:
                    offers.append(
                        dict(
                            **base,
                            **item,
                            book="UNATTRIBUTED_FEED",
                            timing=timing,
                            timestamp=stamp,
                        )
                    )
    save(BASE / "sources.csv", receipts)
    return offers


def process():
    import pandas as pd

    offers = extract()
    print(len(offers), flush=True)
    contracts = load(AUDIT / "logs/supplemental_markets.csv")
    scores = {
        r["fixture_id"]: r for r in load(AUDIT / "logs/approved_score_checks.csv")
    }
    labels = {}
    for row in contracts:
        fid = row["fixture_id"]
        if fid not in scores or row["model_variant"] != "primary":
            continue
        family = row["market_type"]
        side = {"O": "OVER", "U": "UNDER", "A": "AWAY", "B": "HOME"}[row["side"]]
        if family != "total":
            assert (
                row["participant_as_requested"]
                .lower()
                .endswith(scores[fid][side.lower()].lower())
            )
        line = float(row["line"]) if row["line"] else ""
        if family == "moneyline":
            line = ""
        elif family == "spread" and "/ML" in row["original_outcome_text"]:
            family, line = "moneyline", ""
        labels[fid, family, side, line] = row
    for item in offers:
        fid, family, side, line = [
            item[k] for k in ("fixture_id", "family", "side", "line")
        ]
        opp = {"AWAY": "HOME", "HOME": "AWAY", "OVER": "UNDER", "UNDER": "OVER"}[side]
        row = labels.get((fid, family, side, line))
        other = labels.get((fid, family, opp, -line if family == "spread" else line))
        item["outcome_id"] = row["outcome_id"] if row else ""
        item["exact_two_supplied"] = bool(
            row and other and other["market_id"] == row["market_id"]
        )
        item["grade"] = row["recomputed_grade"] if row else ""
        item["p_normalized"] = ""
    groups = {}
    for item in offers:
        key = tuple(item[k] for k in ("fixture_id", "family", "book", "timestamp"))
        groups.setdefault(key, []).append(item)
    for key, group in groups.items():
        if len(group) != 2 or not all(x["exact_two_supplied"] for x in group):
            continue
        if len({x["side"] for x in group}) != 2:
            continue
        mass = sum(implied(x["price"]) for x in group)
        for x in group:
            x["p_normalized"] = implied(x["price"]) / mass
    save(STORE / "prices.csv", offers)
    paired = [
        {k: v for k, v in x.items() if k != "price"}
        for x in offers
        if x["p_normalized"] != ""
    ]
    save(BASE / "paired.csv", paired)
    print(
        pd.DataFrame(paired)
        .groupby(["timing", "family"])
        .fixture_id.agg(["nunique", "size"])
    )
    print("timed", len([x for x in offers if x["timestamp"]]))
    print("contracts", len(labels))


if __name__ == "__main__":
    process()
