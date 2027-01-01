"""Point-in-time team features from the learning store (FEAT-v1), with true sample sizes and missingness.

Every feature for a target is computed from the store "as of" the forecast horizon: only FINAL results whose
reviewed availability (valid_from) is at or before the horizon, from games on an earlier UTC day, and only team
statistics and availability snapshots published by then. Adding later games, later corrections or later team news
to the store therefore cannot change an earlier feature vector (tested).

Windows L5/L10/L15/L20 are counted in games, report their true n and are never padded. A missing input is NaN with
an explicit indicator, never a league average and never "all players available". Possessions use the reported
POSSESSIONS statistic, else the standard estimate FGA - ORB + TOV + 0.44 FTA (labelled DERIVED), else missing.
"""
from __future__ import annotations

import argparse
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from ml import primary as p
from ml import research_ingest as ri

SPEC_VERSION = "FEAT-2026.10.16-v1"
WINDOWS = (5, 10, 15, 20)
DECAY_HALF_LIFE_GAMES = 8.0
DECAY_MAX_GAMES = 40
OPPONENT_GAMES = 20
LEAGUE_DAYS = 365
STARTERS = {"Basketball": 5, "Soccer": 11, "Ice Hockey": 6, "Rugby League": 13, "Rugby Union": 15,
            "Australian Rules": 18, "American Football": 22, "Baseball": 9}
POSSESSION_PARTS = ("FGA", "ORB", "TOV", "FTA")
GAME_COLUMNS = ["team", "opp", "event_uid", "event_at", "season", "pf", "pa", "is_home", "poss", "poss_status"]

_clock = lru_cache(maxsize=65536)(p.clock)   # the same timestamp text always parses to the same instant


def _all_games(store: ri.Store, competition: str, endpoint: str):
    """Every result revision of one competition as (team, game) rows in output order, with the clocks that decide visibility."""
    res = ri.result_revisions(store)
    ev = store.events.set_index("event_uid")
    res = res.join(ev[["competition", "endpoint", "event_at", "season", "home", "away"]], on="event_uid")
    res = res[(res.competition == competition) & (res.endpoint == endpoint)]
    if res.empty:
        return None
    t_at = pd.DatetimeIndex(res.event_at.map(_clock)).as_unit("ns")
    final = res.status.isin(ri.FINAL_STATUSES).to_numpy(bool)
    # A postponed or abandoned game may have no score or finish time; those rows only ever hide an earlier final one.
    hs, as_ = ([int(x) if f else 0 for x, f in zip(col, final)] for col in (res.hs, res.as_))
    final_at = [_clock(x) if f else pd.Timestamp(0, tz="UTC") for x, f in zip(res.final_at, final)]
    n = len(res)
    uid = res.event_uid.tolist()
    games = pd.DataFrame(dict(team=res.home.tolist() + res.away.tolist(), opp=res.away.tolist() + res.home.tolist(), event_uid=uid * 2,
                              event_at=t_at.append(t_at), season=res.season.tolist() * 2, pf=hs + as_, pa=as_ + hs,
                              is_home=[1] * n + [0] * n, row=list(range(n)) * 2))
    games = games.sort_values(["team", "event_at", "event_uid"], ascending=[True, False, True], kind="stable").reset_index(drop=True)
    clocks = lambda col: pd.DatetimeIndex(col).as_unit("ns").asi8
    return dict(games=games[GAME_COLUMNS[:8]], row=games.row.to_numpy(), uid=pd.factorize(np.array(uid, dtype=object))[0],
                final=final, valid_from=clocks(res.valid_from), t_at=t_at.asi8,
                final_at=clocks(final_at))


def team_games(store: ri.Store, competition: str, endpoint: str, as_of) -> pd.DataFrame:
    """One row per (team, prior game) visible at ``as_of``; sorted newest first within team."""
    limit = p.clock(as_of)
    if store.results.empty:
        return pd.DataFrame(columns=GAME_COLUMNS)
    g = ri._once(store, f"games|{competition}|{endpoint}", ("RESULTS.csv", "SOURCE_OBSERVATIONS.csv", "EVENTS.csv"),
                 lambda: _all_games(store, competition, endpoint))
    if g is None:
        return pd.DataFrame(columns=GAME_COLUMNS)
    now = limit.as_unit("ns").value
    seen = np.flatnonzero(g["valid_from"] <= now)
    latest = seen[np.append(g["uid"][seen][1:] != g["uid"][seen][:-1], True)] if len(seen) else seen   # last visible revision of each event
    use = np.zeros(len(g["uid"]), bool)
    use[latest] = (g["final"] & (g["t_at"] < limit.normalize().as_unit("ns").value) & (g["final_at"] <= now))[latest]
    out = g["games"][use[g["row"]]].reset_index(drop=True)
    if out.empty:
        return pd.DataFrame(columns=GAME_COLUMNS)
    stats = ri.effective_stats(store, limit)
    lookup = {(u, t, s): float(v) for u, t, s, v in zip(stats.event_uid, stats.team, stats.stat, stats.value)}

    def possessions(uid, team):
        if (uid, team, "POSSESSIONS") in lookup:
            return lookup[(uid, team, "POSSESSIONS")], "OBSERVED"
        parts = [lookup.get((uid, team, s)) for s in POSSESSION_PARTS]
        if all(x is not None for x in parts):
            fga, orb, tov, fta = parts
            return fga - orb + tov + 0.44 * fta, "DERIVED"
        return math.nan, "MISSING"

    poss, status = np.full(len(out), math.nan), ["MISSING"] * len(out)
    for i in np.flatnonzero(out.event_uid.isin({key[0] for key in lookup}).to_numpy(bool)):
        uid = out.event_uid.iat[i]
        ph, sh = possessions(uid, out.team.iat[i])
        po, so = possessions(uid, out.opp.iat[i])
        # Possessions per game are shared by both sides; average both teams' estimates where both exist.
        vals = [x for x in (ph, po) if not math.isnan(x)]
        poss[i] = float(np.mean(vals)) if vals else math.nan
        status[i] = "OBSERVED" if "OBSERVED" in (sh, so) else ("DERIVED" if vals else "MISSING")
    return out.assign(poss=poss, poss_status=status)


def _mean(values) -> float:
    values = [v for v in values if not (isinstance(v, float) and math.isnan(v))]
    return float(np.mean(values)) if values else math.nan


def build(store: ri.Store, competition: str, endpoint: str, home: str, away: str, as_of, *,
          target_event_uid: str = "", season: str = "") -> dict:
    """Ordered feature dictionary: values, ``<name>__n`` sample sizes and ``<name>__missing`` indicators."""
    limit = p.clock(as_of)
    games = team_games(store, competition, endpoint, limit)
    sport = competition.split("/", 1)[0]
    feats: dict = {"spec_version": SPEC_VERSION, "as_of": limit.isoformat()}

    def put(name, value, n):
        value = float(value) if value is not None else math.nan
        feats[name] = value
        feats[name + "__n"] = int(n)
        feats[name + "__missing"] = int(math.isnan(value))

    # Rows are sorted by team, newest first, so each team is one slice of these arrays.
    team, opp, season_of = games.team.tolist(), games.opp.tolist(), games.season.astype(str).tolist()
    pf, pa = games.pf.to_numpy(float), games.pa.to_numpy(float)
    poss, is_home = games.poss.to_numpy(float), games.is_home.to_numpy(float)
    net = pf - pa
    first = [i for i, t in enumerate(team) if not i or t != team[i - 1]] + [len(team)]
    span = {team[i]: (i, j) for i, j in zip(first[:-1], first[1:])}
    mean = lambda x: float(x.sum() / len(x)) if len(x) else math.nan

    # Opponent strength: each team's mean margin over its last OPPONENT_GAMES visible games.
    strength = {t: mean(net[i:min(j, i + OPPONENT_GAMES)]) for t, (i, j) in span.items()}

    for side, name in (("home", home), ("away", away)):
        i, j = span.get(name, (0, 0))
        for n in WINDOWS:
            e = min(j, i + n)
            k = e - i
            put(f"{side}_L{n}_pf", mean(pf[i:e]), k)
            put(f"{side}_L{n}_pa", mean(pa[i:e]), k)
            put(f"{side}_L{n}_net", mean(net[i:e]), k)
            known = int((~np.isnan(poss[i:e])).sum())
            if k > 0 and known == k:
                total = poss[i:e].sum()
                put(f"{side}_L{n}_ortg", 100 * pf[i:e].sum() / total, k)
                put(f"{side}_L{n}_drtg", 100 * pa[i:e].sum() / total, k)
                put(f"{side}_L{n}_pace", mean(poss[i:e]), k)
            else:
                for stat in ("ortg", "drtg", "pace"):
                    put(f"{side}_L{n}_{stat}", math.nan, known)
        e = min(j, i + DECAY_MAX_GAMES)
        if e > i:
            wts = 0.5 ** (np.arange(e - i) / DECAY_HALF_LIFE_GAMES)
            put(f"{side}_decay_pf", float(np.average(pf[i:e], weights=wts)), e - i)
            put(f"{side}_decay_pa", float(np.average(pa[i:e], weights=wts)), e - i)
            put(f"{side}_decay_net", float(np.average(net[i:e], weights=wts)), e - i)
        else:
            for stat in ("pf", "pa", "net"):
                put(f"{side}_decay_{stat}", math.nan, 0)
        adj = [net[r] + strength.get(opp[r], math.nan) for r in range(i, min(j, i + 10))]
        put(f"{side}_oppadj_L10_net", _mean(adj), sum(not math.isnan(x) for x in adj))
        this_season = season or (str(games.season.iat[i]) if j > i else "")
        s = net[[r for r in range(i, j) if season_of[r] == this_season]] if this_season else net[:0]
        put(f"{side}_season_net", mean(s), len(s))
        venue = net[i:j][is_home[i:j] == (1 if side == "home" else 0)][:20]
        put(f"{side}_venue_L20_net", mean(venue), len(venue))
        rest = (limit.normalize() - games.event_at.iat[i].normalize()).days if j > i else math.nan
        put(f"{side}_rest_days", rest, int(j > i))

        avail = ri.availability_as_of(store, target_event_uid, limit) if target_event_uid else pd.DataFrame()
        a = avail[avail.team == name] if len(avail) else avail
        starters = int(((a.role == "STARTER") & (a.confirmation == "OFFICIAL_CONFIRMED") &
                        (a.status == "CONFIRMED_ACTIVE")).sum()) if len(a) else 0
        out = int((a.status == "CONFIRMED_OUT").sum()) if len(a) else 0
        if len(a):
            put(f"{side}_confirmed_starters", starters, len(a))
            put(f"{side}_confirmed_out", out, len(a))
            need = STARTERS.get(sport)
            put(f"{side}_lineup_confirmed", float(starters >= need) if need else math.nan, len(a))
        else:  # Unknown availability stays unknown: never zero absences or a healthy roster.
            for stat in ("confirmed_starters", "confirmed_out", "lineup_confirmed"):
                put(f"{side}_{stat}", math.nan, 0)

    recent = is_home == 1
    if len(games):
        recent &= ((limit - games.event_at).dt.days <= LEAGUE_DAYS).to_numpy(bool)
    put("league_mean_total", mean((pf + pa)[recent]), int(recent.sum()))
    put("league_home_margin", mean(net[recent]), int(recent.sum()))
    for stem in [f"L{n}_net" for n in WINDOWS] + ["decay_net", "oppadj_L10_net", "season_net", "rest_days"]:
        h, a = feats[f"home_{stem}"], feats[f"away_{stem}"]
        put(f"diff_{stem}", h - a, min(feats[f"home_{stem}__n"], feats[f"away_{stem}__n"]))
    return feats


def value_names(feats: dict) -> list[str]:
    return [k for k in feats if k not in ("spec_version", "as_of") and not k.endswith(("__n", "__missing"))]


def snapshot_rows(forecast_id: str, event: str, feats: dict, store: ri.Store) -> list[dict]:
    digest = ri.store_digest(store)
    return [dict(forecast_id=forecast_id, event_uid=event, as_of=feats["as_of"], spec_version=feats["spec_version"],
                 store_view_seq=store.view_seq, store_digest=digest, feature=name,
                 value=repr(feats[name]), n=feats[name + "__n"],
                 status="MISSING" if feats[name + "__missing"] else "OBSERVED")
            for name in value_names(feats)]


def write_snapshot(path: Path, rows: list[dict]) -> None:
    """Append-only FEATURE_SNAPSHOTS.csv; a forecast ID can be written once."""
    path = Path(path)
    if path.exists():
        existing = pd.read_csv(path, dtype=str, keep_default_na=False)
        if rows and rows[0]["forecast_id"] in set(existing.forecast_id):
            raise p.AdmissionError("feature snapshot already frozen for this forecast ID")
    ri._append(path, tuple(rows[0]), rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--store", type=Path, required=True)
    for name in ("competition", "endpoint", "home", "away", "as-of"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--event-uid", default="")
    parser.add_argument("--forecast-id", default="")
    parser.add_argument("--snapshot", type=Path, help="append the frozen snapshot to this FEATURE_SNAPSHOTS.csv")
    args = parser.parse_args(argv)
    store = ri.load_store(args.store)
    feats = build(store, args.competition, args.endpoint, args.home, args.away, args.as_of,
                  target_event_uid=args.event_uid)
    for name in value_names(feats):
        print(f"{name}={feats[name]!r} n={feats[name + '__n']}")
    if args.snapshot:
        if not args.forecast_id.strip():
            raise SystemExit("--forecast-id required with --snapshot")
        write_snapshot(args.snapshot, snapshot_rows(args.forecast_id, args.event_uid, feats, store))


if __name__ == "__main__":
    main()
