"""Extend the older private tables backwards, without rewriting any release."""

from unittest.mock import patch

from ml.bulk import cricket
from ml.bulk import historical_boxes_2015_2021 as boxes
from ml.bulk import history_context_2015_2021 as context
from ml.bulk.audit_capture import ROOT
from ml.bulk.backfill_2021 import write_cricket_deliveries


def historical():
    out = ROOT / "early"
    out.mkdir(exist_ok=True, parents=True)
    with patch.object(context, "PERIOD", ("2011-12-16", "2014-12-31")):
        boxes.nba(out, True)
        boxes.nhl(out, True, seasons=[2014])


def baseball_and_nfl():
    out = ROOT / "early"
    out.mkdir(exist_ok=True, parents=True)
    with patch.object(context, "PERIOD", ("2011-12-16", "2014-12-31")):
        context.nfl(True).to_csv(out / "NFL_GAMES.csv", index=False)
        games, _, _ = context.retrosheet(out, True, include_box_scores=True)
        games.to_csv(out / "MLB_GAMES.csv", index=False)


def nhl_extension():
    out = ROOT / "early/nhl_extension"
    out.mkdir(exist_ok=True, parents=True)
    with patch.object(context, "PERIOD", ("2011-12-16", "2014-12-31")):
        boxes.nhl(out, False, seasons=range(2011, 2014), cache_home=ROOT)


def cricket_history():
    cache = cricket.Cache(context.HOME / "cricket")
    out = ROOT / "early/cricket"
    archives = tuple(
        (s, n)
        for s, n in cricket.ARCHIVES
        if cache.has(cricket.DOWNLOADS + s + "_json.zip")
    )
    cricket.build(cache, out, since="2011-12-16", until="2015-01-01", archives=archives)
    print(write_cricket_deliveries(cache, out / "MATCHES.csv", out, archives))


if __name__ == "__main__":
    cricket_history()
    historical()
    baseball_and_nfl()
    nhl_extension()
