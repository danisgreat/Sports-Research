import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup
from capture import B

P = Path(__file__).parent
seen = set()
matches = []
events = []


def add(comp, d, first, second, sets, source, key):
    if key in seen:
        return
    seen.add(key)
    scores = [(x, y) for x, y in sets]
    if (
        sum(x > y for x, y in scores) != 2
        or len(scores) > 3
        or any(
            (max(x, y), min(x, y)) not in [(6, t) for t in range(5)] + [(7, 5), (7, 6)]
            for x, y in scores
        )
    ):
        return
    if int(hashlib.sha256(key.encode()).hexdigest()[:2], 16) % 2:
        first, second = second, first
        scores = [(y, x) for x, y in scores]
    matches.append(
        (
            "Tennis/" + comp,
            d,
            first,
            second,
            sum(x for x, y in scores),
            sum(y for x, y in scores),
            source,
        )
    )
    events.append(
        (key, d, first, second, " ".join(f"{x}-{y}" for x, y in scores), source)
    )


draws = {}
players_by_id = {}
proof = {}
for f in sorted(B.glob("*.json")):
    m = json.loads(f.read_bytes())
    if not m["url"].endswith("/draw"):
        continue
    data = (B / m["sha"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == m["sha"]
    page = BeautifulSoup(data, "html.parser")
    assert "M 25" in page.title.get_text()
    ids = {}
    for a in page.select("a.competition-draw-full-match"):
        key = a["href"].split("/")[3]
        ids.setdefault(key, "")
        score = a.select_one(".competition-draw-full-score")
        if score:
            for tag in score.select("sup"):
                tag.decompose()
            ids[key] = score.get_text(" ", strip=True, types=None)
    assert len(ids) == 31
    draws[m["url"][:-5]] = ids

for f in sorted(B.glob("*.json")):
    meta = json.loads(f.read_bytes())
    url = meta["url"]
    if "/orderofplay/2026-" not in url:
        continue
    data = (B / meta["sha"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha"]:
        raise ValueError(f)
    page = BeautifulSoup(data, "html.parser")
    if "/orderofplay/2026-" not in url or "M 25" not in page.title.get_text():
        continue
    for match in page.select("a.tt-match.played"):
        names = match.select(".players .player")
        if len(names) != 2 or "winner" not in names[0].get("class", []):
            continue
        players = [a.select_one(".name").get_text(strip=True) for a in names]
        scores = [s.get_text(strip=True) for s in match.select(".final-line .set")]
        if not all(re.fullmatch("[0-7][0-7]", s) for s in scores):
            continue
        event = url.split("/orderofplay/")[0]
        key = match["data-match-id"]
        if (
            key not in draws[event]
            or not scores
            or "".join(scores) != draws[event][key].replace(" ", "")
        ):
            continue
        players_by_id[key] = {
            n: a["data-player-id"] for a, n in zip(names, players, strict=True)
        }
        proof[key] = event + "/draw"
        add(
            "ITF M25",
            url[-10:],
            *players,
            [(int(v[0]), int(v[1])) for v in scores],
            url,
            match["data-match-id"],
        )


def save(file, header, rows):
    with file.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


save(
    B / "matches.csv",
    "competition date home away home_score away_score source",
    sorted(matches),
)
save(B / "sets.csv", "match_id date first second set_scores source", events)
player_rows = []
for key, d, first, second, score, source in events:
    values = [tuple(map(int, m.split("-"))) for m in score.split()]
    for i, name in enumerate([first, second]):
        sets = sum(a[i] > a[1 - i] for a in values)
        player_rows.append(
            (
                key,
                d,
                players_by_id[key][name],
                name,
                players_by_id[key][[second, first][i]],
                sum(a[i] for a in values),
                sum(a[1 - i] for a in values),
                sets,
                len(values) - sets,
                int(sets == 2),
                source,
                proof[key],
            )
        )
save(
    B / "players.csv",
    "match_id date player_id player opponent_id games_for games_against sets_for sets_against won source draw",
    player_rows,
)
save(
    B / "draw_check.csv",
    "match_id draw score",
    [(k, proof[k], score) for k, d, a, b, score, url in events],
)
counts = Counter(r[0] for r in matches)
save(
    P / "status.csv",
    "competition source rows reason",
    [
        (c, s, counts[c], note)
        for c, s, note in [
            (
                "Tennis/ITF M15",
                "Local logs only",
                "P-124 P-162 are excluded historical evidence only.",
            ),
            (
                "Tennis/ITF M25",
                "TennisTemple",
                "Dated match IDs and scores verified against four explicit 2026 M25 draws.",
            ),
            (
                "Tennis/UTR PTT Clemson Men",
                "P-077",
                "2-0 sets only. No confirmed game scores.",
            ),
        ]
    ],
)
print(counts)
