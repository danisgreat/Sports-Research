"""Calendar register for source-specific samples, not a unique game total."""

import json

import pandas as pd

from . import BASE, OUT, save
from .crosscheck import compare, record

KEY = ["sport", "rank", "year"]
STAGES = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"]
CANCELLED = {
    (
        "American football",
        3,
    ): "https://static.cfl.ca/wp-content/uploads/2025-CFL-Guide-Final.pdf#page=195",
    ("Ice hockey", 2): "https://www.iihf.com/medalists",
    **{
        ("Baseball", r): "https://www.milb.com/news/2020-season-cancellation"
        for r in [5, 17, 18]
    },
}


def read(n):
    return pd.read_csv(BASE / (n + ".csv.gz"), low_memory=False, dtype={"event": str})


def normalized(t):
    t = t.copy()
    # The 2019/20 promotion playoff and Turkish run-in were played after June.
    for url, old, new in [
        ("braz2020", r"^2020-0[12]-", "2021"),
        ("eng2020", r"^2019-0[78]-", "2020"),
        ("tur2020", r"^2019-07-", "2020"),
    ]:
        fix = t.source.str.contains(url) & t.date.str.match(old)
        t.loc[fix, "date"] = new + t.loc[fix, "date"].str[4:]
    t["year"] = t.date.str[:4].astype(int)
    t["substitute"] = t.substitute.eq(True)
    t["phase"] = t.phase.fillna("")
    t.loc[(t.feed == "npb_games") & t.a.isin(["CL", "PL"]), "phase"] = "all_star"
    t.loc[t.feed == "rlp", "league"] = "RLP " + t.loc[t.feed == "rlp", "rank"].astype(
        str
    )
    t.loc[t.feed == "columns", "feed"] = "rugby"
    t.loc[t.feed == "early", "feed"] = "cricket_cards"
    t.loc[t.feed == "soccer", "feed"] = "football"
    t.loc[t.feed == "section", "feed"] = "clubs"
    t.loc[t.feed == "stamps", "feed"] = "gridiron"
    t.loc[t.feed == "npb_games", ["a", "b"]] = t.loc[
        t.feed == "npb_games", ["a", "b"]
    ].replace({"Bs": "B"})
    t["a"] = t.a.str.strip()
    t["b"] = t.b.str.strip()
    return t


def eur_ok(detail, x, y):
    try:
        sides = json.loads(detail)
        return len(sides) == 2 and all(
            sum(p["partials" + str(k)] for k in range(1, 5))
            + sum((p.get("extraPeriods") or {}).values())
            == score
            for p, score in zip(sides, [x, y], strict=True)
        )
    except (ValueError, KeyError, TypeError):
        return False


def scoring_ok(detail, x, y):
    try:
        q = json.loads(detail)
        return len(q) == 2 and all(
            isinstance(p, list) and sum(int(e["value"]) for e in p) == score
            for p, score in zip(q, [x, y], strict=True)
        )
    except (ValueError, KeyError, TypeError):
        return False


def clean():
    t = pd.concat([read(n).assign(stage=n) for n in STAGES], ignore_index=True)
    t["reason"] = ""

    def hold(mask, reason):
        t.loc[mask & t.reason.eq(""), "reason"] = reason

    hold(t.feed.eq("baseball"), "use official date and game ID in classic")
    hold(
        t.feed.eq("finals") & t["rank"].eq(3),
        "replaced by complete Korean Series parsing",
    )
    hold(
        t.feed.eq("clubs") & t.a.str.startswith("Ferris"),
        "multi-season redirect, replaced by section",
    )
    hold(
        t.feed.eq("clubs") & t.a.str.startswith("Lindsey") & t.year.eq(2020),
        "spring season date differs from season year",
    )
    hold(
        t.feed.eq("football") & t["rank"].isin([11, 17]),
        "scorer annotation parser superseded",
    )
    t = normalized(t)
    hold(t.phase.str.contains("League 1 Cup", case=False), "different cup")
    hold(
        t.feed.eq("aus") & (t.a.isin(["SANFL", "WAFL"]) | t.b.isin(["SANFL", "WAFL"])),
        "interstate representative",
    )
    hold(
        t.sport.isin(["Rugby league", "Rugby union"]) & (t.score_a + t.score_b).eq(0),
        "zero-score or cancelled",
    )
    invalid = r"[\[\]" + "\ufffd" + "]"
    hold(
        t.a.eq(t.b)
        | t.a.isna()
        | t.b.isna()
        | t.a.str.contains(invalid)
        | t.b.str.contains(invalid),
        "invalid or annotated side",
    )
    hold(
        t.feed.eq("football")
        & (t.a.str.contains(r"\s{2,}") | t.b.str.contains(r"\s{2,}")),
        "ambiguous side",
    )
    hold(
        t.feed.eq("tennis") & t.league.str.contains(r"\bNextGen\b") & (t.year < 2017),
        "tournament mismatch",
    )
    e = t[t.feed == "euro"]
    hold(
        t.index.isin(
            [
                g.Index
                for g in e.itertuples()
                if not eur_ok(g.detail, g.score_a, g.score_b)
            ]
        ),
        "period totals",
    )
    t["scoring_log_ok"] = False
    u = t[t.feed == "rugby"]
    t.loc[u.index, "scoring_log_ok"] = [
        scoring_ok(g.detail, g.score_a, g.score_b) for g in u.itertuples()
    ]
    ids = t[t.reason.eq("") & t.event.notna()].copy()
    ids["priority"] = ids["rank"].eq(6).astype(int)
    ids = ids.sort_values("priority", ascending=False, kind="stable")
    for _, group in ids[ids.duplicated(["feed", "event"], keep=False)].groupby(
        ["feed", "event"]
    ):
        if len(group.drop_duplicates(["date", "score_a", "score_b"])) > 1:
            hold(t.index.isin(group.index), "conflicting event ID")
        else:
            hold(t.index.isin(group.index[1:]), "repeated event ID")
    # Same feed, exact side, league and date. Keep distinct baseball doubleheaders.
    q = t[t.reason.eq("") & ~t.sport.isin(["Baseball", "Tennis"])].copy()
    both = pd.concat(
        [q[["feed", "league", "date"]].assign(side=q[k]) for k in ["a", "b"]]
    )
    hold(t.index.isin(both[both.duplicated(keep=False)].index), "ambiguous team date")
    hold(
        t.sport.eq("Tennis") & t.duplicated(["sport", "date", "a", "b"], keep=False),
        "repeated player pair",
    )
    pairs = compare(t[t.reason == ""])
    conflicts = pairs[~pairs.scores_agree]
    hold(
        t.index.isin(conflicts.ix_x) | t.index.isin(conflicts.ix_y),
        "two-source score disagreement",
    )
    return t[t.reason == ""].copy(), t[t.reason != ""].copy(), pairs


def summarise(t):
    scope = pd.read_csv(OUT / "scope.csv")
    t = t.copy()
    t["series"] = t.feed + " / " + t.league
    counts = (
        t.groupby([*KEY, "substitute", "series"])
        .size()
        .rename("observations")
        .reset_index()
    )

    def samples(alt):
        c = counts[counts.substitute == alt]
        label = "alt" if alt else "direct"
        rows = []
        for k, g in c.groupby(KEY):
            rows.append(
                dict(zip(KEY, k, strict=True))
                | {
                    label + "_sample_max": int(g.observations.max()),
                    label + "_feeds": " | ".join(
                        f"{v.series} ({v.observations})" for v in g.itertuples()
                    ),
                }
            )
        return pd.DataFrame(rows)

    x = scope.merge(samples(False), how="left", on=KEY, validate="1:1").merge(
        samples(True), how="left", on=KEY, validate="1:1"
    )
    for k in ("alt_sample_max", "direct_sample_max"):
        x[k] = x[k].fillna(0).astype(int)
    x["updated_status"] = x.status
    x.loc[(x.alt_sample_max > 0) & x.status.eq("unlinked"), "updated_status"] = (
        "alternate_only"
    )
    x["annual_result_only"] = 0
    d = read("doubles_finals")
    for y, g in d.groupby("year"):
        m = x.sport.eq("Tennis") & x["rank"].eq(16) & x.year.eq(y)
        x.loc[m, "annual_result_only"] = len(g)
        x.loc[m & x.status.eq("unlinked"), "updated_status"] = "annual_only"
    x.loc[x.direct_sample_max > 0, "updated_status"] = "dated_fixtures"
    x["cancellation_reference"] = ""
    for (s, r), url in CANCELLED.items():
        m = (
            x.sport.eq(s)
            & x["rank"].eq(r)
            & x.year.eq(2020)
            & x.updated_status.ne("dated_fixtures")
        )
        x.loc[m, "cancellation_reference"] = url
        x.loc[m, "updated_status"] = "cancelled"
    x["newly_dated"] = x.updated_status.eq("dated_fixtures") & x.status.ne(
        "dated_fixtures"
    )
    if (
        len(x) != 1400
        or x.complete_schedule_verified.any()
        or len(counts.merge(x, on=KEY)) != len(counts)
    ):
        raise ValueError("register scope")
    return x, counts


def main():
    t, q, pairs = clean()
    x, c = summarise(t)
    record(pairs)
    print(len(t), len(q), x.updated_status.value_counts(), flush=True)
    print(x.groupby("sport").newly_dated.sum())
    save("samples", t, True)
    save("excluded_rows", q, True)
    save(
        "dispositions",
        q.groupby(["stage", "feed", "reason"]).size().rename("rows").reset_index(),
    )
    save("coverage", x)
    save("remaining", x[x.updated_status.ne("dated_fixtures")])
    save("samples_by_series", c)
    save(
        "by_sport",
        pd.crosstab(x.sport, x.updated_status)
        .join(x.groupby("sport").newly_dated.sum())
        .reset_index(),
    )
    t["has_lineup"] = t.lineup.notna() & ~t.lineup.isin(["null", "[null, null]", "{}"])
    t["has_official"] = t.officials.notna() & ~t.officials.isin(["null", "{}"])
    stats = (
        t.groupby([*KEY, "feed", "league", "phase"], dropna=False)
        .agg(
            samples=("source", "size"),
            venues=("venue", "count"),
            officials=("has_official", "sum"),
            lineups=("has_lineup", "sum"),
            matched_scoring_logs=("scoring_log_ok", "sum"),
            reports_linked=("report_link", "count"),
            mean_total=("score_a", "mean"),
            side_b_mean=("score_b", "mean"),
        )
        .reset_index()
    )
    stats["mean_total"] += stats.pop("side_b_mean")
    save("annual", stats)


if __name__ == "__main__":
    main()
