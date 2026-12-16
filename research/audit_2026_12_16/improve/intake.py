"""Build all price-free pair candidates and the full intake ledger."""

import re
from collections import defaultdict

import pandas as pd
from threadpoolctl import threadpool_limits

from ..actual import inputs, past
from ..actual.projection import HERE as OLD
from ..actual.projection import read
from .replay import forecast
from .train import HERE, SPORTS

ALIAS = {
    41: "Wolves/",
    65: "Lynx/Valkyries",
    84: "Mercury/Mystics",
    93: "LG/NC",
    101: "Germany/Türkiye",
    122: "Bahrain/Oman",
    158: "Las Vegas/Toronto",
    159: "Los Angeles/Washington",
    268: "KT/Hanwha",
    335: "SD/WSH",
    376: "Los Angeles/San Francisco",
    413: "Indianapolis/Baltimore",
    422: "Kansas City/Denver",
    465: "Toronto/Indiana",
    468: "Golden State/Portland",
    484: "NYL/ATL",
    485: "Rams/NYG",
    486: "SF/MIN",
    497: "Klaipėda/Juventus",
    504: "Liberty/Dream",
    531: "Aces/Fever",
    550: "Anaheim/Edmonton",
    553: "Kobe/Chiba",
    554: "Nagasaki/Shinshu",
    557: "NC/KIA",
    559: "SSG/Samsung",
    572: "Samsung/KT",
    573: "KIA/Lotte",
    574: "Kyoto/SeaHorses Mikawa",
    576: "Tokyo Sunrockers/Sendai",
    594: "Samsung/LG",
    599: "Broncos/Seahawks",
    610: "Chiba/Dragonflies",
    615: "Nagoya/Okayama",
    634: "CLE/TB",
    641: "Mobis/Sono",
    642: "Toronto/Colorado",
    645: "Akita/Ibaraki",
    646: "Hiroshima/Sendai",
    653: "Wonju/Suwon",
    654: "Kawasaki/Saga",
    666: "Alytus/Mazeikiai",
    680: "Niigata/Gifu",
    681: "Changwon/Suwon",
    688: "Chiba/Akita",
}


def parse(r, g):
    t = r["contract"].split("[")[0].strip().replace("−", "-")
    f = r["family"]
    lane = g["lane"]

    def has(pattern):
        return re.search(pattern, t, re.IGNORECASE)

    if lane != "cricket" and has(
        r"\b(f5|h1|h2|2h|first five|first 5|quarter|1q|2q|q1|q2|period|inning|sets?|2nd half|second half|rebounds|player|corners|cards|shots|strikeouts)\b"
    ):
        return
    named = past.matched(g["a"], g["b"], t)
    # Scoped aliases from the fixture register, in observation order.
    code = int(g["card"][2:])
    if code in ALIAS:
        for side, pat in zip(("HOME", "AWAY"), ALIAS[code].split("/"), strict=True):
            if pat and has(r"^(?:" + pat + r")\b"):
                named = side
                break
    if lane != "cricket" and f in ("TOTAL", "PERIOD") and not r["line"]:
        m = has(r"^(?:1H )?([OU])(\d+\.[05])\b")
        if m:
            r = dict(r, direction="OVER" if m[1].upper() == "O" else "UNDER", line=m[2])
    if lane.startswith("soccer") and has(r"\b(1X|X2)\b") and not has("half"):
        side = "HOME" if has(r"\b1X\b") else "AWAY"
        if not named or named == side:
            return r["row_id"], "MARGIN", side, 0.5, t
    if (
        lane.startswith("soccer")
        and has("both teams to score|BTTS")
        and has(r"\b(yes|no)\b")
    ):
        return r["row_id"], "BTTS", "OVER" if has(r"\byes\b") else "UNDER", 0.5, t
    if (
        f == "HANDICAP"
        and named
        and r["line"]
        and code in ALIAS
        and lane not in ("tennis", "cricket")
        and not has("half|1h|regulation only|first| / combined")
        and float(r["line"])
        and float(r["line"]) * 2 % 1 == 0
    ):
        return r["row_id"], "MARGIN", named, float(r["line"]), t
    if lane == "baseball" and has(r"(11 innings|extra innings)"):
        r = dict(
            r,
            contract=re.sub(
                r"11 innings|extra innings", "extras", t, flags=re.IGNORECASE
            ),
        )
    if lane == "baseball" and f == "WINNER" and named and has("ML"):
        return r["row_id"], "MARGIN", named, 0.0, t
    if code == 557 and f == "WINNER" and named and has("three-way win"):
        return r["row_id"], "MARGIN", named, -0.5, t
    if code == 581 and has("either team wins"):
        return r["row_id"], "NO_DRAW", "OVER", 0.5, t
    if (
        lane == "tennis"
        and named
        and (f == "WINNER" or code == 639)
        and has(r"\bML\b|match winner|to win$")
    ):
        return r["row_id"], "MATCH", "OVER" if named == "HOME" else "UNDER", 0.5, t
    if code == 639 and r["direction"] == "UNDER" and has("21.5 games"):
        return r["row_id"], "TOTAL", "UNDER", 21.5, t
    if (
        lane == "tennis"
        and f == "HANDICAP"
        and not has("games?")
        and g["card"] != "P-243"
        and abs(float(r["line"] or 0)) <= 2
    ):
        return
    if lane == "cricket":
        comp = g["group"]
        if (
            g["card"] == "P-286"
            or has("wicket|12 overs")
            or (" / " in t and code != 171)
        ):
            return
        if f not in ("TOTAL", "TEAM_TOTAL", "PERIOD"):
            return
        if not r["line"]:
            m = has(r"\b([OU])(\d+\.[05])\b")
            if not m:
                return
            r = dict(r, direction="OVER" if m[1] == "O" else "UNDER", line=m[2])
        if r["direction"] not in ("OVER", "UNDER"):
            return
        if "Hundred" in comp:
            metric = (
                "EARLY"
                if has(r"\b25[ -]?b|powerplay")
                else "TOTAL"
                if has("100|innings")
                else None
            )
        elif "ODI" in comp or "One Day" in comp:
            metric = (
                "FIVE"
                if has(r"first 5|after 5|\b5[ -]overs?")
                else "EARLY"
                if has("first 10")
                else "TOTAL"
                if has("innings|inns|50-over")
                else None
            )
        elif re.search("CPL|BBL|T20", comp):
            metric = (
                "SIX"
                if has(r"\b(6|six)\b(?!\.)|powerplay|\bPP\b")
                else "TOTAL"
                if has("innings|inns|20[ -]ov")
                else None
            )
        else:
            return
        if code in (175, 622) and float(r["line"]) > 90:
            metric = "TOTAL"
        if not metric or (float(r["line"]) < 90) != (metric != "TOTAL"):
            return
        return r["row_id"], metric, r["direction"], float(r["line"]), t
    if has(r"\b(half|1h)\b"):
        if not lane.startswith("soccer") or not has(r"(first|1st)[ -]half|1h") or named:
            return
        r = dict(r, family="PERIOD")
        g = dict(g, lane="soccer")
    if f in ("TOTAL", "TEAM_TOTAL") and (named or has("team total")):
        if (
            not named
            or lane == "tennis"
            or not r["line"]
            or r["direction"] not in ["OVER", "UNDER"]
        ):
            return
        if has("combined|full match total"):
            return
        return r["row_id"], named + "_TOTAL", r["direction"], float(r["line"]), t
    if f in ("HANDICAP", "WINNER") and lane == "soccer":
        g = dict(g, lane="soccer_ft")
        if (
            f == "HANDICAP"
            and named
            and r["line"]
            and float(r["line"]) == 0.5
            and has("double chance")
        ):
            return r["row_id"], "MARGIN", named, 0.5, t
    z = past.parse(r, g)
    if (
        z
        and f == "WINNER"
        and lane in ("soccer", "soccer_ft")
        and not has("draw no bet")
    ):
        return z[0], z[1], z[2], -0.5, z[4]
    if z and z[3] * 2 == round(z[3] * 2):
        return z


def run():
    raw = defaultdict(list)
    for r in read(OLD / "history/lines.csv"):
        raw[r["card"], r["view"]].append(r)
    links = {}
    for file in [
        "early/joins.csv",
        "late/joins.csv",
        "extra.csv",
        "early/more_status.csv",
        "revisions.csv",
    ]:
        if not (HERE / file).exists():
            continue
        for g in read(HERE / file):
            if g["group"].startswith("Cricket/"):
                g["lane"] = "cricket"
            assert g["card"] not in links
            links[g["card"]] = g
    order = {r["card"]: r for r in read(HERE / "late/forecast_order.csv")}
    ledger = read(OLD / "history_coverage.csv")
    events = [e for e in inputs.events() if e[1] != "POST_START"]
    for g in ledger:
        k = g["card"]
        g["old"] = g.pop("reason")
        g.pop("priced")
        if k in links:
            assert not g["lane"]
            g.update(links[k])
        g["status"] = "IDENTITY_HOLD"
        if not g["lane"]:
            if not any(r["contract"] for r in raw[k, g["view"]]):
                g.update(
                    status="NO_CONTRACT",
                    source=raw[k, g["view"]][0]["source"],
                    basis=raw[k, g["view"]][0]["title"],
                )
            continue
        if g.get("basis", "").startswith("HOLD_"):
            g["status"] = "NO_CONTRACT"
            continue
        if g.get("basis", "").startswith(
            ("LIVE_", "DAY_TWO", "UNVERIFIED_START", "KICKOFF_TIME_DISPUTED")
        ):
            g["status"] = "TIMING_HOLD"
            continue
        if k == "P-445":
            g.update(status="NO_ACTION", basis="CHASE_GATE_COMBINED_4_LINE_777")
            continue
        if k in order:
            for field in ("date", "a", "b"):
                g["scheduled_" + field] = order[k][field]
        g["status"] = "NO_SUPPORTED_CONTRACT"
        if g["lane"] not in SPORTS:
            continue
        lines = [z for r in raw[k, g["view"]] if (z := parse(r, g))]
        if k == "P-228":
            lines = [l for l in lines if l[1] == "TOTAL"]
        if not lines:
            continue
        a, b = g["a"], g["b"]
        if g["lane"] == "cricket":
            named = {past.matched(a, b, l[-1]) for l in lines}
            named.discard(None)
            if k == "P-017":
                named = {"AWAY"}
            if k in {"P-322", "P-325", "P-622"}:
                named = {"HOME"}
            if len(named) > 1:
                continue
            if not named and g["game_id"]:
                continue
            if "AWAY" in named:
                a, b = b, a
        events.append((k, "HISTORICAL", g["lane"], g["group"], a, b, g["date"], lines))
    bycard = {g["card"]: g for g in ledger}
    pairs = []
    sides = []
    for i, e in enumerate(sorted(events, key=lambda e: (e[2], e[3], e[6]))):
        if i % 40 == 0:
            print(i, e[:4], flush=True)
        x, y = forecast(*e)
        if e[0] in bycard:
            bycard[e[0]].update(
                status="PAIR" if y else "ONE_AXIS" if x else "NO_PATH", supported=len(x)
            )
        sides += x
        pairs += y
    assert set(links) <= set(bycard)
    for file, rows in [("ledger", ledger), ("candidates", pairs), ("sides", sides)]:
        pd.DataFrame(rows).to_csv(HERE / f"{file}.csv", index=False)
    print(pd.DataFrame(ledger).groupby(["old", "status"]).size(), len(pairs))


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
