"""Compare known league pairs by exact date and unordered sides after explicit aliases."""

import pandas as pd

from . import save

ALIASES = {
    "Soccer": {
        "Consadole Sapporo": "Hokkaido Consadole Sapporo",
        "Athletico/PR": "Athletico Paranaense",
        "Atlético/MG": "Atlético Mineiro",
        "Atlético/GO": "Atlético Goianiense",
        "Gręmio": "Grêmio Porto Alegre",
        "Săo Paulo": "São Paulo FC",
        "Bragantino": "Red Bull Bragantino",
        "Santos": "Santos FC",
        "Avaí": "Avaí SC",
        **{
            v[:-3]: v
            for v in [
                "Bahia BA",
                "Botafogo RJ",
                "CSA AL",
                "Ceará CE",
                "Corinthians SP",
                "Coritiba PR",
                "Flamengo RJ",
                "Fluminense RJ",
                "Fortaleza CE",
                "Goiás GO",
                "Sport Recife PE",
                "Vasco da Gama RJ",
            ]
        },
    },
    "Cricket": {
        v: team
        for team, names in [
            ("Auckland", ["Auckland Hearts", "Auckland Aces"]),
            (
                "Northern Districts",
                ["Northern Knights", "Northern Spirit", "Northern Brave"],
            ),
            ("Otago", ["Otago Sparks", "Otago Volts"]),
            ("Central Districts", ["Central Hinds", "Central Stags"]),
            ("Wellington", ["Wellington Firebirds", "Wellington Blaze"]),
            ("Canterbury", ["Canterbury Kings", "Canterbury Magicians"]),
        ]
        for v in names
    },
    "Australian rules": {"* Adelaide": "Adelaide", "Devoport": "Devonport"},
}


def compare(t):
    parts = []
    for sport, ranks, one, two in [
        ("Soccer", [9, 17], "football", "openf"),
        ("Cricket", [11, 14, 15, 16, 18], "cricket_cards", "sheets"),
        ("Australian rules", [5], "aus", "wafl"),
    ]:
        q = t[
            t.sport.eq(sport) & t["rank"].isin(ranks) & t.feed.isin([one, two])
        ].copy()
        q["ix"] = q.index
        keys = ["sport", "rank", "year", "date", "team1", "team2"]
        a, b = q.a.replace(ALIASES[sport]), q.b.replace(ALIASES[sport])
        q["team1"] = a.where(a < b, b)
        q["team2"] = b.where(a < b, a)
        q["s1"] = q.score_a.where(a < b, q.score_b)
        q["s2"] = q.score_b.where(a < b, q.score_a)
        q = q.drop_duplicates([*keys, "feed"], keep=False)
        cols = [*keys, "s1", "s2", "source", "ix"]
        pair = q[q.feed == one][cols].merge(
            q[q.feed == two][cols], on=keys, validate="1:1"
        )
        pair["scores_agree"] = pair.s1_x.eq(pair.s1_y) & pair.s2_x.eq(pair.s2_y)
        parts.append(pair)
    return pd.concat(parts, ignore_index=True)


def record(pairs):
    save("comparisons", pairs, True)
    save(
        "score_checks",
        pairs.groupby(["sport", "rank", "year"])
        .agg(paired=("date", "size"), agreed=("scores_agree", "sum"))
        .reset_index(),
    )
