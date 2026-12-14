"""Cross-provider audits using exact player identifiers and season definitions."""

import io
import json
import sys

import pandas as pd

from . import YEARS, cached, download, save
from .align import read


def keys():
    for k in "0123456789abcdef":
        yield f"https://raw.githubusercontent.com/chadwickbureau/register/master/data/people-{k}.csv"


def stats(y, group):
    return f"https://statsapi.mlb.com/api/v1/stats?stats=season&group={group}&sportIds=1&season={y}&gameType=R&playerPool=ALL&limit=5000"


def register():
    d = pd.concat(
        [
            pd.read_csv(
                io.BytesIO(cached(u)),
                usecols=["key_mlbam", "key_retro"],
                dtype={"key_mlbam": "Int64"},
            ).dropna()
            for u in keys()
        ]
    ).drop_duplicates()
    d = d[~(d.key_mlbam.duplicated(False) | d.key_retro.duplicated(False))]
    return d.set_index("key_retro").key_mlbam


def official(group):
    for year in YEARS:
        url = stats(year, group)
        m = json.loads(cached(url))["stats"][0]
        assert len(m["splits"]) == m["totalSplits"]
        for v in m["splits"]:
            assert int(v["season"]) == year
            yield dict(
                year=year,
                pid=v["player"]["id"],
                name=v["player"]["fullName"],
                source=url,
                **v["stat"],
            )


def audit(group, ref, reg, write):
    hit = group == "hitting"
    columns = {
        "double": "doubles",
        "triple": "triples",
        "hr": "homeRuns",
        "walk": "baseOnBalls",
        "k": "strikeOuts",
        "hits": "hits",
    }
    if hit:
        columns.update(
            pa="plateAppearances",
            ab="atBats",
            bases="totalBases",
            hbp="hitByPitch",
            sh="sacBunts",
            sf="sacFlies",
            gdp="groundIntoDoublePlay",
            rbi="rbi",
        )
        who = "batter"
        d = read("batting_checked")
    else:
        columns.update(pa="battersFaced", outs="outs", hbp="hitBatsmen")
        who = "pitcher"
        d = read("pitching_checked")
        d["hits"] = d.single + d.double + d.triple + d.hr
    r = (
        d.merge(reg, on="gid", validate="m:1")
        .groupby(["year", who])[list(columns)]
        .sum()
        .reset_index()
    )
    r["pid"] = r[who].map(ref)
    print(group, len(r), "missing ID", r.pid.isna().sum())
    if write:
        save(group + "_unmapped", r[r.pid.isna()], True)
    o = pd.DataFrame(official(group))
    if write:
        save(group + "_official", o, True)
    q = r.dropna(subset="pid").merge(
        o,
        how="outer",
        on=["year", "pid"],
        validate="1:1",
        indicator=True,
        suffixes=("", "_official"),
    )
    rows = []
    for c, source in columns.items():
        if c == source:
            source += "_official"
        v = q[q._merge == "both"]
        delta = v[c] - v[source]
        assert delta.notna().all()
        for year, z in v.groupby("year"):
            diff = delta.loc[z.index]
            rows.append(
                {
                    "group": group,
                    "year": year,
                    "metric": c,
                    "compared": len(z),
                    "equal": diff.eq(0).sum(),
                    "absolute_error": diff.abs().sum(),
                }
            )
        q["diff_" + c] = q[c] - q[source]
    s = pd.DataFrame(rows)
    print(
        s.groupby("metric")
        .sum(numeric_only=True)[["compared", "equal", "absolute_error"]]
        .T.to_string()
    )
    print(q._merge.value_counts().to_dict())
    checks = q.filter(regex="^diff_")
    q["agreed"] = checks.eq(0).all(axis=1) & q._merge.eq("both")
    exceptions = q[~q.agreed]
    print(exceptions[["year", "pid", "name", who, "pa", "_merge"]].head(4))
    leaders = []
    for label in (
        [
            "homeRuns",
            "hits",
            "rbi",
            "totalBases",
            "baseOnBalls",
            "doubles",
            "triples",
            "stolenBases",
            "runs",
        ]
        if hit
        else ["strikeOuts", "wins", "saves", "outs", "completeGames", "shutouts"]
    ):
        col = label + "_official" if label in columns else label
        x = q[q[col].eq(q.groupby("year")[col].transform("max"))]
        key = {v: k for k, v in columns.items()}.get(label)
        for i, b in x.iterrows():
            leaders.append(
                {
                    "year": b.year,
                    "group": group,
                    "metric": label,
                    "player_id": b.pid,
                    "name": b["name"],
                    "value": b[col],
                    "reconstructed": b[key] if key else None,
                    "source": b.source,
                }
            )
    if write:
        save(group + "_audit", q, True)
        save(group + "_exceptions", exceptions, True)
    return s, pd.DataFrame(leaders)


def umpires(ref, j, write):
    positions = {
        "umphome": "Home Plate",
        "ump1b": "First Base",
        "ump2b": "Second Base",
        "ump3b": "Third Base",
        "umplf": "Left Field",
        "umprf": "Right Field",
    }
    m = (
        read("games_checked")[["gid", *positions]]
        .melt(id_vars="gid", var_name="role", value_name="retro_id")
        .dropna()
    )
    m.role = m.role.map(positions)
    m = m.merge(j[["gid", "game", "season"]], on="gid", validate="m:1")
    m["mapped"] = m.retro_id.map(ref)
    o = read("officials")
    q = m.merge(
        o[o.game.isin(j.game)],
        on=["game", "role"],
        how="outer",
        validate="1:1",
        indicator=True,
    )
    q["agreed"] = q.mapped.eq(q.pid).fillna(False)
    print("umpires", len(q), q.agreed.sum(), q.mapped.notna().sum())
    if write:
        save("crew_comparison", q, True)
        save(
            "crew_checks",
            q.groupby(["season", "role"], dropna=False)
            .agg(
                rows=("game", "size"),
                identified=("mapped", "count"),
                agreed=("agreed", "sum"),
            )
            .reset_index(),
        )
        save(
            "crew_history",
            o.merge(
                read("mlb")[
                    ["game", "day", "home", "away", "venue", "phase", "source"]
                ],
                on="game",
                validate="m:1",
            ).sort_values(["pid", "day", "game"]),
            True,
        )


def main():
    if "--download" in sys.argv:
        download(
            [*keys(), *(stats(y, g) for y in YEARS for g in ["hitting", "pitching"])]
        )
    write = "--write" in sys.argv
    ref = register()
    j = read("linked_final")
    reg = j[j.phase == "R"][["gid", "season"]].rename(columns={"season": "year"})
    a, l = zip(*(audit(g, ref, reg, write) for g in ["hitting", "pitching"]))
    umpires(ref, j, write)
    if write:
        save("player_checks", pd.concat(a))
        save("leaders", pd.concat(l))


if __name__ == "__main__":
    main()
