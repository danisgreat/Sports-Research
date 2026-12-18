"""Recover public schedule pages through the repository admission checks."""

import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import source_access

D = Path.home() / "sports_private_data/claude_20261218/round8/soccer_r7a"
D.mkdir(parents=True, exist_ok=True)
OLD = ROOT / "research/audit_2026_12_17/gap_fill/soccer_r7a"

spec = importlib.util.spec_from_file_location("old", OLD / "normalize.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)


def capture(url):
    key = hashlib.sha256(url.encode()).hexdigest()[:24]
    target = D / (key + ".html")
    if not target.exists():
        time.sleep(0.45)
        try:
            raw, final = source_access.fetch(url, timeout=12)
            target.write_bytes(raw)
            record = [
                datetime.now(timezone.utc).isoformat(),
                url,
                final,
                target.name,
                hashlib.sha256(raw).hexdigest(),
            ]
        except (OSError, source_access.SourceAccessError) as e:
            record = [datetime.now(timezone.utc).isoformat(), url, str(e), "", ""]
        with (D / "receipts.csv").open("a", encoding="utf8", newline="") as f:
            csv.writer(f).writerow(record)
        if not target.exists():
            return None
    return BeautifulSoup(target.read_bytes(), "html.parser", from_encoding="utf-8")


def club(name):
    s = old.fold(name.lower()).replace("deportivo espanol", "csdc espanol")
    hits = [c for k, c in old.CANON if k in s]
    if len(hits) == 1 and "reserv" in s:
        return hits[0] + " Reserves"
    return None


def ole():
    queue = ["/team/leones-de-rosario-reserve"]
    seen = set()
    while queue and len(seen) < 38:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        soup = capture("https://oleball.com" + path)
        if soup is None:
            continue
        links = {
            x["href"] for x in soup.select('tbody a[href^="/team/"]') if club(x.text)
        }
        queue.extend(sorted(links - seen))
        print(len(seen), path, len(links), flush=True)


def ole_games():
    seen = set()
    for t, url, _, file, h in list(csv.reader((D / "receipts.csv").open())):
        if not file or "/team/" not in url:
            continue
        s = capture(url)
        for tr in s.select("tbody tr"):
            td = tr.select("td")
            if len(td) < 5 or "Argentina Reserve League" not in td[1].text:
                continue
            d = td[0].get_text(strip=True)[:10]
            a = tr.select_one(".hub-table__score a")
            if "2026-10-01" <= d <= "2026-11-21" and a and a["href"] not in seen:
                seen.add(a["href"])
                snap = capture("https://oleball.com" + a["href"])
                if snap:
                    print(a["href"], flush=True)


def days():
    from concurrent.futures import ThreadPoolExecutor
    from datetime import date, timedelta

    def day(i):
        datekey = date(2026, 10, 1) + timedelta(days=i)

        url = "https://sporty.com/football/matches/" + str(datekey)
        if (D / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".html")).exists():
            return
        s = capture(url)
        print(datekey, len(s.text) if s else "missing", flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(day, range(51)))


def seeds():
    for r in csv.DictReader((OLD / "sources.csv").open(encoding="utf8")):
        if r["source_id"] == "sporty_c_res":
            capture(r["repo_or_url"])
    capture(
        "https://www.calcioargentino.it/2026/10/22/il-barracas-asfalta-il-paraguayo-per-20-0-e-successo-davvero-nel-torneo-reserva/"
    )
    capture(
        "https://www.conclusion.com.ar/deportes/leones-enfrenta-a-lujan-en-la-final-del-torneo-de-reserva-de-la-primera-c/11/2026/"
    )


EXPECTED = "4da82d3927f68347ae7b5d519dc2765481f88c256227aec37151d68ce46e75ee"


def normalize(output=None):
    output = output or D
    records = list(csv.reader((D / "receipts.csv").open(encoding="utf8")))
    files = {r[1]: r for r in records if r[3]}
    events = {}
    check = {}
    st = Counter()
    for url, (_, _, _, file, digest) in sorted(files.items()):
        raw = (D / file).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Changed source " + file)
        if "oleball.com/match/" in url:
            s = BeautifulSoup(raw, "html.parser", from_encoding="utf8")
            for field in s.select('script[type="application/ld+json"]'):
                obj = json.loads(field.string)
                if isinstance(obj, list) and obj:
                    obj = obj[0]
                if isinstance(obj, dict) and "homeTeam" in obj:
                    d = obj["startDate"][:10]
                    a, b = club(obj["homeTeam"]["name"]), club(obj["awayTeam"]["name"])
                    text = " ".join(s.stripped_strings)
                    m = re.search(
                        r"(?:League ← Home .+?|UTC )([0-9]+) - ([0-9]+) ", text
                    )
                    if a and b and m:
                        check[(d, a, b)] = ":".join(m.groups())
        if not url.startswith("https://sporty.com/"):
            continue
        if "75195" not in raw.decode("utf8"):
            continue
        for e in old.nuxt_events(D / file):
            if (
                e["fixtureTournamentName"]
                != "Campeonato De Reserva De Primera Division C"
            ):
                continue
            kickoff = datetime.fromtimestamp(e["fixtureStartTime"] / 1000, timezone.utc)
            datekey = kickoff.date().isoformat()
            if not (
                "2026-10-01" <= datekey <= "2026-11-19"
                or (
                    datekey == "2026-08-25"
                    and e["eventId"] == "sr:match:111111114356776"
                )
            ):
                continue
            key = (
                datekey,
                old.canon(e["fixtureHomeTeamName"]),
                old.canon(e["fixtureAwayTeamName"]),
            )
            ev = (
                key,
                e["eventStatus"],
                e["eventScore"] or "",
                kickoff.strftime("%H:%M"),
                url,
            )
            eid = e["eventId"]
            if eid in events:
                prior = events[eid]
                if key != prior[0] or (prior[2] and ev[2] and prior[2] != ev[2]):
                    raise ValueError("Conflicting event " + eid)
                if prior[2]:
                    continue
            events[eid] = ev
    grouped = defaultdict(list)
    booked = defaultdict(set)
    for eid, (key, status, score, clock, url) in sorted(events.items()):
        st[status] += 1
        if status != "Abandoned":
            for team in key[1:]:
                booked[key[0], team].add(key)
        if status in ("Finished", "Ended") and re.fullmatch(r"\d+:\d+", score):
            grouped[key].append((eid, score, clock, url))
    rows = []
    conflicts = []
    comparisons = []
    held = {
        (r["date"], r["home"], r["away"])
        for r in csv.DictReader((OLD / "conflicts.csv").open(encoding="utf8"))
    }
    for key, group in sorted(grouped.items()):
        dt, a, b = key
        scores = {v[1] for v in group}
        if (
            len(scores) != 1
            or key in held
            or any(len(booked[dt, t]) > 1 for t in (a, b))
        ):
            conflicts.append([*key, sorted(scores)])
            continue
        ids = ";".join(v[0] for v in group)
        feeds = "both_feeds" if len(group) > 1 else "one_feed"
        score = group[0][1]
        if key in check:
            comparisons.append([*key, score, check[key], score == check[key]])
        stage = (
            "FINAL"
            if dt == "2026-11-19" and (a, b) == ("Lujan Reserves", "Leones FC Reserves")
            else ""
        )
        ref = f"sporty {ids} {feeds} kickoff {group[0][2]}UTC date_basis=UTC {group[0][3]}"
        rows.append(
            [
                old.SCOPE,
                "Soccer",
                "2026",
                dt,
                a,
                b,
                *score.split(":"),
                "",
                stage,
                "FT_90",
                "sporty_c_res",
                ref,
            ]
        )
    if len(comparisons) < 11 or not all(row[-1] for row in comparisons):
        raise ValueError("Insufficient or mismatched independent checks")
    for name, header, values in [
        (
            "matches",
            "scope sport season date home away home_score away_score neutral stage endpoint source_id source_ref",
            rows,
        ),
        ("crosscheck", "date home away sporty oleball agree", comparisons),
        ("conflicts", "date home away scores", conflicts),
    ]:
        with io.StringIO(newline="") as f:
            w = csv.writer(f)
            w.writerow(header.split())
            w.writerows(values)
            payload = f.getvalue().encode("utf8")
            if name == "matches" and hashlib.sha256(payload).hexdigest() != EXPECTED:
                raise ValueError(
                    "New coverage or scores differ from the reviewed snapshot. Reconcile before publication."
                )
            (output / (name + ".csv")).write_bytes(payload)
    print(
        "raw",
        len(events),
        st,
        "accepted",
        len(rows),
        "both feeds",
        sum("both_feeds" in r[-1] for r in rows),
        "checks",
        len(check),
        len(comparisons),
        "held",
        conflicts,
    )
    print("days", Counter(r[3] for r in rows))


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        seeds()
        days()
        ole()
        ole_games()
    normalize()
