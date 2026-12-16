"""Build cutoff-eligible score tables from captured sources."""

import io
import re
from collections import Counter
from zipfile import ZipFile

import pandas as pd

from .capture import END, HERE, PRIVATE, START, csv, get, parquet, read_json

WNBA = "Basketball/WNBA"
KBO = "Baseball/KBO"
BEL = "Soccer/Belgian Pro League"
CHN = "Soccer/Chinese Super League"
DEN = "Soccer/Denmark Superliga"
FRA = "Soccer/France Ligue 3"
WNBA_NAMES = {
    "LA": "LAS",
    "LV": "LVA",
    "NY": "NYL",
    "CONN": "CON",
    "POR": "PDX",
    "GS": "GSV",
    "WSH": "WAS",
}
KBO_TEAMS = {
    "넥센": "Kiwoom Heroes",
    "키움": "Kiwoom Heroes",
    "KIA": "Kia Tigers",
    "기아": "Kia Tigers",
    "두산": "Doosan Bears",
    "롯데": "Lotte Giants",
    "삼성": "Samsung Lions",
    "KT": "KT Wiz",
    "SK": "SSG Landers",
    "SSG": "SSG Landers",
    "LG": "LG Twins",
    "한화": "Hanwha Eagles",
    "NC": "NC Dinos",
}
BEL_NAMES = {
    "Anderlecht": "RSC Anderlecht",
    "Antwerp": "Royal Antwerp FC",
    "Beveren": "Waasland-Beveren",
    "Club Brugge": "Club Brugge KV",
    "Cercle Brugge": "Cercle Brugge",
    "Gent": "KAA Gent",
    "Genk": "KRC Genk",
    "Mechelen": "KV Mechelen",
    "Charleroi": "Sporting Charleroi",
    "Kortrijk": "KV Kortrijk",
    "Waregem": "SV Zulte Waregem",
    "Westerlo": "KVC Westerlo",
    "Standard": "Standard Liège",
    "St Truiden": "Sint-Truidense VV",
    "St. Gilloise": "Union Saint-Gilloise",
    "RAAL La Louviere": "RAAL La Louviére",
    "Eupen": "KAS Eupen",
    "Oostende": "KV Oostende",
    "Mouscron": "Royal Excel Mouscron",
    "Lokeren": "Sporting Lokeren",
    "Dender": "FCV Dender EH",
    "Beerschot VA": "K Beerschot VA",
    "Leuven": "Oud-Heverlee Leuven",
}
DEN_NAMES = {
    "Randers FC": "Randers",
    "Aarhus": "AGF",
    "Brondby": "Brøndby IF",
    "Lyngby": "Lyngby BK",
}
CHN_NAMES = {
    "Shanghai Shenhua FC": "Shanghai Shenhua",
    "Shandong Luneng": "Shandong Taishan",
    "Dalian Yifang F.C.": "Dalian Pro",
    "Shanghai Port": "Shanghai Port FC",
    "Shanghai SIPG": "Shanghai Port FC",
    "Henan": "Henan Jianye",
    "Henan Songshan Longmen": "Henan Jianye",
    "Zhejiang Professional FC": "Zhejiang Professional",
    "Zhejiang Greentown": "Zhejiang Professional",
    "Hangzhou Greentown": "Zhejiang Professional",
    "Guangzhou R&F": "Guangzhou City",
}


def quarters(text, score):
    if pd.isna(text):
        return None
    items = re.findall(
        r"'value':\s*(\d+)(?:\.0)?\s*,[^{}]*?'period':\s*(\d+)(?:\.0)?(?=[,}])",
        str(text),
    )
    if not items and "'period'" not in str(text):
        points = re.findall(r"'value':\s*(\d+)(?:\.0)?(?=\s*[,}])", str(text))
        items = [(point, str(i)) for i, point in enumerate(points, 1)]
    values = {int(period): int(points) for points, period in items}
    if (
        len(values) != len(items)
        or len(values) < 4
        or set(values) != set(range(1, len(values) + 1))
    ):
        return None
    return values if pd.notna(score) and sum(values.values()) == int(score) else None


def wnba():
    rows = []
    for year in range(2012, 2027):
        f = f"wnba_{year}.parquet"
        d = parquet(f)
        d = d[d.status_type_name.eq("STATUS_FINAL") & d.season_type.isin([2, 3])]
        for r in d.itertuples():
            home, away = (
                quarters(r.home_linescores, r.home_score),
                quarters(r.away_linescores, r.away_score),
            )
            if (
                not home
                or not away
                or home.keys() != away.keys()
                or r.home_score == r.away_score
            ):
                continue
            if r.home_display_name.startswith(
                "Team "
            ) or r.away_display_name.casefold().startswith("team "):
                continue
            a, b = [
                WNBA_NAMES.get(t, t) for t in (r.home_abbreviation, r.away_abbreviation)
            ]
            rows.append(
                {
                    "competition": WNBA,
                    "date": str(r.game_date),
                    "a": a,
                    "b": b,
                    "pf": int(r.home_score),
                    "pa": int(r.away_score),
                    "game_id": "espn:" + str(r.game_id),
                    "source": f,
                    "neutral": bool(r.neutral_site)
                    if pd.notna(r.neutral_site)
                    else False,
                    "q1_home": home[1],
                    "q1_away": away[1],
                    "ht_home": home[1] + home[2],
                    "ht_away": away[1] + away[2],
                    "reg_home": sum(home[i] for i in range(1, 5)),
                    "reg_away": sum(away[i] for i in range(1, 5)),
                }
            )
    return pd.DataFrame(rows).drop_duplicates("game_id")


def kbo():
    parts = []
    for f in ("kbo_schedule.xlsx", "kbo_postseason_schedule.xlsx"):
        d = pd.read_excel(io.BytesIO(get(f)))
        d = d[d.game_status.eq("final")].dropna(subset=["home_score", "away_score"])
        parts.append(
            pd.DataFrame(
                {
                    "competition": KBO,
                    "date": d.game_date,
                    "a": d.home_team.map(KBO_TEAMS),
                    "b": d.away_team.map(KBO_TEAMS),
                    "pf": d.home_score,
                    "pa": d.away_score,
                    "game_id": d.game_id,
                    "source": f,
                    "f5_home": d.home_first_5_runs,
                    "f5_away": d.away_first_5_runs,
                }
            )
        )
    old = csv("kbo_early.csv")
    old = old[
        old.Date.str[:4].isin(["2012", "2013", "2014"])
        & old["비고"].isin(["정규시즌", "준플레이오프", "플레이오프", "한국시리즈"])
    ]
    early = pd.DataFrame(
        {
            "competition": KBO,
            "date": old.Date.str[:10],
            "a": old["홈팀"].map(KBO_TEAMS),
            "b": old["원정팀"].map(KBO_TEAMS),
            "pf": old["홈팀점수"],
            "pa": old["원정팀점수"],
            "source": "kbo_early.csv",
        }
    ).dropna(subset=["a", "b", "pf", "pa"])
    early["game_id"] = [
        f"{d}:{a}:{b}:{r}"
        for r, (d, a, b) in zip(
            early.index,
            early[["date", "a", "b"]].itertuples(index=False, name=None),
            strict=True,
        )
    ]
    parts.append(early)
    raw = pd.concat(parts).drop_duplicates("game_id")
    other = {}
    for y in range(2021, 2027):
        capture = read_json(f"kbo_{y}.json")
        for r in capture["games"] if isinstance(capture, dict) else capture:
            if r.get(
                "isFinal", r.get("status", {}).get("abstractGameState") == "F"
            ) and not r.get("isPostseason"):
                other[r["gamePk"]] = tuple(
                    r["teams"][t]["score"] for t in ("home", "away")
                )
    flags = []
    for r in raw.itertuples():
        key = r.game_id
        flags.append(
            "NO_SECOND_ROW"
            if key not in other
            else "AGREES"
            if (r.pf, r.pa) == other[key]
            else "CONFLICT"
        )
    raw["crosscheck"] = flags
    conflicts = raw[raw.crosscheck.eq("CONFLICT")]
    conflicts.to_csv(HERE / "kbo_conflicts.csv", index=False)
    print("KBO score cross-check", Counter(flags), flush=True)
    return raw[raw.crosscheck.ne("CONFLICT")]


def soccer_frame(f, group, new=False):
    d = csv(f, on_bad_lines="skip")
    if new:
        date = d["date"]
        d = d.rename(
            columns={
                "home": "a",
                "away": "b",
                "ft_home": "pf",
                "ft_away": "pa",
                "home_corners": "corners_home",
                "away_corners": "corners_away",
            }
        )
    elif "HomeTeam" in d:
        date = pd.to_datetime(
            d["Date"], dayfirst=True, format="mixed", errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        d = d.rename(
            columns={
                "HomeTeam": "a",
                "AwayTeam": "b",
                "FTHG": "pf",
                "FTAG": "pa",
                "HTHG": "ht_home",
                "HTAG": "ht_away",
                "HC": "corners_home",
                "AC": "corners_away",
            }
        )
    else:
        date = pd.to_datetime(
            d["Date"], dayfirst=True, format="mixed", errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        d = d.rename(columns={"Home": "a", "Away": "b", "HG": "pf", "AG": "pa"})
    d = d.copy().assign(date=date, competition=group, source=f)
    cols = [
        "date",
        "competition",
        "a",
        "b",
        "pf",
        "pa",
        "ht_home",
        "ht_away",
        "corners_home",
        "corners_away",
        "source",
    ]
    d = d.reindex(columns=cols).dropna(subset=cols[:6])
    for c in ["a", "b"]:
        d[c] = (
            d[c]
            .str.strip()
            .replace({BEL: BEL_NAMES, CHN: CHN_NAMES, DEN: DEN_NAMES, FRA: {}}[group])
        )
    return d


def china_early(year):
    from lxml import html

    name = f"china_{year}.html"
    document = html.fromstring(get(name))
    text = document.xpath("//pre")[0].text_content()
    start = text.index("Round 1")
    text = text[start:].split("Final Table:")[0]
    end = text.rfind("Round 30")
    if end < 0:
        raise ValueError(f"No final round in {name}")
    rows = []
    day = None
    for line in text.splitlines():
        line = line.strip()
        q = re.fullmatch(r"(?:Round \d+\s+)?\[([A-Za-z]{3} \d{1,2})\]", line)
        if q:
            day = pd.to_datetime(f"{year} {q[1]}", format="%Y %b %d").strftime(
                "%Y-%m-%d"
            )
            continue
        m = re.fullmatch(r"(.+?)\s{2,}(\d+)-(\d+)\s+(.+?)", line)
        if m and day and "[" not in m[4]:
            aliases = {
                **CHN_NAMES,
                "Dalian Aerbin": "Dalian Pro",
                "Qingdao Jonoon": "Qingdao Hainiu",
                "Henan Construction": "Henan Jianye",
                "Jiangsu Sainty": "Jiangsu Suning",
                "Tianjin Teda": "Tianjin Jinmen Tiger",
                "Wuhan Zall": "Wuhan FC",
                "Guizhou Renhe": "Beijing Renhe",
                "Liaoning Whowin": "Liaoning",
            }
            rows.append(
                {
                    "competition": CHN,
                    "date": day,
                    "a": aliases.get(m[1], m[1]),
                    "b": aliases.get(m[4], m[4]),
                    "pf": int(m[2]),
                    "pa": int(m[3]),
                    "source": name,
                }
            )
    d = pd.DataFrame(rows)
    assert 220 <= len(d) <= 240 and d.a.nunique() == d.b.nunique() == 16, (
        name,
        len(d),
        d.a.nunique(),
        d.b.nunique(),
    )
    return d


def soccer():
    tables = []
    for group, path, second in [
        (
            BEL,
            [f"bel_{y % 100:02}{(y + 1) % 100:02}.csv" for y in range(2011, 2027)],
            "BEL_1_pro-league.csv",
        ),
        (DEN, ["DNK.csv"], "DEN_1_superliga.csv"),
        (CHN, ["CHN.csv"], "CHN_1_super-league.csv"),
    ]:
        d = pd.concat([soccer_frame(f, group) for f in path]).drop_duplicates(
            ["date", "a", "b"], keep=False
        )
        b = soccer_frame(second, group, True).drop_duplicates(
            ["date", "a", "b"], keep=False
        )
        k = ["date", "a", "b"]
        both = d.merge(b, on=k, suffixes=("", "_other"))
        conflict = both[both.pf.ne(both.pf_other) | both.pa.ne(both.pa_other)]
        # A conflict is admitted only after both published scores match the reviewed record.
        corrections = pd.read_csv(HERE / "score_corrections.csv")
        decisions = corrections[corrections.group.eq(group)].rename(
            columns={
                "archived_home": "pf_other",
                "archived_away": "pa_other",
                "accepted_home": "pf",
                "accepted_away": "pa",
            }
        )
        accepted = conflict.merge(
            decisions, on=[*k, "pf", "pa", "pf_other", "pa_other"]
        )
        keys = pd.MultiIndex.from_frame(
            conflict.loc[
                ~pd.MultiIndex.from_frame(conflict[k]).isin(
                    pd.MultiIndex.from_frame(accepted[k])
                ),
                k,
            ]
        )
        print(group, len(d), len(both), len(conflict))
        good = d.loc[~pd.MultiIndex.from_frame(d[k]).isin(keys)]
        tables.append(good)
        # Footballdata is the long archive. Admit distinct independently captured fixtures.
        if group != BEL:
            tables.append(
                b.loc[
                    ~pd.MultiIndex.from_frame(b[k]).isin(pd.MultiIndex.from_frame(d[k]))
                ]
            )
    france = soccer_frame("FRA_3_ligue-3.csv", FRA, True).drop_duplicates(
        ["date", "a", "b"], keep=False
    )
    d = pd.concat([*tables, china_early(2012), china_early(2013), france])
    d["game_id"] = [
        f"soc:{date}:{a}:{b}"
        for date, a, b in d[["date", "a", "b"]].itertuples(index=False, name=None)
    ]
    return d


def test_innings():
    import json

    rows = []
    with ZipFile(io.BytesIO(get("tests.zip"))) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            match = json.loads(archive.read(name))
            info = match["info"]
            if (
                not info["dates"]
                or info.get("match_type") != "Test"
                or info.get("gender") != "male"
            ):
                continue
            first, last = info["dates"][0], info["dates"][-1]
            if first < START or last > END:
                continue
            for innings in match["innings"][:2]:
                overs = innings["overs"]
                if len(overs) < 5 or innings.get("super_over"):
                    continue
                bats = innings["team"]
                bowl = next(t for t in info["teams"] if t != bats)
                runs = [sum(v["runs"]["total"] for v in o["deliveries"]) for o in overs]
                penalties = innings.get("penalty_runs", {})
                if penalties:
                    continue
                # Exclude forfeits and unfinished first innings. A declaration is a complete innings.
                wickets = sum(
                    w["kind"] not in ("retired hurt",)
                    for o in overs
                    for v in o["deliveries"]
                    for w in v.get("wickets", [])
                )
                if not innings.get("declared", False) and wickets < 10:
                    continue
                rows.append(
                    {
                        "competition": "Cricket/Men's Test",
                        "date": first,
                        "available": last,
                        "a": bats,
                        "b": bowl,
                        "five": sum(runs[:5]),
                        "total": sum(runs),
                        "game_id": name[:-5],
                    }
                )
    return pd.DataFrame(rows)


def main():
    summary = []
    for name, result in [
        ("wnba", wnba()),
        ("kbo", kbo()),
        ("soccer", soccer()),
        ("test", test_innings()),
    ]:
        d = (
            result.dropna(subset=["a", "b", "game_id"])
            .query("@START <= date <= @END and a != b")
            .copy()
        )
        d = d.sort_values(["date", "game_id", "a"])
        d.to_parquet(PRIVATE / f"{name}.parquet", index=False)
        for group, g in d.groupby("competition"):
            summary.append(
                {
                    "dataset": name,
                    "group": group,
                    "rows": len(g),
                    "first": g.date.min(),
                    "last": g.date.max(),
                    "years": " ".join(sorted(set(g.date.str[:4]))),
                    "half": g.ht_home.notna().sum() if "ht_home" in g else 0,
                    "corners": g.corners_home.notna().sum()
                    if "corners_home" in g
                    else 0,
                }
            )
    report = pd.DataFrame(summary)
    report.to_csv(HERE / "normalized.csv", index=False)
    print(report.to_string(index=False))


if __name__ == "__main__":
    main()
