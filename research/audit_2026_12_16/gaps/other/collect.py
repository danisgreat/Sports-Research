"""Collect public historical result pages via repository source admission."""

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from ml.source_access import fetch

BASE = Path.home() / "sports_private_data/audit_20261216/gaps/other"
CACHE = BASE / "raw"
CACHE.mkdir(parents=True, exist_ok=True)


def get(item):
    key, url = item
    f = CACHE / (key + ".json")
    if f.exists():
        return
    try:
        data, final = fetch(url, timeout=15)
        sha = hashlib.sha256(data).hexdigest()
        (CACHE / sha).write_bytes(data)
        f.write_text(
            json.dumps(
                {
                    "url": url,
                    "final": final,
                    "sha256": sha,
                    "at": datetime.now(timezone.utc).isoformat(),
                }
            )
        )
    except (ValueError, OSError) as e:
        print(key, str(e)[:70], flush=True)


if __name__ == "__main__":
    jobs = [
        (
            f"pcl{y}",
            f"https://statsapi.mlb.com/api/v1/schedule?sportId=11&leagueId=112&season={y}&gameType=R",
        )
        for y in range(2012, 2027)
        if y not in (2020, 2021)
    ]
    jobs += [
        (f"aus{y}", f"https://en.wikipedia.org/wiki/{y}_AIHL_season")
        for y in range(2012, 2027)
        if y not in (2020, 2021)
    ]
    jobs += list(
        {
            "fcs2012": "https://en.wikipedia.org/wiki/2012_Bethune%E2%80%93Cookman_Wildcats_football_team",
            "fcs2013": "https://en.wikipedia.org/wiki/2013_Florida_A&M_Rattlers_football_team",
            "fcs2014": "https://en.wikipedia.org/wiki/2014_North_Carolina_A&T_Aggies_football_team",
            "fcs2015": "https://en.wikipedia.org/wiki/2015_South_Carolina_State_Bulldogs_football_team",
            "fcs2016": "https://en.wikipedia.org/wiki/2016_Bethune%E2%80%93Cookman_Wildcats_football_team",
            "fcs2017": "https://en.wikipedia.org/wiki/2017_South_Carolina_State_Bulldogs_football_team",
            "fcs2018": "https://en.wikipedia.org/wiki/2018_North_Carolina_Central_Eagles_football_team",
            "fcs2019": "https://en.wikipedia.org/wiki/2019_Bethune%E2%80%93Cookman_Wildcats_football_team",
            "fcs2021": "https://en.wikipedia.org/wiki/2021_North_Carolina_Central_Eagles_football_team",
            "fcs2022": "https://en.wikipedia.org/wiki/2022_Howard_Bison_football_team",
            "fcs2023": "https://en.wikipedia.org/wiki/2023_South_Carolina_State_Bulldogs_football_team",
            "fcs2024": "https://en.wikipedia.org/wiki/2024_Norfolk_State_Spartans_football_team",
            "fcs2025": "https://en.wikipedia.org/wiki/2025_North_Carolina_Central_Eagles_football_team",
            "fcs2026": "https://en.wikipedia.org/wiki/2026_Howard_Bison_football_team",
            "meac": "https://en.wikipedia.org/wiki/MEAC/SWAC_Challenge",
            "rug2021": "https://fr.wikipedia.org/wiki/Saison_2021_du_Supersevens",
            "rug2022": "https://fr.wikipedia.org/wiki/Saison_2022_du_Supersevens",
            "rug2023": "https://fr.wikipedia.org/wiki/Saison_2023_du_Supersevens",
            "rug2024": "https://fr.wikipedia.org/wiki/Saison_2024_du_Supersevens",
            "rug2025": "https://fr.wikipedia.org/wiki/Saison_2025_du_Supersevens",
            "rug2026": "https://fr.wikipedia.org/wiki/Saison_2026_du_Supersevens",
            "u20": "https://www.flashscore.com/hockey/finland/sm-sarja-u20/results/",
        }.items()
    )
    jobs += [
        (
            f"nhl{y}_{n:04}",
            f"https://www.nhl.com/scores/htmlreports/{y}{y + 1}/GS01{n:04}.HTM",
        )
        for n in range(1, 121)
        for y in range(2026, 2012, -1)
        if y != 2020
    ]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(get, jobs))
