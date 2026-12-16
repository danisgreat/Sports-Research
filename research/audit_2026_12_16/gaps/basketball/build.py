import hashlib
import re
from pathlib import Path
from urllib.parse import quote

from ml import source_access

ROOT = Path.home() / "sports_private_data/audit_20261216/gaps/basketball"
BASE = Path(__file__).resolve().parent


def more():
    for y in range(2025, 2015, -1):
        s = f"{y}–{(y + 1) % 100:02}"
        yield "EuroLeague Women Qualifiers", s + " EuroLeague Women qualification round"
        yield (
            "Basketball Champions League Qualification",
            s + " Basketball Champions League qualification rounds",
        )
        yield "EuroLeague Women", s + " EuroLeague Women regular season"
        if y == 2025:
            yield "FIBA Asia Cup Pre-Qualifiers", "2025 FIBA Asia Cup qualification"
            yield "FIBA Asia Cup Pre-Qualifiers", "2022 FIBA Asia Cup qualification"
            yield "FIBA Women's World Cup", "2014 FIBA World Championship for Women"
            yield "Germany Bundesliga", "2024–25 Basketball Bundesliga playoffs"


def targets():
    yield from more()
    for region, name in [
        ("Europe", "European"),
        ("Asia", "Asian"),
        ("Africa", "African"),
    ]:
        for y in (2023, 2019, 2027):
            for ext in (" – Qualifiers", ""):
                yield (
                    f"FIBA World Cup {name} Qualifiers",
                    f"{y} FIBA Basketball World Cup qualification ({region}){ext}",
                )
    for y in (2022, 2018, 2014, 2026):
        for k in (
            "Group A",
            "Group B",
            "Group C",
            "Group D",
            "final round",
            "final phase",
            "knockout stage",
        ):
            yield "FIBA Women's World Cup", f"{y} FIBA Women's Basketball World Cup {k}"
    for y in (2022, 2018, 2014):
        yield "Asian Games Men", f"Basketball at the {y} Asian Games – Men"
    for y in (2025, 2022):
        yield (
            "FIBA Asia Cup Pre-Qualifiers",
            f"{y} FIBA Asia Cup qualification – Pre-qualifiers",
        )
    for y in range(2025, 2010, -1):
        s = f"{y}–{(y + 1) % 100:02}"
        for key, suffix in [
            (
                "Basketball Champions League Qualification",
                "Basketball Champions League qualifying rounds",
            ),
            ("EuroLeague Women Qualifiers", "EuroLeague Women qualifying rounds"),
            ("EuroLeague Women", "EuroLeague Women"),
            ("Germany Bundesliga", "Basketball Bundesliga"),
            ("Lithuania LKL", "Lietuvos krepšinio lyga"),
            ("Finland Korisliiga", "Korisliiga"),
        ]:
            if y < 2016 and "Champions League" in suffix:
                continue
            yield key, f"{s} {suffix}"
        yield "PBA Governors' Cup", f"{y} PBA Governors' Cup"
    for key, t in [
        ("Mexico LNBP", "2023 LNBP season"),
        ("Algeria Super Division", "Algerian Basketball Championship"),
        ("Czech women's 1. liga", "Czech Women's Basketball League"),
        ("El Salvador LMB", "Liga Mayor de Baloncesto"),
        ("Finland Men's I Divisioona A", "Miesten I divisioona"),
        (
            "Women's international friendly",
            "2024 United States women's Olympic basketball team",
        ),
    ]:
        yield key, t


def path(item):
    _key, title = item
    url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="()'")
    return url, ROOT / (hashlib.sha256(url.encode()).hexdigest() + ".html")


def capture(item):
    url, p = path(item)
    if p.exists():
        return
    try:
        b = source_access.fetch_bytes(url, timeout=15)
        p.write_bytes(b)
        print(item, len(b), flush=True)
    except (OSError, ValueError) as e:
        print(item, str(e), flush=True)
        if getattr(e, "code", None) == 429:
            raise


def collect(items=None):
    import time

    ROOT.mkdir(parents=True, exist_ok=True)
    for item in items or targets():
        capture(item)
        time.sleep(0.6)


def build():
    import pandas as pd

    from ml.bulk import basketball as b
    from ml.bulk import derived as d

    seen = {}
    scopes = {}
    receipts = []
    for key, title in targets():
        url, p = path((key, title))
        comp = "Basketball/" + key
        info = scopes.setdefault(
            comp,
            {
                "competition": comp,
                "source": url,
                "rows": 0,
                "reason": "No usable page captured, including rate limits and absent pages",
            },
        )
        if not p.exists():
            continue
        data = p.read_bytes()
        receipts.append(
            {
                "competition": comp,
                "url": url,
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
        if not info["rows"]:
            info.update(
                source=url,
                reason="No eligible dated box with full score and two resolved names",
            )
        for box in b.wiki_boxes(data.decode("utf8")):
            prm = box["params"].copy()
            heading = box["heading"].lower()
            if re.search(r"all[ -]?star|exhibition|friendly", heading):
                continue
            if (
                "Pre-Qualifiers" in key
                and "pre-qual" not in heading
                and "Pre-qualifiers" not in title
            ):
                continue
            if "World Cup" in key and "pre-qual" in heading:
                continue
            if key == "EuroLeague Women" and "qualif" in heading:
                continue
            if key == "Women's international friendly" and "exhibition" not in heading:
                continue
            if key in (
                "El Salvador LMB",
                "Czech women's 1. liga",
                "Algeria Super Division",
                "Finland Men's I Divisioona A",
            ):
                continue
            if "forfeit" in str(prm).lower():
                continue
            for field in ("teamA", "teamB", "team1", "team2"):
                if field in prm:
                    prm[field] = re.sub(
                        r"\{\{bkw?(?:-rt)?\|([A-Z]{3})\}\}",
                        r"\1",
                        prm[field],
                        flags=re.IGNORECASE,
                    )
            season = title[:4] if title[:4].isdigit() else title
            if key == "Asian Games Men":
                season = re.search(r"20\d\d", title)[0]
                prm["date"] = (
                    prm.get("date", "") + " " + ("2023" if season == "2022" else season)
                )
            if key == "PBA Governors' Cup":
                if season == "2021":
                    continue
                prm["date"] = prm.get("date", "") + ", " + season
            r = b.box_game(comp, season, prm, heading, title, url)
            if not r or not "2011-12-16" <= r["date"] <= "2026-12-14":
                continue
            if r.get("home_reg_pts") is None:
                continue
            a, v = r["home_team"], r["away_team"]
            h, t = r["home_pts"], r["away_pts"]
            if not a or not v or a == v or min(h, t) <= 0 or h == t or r["note"]:
                continue
            if r.get("home_reg_pts") is not None and (
                h != r["home_reg_pts"] + r["home_ot_pts"]
                or t != r["away_reg_pts"] + r["away_ot_pts"]
            ):
                continue
            k = (comp, r["date"], *sorted([a, v]))
            if k in seen:
                continue
            seen[k] = r
            info.update(
                source=url,
                rows=info["rows"] + 1,
                reason="Partial dated final scores from published game boxes",
            )
    games = pd.DataFrame(seen.values()).sort_values(
        ["competition", "date", "home_team"]
    )
    games["game_id"] = [
        "wg" + hashlib.sha256(str(k).encode()).hexdigest()[:18]
        for k in games[["competition", "date", "home_team", "away_team"]].itertuples(
            index=False, name=None
        )
    ]
    games.to_csv(ROOT / "boxes.csv", index=False)
    games["neutral"] = 1
    games.drop(columns="source").rename(
        columns={
            "home_team": "home",
            "away_team": "away",
            "home_pts": "home_score",
            "away_pts": "away_score",
            "source_url": "source",
        }
    ).to_csv(
        ROOT / "matches.csv",
        columns=[
            "competition",
            "date",
            "home",
            "away",
            "home_score",
            "away_score",
            "source",
            "neutral",
        ],
        index=False,
    )
    pd.DataFrame(receipts).to_csv(BASE / "receipts.csv", index=False)
    pd.DataFrame(scopes.values()).sort_values("competition").to_csv(
        BASE / "status.csv", index=False
    )
    print(games.groupby("competition").size(), len(games), flush=True)
    frame = games.rename(
        columns={
            "home_team": "home",
            "away_team": "away",
            "home_pts": "hs",
            "away_pts": "as_",
        }
    )
    frame["date"] = pd.to_datetime(frame.date).dt.date
    frame["neutral"] = True
    frame["final_home"], frame["final_away"] = frame.hs, frame.as_
    result = d.features(frame, d.SPORTS["basketball"])
    assert len(result) == len(games) * 2
    result.to_csv(ROOT / "TEAM_GAME_FEATURES_BASKETBALL.csv", index=False)


if __name__ == "__main__":
    build()
