#!/usr/bin/env python3
"""Gap-fill normaliser, cricket, 17 Dec 2026.  Run: python3 -I normalize.py

Reads the two Cricsheet mirrors captured by capture.py and writes, deterministically:
  private  matches.csv      rows for the gap scope-years only (spec schema)
  private  incomplete.csv   matches of a gap scope-year where a listed team never batted (no score to report)
  repo     coverage.csv, conflicts.csv, crosscheck_summary.csv
Nothing is inferred: innings totals are the sum of the 'runs.total' of every delivery in the source file plus
any 'penalty_runs' the file records for that innings; super-over innings are not added to the totals.
No betting or fantasy fields exist in the source files, so none are dropped.
"""
import csv, io, json, os, re, zipfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/cricket")
RAW = os.path.join(PRIV, "raw")
GAPS = "/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv"
WIN_LO, WIN_HI = "2011-12-16", "2026-12-15"
S1, S2 = "cricsheet_mirror_saravanan_2025_08", "cricsheet_mirror_yash006_2026_02"

TRI = re.compile(r"Tri-Series|Tri-Nation|Triangular", re.I)
# Named three-team ODI tournaments whose Cricsheet event name does not contain the word "tri".
ODI_TRI_ALLOW = {("Commonwealth Bank Series", "2011/12")}  # Australia, India, Sri Lanka; 12 league games + 3 finals
W_ASIA = {"Asian Cricket Council Women's Twenty20 Asia Cup", "Women's Twenty20 Asia Cup", "Women's Asia Cup"}


def gap_years():
    g = {}
    with open(GAPS, newline="") as f:
        for r in csv.DictReader(f):
            if r["sport"] == "Cricket":
                g[r["competition"]] = set(r["missing_slices"].split())
    return g


def scopes_for(info):
    """Return the list of gap scopes this match truly belongs to (by gender, format and event name)."""
    out = []
    g, mt = info.get("gender"), info.get("match_type")
    if info.get("team_type") != "international":
        return out
    ev = (info.get("event") or {}).get("name", "")
    season = str(info.get("season", ""))
    if mt == "ODI":
        out.append("Cricket/Men's ODI" if g == "male" else "Cricket/Women's ODI")
        if g == "male" and (TRI.search(ev) or (ev, season) in ODI_TRI_ALLOW):
            out.append("Cricket/ODI Tri-Series")
    elif mt == "T20":
        out.append("Cricket/Men's T20I" if g == "male" else "Cricket/Women's T20I")
        if g == "male" and ev.startswith("Namibia ") and TRI.search(ev):
            out.append("Cricket/Namibia T20I Tri-Series")
        if g == "female" and ev in W_ASIA:
            out.append("Cricket/Women's T20 Asia Cup")
    return out


def innings_summary(j):
    """team -> (runs, wickets, 'overs.balls') for regular innings only; plus count of super-over innings."""
    res, so = {}, 0
    for inn in j.get("innings", []):
        if inn.get("super_over"):
            so += 1
            continue
        runs = wk = legal = 0
        for ov in inn.get("overs", []):
            for d in ov.get("deliveries", []):
                runs += d["runs"]["total"]
                wk += len(d.get("wickets", []))
                ex = d.get("extras", {})
                if "wides" not in ex and "noballs" not in ex:
                    legal += 1
        pen = inn.get("penalty_runs") or {}
        runs += int(pen.get("pre", 0)) + int(pen.get("post", 0))
        team = inn["team"]
        if team in res:  # a second regular innings for one team would not be a limited-overs match
            raise ValueError("two regular innings for " + team)
        res[team] = (runs, wk, legal)
    return res, so


def overs_txt(legal, bpo):
    return "%d.%d" % (legal // bpo, legal % bpo)


def outcome_txt(o):
    if "winner" in o:
        by = o.get("by", {})
        how = " ".join("by %s %s" % (v, k) for k, v in by.items()) if by else ""
        s = "%s won %s" % (o["winner"], how)
    elif "eliminator" in o:
        s = "tie; %s won eliminator" % o["eliminator"]
    elif "bowl_out" in o:
        s = "tie; %s won bowl-out" % o["bowl_out"]
    else:
        s = str(o.get("result", "unknown"))
    if o.get("result") and "winner" not in o and ("eliminator" in o or "bowl_out" in o):
        pass
    if o.get("method"):
        s += " (%s)" % o["method"]
    return s.strip()


def endpoint(info, so):
    base = "ODI" if info["match_type"] == "ODI" else "T20"
    o = info["outcome"]
    if o.get("result") == "no result":
        return base + "_NO_RESULT"
    if "eliminator" in o or "bowl_out" in o or so:
        return base + "_TIE_SUPER_OVER_SEPARATE"
    if o.get("result") == "tie":
        return base + "_TIE"
    if o.get("method"):
        return base + "_DLS"
    return base


def stage(info):
    ev = info.get("event") or {}
    if ev.get("stage"):
        return re.sub(r"[^A-Z0-9]+", "_", str(ev["stage"]).upper()).strip("_")
    if ev.get("group"):
        return "GROUP"
    return ""


def build_row(scope, mid, j, sid):
    info = j["info"]
    t1, t2 = info["teams"]
    inn, so = innings_summary(j)
    bpo = info.get("balls_per_over", 6)
    ev = info.get("event") or {}

    def side(t):
        if t not in inn:
            return "did not bat"
        r, w, l = inn[t]
        return "%d/%d (%s ov)" % (r, w, overs_txt(l, bpo))
    ref = ["cricsheet:%s" % mid, "event=%s" % ev.get("name", ""),
           "match_no=%s" % ev.get("match_number", ""), "venue=%s" % info.get("venue", ""),
           "result=%s" % outcome_txt(info["outcome"]), "%s %s" % (t1, side(t1)), "%s %s" % (t2, side(t2))]
    if len(info["dates"]) > 1:
        ref.append("all_dates=%s" % "/".join(info["dates"]))
    if so:
        ref.append("super_over_innings=%d (not in totals)" % so)
    row = dict(scope=scope, sport="Cricket", season=str(info.get("season", "")), date=info["dates"][0],
               home=t1, away=t2,
               home_score=inn[t1][0] if t1 in inn else "", away_score=inn[t2][0] if t2 in inn else "",
               neutral="", stage=stage(info), endpoint=endpoint(info, so), source_id=sid,
               source_ref=" | ".join(ref))
    return row


def iter_s1():
    base = os.path.join(RAW, S1, "repo", "Raw_Json_Files")
    for sub in ("odis_json", "t20s_json"):
        d = os.path.join(base, sub)
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                with open(os.path.join(d, n), "rb") as f:
                    yield n[:-5], json.loads(f.read())


def iter_s2():
    for z in ("odis_json.zip", "t20s_json.zip"):
        zf = zipfile.ZipFile(os.path.join(RAW, S2, z))
        for n in sorted(zf.namelist()):
            if n.endswith(".json"):
                yield os.path.basename(n)[:-5], json.loads(zf.read(n))


COLS = "scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref".split(",")


def main():
    gaps = gap_years()
    rows, incomplete = [], []
    per_src = {S1: {}, S2: {}}       # (scope, match id) -> row, for the cross-check
    seen_window = {S1: Counter(), S2: Counter()}
    for sid, it in ((S1, iter_s1()), (S2, iter_s2())):
        for mid, j in it:
            info = j["info"]
            date = info["dates"][0]
            if not (WIN_LO <= date <= WIN_HI):
                continue
            for scope in scopes_for(info):
                seen_window[sid][(scope, date[:4])] += 1
                if date[:4] not in gaps.get(scope, ()):
                    continue
                row = build_row(scope, mid, j, sid)
                per_src[sid][(scope, mid)] = row
                if row["home_score"] == "" or row["away_score"] == "":
                    incomplete.append(row)
                else:
                    rows.append(row)
    rows.sort(key=lambda r: (r["scope"], r["date"], r["home"], r["away"], r["source_id"], r["source_ref"]))
    incomplete.sort(key=lambda r: (r["scope"], r["date"], r["home"], r["away"], r["source_id"]))
    for name, data in (("matches.csv", rows), ("incomplete.csv", incomplete)):
        with open(os.path.join(PRIV, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, COLS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)

    # coverage
    cov = defaultdict(list)
    for r in rows:
        cov[(r["scope"], r["date"][:4], r["source_id"])].append(r)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("scope,year,source_id,rows,first_date,last_date,endpoint_mix".split(","))
        for k in sorted(cov):
            rs = cov[k]
            mix = Counter(r["endpoint"] for r in rs)
            w.writerow([*k, len(rs), min(r["date"] for r in rs), max(r["date"] for r in rs),
                        " ".join("%s:%d" % kv for kv in sorted(mix.items()))])

    # cross-check the two snapshots, match id by match id
    conf, summ = [], Counter()
    keys = sorted(set(per_src[S1]) | set(per_src[S2]))
    for k in keys:
        a, b = per_src[S1].get(k), per_src[S2].get(k)
        scope, mid = k
        yr = (a or b)["date"][:4]
        if a and b:
            diffs = [c for c in ("date", "home", "away", "home_score", "away_score", "endpoint", "season")
                     if str(a[c]) != str(b[c])]
            if a["source_ref"] != b["source_ref"]:
                diffs.append("source_ref")
            if diffs:
                summ[(scope, yr, "differ")] += 1
                conf.append([scope, a["date"], a["home"], a["away"], "cricsheet:" + mid, ";".join(diffs),
                             "|".join(str(a[c]) for c in ("date", "home_score", "away_score", "endpoint")),
                             "|".join(str(b[c]) for c in ("date", "home_score", "away_score", "endpoint")),
                             "NOT_RESOLVED (no third source)"])
            else:
                summ[(scope, yr, "identical")] += 1
        elif a:
            summ[(scope, yr, "only_" + S1)] += 1
            conf.append([scope, a["date"], a["home"], a["away"], "cricsheet:" + mid, "missing_in_" + S2,
                         "present", "absent", "NOT_RESOLVED"])
        else:
            late = b["date"] > "2025-06-29"
            summ[(scope, yr, "only_" + S2 + ("_after_S1_snapshot" if late else ""))] += 1
            if not late:
                conf.append([scope, b["date"], b["home"], b["away"], "cricsheet:" + mid, "missing_in_" + S1,
                             "absent", "present", "NOT_RESOLVED (added to Cricsheet after the older snapshot?)"])
    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("scope,date,home,away,match_ref,fields_differing,%s,%s,resolution" % (S1, S2)).split(","))
        w.writerows(conf)
    with open(os.path.join(HERE, "crosscheck_summary.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["scope", "year", "status", "matches"])
        for k in sorted(summ):
            w.writerow([*k, summ[k]])

    # facts used by still_open.csv / NOTES.md (printed, not written)
    for sid in (S1, S2):
        dec = {k: v for k, v in seen_window[sid].items() if k[1] == "2011"}
        print(sid, "rows in 16-31 Dec 2011 by scope:", dec or "none")
    print("matches.csv rows:", len(rows), "| incomplete:", len(incomplete), "| conflicts:", len(conf))


if __name__ == "__main__":
    main()
