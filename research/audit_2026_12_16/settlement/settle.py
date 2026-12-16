"""Recover missing outcomes against frozen requests without changing the original records."""

import csv
import hashlib
import io
import json
import subprocess
from decimal import Decimal

from bs4 import BeautifulSoup
from pypdf import PdfReader

from ml import one_chat

from .capture import CAP, HERE, ROOT, get

REF = "acb68ac6598c1e71dffb101034c79c2feb208b38"
OUT = ROOT / "research/one_chat/outcomes/2026-12-17-1/OUTCOMES.csv"
EVENTS = {
    "mia": (
        "202612019C4D7FA214524DB2-G0005",
        "NBA:0022600321",
        "2026-12-02T00:42Z",
        "Start of 1st Period (7:42 PM EST)",
    ),
    "mtl": (
        "202612019C4D7FA214524DB2-G0011-retry1",
        "NHL:2026020445",
        "2026-12-03T00:45Z",
        "Start&nbsp;7:45&nbsp;EST",
    ),
    "vil": (
        "MINI20261206T0130A-G0001",
        "REQ:ice-hockey:latvia-premjerliga:vilnaus-hockey-punks:hk-prizma:2026-12-05T1430Z",
        "",
        "",
    ),
}


def read(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows, fields=None):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=fields or rows[0], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = out.getvalue().encode()
    if path == OUT and path.exists():
        assert path.read_bytes() == encoded, "Use an append-only revision"
    else:
        path.write_bytes(encoded)


def frozen(card, file):
    name = f"research/one_chat/requests/{card}/{file}.csv"
    b = subprocess.check_output(["git", "show", f"{REF}:{name}"], cwd=ROOT)
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))


def scores(key, b):
    if key == "vil":
        page = PdfReader(io.BytesIO(b)).pages[0].extract_text()
        assert all(
            t in page
            for t in (
                "05.12.2026",
                "HC Hockey Punks-Mototoja HK Prizma/RTU",
                "3 : 4",
                "(SO)",
                "(1:1, 1:1, 1:1, 0:0, 0:1)",
                "35893.pdf",
            )
        )
        return 3, 4
    soup = BeautifulSoup(b, "lxml")
    if key == "mtl":
        text = " ".join(soup.stripped_strings)
        assert all(
            t in text
            for t in (
                "VISITOR 2 TAMPA BAY LIGHTNING",
                "December 2, 2026",
                "Game 0445 Final HOME 1 MONTRÉAL CANADIENS",
            )
        )
        return 1, 2
    g = json.loads(soup.select_one("#__NEXT_DATA__").string)["props"]["pageProps"][
        "game"
    ]
    assert g["gameStatus"] == 3 and g["gameStatusText"] == "Final"
    assert (g["gameId"], g["gameCode"]) == {
        "mia": ("0022600321", "20261201/ATLMIA"),
        "sac3": ("0022600354", "20261213/NOPSAC"),
    }[key]
    return g["homeTeam"]["score"], g["awayTeam"]["score"]


def grade(family, side, line, h, a):
    delta = {
        "WINNER": {"HOME": h - a, "AWAY": a - h},
        "HANDICAP": {"HOME": h - a, "AWAY": a - h},
        "TOTAL": {"OVER": h + a, "UNDER": -h - a},
    }[family][side]
    if family != "WINNER":
        delta += Decimal(line) * (-1 if side == "OVER" else 1)
    return "WIN" if delta > 0 else "LOSS" if delta < 0 else "PUSH"


def run():
    results = []
    checks = []
    picks = read(ROOT / "research/one_chat/intake/2026-12-06-1/PICKS.csv")
    for key, (card, event, start, excerpt) in EVENTS.items():
        meta, b = get(key)
        h, a = scores(key, b)
        (fixture,) = frozen(card, "EVENT")
        assert fixture["event_id"] == event
        path = CAP.name + "/" + meta["sha256"]
        for c in frozen(card, "CONTRACTS"):
            assert c["period"] == "FULL_GAME" and (
                c["action"] in {"INCLUDE_OT_SO", "INCLUDE_OT"}
                or c["endpoint"] == "FULL_GAME_INCL_OT_SO"
            )
            (p,) = [
                r
                for r in picks
                if r["card_key"] == card
                and all(r[k] == c[k] for k in ("label", "side", "family", "line"))
            ]
            result = grade(c["family"], c["side"], c["line"], h, a)
            row = {
                "card_key": card,
                "label": c["label"],
                "side": c["side"],
                "grade": result,
                "event_id": event,
                "actual_start": start,
                "settled_at": meta["retrieved_at"],
                "final_source": meta["url"],
                "final_capture_sha256": meta["sha256"],
                "final_capture_path": path,
            }
            if start:
                assert excerpt in b.decode(errors="replace")
                row.update(
                    first_play_source=meta["url"],
                    first_play_capture_path=path,
                    first_play_capture_sha256=meta["sha256"],
                    first_play_excerpt=excerpt,
                )
            results.append(row)
            checks.append(
                dict(
                    **c,
                    card=card,
                    home=h,
                    away=a,
                    result=result,
                    original_p=p["p"],
                    request_commit=REF,
                    source=meta["url"],
                )
            )
    assert len(results) == 16
    write(OUT, results, one_chat.OUTCOME_FIELDS)
    parsed, issues = one_chat._read_outcomes([OUT], None, CAP.parent, False)
    assert not issues and len(parsed) == 16, issues
    write(HERE / "verified_contracts.csv", checks)
    meta, b = get("sac3")
    h, a = scores("sac3", b)
    path = ROOT / "research/sport_models/game_logs/2026-12-14-nba-0022600354.csv"
    views = []
    for r in read(path):
        assert (
            r["event_id"] == "0022600354"
            and r["endpoint"] == "FULL_GAME_INCL_OT"
            and r["timing"] == "POST_START_ISSUE"
        )
        spread = grade(
            "HANDICAP",
            {"SAC": "HOME", "NOP": "AWAY"}[r["spread_team"]],
            r["spread_line"],
            h,
            a,
        )
        total = grade("TOTAL", r["total_direction"], r["total_line"], h, a)
        views.append(
            {
                **{
                    k: r[k]
                    for k in (
                        "event_id",
                        "spread_team",
                        "spread_line",
                        "total_direction",
                        "total_line",
                        "joint_probability",
                        "timing",
                        "prospective_eligible",
                    )
                },
                "home_score": h,
                "away_score": a,
                "spread_grade": spread,
                "total_grade": total,
                "both_win": int(spread == total == "WIN"),
                "source": meta["url"],
                "capture_sha256": meta["sha256"],
                "original_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    assert len(views) == 4 and sum(x["both_win"] for x in views) == 1
    write(HERE / "nba_research_settlement.csv", views)
    print(len(parsed), "verified OneChat rows and", len(views), "NBA research views")


if __name__ == "__main__":
    run()
