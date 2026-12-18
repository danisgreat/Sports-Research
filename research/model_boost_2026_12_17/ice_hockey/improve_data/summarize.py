#!/usr/bin/env python3
"""Committed coverage summary for the improve-round DATA agent (no per-game data, no prices).
Writes results/coverage_improve_data.csv and results/source_checks.csv; consolidates private receipts."""
import os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
TAB = os.path.join(PRIV, "improve_data", "tables")

SOURCES = [
    ("www.nhl.com projected-lineups game previews", "USED", "robots: User-agent * Allow / , no content signal; plain "
     "client, 1 request per 1.2 s", "announced goalies, scratches, injuries with datePublished/dateModified, "
     "2023-10 to 2026-12 (yearless slugs before 2025-26, dated slugs after)"),
    ("dailyfaceoff.com starting goalies", "NOT USED (blocked)", "Cloudflare 'you have been blocked' 403 on robots.txt "
     "and pages for a plain client (18 Dec 2026)", "not got round; one page fetched with a browser-like user agent "
     "during probing was deleted unread"),
    ("forge-dapi.d3.nhle.com / api-web.nhle.com", "NOT USED", "content signal ai-train=no; ClaudeBot disallowed",
     "-"),
    ("sportsbookreviewsonline.com archive", "NO DATA", "2023-24 and 2024-25 files return 404 (edge round)", "-"),
    ("sportsbookreview.com betting-odds pages", "PROSPECTIVE ONLY", "robots allows /betting-odds/; plain client 200",
     "per-book opening and latest lines only for a few recent dates (15 Dec 2026 yes; 2023-25 dates empty); "
     "nothing stored; usable to record openers going forward"),
    ("HF oliviersportsdata NHL opening/closing odds", "NOT USED", "single-commercial-user licence; public files are "
     "20-game sales samples", "full file is paid"),
    ("HF michaelmallari/sportsbook-nhl", "NOT RELEVANT", "2021-22 and 2022-23 only", "-"),
    ("HF minmaxxxer NHL consensus 2025-26, 2026-27", "ALREADY USED (edge)", "CC-BY-4.0", "no opening total price"),
    ("GitHub flancast90/sportsbookreview-scraper", "NOT RELEVANT", "MIT; copy of the SBR archive 2011-2022", "-"),
    ("GitHub ovignez-hash/us-sports-master-closing-odds", "NOT USED", "paid product, closing-only samples", "-"),
    ("Princeton Historical Sports Odds Database", "NOT USED", "purchased from OddsWarehouse, NHL to 2023", "-"),
    ("betexplorer.com (European league odds)", "NOT USED (blocked)", "empty 404 to a plain client on every page "
     "incl. the home page (bot filter); not got round", "-"),
    ("oddsportal.com / OddsHarvester", "NOT USED", "terms forbid scraping (edge round)", "-"),
    ("OddsPapi, the-odds-api, SportsGameOdds, api-sports", "NOT USED", "API key / paid", "-"),
    ("GeoNames cities1000", "USED", "CC-BY 4.0, download.geonames.org", "home-city coordinates and time zones"),
    ("en.wikipedia.org/wiki/G-Drive_Arena", "USED (one fact)", "robots allows /wiki/",
     "Avangard Omsk home games in Balashikha 2018 to 1 Oct 2022"),
]


def main():
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    pd.DataFrame(SOURCES, columns=["source", "status", "access", "content"]).to_csv(
        os.path.join(HERE, "results", "source_checks.csv"), index=False)
    rows = []
    pv = pd.read_csv(os.path.join(TAB, "nhl_previews.csv"))
    fl = pd.read_csv(os.path.join(TAB, "nhl_previews_fetchlog.csv"), header=None, names=["key", "slug"]).drop_duplicates(
        "key", keep="last")
    fl["season"] = fl.key.str[:10].map(lambda d: f"{int(d[:4]) - (d[5:7] < '08')}-{(int(d[:4]) - (d[5:7] < '08') + 1) % 100:02d}")
    pv["season"] = pv.date.map(lambda d: f"{int(d[:4]) - (d[5:7] < '08')}-{(int(d[:4]) - (d[5:7] < '08') + 1) % 100:02d}")
    for s, f in fl.groupby("season"):
        p = pv[pv.season == s]
        g = p.drop_duplicates("slug")
        rows.append(dict(table="nhl_previews (announced goalies)", season=s, games_in_results=len(f),
                         games_with_article=int(f.slug.notna().sum()),
                         games_modified_before_puck_drop=int(g.pre_game_ok.sum()),
                         team_rows_with_goalie=int((p.proj_starter.fillna("") != "").sum()),
                         median_hours_before_puck_drop=round(float(g.hours_before_mod.median()), 2)))
    sf = pd.read_csv(os.path.join(TAB, "schedule_features.csv.gz"))
    for c, f in sf.groupby("comp"):
        rows.append(dict(table="schedule_features (travel/rest)", season=f"{f.date.min()[:4]}-{f.date.max()[:4]}",
                         competition=c, games_in_results=len(f),
                         share_km_known=round(float(f.km_a.notna().mean()), 4),
                         median_away_km=round(float(f.km_a.median()), 1),
                         share_b2b_any=round(float(((f.b2b_h == 1) | (f.b2b_a == 1)).mean()), 4),
                         share_3in4_any=round(float(((f.g4_h >= 3) | (f.g4_a >= 3)).mean()), 4),
                         mean_abs_tz_shift_away=round(float(f.tz_a.abs().mean()), 3)))
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "results", "coverage_improve_data.csv"), index=False)
    # receipts: previews + geonames, deduplicated
    rp = os.path.join(TAB, "receipts.csv")
    r = pd.read_csv(rp, header=None, names=["file", "url", "retrieved_utc", "sha256"]).drop_duplicates()
    p2 = pd.read_csv(os.path.join(TAB, "nhl_previews_receipts.csv"), header=None,
                     names=["file", "url", "retrieved_utc", "sha256"])
    pd.concat([r, p2]).drop_duplicates("url", keep="last").to_csv(os.path.join(TAB, "receipts_all.csv"), index=False)
    print(pd.DataFrame(rows).to_string())


if __name__ == "__main__":
    main()
