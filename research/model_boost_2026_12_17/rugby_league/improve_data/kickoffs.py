"""UTC kick-off times per game (needed to read weather at kick-off).
(3) when neither exists (Super League pages not fetched): an assumed local kick-off by weekday (Thu/Fri 20:00,
Sat/Sun 15:00, else 19:45), basis "assumed_weekday_local"; its error is measured on games with a page.

    python kickoffs.py          # private kickoffs_private.csv: match_id, pool, season, date, venue_id, kickoff_utc, basis

Order of sources: (1) NRL.com match centre startTime (UTC, NRL 2021-2026; best/nrlcom_private.jsonl, read only),
(2) RLP match page "Kick Off  7:50pm (local time)" + the venue's time zone (venues.csv) on the table's local date.
The two are compared where both exist (agreement rate printed and written to results/kickoff_check.csv).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import net  # noqa: E402
import rlp_lineups  # noqa: E402

BASE = rlp_lineups.BASE


def _local(t: str):
    m = re.match(r"\s*(\d{1,2}):(\d{2})\s*([ap]m)", str(t), re.I)
    if not m:
        return None
    h, mi = int(m.group(1)) % 12, int(m.group(2))
    if m.group(3).lower() == "pm":
        h += 12
    return h, mi


def nrlcom_starts(g: pd.DataFrame) -> pd.Series:
    """match_id -> UTC start from NRL.com (joined like best/validate_best.nrlcom_frame: date within 1 day, same score)."""
    p = BASE / "best" / "nrlcom_private.jsonl"
    out = {}
    nrl = g[g.pool == "NRL"]
    key = {}
    for r in nrl.itertuples():
        d = pd.Timestamp(r.date).toordinal()
        for k in ((int(r.home_score), int(r.away_score)), (int(r.away_score), int(r.home_score))):
            key.setdefault(k, []).append((d, r.match_id))
    recs = [json.loads(line) for line in p.open()]
    mc = net.PRIV / "nrlcom_mc_private.csv"           # this agent's NRL.com match-centre fetch (NRLW, older NRL)
    if mc.exists():
        M = pd.read_csv(mc)
        recs += [dict(home_score=r.home_score, away_score=r.away_score, startTime=r.startTime, comp=r.comp,
                      weather=r.weather if isinstance(r.weather, str) else None,
                      groundConditions=r.groundConditions if isinstance(r.groundConditions, str) else None)
                 for r in M.itertuples() if pd.notna(r.home_score) and isinstance(r.startTime, str)]
    wx = {}
    nrlw = g[g.pool == "NRLW"]
    keyw = {}
    for r in nrlw.itertuples():
        d = pd.Timestamp(r.date).toordinal()
        for k in ((int(r.home_score), int(r.away_score)), (int(r.away_score), int(r.home_score))):
            keyw.setdefault(k, []).append((d, r.match_id))
    for r in recs:
        if r.get("comp") == 161:
            if r.get("home_score") is None or not r.get("startTime"):
                continue
            st = pd.Timestamp(r["startTime"])
            d = st.tz_convert("Australia/Sydney").toordinal()
            c = [m for day, m in keyw.get((int(r["home_score"]), int(r["away_score"])), []) if abs(day - d) <= 1]
            if len(c) == 1:
                out[c[0]] = st.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
                wx[c[0]] = (r.get("weather"), r.get("groundConditions"))
            continue
        if r.get("home_score") is None or not r.get("startTime"):
            continue
        st = pd.Timestamp(r["startTime"])
        d = st.tz_convert("Australia/Sydney").toordinal()
        c = [m for day, m in key.get((int(r["home_score"]), int(r["away_score"])), []) if abs(day - d) <= 1]
        if len(c) == 1:
            out[c[0]] = st.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            wx[c[0]] = (r.get("weather"), r.get("groundConditions"))
    # NRL.com weather / ground words (timing undocumented: may be filled in after kick-off), same rule as best/
    rows = []
    for mid, (w, gr) in wx.items():
        w, gr = (w or "").lower(), (gr or "").lower()
        rows.append(dict(match_id=mid,
                         nrlcom_rain=float(bool(re.search(r"rain|shower|wet|storm|drizzle", w))) if w else np.nan,
                         nrlcom_wet_ground=float(bool(re.search(r"wet|heavy|soft", gr))) if gr else np.nan))
    X = pd.DataFrame(rows)
    if len(X):
        X["nrlcom_wet"] = np.where(X.nrlcom_rain.notna() | X.nrlcom_wet_ground.notna(),
                                   np.clip(X.nrlcom_rain.fillna(0) + X.nrlcom_wet_ground.fillna(0), 0, 1), np.nan)
        X.to_csv(net.PRIV / "nrlcom_weather_private.csv", index=False)
    return pd.Series(out, dtype=object)


def build():
    g = rlp_lineups.games()
    g = g[(g.season >= 2014) & (g.pool.isin(["NRL", "NRLW", "ORIGIN", "W_ORIGIN"]) | g.is_sl)].drop_duplicates("match_id")
    V = pd.read_csv(HERE / "venues.csv").set_index("venue_id")
    Pg = pd.read_csv(net.PRIV / "rlp_pages_private.csv").drop_duplicates("match_id").set_index("match_id")
    N = nrlcom_starts(g)
    rows, chk, chk_sl = [], [], []
    for r in g.itertuples():
        pool = "SL" if r.is_sl else r.pool
        vid = int(r.venue_id) if pd.notna(r.venue_id) else None
        tz = V.tz.get(vid) if vid is not None else None
        rlp_utc = None
        if r.match_id in Pg.index and tz:
            hm = _local(Pg.at[r.match_id, "kickoff_local"])
            if hm:
                loc = pd.Timestamp(r.date) + pd.Timedelta(hours=hm[0], minutes=hm[1])
                try:
                    rlp_utc = loc.tz_localize(tz, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC")
                except Exception:
                    rlp_utc = None
        nrl_utc = pd.Timestamp(N[r.match_id]) if r.match_id in N.index else None
        if rlp_utc is not None and pool == "SL":
            wd = pd.Timestamp(r.date).weekday()
            hh = 20 if wd in (3, 4) else 15 if wd in (5, 6) else 19.75
            ass = (pd.Timestamp(r.date) + pd.Timedelta(hours=hh)).tz_localize(tz, ambiguous=True,
                                                                               nonexistent="shift_forward")
            chk_sl.append(dict(match_id=r.match_id, diff_min=(ass - rlp_utc).total_seconds() / 60))
        if nrl_utc is not None and rlp_utc is not None:
            chk.append(dict(match_id=r.match_id, pool=pool, season=r.season,
                            diff_min=(rlp_utc - nrl_utc).total_seconds() / 60))
        ko, basis = (nrl_utc, "nrlcom_startTime") if nrl_utc is not None else (rlp_utc, "rlp_local+venue_tz") \
            if rlp_utc is not None else (None, "none")
        if ko is None and tz:   # assumed local kick-off by weekday (Super League pages not yet fetched): flagged
            wd = pd.Timestamp(r.date).weekday()
            hh = 20 if wd in (3, 4) else 15 if wd in (5, 6) else 19.75
            loc = pd.Timestamp(r.date) + pd.Timedelta(hours=hh)
            try:
                ko, basis = loc.tz_localize(tz, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC"), \
                    "assumed_weekday_local"
            except Exception:
                pass
        rows.append(dict(match_id=r.match_id, pool=pool, season=r.season, date=r.date, venue_id=vid, tz=tz,
                         home_key=r.home_key, away_key=r.away_key,
                         kickoff_utc=ko.strftime("%Y-%m-%dT%H:%M:%SZ") if ko is not None else None, kickoff_basis=basis))
    K = pd.DataFrame(rows)
    K.to_csv(net.PRIV / "kickoffs_private.csv", index=False)
    C = pd.DataFrame(chk)
    if len(C):
        s = C.assign(agree_15min=(C.diff_min.abs() <= 15)).groupby(["pool", "season"]).agg(n=("diff_min", "size"),
                                                                                  agree_15min=("agree_15min", "mean"),
                                                                                  median_diff_min=("diff_min", "median"))
        s.to_csv(HERE / "results" / "kickoff_check.csv")
        print(s.to_string())
    if chk_sl:
        A = pd.DataFrame(chk_sl)
        print("SL assumed vs page kick-off: n", len(A), "within 60 min", round(float((A.diff_min.abs() <= 60).mean()), 3),
              "within 150 min", round(float((A.diff_min.abs() <= 150).mean()), 3))
    print(K.groupby(["pool", "kickoff_basis"]).size().unstack(fill_value=0).to_string())
    return K


if __name__ == "__main__":
    build()
