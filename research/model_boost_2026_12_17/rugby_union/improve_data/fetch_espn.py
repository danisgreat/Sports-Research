"""ESPN site API rugby match summaries (rosters = the match-day 23, with ESPN athlete ids; the same ids as the Kaggle
archangel0x01 lineups table, which was built from this feed). Used under the owner's typed override of 17 Dec 2026
("If the stats are good and accurate then include them"), with a measured cross-check against the Kaggle lineups on
overlapping games (results/checks.csv). robots for this host is unreadable (RULES_UNKNOWN); >= 1.1 s per request.

Usage: python3 fetch_espn.py <refs_file>     (one source_ref espn:<league>:<event> per line)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402

BASE = "https://site.api.espn.com/apis/site/v2/sports/rugby/{lg}/summary?event={ev}"
ST = "original (ESPN site API, owner override 17 Dec 2026)"


def path_for(ref):
    _, lg, ev = ref.split(":")
    return net.PRIV / f"raw/espn_summary/{lg}_{ev}.json.gz"


def fetch(refs, refresh=False):
    for i, ref in enumerate(refs):
        _, lg, ev = ref.split(":")
        net.get(BASE.format(lg=lg, ev=ev), path_for(ref), ST, delay=1.1, refresh=refresh)
        if i % 100 == 0:
            print(i, ref, flush=True)


if __name__ == "__main__":
    refs = [x.strip() for x in Path(sys.argv[1]).read_text().split() if x.strip()]
    fetch(refs, refresh="--refresh" in sys.argv)
