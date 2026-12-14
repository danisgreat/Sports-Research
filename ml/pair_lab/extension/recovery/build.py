"""Recover dated games from the source articles, archives and league scoreboards."""

import hashlib
import io
import json
import re
from datetime import date

import pandas as pd
from bs4 import BeautifulSoup

from ml.bulk import ice_hockey, private_afl

from . import YEARS, cached, save
from .four import cfl, ncaa, npb
from .roundthree import euro_scores
from .roundtwo import RANK, opfootball
from .sources import AUS, HSTEMS, aus_urls, ha_urls, rugby_urls


def row(sport, rank, league, day, a, b, x, y, **extra):
    return {
        "sport": sport,
        "rank": rank,
        "league": league,
        "date": str(day)[:10],
        "a": a,
        "b": b,
        "score_a": x,
        "score_b": y,
        **extra,
    }


def build(name, sources):
    logs = []
    rows = []
    for fn, tasks in sources:
        for *args, url in tasks:
            blob = cached(url)
            log = {
                "parser": fn.__name__,
                "url": url,
                "sha256": hashlib.sha256(blob).hexdigest() if blob else "",
                "parsed": 0,
                "accepted": 0,
                "status": "unavailable",
            }
            logs.append(log)
            if not blob:
                continue
            try:
                items = list(fn(blob, *args))
                log["parsed"] = len(items)
                log["status"] = "no_matching_rows"
                for d in items:
                    day = d["date"]
                    try:
                        year = date.fromisoformat(day).year
                    except ValueError:
                        continue
                    if year not in YEARS:
                        continue
                    if not d["a"] or not d["b"] or d["a"] == d["b"]:
                        continue
                    if not all(str(d[k]).isdigit() for k in ["score_a", "score_b"]):
                        continue
                    if (
                        d["sport"] == "Basketball"
                        and d["score_a"] == d["score_b"]
                        and not d.get("allow_tie")
                    ):
                        continue
                    rows.append({**d, "year": year, "feed": fn.__name__, "source": url})
                    log["accepted"] += 1
                    log["status"] = "parsed"
            except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
                log["status"] = str(exc)[:120]
    log = pd.DataFrame(logs)
    print(log.groupby("parser").accepted.sum().to_dict(), flush=True)
    if not rows:
        raise ValueError("No eligible rows")
    t = pd.DataFrame(rows)
    keys = ["feed", "league", "date", "a", "b"]
    if "event" in t:
        keys.append("event")
    t = t.drop_duplicates(keys + ["score_a", "score_b"])
    bad = t.duplicated(keys, keep=False)
    if bad.any():
        save(name + "_conflicts", t[bad], True)
    t = t[~bad].copy()
    save(name + "_log", log)
    save(name, t, True)
    print(t.groupby(["sport", "rank"]).size().to_dict(), flush=True)


def aus(blob, stem, y):
    for g in private_afl.parse_wiki_season(blob.decode(), y):
        if not g["home_q"] or not g["away_q"] or g["phase"] == "representative":
            continue
        a, b = g["home_q"][-1], g["away_q"][-1]
        if any(6 * p[0] + p[1] != p[2] for p in [a, b]):
            continue
        yield row(
            "Australian rules",
            AUS[stem],
            stem.replace("%27", "'"),
            g["date"],
            g["home"],
            g["away"],
            a[2],
            b[2],
            venue=g["venue"],
            phase=g["phase"],
            officials=g["umpires"],
            crowd=g["crowd"],
            detail=json.dumps([g["home_q"], g["away_q"]]),
        )


def ha(blob, stem, y):
    lines = ice_hockey._ha_lines(blob)
    if sum(t.count("\ufffd") for t in lines) > 50:
        lines = ice_hockey._ha_lines(blob.decode("cp1252", errors="replace").encode())
    if stem == "mondial" and y == 2020:
        return
    if stem in ["Suede", "Finlande"]:
        sections = (
            [
                ("SHL", ("SHL",), 4),
                ("Allsvenskan", ("Allsvenskan", "HockeyAllsvenskan"), 13),
            ]
            if stem == "Suede"
            else [("Liiga", ("Liiga",), 6)]
        )
    else:
        league, starts, _ = ice_hockey.HA_SECTIONS[stem][0]
        sections = [
            (
                league.split("/")[1],
                (starts or ())
                + {"Suisse": ("LNA",), "Autriche": ("Bundesliga",)}.get(stem, ()),
                HSTEMS[stem],
            )
        ]
    for league, starts, rank in sections:
        if stem in ("CHL", "mondial"):
            part = lines
        else:
            start = next((i for i, t in enumerate(lines) if t in starts), None)
            if start is None:
                continue
            part = lines[start + 1 :]
            # End the section at its first league table to avoid lower tiers and promotion tournaments.
            end = next(
                (
                    i
                    for i, t in enumerate(part)
                    if re.match(
                        r"^(Classement|Play-offs|Barrages|Quarts de finale|Division 1|VHL$|Allsvenskan$|Mestis$|LNB$|1\. Liga$|2\. Bundesliga$|DEL2$)",
                        t,
                        re.IGNORECASE,
                    )
                ),
                None,
            )
            if end is None and stem != "Russie":
                continue
            part = part[:end]
        _, _, ends = ice_hockey.HA_SECTIONS.get(stem, [("", None, ())])[0]
        games = ice_hockey.parse_hockeyarchives(part, y - 1, league, None, ends)
        for g in games:
            if not g["date"] or g["star"] or g["ext"] == "forfeit":
                continue
            if not (f"{y - 1}-07-01" <= g["date"] <= f"{y}-06-30"):
                continue
            per = re.findall(r"(\d+)-(\d+)", g["per"])
            if len(per) < 3 or [sum(int(v[j]) for v in per) for j in [0, 1]] != [
                g["h"],
                g["a"],
            ]:
                continue
            yield row(
                "Ice hockey",
                rank,
                league,
                g["date"],
                g["home"],
                g["away"],
                g["h"],
                g["a"],
                detail=g["per"],
                phase=g["stage"],
                decision=g["ext"],
            )


def college_hockey(blob, y):
    s = BeautifulSoup(blob, "html.parser")
    day = section = ""
    for tr in s.select("tr"):
        if "stats-section" in tr.get("class", []):
            day = pd.to_datetime(
                tr.get_text(strip=True), format="%A, %B %d, %Y", errors="coerce"
            )
            section = ""
        elif "sked-header" in tr.get("class", []):
            section = tr.get_text(" ", strip=True)
        elif not pd.isna(day) and day and section:
            cells = [c.get_text(" ", strip=True) for c in tr.select("td")]
            if len(cells) < 6 or cells[2] not in ("at", "vs", "vs."):
                continue
            if day.year not in (y, y + 1):
                continue
            yield row(
                "Ice hockey",
                16,
                "NCAA Division I men",
                day,
                cells[3],
                cells[0],
                cells[4],
                cells[1],
                phase=section,
                decision=cells[5],
            )


def npb_games(blob, y, m):
    s = BeautifulSoup(blob, "html.parser")
    for a in s.select("div.stvsteam a[href]"):
        k = re.search(r"/games/s(\d{8})\d+\.html", a["href"])
        t = re.fullmatch(
            r"([A-Za-z]+) (\d+)\s*-\s*(\d+) ([A-Za-z]+)", a.get_text(" ", strip=True)
        )
        if k and t:
            yield row(
                "Baseball",
                2,
                "NPB",
                pd.Timestamp(k[1]),
                t[1],
                t[4],
                t[2],
                t[3],
                event=a["href"],
            )


def league_cfl(blob, y):
    soup = BeautifulSoup(blob, "html.parser")
    for p in soup.select("script[type='application/json']"):
        q = json.loads(p.text)
        if not isinstance(q, list):
            continue
        teams = {
            q[t["ID"]]: q[t["abbreviation"]]
            for t in q
            if isinstance(t, dict) and "abbreviation" in t and "ID" in t
        }
        for t in q:
            if not isinstance(t, dict) or "home_team_score" not in t:
                continue
            r = {
                k: q[v] for k, v in t.items() if isinstance(v, int) and 0 <= v < len(q)
            }
            if r.get("game_status") != "Finished" or not str(
                r["start_at_local"]
            ).startswith(str(y)):
                continue
            yield row(
                "American football",
                3,
                "CFL",
                r["start_at_local"],
                teams[r["home_team_id"]],
                teams[r["away_team_id"]],
                r["home_team_score"],
                r["away_team_score"],
                event=str(r["ID"]),
                phase=r["kind"],
                start=r["start_at"],
            )


def rugby(blob, c, y):
    for g in json.loads(blob):
        if not g.get("date"):
            continue
        a, b = g["home"], g["away"]
        yield row(
            "Rugby union",
            RANK[c],
            c,
            g["date"],
            a["team"],
            b["team"],
            a.get("score"),
            b.get("score"),
            venue=g.get("stadium"),
            detail=json.dumps([a.get("scores"), b.get("scores")]),
            lineup=json.dumps([a.get("lineup"), b.get("lineup")]),
            reference=g.get("url"),
        )


def french(blob, c, y):
    for label in re.findall(r'aria-label="([^"]+)"', blob.decode()):
        m = re.fullmatch(r"(.+) (\d+), (.+) (\d+), ([^,]+), (\d{2})/(\d{2})", label)
        if not m:
            continue
        if int(m[7]) in (7, 8):
            continue
        yield row(
            "Rugby union",
            6 if c == "top-14" else 11,
            c,
            date(y + int(m[7] < "07"), int(m[7]), int(m[6])),
            m[1],
            m[3],
            m[2],
            m[4],
            phase=m[5],
        )


def euro(blob, c, y):
    t = json.loads(blob)
    if len(t["data"]) != t["total"]:
        raise ValueError("Partial page")
    for g in t["data"]:
        if not g["played"] or g["season"]["code"] != f"{c}{y}":
            continue
        a, b = g["local"], g["road"]
        refs = [(g.get("referee" + str(i)) or {}).get("name") for i in range(1, 5)]
        yield row(
            "Basketball",
            2 if c == "E" else 9,
            "EuroLeague" if c == "E" else "EuroCup",
            g.get("localDate") or g["date"],
            a["club"]["name"],
            b["club"]["name"],
            a["score"],
            b["score"],
            event=g["identifier"],
            allow_tie=c == "U",
            start=g.get("utcDate"),
            officials=" | ".join(x for x in refs if x),
            venue=(g.get("venue") or {}).get("name"),
            crowd=g.get("audience"),
            phase=g["phaseType"]["name"],
            detail=json.dumps([a.get("partials"), b.get("partials")]),
        )


def openf(blob, c, rank, y):
    d = json.loads(blob)
    for g in d["matches"]:
        scores = (g.get("score") or {}).get("ft")
        if scores and str(g.get("date")).startswith(str(y)):
            yield row(
                "Soccer",
                rank,
                c,
                g["date"],
                g["team1"],
                g["team2"],
                *scores,
                phase=g.get("round"),
            )


def international(blob):
    t = pd.read_csv(io.BytesIO(blob))
    t = t[
        t.date.between("2015", "2022")
        & t.tournament.isin(["Copa América", "UEFA Euro", "FIFA World Cup"])
    ]
    for g in t.itertuples():
        yield row(
            "Soccer",
            7,
            g.tournament,
            g.date,
            g.home_team,
            g.away_team,
            int(g.home_score),
            int(g.away_score),
            venue=g.city,
            neutral=g.neutral,
        )


def baseball(blob, sport, y):
    if sport != 51 or y != 2017:
        return
    for day in json.loads(blob)["dates"]:
        for g in day["games"]:
            if g["status"]["abstractGameState"] != "Final" or g.get("gameType") not in {
                "F",
                "D",
                "L",
                "W",
            }:
                continue
            a, b = g["teams"]["home"], g["teams"]["away"]
            yield row(
                "Baseball",
                4,
                "World Baseball Classic",
                day["date"],
                a["team"]["name"],
                b["team"]["name"],
                a.get("score"),
                b.get("score"),
                event=g["gamePk"],
                venue=g["venue"]["name"],
            )


def triples(d):
    return [(*k, url) for k, url in d.items()]


if __name__ == "__main__":
    build(
        "first",
        [
            (ha, triples(ha_urls())),
            (aus, triples(aus_urls())),
            (college_hockey, ncaa()),
            (league_cfl, cfl()),
            (euro, euro_scores()),
            (openf, opfootball()),
            (french, triples(rugby_urls())),
            (npb_games, npb()),
            (
                international,
                [
                    (
                        "https://raw.githubusercontent.com/martj42/international_results/master/results.csv",
                    )
                ],
            ),
        ],
    )
