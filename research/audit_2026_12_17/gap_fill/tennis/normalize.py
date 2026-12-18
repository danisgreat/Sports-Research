"""Raw tennis files -> matches.csv (private) plus coverage.csv, conflicts.csv, still_open.csv (here).

Run: python3 -I normalize.py      Deterministic; reads only the files capture.py downloaded.
No betting columns are read from the tennis-data.co.uk copies; only result columns are kept.
"""
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/audit_20261217/gap_fill/tennis"
RAW = PRIV / "raw"
START, END = "2011-12-16", "2026-12-15"
COLS = "scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref".split(",")


def yrs(s):
    return {int(x) for x in s.split()}


ALL = "2011 2012 2013 2014 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026"
# Missing calendar years per scope, copied from GAPS.csv (17 Dec 2026).
GAPS = {
    "Tennis/ATP Almaty": yrs("2011 2012 2013 2014 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024"),
    "Tennis/ATP Challenger Tour": yrs("2011 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025 2026"),
    "Tennis/ATP Shanghai Masters": yrs("2011 2020 2021 2022"),
    "Tennis/ATP Stockholm Open": yrs("2011 2013 2020 2023 2026"),
    "Tennis/ATP Winston-Salem": yrs("2011 2012 2013 2014 2016 2017 2018 2020 2021"),
    "Tennis/ITF M15": yrs(ALL),
    "Tennis/ITF M25": yrs(ALL),
    "Tennis/US Open Men": yrs("2011"),
    "Tennis/US Open Men's Qualifying": yrs("2011 2012 2013 2014 2015 2016 2017 2018 2019 2020 2023 2025"),
    "Tennis/US Open Women": yrs("2011"),
    "Tennis/UTR PTT Clemson Men": yrs(ALL),
    "Tennis/WTA 125": yrs(ALL),
    "Tennis/WTA Korea Open": yrs("2011 2012 2013 2014 2016 2017 2018 2020 2021 2023 2026"),
    "Tennis/WTA Limoges (date conflict)": yrs(ALL),
    "Tennis/WTA Singapore": yrs("2011 2012 2013 2014 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025"),
}

SET = re.compile(r"(\d+)-(\d+)(\(\d+\))?$")
BRK = re.compile(r"\[(\d+)-(\d+)\](\(\d+\))?$")
RET_TOKENS = {"RET", "RE", "Ret'd", "DEF", "Def.", "Default"}
WO_TOKENS = {"W/O", "Walkover"}


def sets_from_score(score, best_of=""):
    """Return (winner_sets, loser_sets, status) or (None, None, reason). Counts only what the string shows.

    status OK = every set finished and the winner has the sets needed (from the source's best_of, else 2);
    RET = the source marks a retirement or default; INCOMPLETE = the string stops early with no mark.
    """
    toks = score.split()
    if not toks:
        return None, None, "EMPTY_SCORE"
    if any(t in WO_TOKENS for t in toks):
        return None, None, "WALKOVER"
    ret = short = False
    w = l = 0
    for t in toks:
        if t in RET_TOKENS or t.startswith("RET+"):
            ret = True
            continue
        m = BRK.match(t)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a == b:
                return None, None, "UNPARSEABLE_SCORE"
            w, l = (w + 1, l) if a > b else (w, l + 1)
            continue
        m = SET.match(t)
        if not m:
            return None, None, "UNPARSEABLE_SCORE"
        a, b, tb = int(m.group(1)), int(m.group(2)), m.group(3)
        hi, lo = max(a, b), min(a, b)
        complete = bool(tb) or (hi >= 6 and hi - lo >= 2) or (hi == 7 and lo in (5, 6)) or (hi >= 10 and hi - lo >= 2)
        if a == b:
            complete = False
        if not complete:
            short = True
            continue  # unfinished set (retirement) or a short format this parser does not judge
        w, l = (w + 1, l) if a > b else (w, l + 1)
    if ret:
        return w, l, "RET"
    need = int(best_of) // 2 + 1 if best_of.strip().isdigit() else 2
    if short or w != need or w <= l:
        return w, l, "INCOMPLETE"
    return w, l, "OK"


def iso(d8):
    return f"{d8[:4]}-{d8[4:6]}-{d8[6:8]}" if re.fullmatch(r"\d{8}", d8) else ""


def norm(name):
    s = unicodedata.normalize("NFKD", name)
    return re.sub(r"[^a-z]", "", "".join(c for c in s if not unicodedata.combining(c)).lower())


def qual(r):
    return bool(re.fullmatch(r"Q\d", r))


def scope_sack_atp_main(r):
    if r["tourney_level"] != "A" or qual(r["round"]):
        return None
    return {"Almaty": "Tennis/ATP Almaty", "Stockholm": "Tennis/ATP Stockholm Open",
            "Winston-Salem": "Tennis/ATP Winston-Salem"}.get(r["tourney_name"])


def scope_tml(r):
    if r["tourney_level"] != "250" or qual(r["round"]):
        return None
    return {"Almaty": "Tennis/ATP Almaty", "Stockholm": "Tennis/ATP Stockholm Open",
            "Winston-Salem": "Tennis/ATP Winston-Salem", "Winston Salem": "Tennis/ATP Winston-Salem"}.get(r["tourney_name"])


def scope_sack_qc(r):
    if r["tourney_level"] == "C" and not qual(r["round"]):
        return "Tennis/ATP Challenger Tour"
    if r["tourney_level"] == "G" and r["tourney_name"].lower() == "us open" and qual(r["round"]):
        return "Tennis/US Open Men's Qualifying"
    return None


def scope_sack_fut(r):
    if qual(r["round"]):
        return None
    lv, nm = r["tourney_level"], r["tourney_name"]
    if lv == "15" or (lv == "S" and nm.startswith("M15 ")):
        return "Tennis/ITF M15"
    if lv == "25" or (lv == "S" and nm.startswith("M25 ")):
        return "Tennis/ITF M25"
    return None


def scope_sack_wta(r):
    """May return two scopes (Limoges rows are also WTA 125 rows when the source labels them level C)."""
    if qual(r["round"]):
        return []
    lv, nm, y = r["tourney_level"], r["tourney_name"], r["tourney_date"][:4]
    out = []
    if lv == "C":
        out.append("Tennis/WTA 125")
    if nm.startswith("Limoges") and lv in ("C", "I"):
        out.append("Tennis/WTA Limoges (date conflict)")
    if nm == "Seoul" and lv in ("I", "P", "C"):
        out.append("Tennis/WTA Korea Open")
    if nm == "Singapore" and lv == "I":
        out.append("Tennis/WTA Singapore")
    return out


rows, rejects = [], []


def add(scope, season, d, home, away, hs, as_, stage, endpoint, sid, ref):
    if scope not in GAPS:
        return
    if not d or not (START <= d <= END):
        rejects.append((scope, sid, ref, "DATE_OUTSIDE_WINDOW_OR_MISSING"))
        return
    if int(d[:4]) not in GAPS[scope]:
        return  # the repository already holds dated rows for that scope-year
    rows.append(dict(zip(COLS, [scope, "Tennis", season, d, home.strip(), away.strip(), hs, as_, "", stage, endpoint, sid, ref])))


def load_sackmann_style(sid, folder, pattern, scoper):
    for f in sorted((RAW / folder).glob(pattern)):
        with f.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                sc = scoper(r)
                if not sc:
                    continue
                scopes = sc if isinstance(sc, list) else [sc]
                ref = f"{f.name}#{r['tourney_id']}/{r['match_num']} {r['tourney_name']} | {r['score'].strip()}"
                w, l, st = sets_from_score(r["score"], r.get("best_of", ""))
                for scope in scopes:
                    if w is None:
                        d = iso(r["tourney_date"])
                        if d and START <= d <= END and int(d[:4]) in GAPS.get(scope, ()):
                            rejects.append((scope, sid, ref, st))
                        continue
                    add(scope, r["tourney_id"][:4], iso(r["tourney_date"]), r["winner_name"], r["loser_name"], w, l,
                        r["round"], "TOURNEY_DATE" if st == "OK" else "TOURNEY_DATE_" + st, sid, ref)


def load_tdcouk():
    sid = "tdcouk_dagbolade"
    base = RAW / sid / "scrapers/tennis_scraper"
    spec = {"winstonsalem": ("Tennis/ATP Winston-Salem", "Winston-Salem"), "stockholm": ("Tennis/ATP Stockholm Open", "Stockholm"),
            "seoul": ("Tennis/WTA Korea Open", "Seoul")}
    for f in sorted(base.glob("*/*.csv")):
        scope, loc = spec[f.parent.name]
        with f.open(encoding="utf-8-sig", newline="") as fh:
            for i, r in enumerate(csv.DictReader(fh), start=2):
                sets = " ".join(f"{int(float(r[f'W{k}']))}-{int(float(r[f'L{k}']))}" for k in range(1, 6)
                                if r.get(f"W{k}", "").strip() and r.get(f"L{k}", "").strip())
                ref = f"{f.parent.name}/{f.name}#line{i} {r['Tournament']} | {sets} ({r['Comment']})"
                if r["Location"] != loc:
                    rejects.append((scope, sid, ref, "UNEXPECTED_LOCATION"))
                    continue
                if r["Comment"] == "Walkover":
                    rejects.append((scope, sid, ref, "WALKOVER"))
                    continue
                try:
                    dd, mm, yy = r["Date"].split("/")
                    d = date(int(yy) + (2000 if len(yy) == 2 else 0), int(mm), int(dd)).isoformat()
                    ws, ls = int(float(r["Wsets"])), int(float(r["Lsets"]))
                except ValueError:
                    rejects.append((scope, sid, ref, "BAD_DATE_OR_SETS"))
                    continue
                ep = "MATCH_DATE" if r["Comment"] == "Completed" else "MATCH_DATE_RET"
                add(scope, f.name[:4], d, r["Winner"], r["Loser"], ws, ls, r["Round"], ep, sid, ref)


load_sackmann_style("sackmann_atp_fork", "sackmann_atp_fork", "atp_matches_2*.csv", scope_sack_atp_main)
load_sackmann_style("sackmann_atp_fork", "sackmann_atp_fork", "atp_matches_qual_chall_2*.csv", scope_sack_qc)
load_sackmann_style("sackmann_atp_fork", "sackmann_atp_fork", "atp_matches_futures_2*.csv", scope_sack_fut)
load_sackmann_style("sackmann_wta_fork", "sackmann_wta_fork", "wta_matches_2*.csv", scope_sack_wta)
load_sackmann_style("sackmann_wta_fork", "sackmann_wta_fork", "wta_matches_qual_itf_2*.csv", scope_sack_wta)
load_sackmann_style("tml_atp", "tml_atp", "2*.csv", scope_tml)
load_tdcouk()

# Check 1: no duplicate (scope,date,home,away,source_id). Later copies go to rejects, never silently merged.
seen, kept = set(), []
for r in rows:
    k = (r["scope"], r["date"], r["home"], r["away"], r["source_id"])
    if k in seen or not r["home"] or not r["away"] or r["home"] == r["away"]:
        rejects.append((r["scope"], r["source_id"], r["source_ref"], "DUPLICATE_KEY_OR_BAD_NAMES"))
        continue
    seen.add(k)
    kept.append(r)
rows = sorted(kept, key=lambda r: (r["scope"], r["date"], r["source_id"], r["source_ref"]))
for r in rows:  # checks 2 and 3
    assert START <= r["date"] <= END and int(r["home_score"]) >= 0 and int(r["away_score"]) >= 0

PRIV.mkdir(parents=True, exist_ok=True)
with (PRIV / "matches.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
with (PRIV / "rejects.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["scope", "source_id", "source_ref", "reason"])
    w.writerows(sorted(rejects))

# coverage.csv
cov = defaultdict(list)
for r in rows:
    cov[(r["scope"], r["date"][:4], r["source_id"])].append(r)
with (HERE / "coverage.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow("scope,year,source_id,rows,first_date,last_date,endpoint_mix".split(","))
    for k in sorted(cov):
        v = cov[k]
        mix = " ".join(f"{e}:{n}" for e, n in sorted(Counter(x["endpoint"] for x in v).items()))
        w.writerow([*k, len(v), min(x["date"] for x in v), max(x["date"] for x in v), mix])

# conflicts.csv: cross-source comparison where two or more sources cover a scope-year.
# Rows are paired first on names, then (for what is left) on an identical score in the same round or event,
# so that a different spelling of a name is reported as such and not as a missing match.
def who(x):
    return f"{x['home']} d. {x['away']} [{x['stage']}] {x['date']} | {x['source_ref']}"


def setstr(x):
    return re.sub(r"\(\d+\)", "", x["source_ref"].split(" | ")[-1]).split(" (")[0].strip()


conf = []
by = defaultdict(lambda: defaultdict(list))
for r in rows:
    by[(r["scope"], r["season"])][r["source_id"]].append(r)
summary = []
for (scope, year), srcs in sorted(by.items()):
    a, b, t = srcs.get("sackmann_atp_fork") or srcs.get("sackmann_wta_fork"), srcs.get("tml_atp"), srcs.get("tdcouk_dagbolade")
    if a and b:  # same schema: compare round + names + score string + tournament date
        ka = {(x["stage"], norm(x["home"]), norm(x["away"])): x for x in a}
        kb = {(x["stage"], norm(x["home"]), norm(x["away"])): x for x in b}
        agree, la, lb = 0, [], []
        for k in sorted(set(ka) | set(kb)):
            x, y = ka.get(k), kb.get(k)
            if not x or not y:
                (la if x else lb).append(x or y)
                continue
            sx, sy = x["source_ref"].split(" | ")[-1], y["source_ref"].split(" | ")[-1]
            if sx != sy:
                conf.append([scope, year, "SCORE_STRING_DIFFERS", x["source_id"], who(x), y["source_id"], who(y),
                             "sets agree" if (x["home_score"], x["away_score"]) == (y["home_score"], y["away_score"]) else "sets differ; not resolved"])
            elif x["date"] != y["date"]:
                conf.append([scope, year, "TOURNEY_DATE_DIFFERS", x["source_id"], who(x), y["source_id"], who(y), "tournament start date only; not resolved"])
            else:
                agree += 1
        for x in la:
            hit = [y for y in lb if y["stage"] == x["stage"] and y["source_ref"].split(" | ")[-1] == x["source_ref"].split(" | ")[-1]]
            if len(hit) == 1:
                lb.remove(hit[0])
                conf.append([scope, year, "NAME_SPELLING_DIFFERS", x["source_id"], who(x), hit[0]["source_id"], who(hit[0]), "same round and score; names kept as each source gives them"])
            else:
                conf.append([scope, year, "MATCH_IN_ONE_SOURCE_ONLY", x["source_id"], who(x), "", "", "not resolved"])
        for y in lb:
            conf.append([scope, year, "MATCH_IN_ONE_SOURCE_ONLY", y["source_id"], who(y), "", "", "not resolved"])
        summary.append((scope, year, a[0]["source_id"], "tml_atp", len(a), len(b), agree))
    if a and t:  # names differ in form (surname + initials): pair on surname suffix; compare sets and date range
        used, agree, lt = set(), 0, []

        def compare(x, y, kind_ok):
            d0 = datetime.strptime(x["date"], "%Y-%m-%d").date()
            dm = datetime.strptime(y["date"], "%Y-%m-%d").date()
            if (int(x["home_score"]), int(x["away_score"])) != (int(y["home_score"]), int(y["away_score"])):
                conf.append([scope, year, "SETS_DIFFER", x["source_id"], who(x), y["source_id"], who(y), "not resolved"])
            elif not (d0 - timedelta(days=3) <= dm <= d0 + timedelta(days=14)):
                conf.append([scope, year, "MATCH_DATE_OUTSIDE_TOURNAMENT_WEEK", x["source_id"], who(x), y["source_id"], who(y), "not resolved"])
            elif kind_ok:
                conf.append([scope, year, kind_ok, x["source_id"], who(x), y["source_id"], who(y), "same event and set scores; names kept as each source gives them"])
            else:
                return 1
            return 0

        for y in t:
            sw = norm(re.sub(r"\b\w+\.", "", y["home"]))
            sl = norm(re.sub(r"\b\w+\.", "", y["away"]))
            hit = [x for x in a if id(x) not in used and norm(x["home"]).endswith(sw) and norm(x["away"]).endswith(sl)]
            if len(hit) != 1:
                lt.append(y)
                continue
            used.add(id(hit[0]))
            agree += compare(hit[0], y, "")
        for y in lt:
            sw = norm(re.sub(r"\b\w+\.", "", y["home"]))
            sl = norm(re.sub(r"\b\w+\.", "", y["away"]))
            rev = [x for x in a if id(x) not in used and norm(x["home"]).endswith(sl) and norm(x["away"]).endswith(sw)]
            hit = [x for x in a if id(x) not in used and setstr(x) == setstr(y)
                   and (norm(x["home"]).endswith(sw) or norm(x["away"]).endswith(sl) or norm(x["home"])[:4] == sw[:4] or norm(x["away"])[:4] == sl[:4]
                        or sw[-4:] in norm(x["home"]) or sl[-4:] in norm(x["away"]))]
            if len(rev) == 1:
                used.add(id(rev[0]))
                conf.append([scope, year, "WINNER_REVERSED", rev[0]["source_id"], who(rev[0]), y["source_id"], who(y), "not resolved"])
            elif len(hit) == 1:
                used.add(id(hit[0]))
                compare(hit[0], y, "NAME_FORM_DIFFERS")
            else:
                conf.append([scope, year, "MATCH_NOT_PAIRED", y["source_id"], who(y), "", "", "not resolved"])
        for x in a:
            if id(x) not in used:
                conf.append([scope, year, "MATCH_NOT_PAIRED", x["source_id"], who(x), "", "", "not resolved"])
        summary.append((scope, year, a[0]["source_id"], "tdcouk_dagbolade", len(a), len(t), agree))
with (HERE / "conflicts.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow("scope,year,kind,source_a,ref_a,source_b,ref_b,resolution".split(","))
    w.writerows(conf)
with (HERE / "crosscheck_summary.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow("scope,year,source_a,source_b,rows_a,rows_b,rows_agreeing_on_first_pass".split(","))
    w.writerows(summary)

# still_open.csv: every gap scope-year with no row, with the reason.
filled = defaultdict(set)
for r in rows:
    filled[r["scope"]].add(int(r["date"][:4]))


def reason(scope, y):
    s = scope.split("/", 1)[1]
    if y == 2011 and s not in ("UTR PTT Clemson Men",):
        return "OUT_OF_WINDOW: only 16-31 Dec 2011 is inside the window and the sources show no match of this scope starting then"
    if s == "ATP Almaty":
        return "COMPETITION_NOT_HELD: sources show the ATP tour event named Almaty first in Oct 2024; the 2020-2023 Nur-Sultan/Astana event is a different city and was not mapped"
    if s == "ATP Shanghai Masters":
        return "COMPETITION_NOT_HELD: no Shanghai Masters rows for this year in sackmann_atp_fork or tml_atp (event not played 2020-2022)"
    if s in ("ATP Stockholm Open", "ATP Winston-Salem", "WTA Korea Open", "US Open Men's Qualifying", "WTA Limoges (date conflict)") and y == 2020:
        return "COMPETITION_NOT_HELD: no rows for 2020 in any source captured (event not played in 2020)"
    if s == "UTR PTT Clemson Men":
        return "NO_GITHUB_HOSTED_SOURCE: no UTR Pro Tennis Tour result dataset found on GitHub (repository and code search, 17 Dec 2026)"
    if y == 2026:
        return "SOURCE_ENDS: sackmann forks stop at 8 Jun 2026 (ATP) / 6 May 2026 (WTA); tml_atp GitHub copy stops Jan 2026; event is later in the year"
    if s in ("ITF M15", "ITF M25"):
        return "COMPETITION_NOT_HELD_UNDER_THIS_NAME: M15/M25 names start with the 2019 season; 2011-2018 rows in the source are ITF Futures (level S, names like 'Turkey F1') with no prize-tier field, so they were not mapped"
    if s == "WTA 125":
        return "COMPETITION_NOT_HELD: no level-C rows in the source before 2012"
    if s == "WTA Limoges (date conflict)":
        return "NOT_A_WTA_EVENT_THIS_YEAR: source lists Limoges as an ITF 50K in 2011-2013 (not mapped)"
    if s == "WTA Singapore":
        return "COMPETITION_NOT_HELD: source shows a WTA tour-level event named Singapore only in 2025; the 2014-2018 WTA Finals in Singapore are a different competition and were not mapped"
    return "NO_ROWS_IN_CAPTURED_SOURCES"


with (HERE / "still_open.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["scope", "years", "reason"])
    for scope in sorted(GAPS):
        g = defaultdict(list)
        for y in sorted(GAPS[scope] - filled[scope]):
            g[reason(scope, y)].append(y)
        for rs, ys in sorted(g.items(), key=lambda kv: kv[1]):
            w.writerow([scope, " ".join(map(str, ys)), rs])
    for scope, note in [
        ("Tennis/ATP Challenger Tour", "PARTIAL: rows only for tournaments starting up to 1 Jun 2026 (source ends 8 Jun 2026)"),
        ("Tennis/ITF M15", "PARTIAL: rows only for tournaments starting up to late May 2026 (source ends 8 Jun 2026)"),
        ("Tennis/ITF M25", "PARTIAL: rows only for tournaments starting up to late May 2026 (source ends 8 Jun 2026)"),
        ("Tennis/WTA 125", "PARTIAL: rows only for tournaments starting up to late Apr 2026 (source ends 6 May 2026)"),
    ]:
        w.writerow([scope, "2026 (part)", note])

n_gap = sum(len(v) for v in GAPS.values())
n_filled = sum(len(filled[s] & GAPS[s]) for s in GAPS)
print("rows", len(rows), "rejects", len(rejects), dict(Counter(x[3] for x in rejects)))
print("gap scope-years", n_gap, "filled", n_filled, "open", n_gap - n_filled, "conflict rows", len(conf))
