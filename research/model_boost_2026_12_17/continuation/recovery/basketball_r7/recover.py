"""Rebuild the Finnish schedules privately. Run from the repository root using python -m."""

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

from ml import source_access

ROOT = Path(__file__).resolve().parents[5]
D = ROOT / "research/audit_2026_12_17/gap_fill/basketball_r7"
P = Path.home() / "sports_private_data/claude_20261218"
OUT = P / "round8/basketball_r7"
SCOPE = "Basketball/Finland Men's I Divisioona A"
TOPO = "https://www.topo.fi/news/topo-palasi-voittojen-tielle-juuso/"
SCHEDULE = "https://www.eurobasket.com/Finland/games-schedule.aspx?SectionID=70&League=2&Season={}&LName=Finland"
TEAMS = {
    2012: "Tapiolan Honka|Ura Basket|SayRi|Pyrinto II|BC Nokia|Huima|Porvoon Tarmo|ToPo|Oulun NMKY",
    2013: "Jarvenpaa|Pyrinto II|BC Nokia|Porvoon Tarmo|Helsinki Seagulls|Oulun NMKY|Kerava ET|FoKoPo",
    2014: "UU-Korihait|Jarvenpaa|Pyrinto II|BC Nokia|BC Jyvaskyla|Porvoon Tarmo|LrNMKY|Oulun NMKY|FoKoPo",
    2015: "UU-Korihait|Jarvenpaa|Pyrinto II|HoNsU Basket|Porvoon Tarmo|Oulun NMKY|HBA-Marsky|FoKoPo",
    2016: "Jarvenpaa|Pyrinto II|Porvoon Tarmo|Lahti|Espoo United|Jyvaskyla BA|ToPo|Oulun NMKY|HBA-Marsky|FoKoPo",
    2017: "Ura Basket|Jarvenpaa|Pyrinto II|Porvoon Tarmo|Lahti|Jyvaskyla BA|ToPo|Oulun NMKY|Korikouvot|HBA-Marsky|FoKoPo|TuNMKY",
    2018: "HNMKY|LoKoKo Bisons|Pyrinto Akatemia|Porvoon Tarmo|Lahti|Jyvaskyla BA|ToPo Juniorit|Oulun NMKY|Korikouvot|HBA-Marsky|FoKoPo|Kristika Turku",
    2019: "HNMKY|LoKoKo Bisons|Pyrinto Ak.A|Jyvaskyla BA|ToPo Juniorit|MuKi|Raiders Basket|Oulun NMKY|Korikouvot|HBA-Marsky|FoKoPo|Kristika Turku",
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def schedule(year, fetch):
    season = f"{year}-{year + 1}"
    url = SCHEDULE.format(season)
    path = OUT / "raw" / f"{year}.html"
    receipts = OUT / "receipts.jsonl"
    if fetch and not path.exists():
        path.parent.mkdir(exist_ok=True)
        body, final = source_access.fetch(url)
        path.write_bytes(body)
        record = [
            datetime.now(timezone.utc).isoformat(),
            url,
            final,
            len(body),
            digest(path),
            path.name,
        ]
        with receipts.open("a", encoding="utf8") as stream:
            print(json.dumps(record), file=stream)
        time.sleep(1.5)
    assert any(
        (r[1], r[4], r[5]) == (url, digest(path), path.name)
        for r in map(json.loads, receipts.read_text().splitlines())
    )
    teams = set(TEAMS[year].split("|"))
    page = BeautifulSoup(path.read_bytes(), "html.parser")
    assert f"1Div.A Full Schedule ({season})" in " ".join(page.stripped_strings)
    stage = None
    for i, tr in enumerate(page.select("tr"), 1):
        cells = tr.select("td")
        if len(cells) != 3:
            title = tr.get_text(strip=True)
            if "Round" in title:
                stage = "REG" if title.startswith("Regular Season") else "PLAYOFF"
            continue
        dt, pair, score = [c.get_text(" ", strip=True) for c in cells]
        clubs = pair.split(" - ") if " - " in pair else pair.split("-")
        if len(clubs) != 2 or not set(clubs) <= teams:
            continue
        home, away = clubs
        day = datetime.strptime(dt.replace(".", ""), "%b %d, %Y").date()  # noqa: DTZ007 - date-only, as printed
        assert date(year, 9, 1) <= day < date(year + 1, 7, 1)
        if day.year > 2019:
            continue
        match = re.fullmatch(r"(\d+)-(\d+)( OT)?", score)
        assert stage and match
        if (day.isoformat(), home, away) == ("2016-03-17", "HBA-Marsky", "FoKoPo"):
            stage_override = "REG"
        else:
            stage_override = stage
        ref = (
            f"{url} | tr={i} | date_basis=local_as_printed | ot_marker={bool(match[3])}"
        )
        yield [
            SCOPE,
            "Basketball",
            season,
            str(day),
            home,
            away,
            match[1],
            match[2],
            "",
            stage_override,
            "FINAL_INCL_OT",
            "eurobasket",
            ref,
        ]


def hockey():
    """Independently re-run the upstream hockey normalizer and both r6 crosschecks in a private sandbox."""
    previous = P / "recovery/basketball_r7"
    work = OUT / "checks"
    folder = work / "basketball_r7"
    cache = folder / "raw" / "urheilusuomi"
    cache.mkdir(parents=True, exist_ok=True)
    for _, _, _, _, sha, name, _ in map(
        json.loads, (previous / "receipts.jsonl").read_text().splitlines()
    ):
        src = previous / "raw" / name
        assert src.parent == previous / "raw/urheilusuomi" and digest(src) == sha
        shutil.copyfile(src, cache / src.name)
    assert len(list(cache.glob("*.html"))) == 14
    other = work / "ice_hockey_r6"
    other.mkdir(exist_ok=True)
    for name in ("matches.csv", "crosscheck_only.csv"):
        shutil.copyfile(P / "gap_fill_data/ice_hockey_r6" / name, other / name)
    for name in ("normalize.py", "crosscheck_u20.py"):
        script = work / name
        text = (D / name).read_text(encoding="utf8")
        script.write_text(
            text.replace(
                "~/sports_private_data/audit_20261217/gap_fill/", work.as_posix() + "/"
            ),
            encoding="utf8",
        )
        subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(script)],
            check=True,
            capture_output=True,
        )
    cross = read(folder / "xcheck_u20_games.csv")
    table = read(folder / "xcheck_u20_table.csv")
    assert len(cross) == 37 and all(r["result"] == "AGREE" for r in cross)
    assert sum(r["result"] == "AGREE" for r in table) == 5
    rows = read(folder / "matches.csv")
    assert len(rows) == 11 and rows == read(previous / "matches.csv")
    return rows


def main(fetch=False):
    OUT.mkdir(parents=True, exist_ok=True)
    ice = hockey()
    rows = [r for year in TEAMS for r in schedule(year, fetch)]
    # A first-party report dated Sunday 19 November identifies the home match as Saturday evening.
    annotation = OUT / "club.csv"
    assert (
        digest(annotation)
        == "40ee7adfa48209c08f72c2b021e08699335215cfcd271cd4a2ef5d0cffd1ff77"
    )
    with annotation.open(encoding="utf8", newline="") as stream:
        (club,) = csv.reader(stream)
    assert club[12].startswith(TOPO) and club[3:6] == [
        "2017-11-18",
        "ToPo",
        "Jyvaskyla BA",
    ]
    rows.append(club)
    rows.sort(key=lambda r: (r[3], r[4], r[5]))
    assert all(r[4] != r[5] and int(r[6]) != int(r[7]) for r in rows)
    assert len({(r[3], t) for r in rows for t in r[4:6]}) == 2 * len(rows)
    assert all("2011-12-16" <= row[3] <= "2026-12-14" for row in rows)
    assert len(rows) == 1035
    print(
        len(rows), Counter(r[3][:4] for r in rows), Counter((r[2], r[9]) for r in rows)
    )
    with (OUT / "matches.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(list(ice[0]))
        w.writerows(rows)
        w.writerows(r.values() for r in ice)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    main(parser.parse_args().fetch)
