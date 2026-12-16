"""Official PCL splits. Team attribution is withheld for multi-club season totals."""

import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pandas as pd

from .other.collect import CACHE, get
from .prepare import HERE, OUT


def run():
    jobs = {
        f"players_{g}_{y}": f"https://statsapi.mlb.com/api/v1/stats?stats=season&group={g}&season={y}&sportIds=11&leagueId=112&playerPool=ALL&limit=2000"
        for y in range(2012, 2027)
        if y not in (2020, 2021)
        for g in ("hitting", "pitching")
    }
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(get, jobs.items()))
    records = []
    audit = []
    for key, url in jobs.items():
        _, g, y = key.split("_")
        path = CACHE / (key + ".json")
        mark = {"season": y, "group": g, "source": url, "rows": 0, "sha256": ""}
        audit.append(mark)
        if not path.exists():
            continue
        meta = json.loads(path.read_bytes())
        raw = (CACHE / meta["sha256"]).read_bytes()
        assert meta["url"] == url and sha256(raw).hexdigest() == meta["sha256"]
        mark["sha256"] = meta["sha256"]
        for data in json.loads(raw)["stats"]:
            assert len(data["splits"]) == data["totalSplits"]
            for r in data["splits"]:
                if (
                    str(r["season"]) != y
                    or r.get("league", {}).get("id") != 112
                    or r["sport"]["id"] != 11
                ):
                    continue
                z = r["stat"]
                n = z.get("plateAppearances" if g == "hitting" else "battersFaced", 0)
                player = r["player"]
                t = r.get("team", {}) if r.get("numTeams") == 1 else {}
                records.append(
                    {
                        "season": y,
                        "discipline": g,
                        "player_id": player["id"],
                        "player": player["fullName"],
                        "team_id": t.get("id"),
                        "team": t.get("name"),
                        "opportunities": n,
                        "strikeout_rate": z["strikeOuts"] / n if n else None,
                        "walk_rate": z["baseOnBalls"] / n if n else None,
                        **z,
                    }
                )
                mark["rows"] += 1
    df = pd.DataFrame(records)
    assert not df.duplicated(["season", "discipline", "player_id", "team_id"]).any()
    df.to_csv(OUT.parent / "PCL_PLAYER_SEASON.csv", index=False)
    pd.DataFrame(audit).to_csv(HERE / "pcl_sources.csv", index=False)
    print(df.groupby(["discipline", "season"]).size())


if __name__ == "__main__":
    run()
