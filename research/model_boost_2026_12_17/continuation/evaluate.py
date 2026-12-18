"""Replay all graded sides. Do not use prices, ranks, observed values or grades to select picks."""

from datetime import date
from functools import lru_cache
from itertools import combinations

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.boost import FOLDER

from . import selection
from .refit import CUT, ROOT, STORE

OLD = ROOT.parents[1] / "audit_2026_12_16"
LIMIT = CUT.toordinal()
MIN_HISTORY = 60
ALIASES = {
    "Cricket/T20 Big Bash Women": "Cricket/WBBL",
    "Cricket/Weber WBBL 12": "Cricket/WBBL",
    "Cricket/T20 BBL women": "Cricket/WBBL",
    "Basketball/NCAAB": "Basketball/NCAA Division I Men",
    "Basketball/Australia NBL": "Basketball/NBL",
    "Basketball/Japan B league Premier": "Basketball/B.LEAGUE PREMIER",
    "Basketball/NBA Cup group stage": "Basketball/NBA",
    "Ice Hockey/NHL Regular Season": "Ice Hockey/NHL",
    "Ice Hockey/Swedish Hockey League": "Ice Hockey/SHL",
    "Ice Hockey/Finland SM Liiga": "Ice Hockey/Liiga",
    "Soccer/Germany Bundesliga 1": "Soccer/Bundesliga",
    "Soccer/English Premier League": "Soccer/Premier League",
    "Tennis/ITF M25": "Tennis/ITF M25|3|Unknown",
    "Tennis/ATP Shanghai Masters": "Tennis/ATP Tour|3|Hard",
    "Rugby Union/URC": "Rugby Union/United Rugby Championship",
    "American Football/NCAAF": "American Football/NCAA FBS",
}


def covered(lane, group, day):
    data = table(lane)
    return (data.group.eq(group) & data.known.le(day)).any()


@lru_cache(None)
def table(lane):
    return pd.read_parquet(STORE / f"{lane}.parquet")


@lru_cache(1)
def extra_formats():
    from research.audit_2026_12_16.improve import formats

    path = STORE / "formats.parquet"
    return pd.read_parquet(path) if path.exists() else formats.history()


def distribution(lane, group, a, b, day, query=None, *, history_table=None):
    if day > LIMIT:
        raise ValueError("history exceeds cutoff")
    if lane == "cricket" and query is None:
        # The archived ledger sometimes orders teams by realized innings. No toss evidence.
        a = b = ""
    if lane == "wnba_half" or group == "Cricket/Men's Test":
        from research.audit_2026_12_16.source_refresh.forecast import observed

        half = lane == "wnba_half"
        sample = observed("wnba" if half else "test")
        h = sample[sample.known.le(day)].copy()
        if len(h) < MIN_HISTORY:
            return None
        if half:
            h["u"] = h.ht_home + h.ht_away
            h["v"] = h.pf + h.pa
        else:
            h["format"] = "TEST"
            h["u"], h["v"] = h.five, h.total
        w = np.exp2((h.known.to_numpy() - day) / 730.5)
        return h, w / w.sum(), "FORMAT_PRIOR"
    if lane == "cricket" and not covered(lane, group, day):
        from research.audit_2026_12_16.improve import formats

        donor = {
            "Cricket/Metro Bank One Day Cup Women": "Cricket/Women's ODI",
            "Cricket/ODI Tri-Series": "Cricket/Men's ODI",
        }.get(group, group)
        if donor in formats.GROUPS:
            f = extra_formats()
            h = f[f.competition.eq(donor) & f.day.lt(day)].copy()
            if len(h) < MIN_HISTORY:
                return None
            h["known"] = h.day + 1
            h["u"] = h["FIVE"] if donor.endswith("ODI") else h["EARLY"]
            h["v"] = h["TOTAL"]
            h["format"] = "ODI" if donor.endswith("ODI") else "HUNDRED"
            w = np.exp2((h.known.to_numpy() - day) / 365.25)
            return h, w / w.sum(), "FORMAT_PRIOR"
        if group not in {
            "Cricket/European T20 Premier League",
            "Cricket/Namibia T20I Tri-Series",
            "Cricket/WCPL",
            "Cricket/Women's T20 Asia Cup",
        }:
            return None
    d = (history_table or table)(lane)
    before = d.known.le(day)
    local = d.group.eq(group)
    hist = d[local & before]
    level = "COMPETITION_PRIOR"
    if len(hist) < MIN_HISTORY:
        if lane == "tennis":
            # Never blend best-of-five with best-of-three.
            if "|" not in group:
                return None
            before &= d.group.str.split("|", regex=False).str[1].eq(group.split("|")[1])
        hist = d[before]
        level = "SPORT_PRIOR"
    if len(hist) < MIN_HISTORY:
        return None
    # Only use an exact fixture's pregame vector. No result or grade is read to choose a match.
    hit = d[local & d.day.eq(day) & d.a.eq(a) & d.b.eq(b)]
    if query is None and len(hit) == 1 and np.isfinite(hit.p.iloc[0]):
        query = hit[["p", "q"]].to_numpy()[0]
    if query is not None and level == "COMPETITION_PRIOR":
        past = hist.dropna(subset=["p", "q"])
        if len(past) >= MIN_HISTORY:
            hist = past
            level = "TEAM_REPLAY"
    if lane == "tennis":
        reverse = hist.assign(
            u=-hist.u, p=-hist.p, pf=hist.pa, pa=hist.pf, y=1 - hist.y
        )
        hist = pd.concat([hist, reverse], ignore_index=True)
    w = np.exp2((hist.known.to_numpy() - day) / 730.5)
    if level == "TEAM_REPLAY":
        z = hist[["p", "q"]].to_numpy()
        scale = np.maximum(
            z.std(axis=0), 0.15 * hist[["u", "v"]].to_numpy().std(axis=0)
        ).clip(0.15)
        r2 = (((z - np.asarray(query)) / scale) ** 2).sum(axis=1)
        # Smooth joint outcomes by proximity to past out-of-year forecasts.
        w *= np.exp(-0.5 * r2 / max(0.25, np.partition(r2, 39)[39]))
    return hist, w / w.sum(), level


def outcome(r, lane, h):
    if r.family == "WINNER" and "corner" in r.contract.lower():
        return None
    if lane == "cricket" and "format" in h:
        odi = h["format"].iloc[0] in ("ODI", "TEST")
        if r.family == "PERIOD" and (
            r.endpoint
            == ("END_OF_COMPLETED_OVER_5" if odi else "END_OF_COMPLETED_BALL_25")
            or (
                not odi
                and r.endpoint == "END_OF_COMPLETED_OVER_6"
                and "powerplay" in r.contract.lower()
                and (
                    "25b" in r.contract.lower()
                    or getattr(r, "card_id", None) == "P-006"
                )
            )
        ):
            return ("FIVE" if odi else "BALL_25"), h.u.to_numpy()
        if r.family == "TEAM_TOTAL" and r.endpoint in (
            "INNINGS_COMPLETE",
            "SCHEDULED_OVERS_OR_ALL_OUT",
            "SCHEDULED_50_OVERS_OR_ALL_OUT"
            if odi
            else "SCHEDULED_100_BALLS_OR_ALL_OUT",
        ):
            return "INNINGS", h.v.to_numpy()
        return None
    if r.family == "PERIOD" and lane == "wnba_half" and r.endpoint == "FIRST_HALF":
        return "HALF", h.u.to_numpy()
    if r.family == "PERIOD":
        if lane == "soccer" and r.endpoint == "FIRST_HALF_INCL_STOPPAGE":
            return "HALF", h.u.to_numpy()
        if lane == "cricket" and r.endpoint == "END_OF_COMPLETED_OVER_6":
            return "SIX", h.u.to_numpy()
    elif r.family == "CORNERS" and lane == "corners":
        return "CORNERS", h.u.to_numpy()
    elif r.family == "TEAM_TOTAL":
        if lane == "cricket":
            if r.endpoint in (
                "INNINGS_COMPLETE",
                "SCHEDULED_20_OVERS_OR_ALL_OUT",
                "SCHEDULED_OVERS_OR_ALL_OUT",
            ):
                return "INNINGS", h.v.to_numpy()
        elif r.subject and r.subject == r.home:
            return "HOME_TOTAL", h.pf.to_numpy()
        elif r.subject and r.subject == r.away:
            return "AWAY_TOTAL", h.pa.to_numpy()
    elif r.family == "TOTAL":
        return "TOTAL", h.v.to_numpy()
    elif r.family in ("HANDICAP", "WINNER") and lane != "cricket":
        if lane == "tennis" and r.family == "WINNER":
            return "MATCH", h.y.to_numpy() - 0.5
        return "MARGIN", (h.pf - h.pa).to_numpy()
    return None


def masks(side, line, v):
    z = {"HOME": v + line, "AWAY": -v + line, "OVER": v - line, "UNDER": line - v}[side]
    return z > 0, z == 0


def eligible(r):
    return (
        r.date < CUT.isoformat()
        and "EARLIEST" not in r.date_basis
        and r.date_basis
        not in {"REPORTING_DATE_UPPER_BOUND", "REGISTER_SETTLEMENT_ORDER"}
    )


def run_card(block, identity, *, history_table=None):
    r = block.iloc[0]
    day = date.fromisoformat(r.date).toordinal()
    uncertain = not eligible(r) or r.date_basis.startswith("MATCHED_")
    if uncertain:
        day = min(day, date(2026, 7, 1).toordinal())
    lane = identity.get("lane") or FOLDER[r.sport]
    if lane == "australian_rules":
        lane = "afl"
    group = identity.get("group") or (
        ("Australian Football" if lane == "afl" else r.sport) + "/" + r.competition
    )
    group = ALIASES.get(group, group)
    if group == "Basketball/WNBA" and block.endpoint.eq("FIRST_HALF").any():
        lane = "wnba_half"
    a, b = r.home, r.away
    if identity.get("date") == r.date and identity.get("a") and identity.get("b"):
        a, b = identity["a"], identity["b"]
    reversed_order = (
        a.casefold() == r.away.casefold() or b.casefold() == r.home.casefold()
    )
    if reversed_order:
        a, b = r.home, r.away
    if uncertain:
        a = b = ""
    if (
        lane == "soccer"
        and not covered(lane, group, day)
        and covered("soccer_ft", group, day)
    ):
        lane = "soccer_ft"
    pools = {}
    lines = []
    usable = []
    for row in block.itertuples():
        lane0 = "corners" if row.family == "CORNERS" else lane
        if lane0 == "soccer_ft" and row.family == "PERIOD":
            lane0 = "soccer"
        base = {
            "row_id": row.Index,
            "card": row.card_id,
            "sport": row.sport,
            "game_key": row.game_key,
            "date": row.date,
            "lane": lane0,
            "group": group,
            "side": row.side,
            "family": row.family,
            "line": row.line,
            "synthetic": row.synthetic_side,
        }
        lines.append(base)
        base["date_basis"] = row.date_basis
        base["as_of"] = date.fromordinal(day).isoformat()
        if row.date >= CUT.isoformat() or identity.get("status") in {
            "NO_ACTION",
            "TIMING_HOLD",
        }:
            base["status"] = "DATE_HOLD"
            continue
        if (
            (reversed_order or identity.get("basis") == "ORDER_CONFLICT_TOTAL_ONLY")
            and lane0 != "cricket"
            and row.family in ("WINNER", "HANDICAP", "TEAM_TOTAL")
        ):
            base["status"] = "ORDER_HOLD"
            continue
        if lane0 not in pools:
            kwargs = (
                {"history_table": history_table} if history_table is not None else {}
            )
            pools[lane0] = distribution(lane0, group, a, b, day, **kwargs)
        if pools[lane0] is None:
            base["status"] = "FORMAT_HOLD" if lane0 == "cricket" else "HISTORY_HOLD"
            continue
        h, w, basis = pools[lane0]
        value = outcome(row, lane0, h)
        if value is None or (row.family != "WINNER" and not row.line):
            base["status"] = "ENDPOINT_HOLD"
            continue
        axis, v = value
        won, push = masks(row.side, float(row.line or 0), v)
        if row.family == "WINNER" and row.sport == "Soccer":
            push = np.zeros_like(push)
        base.update(
            status=basis,
            axis=axis,
            history=len(h),
            last_known=date.fromordinal(int(h.known.max())).isoformat(),
            p=float(w @ won),
            push=float(w @ push),
        )
        if row.synthetic_side == "0" and not uncertain:
            usable.append((base, won, push))
    pairs = []
    for (s, x, px), (t, y, py) in combinations(usable, 2):
        if (
            s["lane"] == "cricket"
            and block.loc[s["row_id"], "subject"] != block.loc[t["row_id"], "subject"]
        ):
            continue
        if s["axis"] == t["axis"] or s["lane"] != t["lane"]:
            continue
        w = pools[s["lane"]][1]
        valid = ~(px | py)
        if w @ valid <= 0:
            continue
        joint = float(w @ (x & y))
        pairs.append(
            {
                "card": r.card_id,
                "sport": r.sport,
                "game_key": r.game_key,
                "date": r.date,
                "first": s["row_id"],
                "second": t["row_id"],
                "basis": s["status"],
                **selection.masses(w, x, y),
                "conditional": joint / float(w @ valid),
                "product": s["p"] * t["p"],
            }
        )
    return lines, pairs


def select(pairs, field):
    return (
        pairs.sort_values(
            ([field, "p_both"] if field == "p_either" else [field])
            + ["first", "second"],
            ascending=([False, False] if field == "p_either" else [False])
            + [True, True],
        )
        .drop_duplicates("game_key")
        .copy()
    )


def grade(pairs, book):
    p = pairs.copy()
    for col in ("first", "second"):
        p[col + "_grade"] = p[col].map(book.result)
        p[col + "_contract"] = p[col].map(book.contract)
    g = p[["first_grade", "second_grade"]]
    p["decided"] = g.isin(["WIN", "LOSS"]).all(axis=1)
    p["settled"] = g.isin(["WIN", "LOSS", "PUSH"]).all(axis=1)
    p["either"] = g.eq("WIN").any(axis=1).astype(int)
    p["both"] = g.eq("WIN").all(axis=1).astype(int)
    return p.set_index("game_key")


def report(pairs, book):
    joint = grade(select(pairs, "p_both"), book)
    product = grade(select(pairs, "product"), book).reindex(joint.index)
    either = grade(select(pairs, "p_either"), book)
    selection.comparisons(either, joint, product)
    groups = [
        ("ALL", joint),
        ("NOVEMBER_ONWARD", joint[joint.date >= "2026-11-01"]),
        *joint.groupby("sport"),
    ]
    rows = []
    for sport, q in groups:
        old = product.loc[q.index]
        matched = q.decided & old.decided
        new = q[matched]
        base = old[matched]
        rows.append(
            {
                "scope": sport,
                "pairs": len(q),
                "matched": len(new),
                "joint_wins": int(new.both.sum()),
                "product_wins": int(base.both.sum()),
                "joint_rate": new.both.mean(),
                "product_rate": base.both.mean(),
                "changed": int(
                    (
                        (new["first"] != base["first"])
                        | (new["second"] != base["second"])
                    ).sum()
                ),
                "brier": ((new.conditional - new.both) ** 2).mean(),
                "mean_decided_probability": new.conditional.mean(),
                "mean_raw_probability": q.p_both.mean(),
            }
        )
    # One million paired game resamples of the win-rate difference.
    # Multinomial sampling of {-1,0,+1} is exactly the empirical bootstrap for this statistic.
    for rec, (_, q) in zip(rows, groups, strict=True):
        old = product.loc[q.index]
        matched = q.decided & old.decided
        delta = (q.both - old.both)[matched]
        if delta.empty:
            continue
        counts = np.bincount(delta.to_numpy(int) + 1, minlength=3)
        samples = np.random.default_rng(1218).multinomial(
            len(delta), counts / len(delta), size=1_000_000
        )
        rec["gain"], rec["loss"] = int(counts[2]), int(counts[0])
        rec["low"], rec["high"] = np.quantile(
            (samples[:, 2] - samples[:, 0]) / len(delta), [0.025, 0.975]
        )
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "comparison.csv", index=False, lineterminator="\n")
    print(out.to_string(index=False))


def main():
    book = pd.read_csv(
        ROOT.parent / "book_lines/BOOK_LINES.csv", dtype=str, keep_default_na=False
    )
    keys = (
        pd.read_csv(OLD / "improve/ledger.csv", keep_default_na=False, dtype=str)
        .set_index("card")
        .to_dict("index")
    )
    lines, pairs = [], []
    safe = book.drop(
        columns=["result", "observed_value", "card_p", "rank", "result_basis", "notes"]
    )
    for card, q in safe.groupby("card_id"):
        l, p = run_card(q, keys.get(card, {}))
        lines.extend(l)
        pairs.extend(p)
    d = pd.DataFrame(lines).set_index("row_id").sort_index()
    assert d.index.equals(book.index)
    d["result"] = book.result
    d.to_csv(ROOT / "replay.csv", lineterminator="\n")
    print(d.status.value_counts())
    report(pd.DataFrame(pairs), book)


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
