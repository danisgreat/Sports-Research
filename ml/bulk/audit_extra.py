"""Earlier openfootball seasons and TennisMyLife event archives, provider-scoped."""

import hashlib
import io
import json
import zipfile

import pandas as pd

from ml.bulk import derived as D
from ml.bulk.audit_capture import OPEN, ROOT, get
from ml.bulk.audit_tables import START
from ml.bulk.backfill_2021 import TENNIS
from ml.bulk_history import SOCCER_CODES

OUT = ROOT / "early"


def tennis():
    frames = []
    for y in range(2012, 2015):
        for series, name in (
            ("ATP main draw", f"{y}.csv"),
            ("WTA main draw", f"{y}_wta.csv"),
            ("ATP Challenger", f"{y}_challenger.csv"),
            ("ATP qualifying", f"atp_quali/{y}_atp_quali.csv"),
        ):
            url = TENNIS + "data/" + name
            b = get(url)
            if not b:
                continue
            d = pd.read_csv(io.BytesIO(b), dtype=str, keep_default_na=False)
            dates = pd.to_datetime(d.tourney_date, format="mixed", errors="coerce")
            frames.append(
                d[dates.between(START, "2014-12-31")].assign(
                    series=series,
                    source_url=url,
                    provider_year=y,
                    date_basis="tournament date",
                )
            )
    data = pd.concat(frames, ignore_index=True)
    data.to_csv(OUT / "TENNIS_EVENT_RESULTS.csv", index=False)
    print(data.groupby("series").size(), flush=True)


def football():
    rows = []
    body = get(OPEN)
    sha = hashlib.sha256(body).hexdigest()
    codes = {
        **SOCCER_CODES,
        "de.3": "Soccer/3. Liga",
        "uefa.cl": "Soccer/UEFA Champions League",
        "cz.1": "Soccer/Czech Chance Liga",
    }
    template = D.BULK / "soccer/v30.1/MATCHES.csv"
    existing = pd.read_csv(template, dtype=str, low_memory=False)
    first = existing.groupby("competition").date.min().to_dict()
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        for member in z.namelist():
            parts = member.split("/")
            if len(parts) != 3 or not member.endswith(".json"):
                continue
            _, season, file = parts
            comp = codes.get(file[:-5])
            if not comp or file == "jp.1.json":
                continue
            for i, m in enumerate(json.loads(z.read(member)).get("matches", [])):
                date = m.get("date") or ""
                if not START <= date < min(first.get(comp, "2026-12-14"), "2026-12-14"):
                    continue
                score = m.get("score") or {}
                if (
                    not isinstance(score, dict)
                    or set(score) - {"ft", "ht"}
                    or len(score.get("ft", [])) != 2
                ):
                    continue
                h, a = score["ft"]
                u, v = score.get("ht", [None, None])
                if not isinstance(h, int) or not isinstance(a, int):
                    continue
                rows.append(
                    {
                        "match_id": f"OF:{season}:{file}:{i}",
                        "competition": comp,
                        "season": season,
                        "date": date,
                        "round": m.get("round"),
                        "home": m["team1"],
                        "away": m["team2"],
                        "ht_home": u,
                        "ht_away": v,
                        "ft_home": h,
                        "ft_away": a,
                        "status": "PLAYED",
                        "source": "openfootball",
                        "source_url": OPEN,
                        "source_sha256": sha,
                    }
                )
    games = pd.DataFrame(rows).drop_duplicates(
        ["competition", "date", "home", "away"], keep=False
    )
    games.reindex(columns=existing.columns).to_csv(OUT / "MATCHES.csv", index=False)
    print(games.groupby("competition").size(), flush=True)
    f = games.rename(columns={"match_id": "game_id", "ft_home": "hs", "ft_away": "as_"})
    f["final_home"], f["final_away"], f["neutral"] = f.hs, f.as_, False
    f.date = pd.to_datetime(f.date).dt.date
    feat = D.features(f, D.SPORTS["soccer"])
    assert len(feat) == 2 * len(f)
    feat.to_csv(OUT / "SOCCER_TEAM_GAME_FEATURES.csv", index=False)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    tennis()
    football()
