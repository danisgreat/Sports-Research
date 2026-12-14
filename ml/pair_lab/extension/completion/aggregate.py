"""Build immutable candidate samples and preserve individual feed identities."""

from pathlib import Path

import pandas as pd

from . import BASE, YEARS, cached, save, series
from . import sources as src
from . import supplement as sup
from .footy import fixtures, venues
from .match import top_league, treize, union_games
from .regional import parse_region, spring
from .scores import observations


def tasks():
    yield observations, series.files()
    yield (
        parse_region,
        (
            t
            for t in [*sup.regional(), *sup.extra()]
            if (t[0], t[1])
            in {
                ("American football", 16),
                ("American football", 17),
                ("Rugby union", 19),
                ("Rugby union", 20),
                ("Rugby league", 20),
                ("Baseball", 6),
            }
        ),
    )
    yield spring, (t for t in sup.extra() if t[1] == 15)
    yield (
        union_games,
        [
            *src.union(),
            *((k, y, u) for sp, k, y, u in sup.extra() if sp == "Rugby union"),
        ],
    )
    yield treize, (t for t in src.foreign() if t[0].startswith("Elite"))


def gather(parts):
    for fn, tasks in parts:
        for *args, url in tasks:
            blob = cached(url)
            if not blob:
                continue
            for d in fn(blob, *args):
                if int(d["date"][:4]) in YEARS:
                    yield dict(d, source=url, feed=fn.__name__)


def read(name):
    return pd.read_csv(
        BASE / (name + ".csv.gz"), low_memory=False, keep_default_na=False
    )


def prepare():
    if not (BASE / "japan.csv.gz").exists():
        save("japan", pd.DataFrame(top_league()), True)
    if not (BASE / "footy.csv.gz").exists():
        save("footy", pd.DataFrame(gather([(fixtures, venues())])), True)
    t = pd.DataFrame(gather(tasks()))
    print(t.groupby(["sport", "feed"]).size(), flush=True)
    save("candidates", t, True)


def select(d):
    d = d.copy()
    d["year"] = pd.to_datetime(d.date, format="%Y-%m-%d").dt.year
    d["phase"] = d.phase.replace("", "unclassified")
    d["score_basis"] = d.score_basis.replace("", "final")
    d["reason"] = ""
    for name in ("a", "b"):
        d[name] = d[name].str.strip()
        d.loc[
            d[name]
            .str.lower()
            .isin(["", "tbd", "tba", "bye", "unknown", "-", "winner", "loser"]),
            "reason",
        ] = "missing side"
    d.loc[
        (d.a == d.b)
        | (
            (d.score_a == 0)
            & (d.score_b == 0)
            & ~d.sport.isin(["Ice hockey", "Soccer"])
        ),
        "reason",
    ] = "check participants or score"
    d["pair"] = [tuple(sorted((a, b))) for a, b in zip(d.a, d.b)]
    cols = ["sport", "rank", "league", "feed", "date", "pair"]
    d["instance"] = ""
    if "game_key" in d:
        cuba = d.feed.eq("beisbolencuba")
        valid = (
            cuba & d.game_key.ne("") & ~d.duplicated(["source", "game_key"], keep=False)
        )
        d.loc[valid, "instance"] = d.loc[valid, "reference"]
        d.loc[cuba & ~valid, "reason"] = "review game link"
    if "start_utc" in d:
        # Back-to-back North American evening games may share a UTC day.
        z = d[
            d.sport.eq("Ice hockey")
            & d.feed.eq("observations")
            & d.duplicated(cols, keep=False)
        ]
        for _, group in z.groupby(cols):
            if (
                len(group) != 2
                or not group.start_utc.str.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d").all()
            ):
                continue
            tm = group.start_utc.map(lambda v: 60 * int(v[:2]) + int(v[-2:]))
            if tm.max() - tm.min() >= 16 * 60:
                d.loc[group.index, "instance"] = group.start_utc
    cols.append("instance")
    d.loc[d.duplicated(cols + ["a", "score_a", "score_b"]), "reason"] = "repeat"
    idx = d[d.reason == ""]
    d.loc[idx[idx.duplicated(cols, keep=False)].index, "reason"] = (
        "conflicting score or order"
    )
    return d.drop(columns=["pair", "instance"])


def all_data():
    from datetime import date

    from .cuba import games as cuban
    from .elf import elf
    from .hockey import fixtures as womens
    from .match import japan_info
    from .russia import games as russian
    from .xleague import archive as xleague

    reviewed = pd.read_csv(
        Path(__file__).with_name("reviewed.csv"), keep_default_na=False
    )
    reviewed["feed"] = "reviewed"
    reviewed.loc[reviewed.sport == "Cricket", "score_basis"] = "innings_runs"
    d = select(
        pd.concat(
            [
                read("candidates"),
                read("japan"),
                read("footy_verified"),
                pd.DataFrame(russian()),
                pd.DataFrame(xleague()),
                pd.DataFrame(cuban()),
                pd.DataFrame(elf()),
                pd.DataFrame(womens()),
                reviewed,
            ],
            ignore_index=True,
        ).fillna("")
    )
    for field in ["detail_match", "scoring_log_ok"]:
        d[field] = d[field].astype(str)
    for g in d[(d.feed == "top_league") & d.detail_match.eq("False")].itertuples():
        more = japan_info(
            cached(g.reference),
            date.fromisoformat(g.date),
            g.a,
            g.b,
            g.score_a,
            g.score_b,
            extended=True,
        )
        if more:
            for k, v in more.items():
                d.at[g.Index, k] = str(v) if v is not None else ""
            d.at[g.Index, "detail_match"] = "True"
    d.loc[
        (d.league == "Rugby Europe Championship")
        & ~(
            d.a.isin(["Portugal", "Russia", "Georgia", "Germany", "Spain", "Romania"])
            & d.b.isin(["Portugal", "Russia", "Georgia", "Germany", "Spain", "Romania"])
        ),
        "reason",
    ] = "outside division 1A"
    d.loc[(d.league == "Top League") & (d.feed == "union_games"), "reason"] = (
        "secondary only"
    )
    d.loc[(d.league == "ELF") & (d.feed == "reviewed"), "reason"] = "secondary only"
    pair = d[
        d.feed.eq("xleague")
        & d.reference.str.endswith("_157.pdf")
        & d.date.eq("2019-11-30")
    ]
    if len(pair) == 2:
        u, v = pair.itertuples()
        if (u.a, u.b, u.score_a, u.score_b) == (v.b, v.a, v.score_b, v.score_a):
            d.at[u.Index, "reason"] = ""
            d.at[v.Index, "reason"] = "reverse listing of game 157"
    d.loc[
        (d.league == "Russian Rugby Championship") & (d.feed == "parse_region"),
        "reason",
    ] = "secondary only"
    d.loc[
        (d.sport == "Tennis") & (d["rank"].isin([19, 20])) & (d.year < 2019), "reason"
    ] = "unverified historical prize category"
    d.loc[
        (d.sport == "Australian rules")
        & d.duplicated("reference", keep=False)
        & d.reference.ne(""),
        "reason",
    ] = "check duplicate event ID"
    return d


if __name__ == "__main__":
    prepare()
