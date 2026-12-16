import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ml import source_access

ROOT = Path.home() / "sports_private_data/audit_20261216/gaps/hoops2"
BASE = Path(__file__).resolve().parent
LEAGUES = {
    "Germany Bundesliga": "germany/bbl",
    "Lithuania LKL": "lithuania/lkl",
    "Finland Korisliiga": "finland/korisliiga",
    "Finland Men's I Divisioona A": "finland/i-divisioona-a",
    "Algeria Super Division": "algeria/super-division",
    "El Salvador LMB": "el-salvador/lmb",
    "Mexico LNBP": "mexico/lnbp",
    "Women's international friendly": "world/friendly-international-women",
    "Czech women's 1. liga": "czech-republic/1-liga-women",
    "Basketball Champions League Qualification": "europe/champions-league",
}


def sources():
    for y in range(2026, 2010, -1):
        for k, v in LEAGUES.items():
            suffix = (
                ""
                if y == 2026
                else f"-{y}"
                if k
                in ("El Salvador LMB", "Mexico LNBP", "Women's international friendly")
                else f"-{y}-{y + 1}"
            )
            url = "https://www.flashscore.com/basketball/" + v + suffix + "/results/"
            yield k, url, ROOT / hashlib.sha256(url.encode()).hexdigest()


def get(item):
    _k, u, p = item
    if p.exists():
        return
    try:
        b = source_access.fetch_bytes(u, timeout=12)
        p.write_bytes(b)
        print(u, len(b), re.findall("~ZA÷([^¬]+)", b.decode("utf8"))[:4], flush=True)
    except (OSError, ValueError) as e:
        print(u, str(e)[:60], flush=True)
        if getattr(e, "code", None) == 429:
            raise


def collect():
    ROOT.mkdir(parents=True, exist_ok=True)
    items = list(sources())
    with ThreadPoolExecutor(5) as pool:
        for i in range(0, len(items), 10):
            list(pool.map(get, items[i : i + 10]))


def build():
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    import pandas as pd

    from ml.bulk import derived

    zones = {
        "germany": "Europe/Berlin",
        "lithuania": "Europe/Vilnius",
        "finland": "Europe/Helsinki",
        "mexico": "America/Mexico_City",
        "czech-republic": "Europe/Prague",
    }
    seen = {}
    status = {}
    receipt = []
    items = list(sources())
    with ThreadPoolExecutor(8) as pool:
        loaded = list(
            pool.map(lambda x: x[2].read_bytes() if x[2].exists() else None, items)
        )
    for (k, url, p), b in zip(items, loaded, strict=True):
        competition = "Basketball/" + k
        state = status.setdefault(
            k,
            {
                "competition": competition,
                "source": url,
                "rows": 0,
                "reason": "No verified season results from this path",
            },
        )
        if b is None:
            continue
        receipt.append({"url": url, "sha256": hashlib.sha256(b).hexdigest()})
        feed = re.search(
            r"""initialFeeds\[['"]results['"]\]\s*=\s*\{\s*data:\s*`([^`]+)`""",
            b.decode("utf8"),
        )
        if not feed:
            continue
        ok = False
        for block in feed[1].split("~"):
            r = dict(x.split("÷", 1) for x in block.split("¬") if "÷" in x)
            if "ZA" in r:
                heading = r["ZA"]
                expected = LEAGUES[k].split("/")[1].replace("-", " ")
                prefix = re.sub(
                    r"[^a-z0-9 ]", "", heading.split(": ")[-1].split(" - ")[0].lower()
                )
                ok = prefix == expected and (
                    "Champions League" not in k or "Qualification" in heading
                )
            if (
                not ok
                or "AA" not in r
                or r.get("AB") != "3"
                or r.get("AC") not in ("3", "10")
            ):
                continue
            if not all(
                r.get(i, "").isdigit()
                for i in (
                    "AG",
                    "AH",
                    "AD",
                    "BA",
                    "BB",
                    "BC",
                    "BD",
                    "BE",
                    "BF",
                    "BG",
                    "BH",
                )
            ):
                continue
            h, a = int(r["AG"]), int(r["AH"])
            if h == a or min(h, a) < 1:
                continue
            x, y = [sum(int(r["B" + c]) for c in cols) for cols in ("ACEG", "BDFH")]
            if r["AC"] == "10" and (
                x != y or not all(r.get(i, "").isdigit() for i in ("BI", "BJ"))
            ):
                continue
            if (x + int(r.get("BI") or 0), y + int(r.get("BJ") or 0)) != (h, a):
                continue
            utc = datetime.fromtimestamp(int(r["AD"]), timezone.utc)
            day = str(
                utc.astimezone(
                    ZoneInfo(zones.get(LEAGUES[k].split("/")[0], "UTC"))
                ).date()
            )
            if not "2011-12-16" <= day <= "2026-12-14":
                continue
            if re.search(r"All Stars|Promotion|Relegation", heading, re.I):
                continue
            if "Champions League" in k and (
                utc.month != 9
                or not re.fullmatch(
                    r"EUROPE: Champions League - Qualification [12]", heading
                )
            ):
                continue
            if "international friendly" in k and any(
                re.search(
                    r" U-?\d\d| Univ\.|Taipei (Blue|White)|Chicago Sky|Dike Napoli|Indiana Fever|Las Vegas Aces|Los Angeles Sparks|Minnesota Lynx|Phoenix Mercury|USK Prague",
                    r[side],
                )
                for side in ("AE", "AF")
            ):
                continue
            if r["AA"] in seen:
                continue
            neutral = int(
                k
                in (
                    "Women's international friendly",
                    "Basketball Champions League Qualification",
                )
            )
            seen[r["AA"]] = {
                "competition": competition,
                "date": day,
                "home": r["AE"],
                "away": r["AF"],
                "home_score": h,
                "away_score": a,
                "source": url,
                "neutral": neutral,
                "game_id": r["AA"],
                "start_utc": utc.isoformat(),
                "heading": heading,
                "season": day[:4],
                "ot": r["AC"] == "10",
            }
            state.update(
                rows=state["rows"] + 1,
                reason="Partial HTML results with complete period scores",
                source=url,
            )
    df = pd.DataFrame(seen.values()).sort_values(["competition", "date", "game_id"])
    print(df.groupby("competition").size(), len(df), flush=True)
    assert not df.duplicated(["competition", "date", "home", "away"]).any()
    df.to_csv(ROOT / "boxes.csv", index=False)
    df.iloc[:, :8].to_csv(ROOT / "matches.csv", index=False)
    pd.DataFrame(receipt).to_csv(BASE / "receipts.csv", index=False)
    pd.DataFrame(status.values()).to_csv(BASE / "status.csv", index=False)
    df["date"] = pd.to_datetime(df.date).dt.date
    df["final_home"] = df["hs"] = df.home_score
    df["final_away"] = df["as_"] = df.away_score
    f = derived.features(df, derived.SPORTS["basketball"])
    assert len(f) == len(df) * 2
    f.to_csv(ROOT / "TEAM_GAME_FEATURES_BASKETBALL.csv", index=False)


if __name__ == "__main__":
    build()

