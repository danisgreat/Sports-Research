"""Fourth-pass calendar register. Never infer a full schedule from a single fixture."""

import json
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
from bs4 import BeautifulSoup

from ..completion.scores import valid_sets
from . import PREV, YEARS, alternates, cached, draws, fixtures, regional, save

MODULE = Path(__file__).parent
SPORTS = {
    "A": "Australian rules",
    "R": "Rugby league",
    "F": "American football",
    "C": "Cricket",
    "S": "Soccer",
    "T": "Tennis",
}
KEY = ["sport", "rank", "year"]


def inputs(name):
    q = pd.read_csv(MODULE / (name + ".csv"), keep_default_na=False)
    q["sport"] = q.pop("code").map(SPORTS)
    if q.sport.isna().any() or not all(
        urlsplit(u).scheme == "https" and urlsplit(u).hostname
        for line in q.urls
        for u in line.split()
    ):
        raise ValueError("evidence")
    return q


def reviewed(old):
    r = inputs("reviewed")
    r["year"] = pd.to_datetime(r.date).dt.year
    r = r.merge(old[KEY + ["competition"]], on=KEY, validate="m:1", how="left").rename(
        columns={"competition": "league"}
    )
    r["feed"] = "reviewed"
    r["source"] = r.urls.str.split().str[0]
    r["reference"] = r.urls.map(lambda x: " ".join(x.split()[1:]))
    r["lineage"] = "direct"
    r.loc[
        (r.sport == "Australian rules") & r["rank"].isin([12, 13]) & (r.year < 2021),
        "lineage",
    ] = "predecessor"
    r.loc[(r.sport == "Rugby league") & (r["rank"] == 10), "league"] = "Elite 1"
    for i, g in r[r.sport == "Tennis"].iterrows():
        league, sets = {
            17: ("w100-charleston", [[6, 2], [7, 6]]),
            18: ("w60-andrezieux", [[3, 6], [6, 2], [6, 1]]),
            20: ("m15-manacor", [[7, 6], [6, 4]]),
        }[g["rank"]]
        if not valid_sets(sets, (g.score_a, g.score_b)):
            raise ValueError("tennis")
        r.loc[i, ["league", "phase", "score_basis", "periods", "stage"]] = [
            league,
            "main_draw",
            "sets",
            json.dumps(sets),
            "F",
        ]
    return r.drop(columns=["year", "urls"])


def ladder(d):
    for y in YEARS:
        url = fixtures.sydney_url(y)
        t = BeautifulSoup(cached(url), "html.parser")
        q = d[
            (d.year == y) & (d.feed == "elite_to_grassroots") & (d.phase == "regular")
        ]
        for tr in t.select("tr")[1:]:
            vs = [
                " ".join(c.get_text(" ", strip=True).split()) for c in tr.select("td")
            ]
            if len(vs) != 10 or not vs[2].isdigit():
                continue
            club = vs[1]
            if club == "Total":
                continue
            a = q[q.a == club]
            b = q[q.b == club]
            attack = list(a.score_a) + list(b.score_b)
            defense = list(a.score_b) + list(b.score_a)
            draws = list(a.score_basis == "abandoned_draw") + list(
                b.score_basis == "abandoned_draw"
            )
            results = [
                0 if draw else x - z for x, z, draw in zip(attack, defense, draws)
            ]
            totals = [
                len(attack),
                sum(x > 0 for x in results),
                sum(x < 0 for x in results),
                results.count(0),
                sum(attack),
                sum(defense),
            ]
            expected = list(map(int, vs[2:8]))
            yield {
                "year": y,
                "club": club,
                "source": url,
                "observed": totals,
                "published": expected,
                "agrees": totals == expected,
            }


def decide(old, d, alt, exc):
    if old.duplicated(KEY).any() or len(old) != 1400 or exc.duplicated(KEY).any():
        raise ValueError("calendar")
    counts = d.groupby(KEY).size().rename("new_samples")
    q = old.merge(counts, on=KEY, how="left", validate="1:1").merge(
        exc, on=KEY, how="left", validate="1:1"
    )
    q.new_samples = q.new_samples.fillna(0).astype(int)
    q["now_dated"] = q.dated | (q.new_samples > 0)
    q["previous_status"] = q.current_status
    q["status_now"] = q.classification.fillna(q.current_status)
    q.loc[q.new_samples > 0, "status_now"] = "dated_partial"
    if (
        q.new_samples.sum() != len(d)
        or q.classification.count() != len(exc)
        or (q.now_dated & q.classification.notna()).any()
    ):
        raise ValueError("unmatched or conflicting evidence")
    q["still_unresolved"] = ~q.now_dated & q.status_now.isin(
        ["unlinked", "week_only", "annual_only", "alternate_only"]
    )
    q["candidate"] = ""
    q["candidate_samples"] = 0
    for (sport, y), g in q[
        ~q.now_dated & ~q.still_unresolved & ~q.substitute_evidence
    ].groupby(["sport", "year"]):
        choices = (
            alt[(alt.sport == sport) & (alt.year == y)]
            .groupby("league")
            .size()
            .sort_values(ascending=False, kind="stable")
        )
        for i, (league, n) in zip(g.sort_values("rank").index, choices.items()):
            q.loc[i, ["candidate", "candidate_samples"]] = [league, n]
    q["action_now"] = (
        "verify full schedule and period, player, staff, venue and report coverage"
    )
    q.loc[~q.now_dated, "action_now"] = "identify and rank an active replacement"
    q.loc[(q.substitute_evidence | q.candidate.ne("")) & ~q.now_dated, "action_now"] = (
        "verify candidate ranking and schedule"
    )
    q.loc[q.still_unresolved, "action_now"] = (
        "seek dated results or definitive edition evidence"
    )
    return q


def validate(d):
    if (
        d[["sport", "league", "a", "b", "date", "source"]].isna().any().any()
        or (d.a == d.b).any()
        or d[["score_a", "score_b"]].lt(0).any().any()
        or not d.year.isin(YEARS).all()
    ):
        raise ValueError("invalid data")
    keys = ["sport", "league", "date", "a", "b"]
    if d.duplicated(keys).any():
        raise ValueError(d[d.duplicated(keys)].to_string())
    for r in d[d.periods.ne("")].itertuples():
        vs = json.loads(r.periods)
        if r.sport == "Tennis":
            if not valid_sets(vs, (r.score_a, r.score_b)):
                raise ValueError("sets")
        elif tuple(map(sum, zip(*vs))) != (r.score_a, r.score_b):
            raise ValueError("periods")


def build(write=False):
    old = pd.read_csv(PREV / "coverage.csv", keep_default_na=False)
    pending = pd.read_csv(PREV / "unresolved.csv")
    exc = inputs("decisions")
    exc["year"] = exc.pop("years").str.split(",")
    exc = exc.explode("year").astype({"year": int})
    issues = []
    players = []
    d = pd.concat(
        [
            reviewed(old),
            pd.DataFrame(fixtures.collect(issues)),
            pd.DataFrame(regional.youth(issues)),
            pd.DataFrame(regional.oceania()),
            pd.DataFrame(regional.nsw(players, issues)),
            pd.DataFrame(draws.collect()),
        ],
        ignore_index=True,
    )
    alt = pd.DataFrame(alternates.collect())
    for data in (d, alt):
        data["year"] = pd.to_datetime(data.date).dt.year
        data["score_basis"] = data.score_basis.fillna("final")
        data["periods"] = data.periods.fillna("")
        validate(data)
    q = decide(old, d, alt, exc)
    check = pd.DataFrame(ladder(d))
    print(len(d), len(alt), len(players), len(check), check.agrees.sum())
    print(check[~check.agrees].drop(columns="source").head(10).to_string(index=False))
    print(
        "gained",
        sum(q.now_dated & ~q.dated),
        "exceptions",
        len(exc),
        "candidates",
        sum(q.candidate.ne("")),
    )
    print(q[~q.now_dated].status_now.value_counts())
    remain = (
        pending[KEY]
        .merge(q, on=KEY)
        .query("not now_dated and classification.isna()", engine="python")
    )
    print(remain[KEY + ["status_now"]].to_string(index=False))
    if write:
        if not q.still_unresolved.sum() == len(remain):
            raise ValueError("status")
        save("samples", d, True)
        save("candidates", alt, True)
        save("nsw_players", pd.DataFrame(players), True)
        save("sydney_ladders", check)
        save("coverage", q)
        save("unresolved", remain)
        save("remaining", q[~q.now_dated])
        save("editions", exc)
        save("excluded_originals", pd.DataFrame(issues, columns=["year", "original"]))
        save(
            "dated_evidence",
            d.groupby(KEY + ["league", "feed", "source"])
            .size()
            .reset_index(name="games"),
        )
        save(
            "candidate_evidence",
            alt.groupby(["sport", "league", "year", "source"])
            .size()
            .reset_index(name="games"),
        )
        save(
            "progress",
            q.assign(
                added=q.now_dated & ~q.dated,
                excluded=q.classification.notna(),
                candidate_added=q.candidate.ne(""),
            )
            .groupby("sport")[
                [
                    "dated",
                    "added",
                    "now_dated",
                    "excluded",
                    "still_unresolved",
                    "candidate_added",
                ]
            ]
            .sum()
            .reset_index(),
        )
    return d, alt, q


if __name__ == "__main__":
    import sys

    build("--write" in sys.argv)
