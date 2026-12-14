"""Reconcile dated, unambiguous team pairs in the same score units."""

import re

import pandas as pd

from . import BASE
from .match import norm

NAMES = {
    "東芝": "Toshiba Brave Lupus",
    "ＮＴＴコム": "NTT Com Shining Arcs",
    "リコー": "Ricoh Black Rams",
    "パナソニック": "Panasonic Wild Knights",
    "NTTドコモ": "NTT DoCoMo Red Hurricanes",
    "神戸製鋼": "Kobelco Steelers",
    "豊田自動織機": "Toyota Industries Shuttles",
    "宗像サニックス": "Munakata Sanix Blues",
    "キヤノン": "Canon Eagles",
    "トヨタ自動車": "Toyota Verblitz",
    "コカ･コーラ": "Coca-Cola Red Sparks",
    "近鉄": "Kintetsu Liners",
    "ヤマハ発動機": "Yamaha Jubilo",
    "サントリー": "Suntory Sungoliath",
    "クボタ": "Kubota Spears",
    "Honda": "Honda Heat",
    "NEC": "NEC Green Rockets",
    "日野": "Hino Red Dolphins",
    "三菱重工相模原": "Mitsubishi Sagamihara Dynaboars",
    "Fukuoka Sanix Blues": "Munakata Sanix Blues",
    "NTT Communications Shining Arcs": "NTT Com Shining Arcs",
}


def key(name, sport):
    if sport == "Rugby union":
        name = NAMES.get(name, name)
    return re.sub(r"[\W_]+", "", norm(name))


def align(t):
    v = []
    for g in t.itertuples():
        a, b = key(g.a, g.sport), key(g.b, g.sport)
        if not a or not b or a == b:
            continue
        x, y = g.score_a, g.score_b
        if g.feed == "ha":
            periods = re.findall(r"(\d+)-(\d+)", g.detail)
            if len(periods) < 3:
                continue
            x, y = [sum(map(int, side)) for side in zip(*periods[:3])]
        if a > b:
            a, b, x, y = b, a, y, x
        v.append(
            (g.Index, g.sport, g.rank, g.date, a, b, int(x), int(y), g.source, g.feed)
        )
    names = ["id", "sport", "rank", "date", "a", "b", "x", "y", "source", "feed"]
    return pd.DataFrame(v, columns=names).drop_duplicates(names[1:6], keep=False)


def compare(d):
    other = pd.read_csv(
        BASE.parent / "recovery/active_samples.csv.gz",
        keep_default_na=False,
        low_memory=False,
    )
    other = other[
        other.feed.isin(["ha", "openf", "team_games"])
        & other.sport.isin(["Basketball", "Soccer", "Ice hockey"])
    ]
    other = pd.concat(
        [other, d[(d.feed == "union_games") & (d["rank"] == 9)]], ignore_index=True
    )
    x = align(
        d[
            d.feed.isin(["observations", "top_league"])
            & d.sport.isin(["Ice hockey", "Basketball", "Soccer", "Rugby union"])
        ]
    )
    y = align(other)
    out = x.merge(
        y,
        on=["sport", "rank", "date", "a", "b"],
        validate="1:1",
        suffixes=("_new", "_comparison"),
    )
    out["match"] = (out.x_new == out.x_comparison) & (out.y_new == out.y_comparison)
    out["basis"] = out.sport.map(
        {
            "Ice hockey": "regulation",
            "Basketball": "final",
            "Rugby union": "final",
            "Soccer": "regulation",
        }
    )
    return out.drop(columns="id_comparison")
