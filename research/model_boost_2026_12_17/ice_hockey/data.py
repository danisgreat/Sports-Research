#!/usr/bin/env python3
"""Ice hockey model boost (17 Dec 2026): assemble the dated training table with receipts.

Inputs (all private, outside Git):
  ~/sports_private_data/model_boost_2026_12_17/ice_hockey/raw/flashscore/<slug>/  season results pages captured by
      research/audit_2026_12_17/gap_fill/ice_hockey_r4/fs_browser.js (page.html + the feed blocks the page itself
      received + meta.json with sha256 of every file). Fields read: AA event id, AD unix start, AE/AF clubs,
      AG/AH final incl. OT and the shootout goal, AT/AU score after regulation, AC status (3 regulation, 10 after
      OT, 11 after shootout). No odds field is read or written.
  ~/sports_private_data/audit_20261217/gap_fill/combined.csv  (fit_allowed=1 rows only) for competitions this
      capture does not cover (junior leagues, Kazakhstan, Latvia, AIHL finals).
Outputs (private): tables/games.csv, tables/receipts.csv, tables/coverage.csv, tables/crosscheck.csv

Usage: python3 -I data.py
"""
import collections
import csv
import datetime as dt
import glob
import json
import os
import re

import numpy as np
import pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
RAW = os.path.join(PRIV, "raw", "flashscore")
TAB = os.path.join(PRIV, "tables")
GAP = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/combined.csv")
WINDOW = ("2009-07-01", "2026-12-16")

FS_COMP = {
    "usa__nhl": "NHL", "russia__khl": "KHL", "usa__ahl": "AHL", "sweden__shl": "SHL",
    "sweden__hockeyallsvenskan": "HockeyAllsvenskan", "finland__liiga": "Liiga", "germany__del": "DEL",
    "czech-republic__extraliga": "Czech Extraliga", "switzerland__national-league": "Swiss National League",
    "denmark__metal-ligaen": "Denmark Metal Ligaen", "australia__aihl": "AIHL",
}
# gap-fill scopes used only where the Flashscore capture above has nothing
GAP_ONLY = {
    "Ice Hockey/Czech U20 Extraliga": "Czech U20 Extraliga", "Ice Hockey/Finland U20 SM-sarja": "Finland U20 SM-sarja",
    "Ice Hockey/Jastar Hokei Ligasy": "Jastar Hokei Ligasy", "Ice Hockey/Kazakhstan Pro Hokei Ligasy": "Kazakhstan Pro Hokei Ligasy",
    "Ice Hockey/Latvia Premjerliga": "Latvia Premjerliga",
}
# official gap-fill sources used as an independent cross-check of the Flashscore rows
XCHECK = {"liiga_api_v2": "Liiga", "hokejcz_elh": "Czech Extraliga", "swehockey_stats": None}


def fs_parse(text):
    out, hdr = [], None
    for rec in text.split("¬~"):
        f = dict(x.split("÷", 1) for x in rec.split("¬") if "÷" in x)
        if "ZA" in f:
            hdr = f
        elif "AA" in f:
            out.append((hdr, f))
    return out


def page_feed(h):
    i = h.find("initialFeeds['results']")
    if i < 0:
        return ""
    j = h.find("`", i)
    k = h.find("`", j + 1)
    return h[j + 1:k]


def stage_of(za):
    suf = za.split(":", 1)[1] if ":" in za else za
    suf = suf.strip()
    parts = suf.split(" - ", 1)
    s = parts[1].strip().lower() if len(parts) > 1 else ""
    if "all star" in s or "all-star" in s:
        return None
    if "pre-season" in s or "preseason" in s:
        return "PRESEASON"
    if s == "":
        return "REG"
    if "play off" in s or "playoff" in s or "final" in s:
        return "PLAYOFF"
    return "OTHER:" + s


def flashscore_rows():
    rows, receipts, skipped = [], [], collections.Counter()
    seen = set()
    for d in sorted(glob.glob(RAW + "/*__*/")):
        slug = os.path.basename(d.rstrip("/"))
        mp = os.path.join(d, "meta.json")
        if not os.path.exists(mp):
            continue
        meta = json.load(open(mp))
        pref = re.sub(r"-(\d{4}(-\d{4})?|CURRENT)$", "", slug)
        comp = FS_COMP.get(pref)
        if comp is None:
            continue
        receipts.append(dict(file=slug + "/page.html", url=meta["url"], retrieved_utc=meta["retrieved_utc"],
                             sha256=meta.get("page_sha256", ""), bytes=meta.get("page_bytes", "")))
        for fd in meta.get("feeds", []):
            receipts.append(dict(file=slug + "/" + fd["file"], url=fd["url"], retrieved_utc=meta["retrieved_utc"],
                                 sha256=fd["sha256"], bytes=fd["bytes"]))
        h = open(d + "page.html", encoding="utf8").read()
        ev = [(x, "page.html") for x in fs_parse(page_feed(h))]
        for f in sorted(glob.glob(d + "feed_*.txt")):
            ev += [(x, os.path.basename(f)) for x in fs_parse(open(f, encoding="utf8").read())]
        for (hd, f), src in ev:
            if f["AA"] in seen:
                continue
            seen.add(f["AA"])
            st = stage_of(hd["ZA"] if hd else "")
            if st is None:
                skipped[(comp, "ALL_STAR")] += 1
                continue
            ac = f.get("AC")
            if ac not in ("3", "10", "11"):
                skipped[(comp, "STATUS_%s" % ac)] += 1
                continue
            hs, as_ = f.get("AG", ""), f.get("AH", "")
            if not (hs.isdigit() and as_.isdigit()):
                skipped[(comp, "NO_SCORE")] += 1
                continue
            hs, as_ = int(hs), int(as_)
            rh, ra = f.get("AT", ""), f.get("AU", "")
            if ac == "3":
                if hs == as_:
                    skipped[(comp, "LEVEL_REG_FINAL")] += 1
                    continue
                rh, ra, dec = hs, as_, "REG"
            else:
                dec = "OT" if ac == "10" else "SO"
                if abs(hs - as_) != 1:
                    skipped[(comp, "OT_MARGIN_NOT_1")] += 1
                    continue
                rh = ra = min(hs, as_)
                if f.get("AT", "").isdigit() and int(f["AT"]) != rh:
                    skipped[(comp, "REG_FIELD_DISAGREES")] += 1
            c = "NHL Preseason" if (comp == "NHL" and st == "PRESEASON") else comp
            ts = int(f["AD"])
            rows.append(dict(comp=c, stage=st, ts=ts,
                             date=dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d"),
                             home=f.get("AE") or f.get("CX", ""), away=f.get("AF", ""), hg=hs, ag=as_,
                             reg_h=int(rh), reg_a=int(ra), decided=dec, neutral=0, source="flashscore_results",
                             ref="flashscore/%s/%s#%s" % (slug, src, f["AA"])))
    return rows, receipts, skipped


def gap_rows(fs_comps_years):
    g = pd.read_csv(GAP, low_memory=False)
    g = g[g.sport.eq("Ice Hockey") & g.fit_allowed.eq(1) & g.scope.isin(GAP_ONLY)]
    g = g[g.endpoint.isin(["FINAL_REG", "FINAL_INCL_OT", "FINAL_INCL_SO"])]
    # one source per competition-year: keep the source with most rows
    g["comp"] = g.scope.map(GAP_ONLY)
    cnt = g.groupby(["comp", "year", "source_id"]).size().rename("n").reset_index()
    best = cnt.sort_values("n").drop_duplicates(["comp", "year"], keep="last")
    g = g.merge(best[["comp", "year", "source_id"]], on=["comp", "year", "source_id"])
    out = []
    for r in g.itertuples(index=False):
        hs, as_ = int(r.home_score), int(r.away_score)
        if r.endpoint == "FINAL_REG":
            if hs == as_:
                continue
            rh, ra, dec = hs, as_, "REG"
        else:
            if abs(hs - as_) != 1:
                continue
            rh = ra = min(hs, as_)
            dec = "OT" if r.endpoint == "FINAL_INCL_OT" else "SO"
        ts = int(pd.Timestamp(r.date + " 17:00", tz="UTC").timestamp())
        out.append(dict(comp=r.comp, stage=str(r.stage), ts=ts, date=r.date, home=r.home, away=r.away, hg=hs, ag=as_,
                        reg_h=rh, reg_a=ra, decided=dec, neutral=int(str(r.neutral) in ("1", "1.0", "True")),
                        source=r.source_id, ref=str(r.source_ref)[:120]))
    return out


MP = os.path.join(PRIV, "raw", "moneypuck", "all_teams.csv")


def moneypuck(d):
    """NHL expected goals per game (MoneyPuck game-by-game team file, situation 'all'): xG and shot attempts for
    each side, joined to the Flashscore NHL rows on local date (Flashscore UTC date - 0/1 day) and club mapping
    learnt from co-occurrence. Box statistics enter the model only lagged (after the game's date)."""
    if not os.path.exists(MP):
        return d
    m = pd.read_csv(MP, usecols=["gameId", "playerTeam", "home_or_away", "gameDate", "situation", "xGoalsFor",
                                 "shotAttemptsFor", "goalsFor"])
    m = m[m.situation.eq("all")]
    h = m[m.home_or_away.eq("HOME")].rename(columns={"playerTeam": "mh", "xGoalsFor": "xg_h",
                                                       "shotAttemptsFor": "sa_h", "goalsFor": "mg_h"})
    a = m[m.home_or_away.eq("AWAY")].rename(columns={"playerTeam": "ma", "xGoalsFor": "xg_a",
                                                       "shotAttemptsFor": "sa_a", "goalsFor": "mg_a"})
    g = h[["gameId", "gameDate", "mh", "xg_h", "sa_h", "mg_h"]].merge(
        a[["gameId", "ma", "xg_a", "sa_a", "mg_a"]], on="gameId")
    g["ldate"] = pd.to_datetime(g.gameDate.astype(str)).dt.strftime("%Y-%m-%d")
    nhl = d[d.comp.eq("NHL")]
    cand = []
    for off in (0, 1):
        x = g.copy()
        x["date"] = (pd.to_datetime(x.ldate) + pd.Timedelta(days=off)).dt.strftime("%Y-%m-%d")
        cand.append(x.merge(nhl[["date", "home", "away", "reg_h", "reg_a"]], on="date"))
    c = pd.concat(cand)
    c = c[(c.mg_h - c.reg_h).abs().le(1) & (c.mg_a - c.reg_a).abs().le(1)]
    pairs = pd.concat([c[["mh", "home"]].set_axis(["abbr", "name"], axis=1), c[["ma", "away"]].set_axis(["abbr", "name"], axis=1)])
    cnt = pairs.value_counts().rename("n").reset_index()
    mp = cnt.sort_values("n").drop_duplicates("abbr", keep="last").set_index("abbr").name.to_dict()
    g["home"], g["away"] = g.mh.map(mp), g.ma.map(mp)
    out = []
    for off in (0, 1):
        x = g.copy()
        x["date"] = (pd.to_datetime(x.ldate) + pd.Timedelta(days=off)).dt.strftime("%Y-%m-%d")
        out.append(x[["date", "home", "away", "xg_h", "xg_a", "sa_h", "sa_a"]])
    x = pd.concat(out).drop_duplicates(["date", "home", "away"], keep=False)
    d = d.merge(x, on=["date", "home", "away"], how="left")
    d.loc[~d.comp.eq("NHL"), ["xg_h", "xg_a", "sa_h", "sa_a"]] = np.nan
    pd.Series(mp).rename("flashscore_name").to_csv(os.path.join(TAB, "moneypuck_club_map.csv"))
    print("MoneyPuck xG joined to", int(d.xg_h.notna().sum()), "of", int(d.comp.eq("NHL").sum()), "NHL rows")
    return d


def crosscheck(fs):
    """Compare Flashscore rows with official-source gap-fill rows (liiga.fi API, hokej.cz, swehockey)."""
    g = pd.read_csv(GAP, low_memory=False)
    g = g[g.source_id.isin(["liiga_api_v2", "hokejcz_elh", "swehockey_stats"])]
    g = g[g.endpoint.isin(["FINAL_REG", "FINAL_INCL_OT", "FINAL_INCL_SO"])]
    scope = {"Ice Hockey/Liiga": "Liiga", "Ice Hockey/Czech Extraliga": "Czech Extraliga",
             "Ice Hockey/SHL": "SHL", "Ice Hockey/HockeyAllsvenskan": "HockeyAllsvenskan"}
    g = g[g.scope.isin(scope)]
    g["comp"] = g.scope.map(scope)
    res = []
    for comp, gg in g.groupby("comp"):
        f = fs[fs.comp.eq(comp)]
        if f.empty:
            continue
        key = collections.defaultdict(list)
        for r in f.itertuples(index=False):
            key[(r.date, r.hg, r.ag)].append(r)
        n = ok = 0
        for r in gg.itertuples(index=False):
            if r.date < f.date.min() or r.date > f.date.max():
                continue
            n += 1
            d0 = dt.date.fromisoformat(r.date)
            hit = any(key.get(((d0 + dt.timedelta(days=k)).isoformat(), int(r.home_score), int(r.away_score)))
                      for k in (-1, 0, 1))
            ok += hit
        res.append(dict(comp=comp, official_rows_in_range=n, matched_date_pm1_and_score=ok,
                        share=round(ok / n, 4) if n else np.nan))
    return pd.DataFrame(res)


def main():
    os.makedirs(TAB, exist_ok=True)
    rows, receipts, skipped = flashscore_rows()
    fs = pd.DataFrame(rows)
    gp = pd.DataFrame(gap_rows(set()))
    d = pd.concat([fs, gp], ignore_index=True)
    d = d[(d.date >= WINDOW[0]) & (d.date <= WINDOW[1])]
    d = d[d.home.ne("") & d.away.ne("") & d.home.ne(d.away)]
    # same clubs, same day, same score from two pages (CURRENT vs dated slug) -> keep one
    d = d.drop_duplicates(["comp", "date", "home", "away", "hg", "ag"])
    d = moneypuck(d)
    d = d.sort_values(["ts", "comp", "home"]).reset_index(drop=True)
    d.to_csv(os.path.join(TAB, "games.csv"), index=False)
    pd.DataFrame(receipts).to_csv(os.path.join(TAB, "receipts.csv"), index=False)
    pd.DataFrame([dict(comp=k[0], reason=k[1], n=v) for k, v in sorted(skipped.items())]).to_csv(
        os.path.join(TAB, "skipped.csv"), index=False)
    d["year"] = d.date.str[:4]
    cov = d.groupby(["comp", "year"]).size().unstack(fill_value=0)
    cov.to_csv(os.path.join(TAB, "coverage.csv"))
    xc = crosscheck(fs) if len(fs) else pd.DataFrame()
    xc.to_csv(os.path.join(TAB, "crosscheck.csv"), index=False)
    print(len(d), "rows")
    print(cov.to_string())
    print(xc.to_string())
    print(d.groupby("comp").decided.value_counts(normalize=True).unstack().round(3).to_string())


if __name__ == "__main__":
    main()
