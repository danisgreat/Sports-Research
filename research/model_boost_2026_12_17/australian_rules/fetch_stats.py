#!/usr/bin/env python3
"""AFL men team match statistics from afltables.com match pages (original source), for LAGGED features only.

    python3 research/model_boost_2026_12_17/australian_rules/fetch_stats.py crawl [first_year]   # resumable, 1.2 s/request
    python3 research/model_boost_2026_12_17/australian_rules/fetch_stats.py build                # tables/team_stats.csv

Parsing reuses ml.bulk.private_afl (season and match page parsers). Raw pages: private raw/afltables/.
"""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
sys.path[:0] = [HERE, ROOT]
import data as D  # noqa: E402
from ml.bulk.private_afl import parse_at_match, parse_at_season  # noqa: E402

AT = "https://afltables.com/afl"
KEEP = ["kicks", "marks", "handballs", "disposals", "hitouts", "tackles", "rebound_50s", "inside_50s", "clearances", "clangers",
        "frees_for", "contested_possessions", "uncontested_possessions", "contested_marks", "marks_inside_50", "one_percenters"]


def page_path(url):
    return os.path.join(D.RAW, "afltables", url.split("/afl/", 1)[1].replace("/", "_"))


def crawl(first=2010, last=2026):
    for year in range(last, first - 1, -1):
        url = f"{AT}/seas/{year}.html"
        p = D.get(url, page_path(url), min_gap=1.2, refresh=(year == 2026))
        games = parse_at_season(open(p, encoding="latin-1").read(), url)
        n = 0
        for g in games:
            if g["match_url"]:
                D.get(g["match_url"], page_path(g["match_url"]), min_gap=1.2)
                n += 1
        print(year, len(games), n, flush=True)


def build(first=2010, last=2026):
    rows = []
    for year in range(first, last + 1):
        url = f"{AT}/seas/{year}.html"
        p = page_path(url)
        if not os.path.exists(p):
            continue
        for g in parse_at_season(open(p, encoding="latin-1").read(), url):
            mp = page_path(g["match_url"]) if g["match_url"] else ""
            if not mp or not os.path.exists(mp):
                continue
            m = parse_at_match(open(mp, encoding="latin-1").read())
            if not m or len(m["team_totals"]) != 2:
                continue
            for team in m["teams"]:
                tt = m["team_totals"].get(team, {})
                rows.append(dict(date=g["date"], team=D.canon(team), home=D.canon(g["home"]), away=D.canon(g["away"]),
                                 **{k: tt.get(k, "") for k in KEEP}, source_ref="afltables/" + os.path.basename(mp)))
    d = pd.DataFrame(rows)
    d.to_csv(os.path.join(D.TABLES, "team_stats.csv"), index=False)
    print(d.shape, d.groupby(d.date.str[:4]).size().to_dict())


if __name__ == "__main__":
    if sys.argv[1] == "crawl":
        crawl(int(sys.argv[2]) if len(sys.argv) > 2 else 2010)
    else:
        build()
