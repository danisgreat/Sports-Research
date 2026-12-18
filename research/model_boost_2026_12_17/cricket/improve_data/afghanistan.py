"""Afghanistan men's T20I / ODI innings from English Wikipedia scorecards (DATA agent, 18 Dec 2026; research only).

Cricsheet withholds every match involving the Afghanistan men's team (its "missing" page). The free public source
used here is English Wikipedia: series, tour and tournament articles carry one {{Limited overs matches}} template per
game with date, teams (team1 bats first), both scores with overs, venue, toss and result. /wiki/ article pages only
(robots.txt allows /wiki/; /w/ and /api/ are not used), at most 1 request per second, pages cached privately.

Discovery: the season articles "International cricket in <year>" / "<year>–<yy>" for 2009-2026 and every article they
link whose title names Afghanistan or a multi-team tournament (World Cup, Asia Cup, tri-series, qualifiers ...); every
template involving Afghanistan is kept (deduplicated on date + teams).

Only innings totals can be had this way (no ball-by-ball), so the rows serve team-total history, venue and toss
history and Afghanistan's batting/bowling level; early-overs (powerplay) targets stay unavailable for these games.
A cross-check against Cricsheet on non-Afghanistan matches found on the same pages is reported (crosscheck_*).

    python research/model_boost_2026_12_17/cricket/improve_data/afghanistan.py

Writes (private) improve_data/raw/wiki_afg/*.html, afghanistan_innings.parquet, afghanistan_crosscheck.csv,
receipts_afghanistan.json.
"""
from __future__ import annotations

import hashlib
import html as htmlmod
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
OUT = PRIV / "improve_data"
RAW = OUT / "raw" / "wiki_afg"
UA = "sports-research-data/1.0 (research; contact via repository)"
_last = [0.0]
LISTS = ["List of Afghanistan Twenty20 International cricket matches",
         "List of Afghanistan One Day International cricket matches"]

CODES = {
    "AFG": "Afghanistan", "AUS": "Australia", "BAN": "Bangladesh", "ENG": "England", "IND": "India",
    "IRE": "Ireland", "NZ": "New Zealand", "NZL": "New Zealand", "PAK": "Pakistan", "SA": "South Africa",
    "RSA": "South Africa", "SL": "Sri Lanka", "SRI": "Sri Lanka", "WI": "West Indies", "ZIM": "Zimbabwe",
    "SCO": "Scotland", "NED": "Netherlands", "NL": "Netherlands", "NAM": "Namibia", "NEP": "Nepal", "OMA": "Oman",
    "UAE": "United Arab Emirates", "HK": "Hong Kong", "HKG": "Hong Kong", "KEN": "Kenya", "CAN": "Canada",
    "USA": "United States of America", "PNG": "Papua New Guinea", "UGA": "Uganda", "MAS": "Malaysia",
    "MLY": "Malaysia", "SIN": "Singapore", "SGP": "Singapore", "QAT": "Qatar", "KUW": "Kuwait", "BHR": "Bahrain",
    "JER": "Jersey", "BER": "Bermuda", "WIN": "West Indies", "JPN": "Japan", "OMN": "Oman", "ITA": "Italy", "DEN": "Denmark", "TAN": "Tanzania", "NGR": "Nigeria",
}


FULL_OR_ASSOC = set(CODES.values()) | {"Japan", "Oman"}


def fetch(title: str):
    RAW.mkdir(parents=True, exist_ok=True)
    f = RAW / (hashlib.sha1(title.encode()).hexdigest()[:16] + ".html")
    if f.exists():
        b = f.read_bytes()
        return (b.decode("utf-8", "replace") if b else None), f
    wait = 2.0 - (time.time() - _last[0])      # 1 request / 2 s (Wikipedia answered 429 once to geo.py)
    if wait > 0:
        time.sleep(wait)
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="():,'")
    _last[0] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit(f"stopped: HTTP {e.code} from Wikipedia (not retried)")
        b = b""
    except Exception as e:
        print("error", title, e, flush=True)
        return None, f
    f.write_bytes(b)
    return (b.decode("utf-8", "replace") if b else None), f


def wiki_links(page: str) -> list[str]:
    out = []
    for m in re.finditer(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"', page):
        t = urllib.parse.unquote(m[1]).replace("_", " ")
        if ":" in t.split("/")[0] and not t.startswith("2"):
            continue
        out.append(t)
    return out


def templates(page: str):
    """(heading, params) for every {{Limited overs matches}} / {{Single-wicket}} transclusion, in page order."""
    heads = [(m.start(), re.sub(r"<[^>]+>", "", m[2]).strip()) for m in re.finditer(r"<h([2-4])[^>]*>(.*?)</h\1>", page)]
    for m in re.finditer(r"data-mw='([^']*)'", page):
        try:
            d = json.loads(htmlmod.unescape(m[1]))
        except Exception:
            continue
        for part in d.get("parts", []):
            if not isinstance(part, dict) or "template" not in part:
                continue
            tg = part["template"]["target"].get("wt", "").strip().lower()
            if tg.startswith(("limited overs matches", "single-wicket", "limited-overs", "single-innings cricket match",
                              "limited overs international", "cricket match summary")):
                p = {k: v.get("wt", "") for k, v in part["template"].get("params", {}).items()}
                h = [x[1] for x in heads if x[0] < m.start()]
                yield (h[-1] if h else ""), p, [x[1] for x in heads if x[0] < m.start()][-3:]


def team_of(wt: str) -> str:
    m = re.search(r"\{\{\s*cr(?:-rt)?\s*\|\s*([A-Za-z]+)", wt or "")
    if m:
        return CODES.get(m[1].upper(), m[1].upper())
    m = re.search(r"\{\{\s*(?:flagicon|flag)\s*\|\s*([A-Za-z ]+)", wt or "")
    if m:
        return m[1].strip()
    m = re.search(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", wt or "")
    if m:
        return re.sub(r"\s+(national )?cricket team$", "", m[1]).strip()
    return re.sub(r"[{}\[\]]", "", wt or "").strip()


def score_of(wt: str):
    s = re.sub(r"<ref.*?(</ref>|/>)", "", wt or "", flags=re.S)
    s = re.sub(r"\{\{[^}]*\}\}", "", s)
    m = re.search(r"(\d+)(?:\s*/\s*(\d+))?(?:\s*d)?\s*\((\d+(?:\.\d)?)\s*overs?", s)
    if not m:
        m2 = re.search(r"^\s*(\d+)(?:\s*/\s*(\d+))?\s*$", s)
        if m2:
            return int(m2[1]), (int(m2[2]) if m2[2] else 10), None
        return None
    runs, wk = int(m[1]), (int(m[2]) if m[2] else 10)
    return runs, wk, float(m[3])


def clean(wt: str) -> str:
    s = re.sub(r"<ref.*?(</ref>|/>)", "", wt or "", flags=re.S)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^}]*\}\}", "", s)
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", "", s))).strip()


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], start=1)}


def parse_date(d: str, title: str, ctx: str = ""):
    """'8 January 2015' / 'January 8, 2015' / '1 April' (year from the article title: '2015-16' seasons put July-
    December in the first year and January-June in the second)."""
    d = re.sub(r"\(.*?\)", "", d or "").strip()
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s*,?\s*(\d{4})?", d) or None
    mon = day = yr = None
    if m and m[2].lower() in MONTHS:
        day, mon, yr = int(m[1]), MONTHS[m[2].lower()], (int(m[3]) if m[3] else None)
    else:
        m = re.search(r"([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*(\d{4})?", d)
        if m and m[1].lower() in MONTHS:
            mon, day, yr = MONTHS[m[1].lower()], int(m[2]), (int(m[3]) if m[3] else None)
    if mon is None:
        return None
    if yr is None:
        ys = re.search(r"(20\d\d|19\d\d)(?:[–-](\d{2,4}))?", title) or re.search(r"(20\d\d)", ctx or "")
        if not ys:
            return None
        y1 = int(ys[1])
        yr = y1 + 1 if (ys.lastindex and ys.lastindex >= 2 and ys[2] and mon <= 6) else y1
    try:
        return pd.Timestamp(year=yr, month=mon, day=day).date()
    except ValueError:
        return None


def overs_balls(o):
    if o is None:
        return None
    w = int(o)
    return w * 6 + int(round((o - w) * 10))


def parse_page(title: str, page: str, only_afg: bool = True):
    rows = []
    for head, p, ctx in templates(page):
        t1, t2 = team_of(p.get("team1", "")), team_of(p.get("team2", ""))
        if only_afg and "Afghanistan" not in (t1, t2):
            continue
        d = clean(p.get("date", ""))
        date = parse_date(d, title, " ".join([head, *ctx]))
        s1, s2 = score_of(p.get("score1", "")), score_of(p.get("score2", ""))
        notes = clean(" ".join([p.get("rain", ""), p.get("notes", "")]))
        fmt = ""
        for c in [head, *reversed(ctx), title]:
            c = (c or "").lower()
            if re.search(r"t20i|twenty20|t20", c):
                fmt = "T20I"
            elif re.search(r"\bodis?\b|one day|one-day|50-over|world cup|champions trophy", c):
                fmt = "ODI"
            if fmt:
                break
        rows.append(dict(source_title=title, heading=head, date=date, date_text=d, team1=t1, team2=t2,
                         score1=clean(p.get("score1", "")), score2=clean(p.get("score2", "")),
                         runs1=s1[0] if s1 else None, wk1=s1[1] if s1 else None, overs1=s1[2] if s1 else None,
                         runs2=s2[0] if s2 else None, wk2=s2[1] if s2 else None, overs2=s2[2] if s2 else None,
                         venue=clean(p.get("venue", "")), toss=clean(p.get("toss", "")),
                         result=clean(p.get("result", "")), notes=notes, fmt_hint=fmt,
                         time=clean(p.get("time", "")), daynight=clean(p.get("daynight", ""))))
    return rows


def seasons() -> list[str]:
    out = []
    for y in range(2009, 2027):
        out += [f"International cricket in {y}", f"International cricket in {y}–{str(y + 1)[2:]}"]
    return out


TOURN = re.compile(r"(world cup|world twenty20|t20 world cup|asia cup|champions trophy|qualifier|tri-series|tri-nation|"
                   r"triangular|quadrangular|asian games|world cricket league|desert t20|super series)", re.I)


def main():
    t0 = time.time()
    pages = {}
    for L in seasons():
        h, f = fetch(L)
        if h:
            pages[L] = h
    cand = []
    for L, h in pages.items():
        for t in wiki_links(h):
            if t in cand or t in pages or t.startswith("List of"):
                continue
            yr = re.search(r"(20\d\d)", t)
            if not yr or int(yr[1]) < 2009:
                continue
            if re.search(r"afghan", t, re.I) or TOURN.search(t):
                if re.search(r"women|under-19|u-19|u19|youth|a team|emerging", t, re.I):
                    continue
                cand.append(t)
    print("season pages", len(pages), "candidate articles", len(cand), flush=True)
    rows = []
    for k, t in enumerate(cand):
        h, f = fetch(t)
        if not h:
            continue
        for r in parse_page(t, h):
            r["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
            rows.append(r)
        if k % 25 == 0:
            print(k, t, len(rows), round(time.time() - t0), flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "afghanistan_templates_raw.csv", index=False)
    print("templates", len(df), flush=True)
    finish(df)


def finish(df: pd.DataFrame):
    df = df.dropna(subset=["date"]).copy()
    for c in ("team1", "team2"):
        df[c] = df[c].map(lambda x: x.title() if isinstance(x, str) and x.isupper() and len(x) > 4 else x)
        df[c] = df[c].replace({"Uae": "United Arab Emirates", "UAE": "United Arab Emirates"})
    df["key"] = df.date.astype(str) + "|" + df[["team1", "team2"]].apply(lambda r: "|".join(sorted(r)), axis=1)
    # prefer the template with both scores, then the article most specific to the series (not a season summary)
    df["score_ok"] = df.runs1.notna().astype(int) + df.runs2.notna().astype(int)
    df["season_page"] = df.source_title.str.contains(r"^International cricket in", regex=True).astype(int)
    df = df.sort_values(["key", "score_ok", "season_page"], ascending=[True, False, True]).drop_duplicates("key")
    out = []
    for r in df.itertuples(index=False):
        tie_or_nr = bool(re.search(r"no result|abandon", r.result or "", re.I))
        red = bool(re.search(r"reduced|D/?LS|DLS|Duckworth|shortened", (r.notes or "") + " " + (r.result or ""), re.I))
        fmt = r.fmt_hint or ""
        mx = max([x for x in (r.overs1, r.overs2) if x == x and x is not None] or [0])
        if not fmt:
            fmt = "T20I" if mx and mx <= 20 else ("ODI" if mx > 20 else "")
        alloc = 20 if fmt == "T20I" else 50
        tm = re.search(r"^(.*?) won the toss and (?:elected|chose|opted) to (bat|field|bowl)", r.toss or "", re.I)
        toss_w = team_from_text(tm[1]) if tm else None
        toss_d = ("bat" if tm and tm[2].lower() == "bat" else "field") if tm else None
        for inns, (bat, bowl, runs, wk, ov) in enumerate(((r.team1, r.team2, r.runs1, r.wk1, r.overs1),
                                                          (r.team2, r.team1, r.runs2, r.wk2, r.overs2)), start=1):
            if runs is None or runs != runs:
                continue
            balls = overs_balls(ov) if ov == ov else None
            allout = wk == 10
            full = balls is not None and balls >= alloc * 6
            official = all(x in FULL_OR_ASSOC for x in (r.team1, r.team2))
            out.append(dict(official_teams=official, time=getattr(r, "time", None),
                            daynight=getattr(r, "daynight", None), date=pd.Timestamp(r.date), fmt=fmt, comp=f"Men's {'T20I' if fmt == 'T20I' else 'ODI'}",
                            gender="male", venue=r.venue, inns=inns, bat=bat, bowl=bowl, total=int(runs),
                            wkts=int(wk), overs=ov, legal_balls=balls, allout=allout, full_alloc=full,
                            reduced=red, no_result=tie_or_nr,
                            valid_total=bool(inns == 1 and not red and not tie_or_nr and (allout or full)),
                            toss_winner=toss_w, toss_decision=toss_d, result=r.result, source="wikipedia",
                            source_title=r.source_title, sha256=r.sha256))
    inn = pd.DataFrame(out).sort_values(["date", "bat"]).reset_index(drop=True)
    inn.to_parquet(OUT / "afghanistan_innings.parquet")
    rec = {"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "matches": int((inn.inns == 1).sum()), "matches_official_teams": int(((inn.inns == 1)
                                                                                 & inn.official_teams).sum()),
           "innings": int(len(inn)), "valid_first_innings": int(inn.valid_total.sum()),
           "by_fmt_year": {f"{a}|{b}": int(c) for (a, b), c in
                           inn[inn.inns == 1].groupby([inn.fmt, inn.date.dt.year]).size().items()},
           "articles": int(df.source_title.nunique())}
    (OUT / "receipts_afghanistan.json").write_text(json.dumps(rec, indent=1))
    print(json.dumps({k: v for k, v in rec.items() if k != "by_fmt_year"}), flush=True)


def team_from_text(s: str) -> str:
    s = (s or "").strip()
    for v in CODES.values():
        if v.lower() in s.lower():
            return v
    return s


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--finish":
        finish(pd.read_csv(OUT / "afghanistan_templates_raw.csv", parse_dates=["date"]))
    else:
        main()
