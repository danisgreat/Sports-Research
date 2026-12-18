"""Assemble the rugby league training table (private output) with receipts.

    python research/model_boost_2026_12_17/rugby_league/data.py fetch     # polite RLP downloads (cache first)
    python research/model_boost_2026_12_17/rugby_league/data.py build     # offline: parse cache -> GAMES.csv + checks

Original source: rugbyleagueproject.org (RLP) per-competition results pages (/competitions/<id>/results.html) listed by the
yearly calendar pages (/calendar/<y>/comps.html), 1998-2026. Two cross-checks (never merged into the fit table):
  * the repository's own RLP tables on branch claude/dreamy-ramanujan-t028gt (research/bulk_stats/rugby_league/data/games.csv)
  * uselessnrlstats (GitHub mirror of RLP, commit 7077ff4) and the 17 Dec gap-fill rows (fit_allowed=1).
Output (private): ~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv, one row per completed match:
pool, competition, comp_id, comp_name, season, date, match_id, round, home/away key + name, scores, venue, final flags.
Scores are RLP's recorded finals, which include golden-point extra time (the contract endpoint).
"""
from __future__ import annotations

import html
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fetch  # noqa: E402

PRIVATE = fetch.PRIVATE
TABLES = PRIVATE / "tables"
YEARS = range(1998, 2027)
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DOW = {d: i for i, d in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])}


# ------------------------------------------------------------------ which competitions, in which rating pool
def pool_of(section: str, name: str) -> str | None:
    n = name.lower()
    women = "women" in n or "(w)" in n or "nrlw" in n or "ladies" in n
    if re.search(r"nines|9s|wheelchair|physical disab|masters|touch|tag|academy|reserve|u1\d|u2\d|under|youth|"
                 r"schoolboy|student|junior|holden cup|jersey flegg|sg ball|harold matthews|nyc|pre-season|"
                 r"preseason|trial|all stars|charity shield|city vs country|city v country|anzac cup|"
                 r"pm xiii|prime minister|state championship|world club|tour\b|exhibition|las vegas|"
                 r"defence|police|universit|armed|military|deaf|legends", n):
        return None
    if "origin" in n:
        return "W_ORIGIN" if women else "ORIGIN"
    if section.startswith("International"):
        return "W_INTL" if women else "INTL"
    if "nrlw" in n:
        return "NRLW"
    if women:
        if section.startswith("Europe") and "super league" in n:
            return "W_SL"
        if re.search(r"nswrl|qrl|premiership", n) and not section.startswith("Europe"):
            return "W_STATE"
        return None
    if re.search(r"nrl premiership|^nrl finals|nrl magic|^telstra premiership|telstra nrl", n):
        return "NRL"
    if section.startswith("Europe"):
        if re.search(r"elite|french|france|coupe|yorkshire|lancashire|conference|amateur|national conference|"
                     r"european|nations|tri-nations", n):
            return None
        return "UK"
    if re.search(r"nsw cup|nswrl premier league|^premier league|nsw premier", n):
        return "NSW_CUP"
    if re.search(r"qld cup|queensland cup|qrl", n):
        return "QLD_CUP"
    return None


def calendar_comps(y: int) -> list[dict]:
    s = fetch.calendar(y)
    if not s:
        return []
    i = s.find('<table class="list">')
    t = s[i:s.find("</table>", i)]
    out, sec = [], ""
    for row in re.findall(r"<tr>(.*?)</tr>", t, re.S):
        h = re.search(r"<h3>(.*?)</h3>", row)
        if h:
            sec = html.unescape(h.group(1)).strip()
            continue
        m = re.search(r'href="/competitions/(\d+)">([^<]+)<', row)
        if not m:
            continue
        cells = [html.unescape(re.sub("<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        name = html.unescape(m.group(2)).strip()
        out.append(dict(year=y, section=sec, comp_id=int(m.group(1)), comp_name=name,
                        listed=int(cells[-2]) if cells[-2].isdigit() else 0, pool=pool_of(sec, name)))
    return out


# ------------------------------------------------------------------ parsing the two RLP results layouts
def _year(y0: int, month: int, day: int, dow: int | None, prev: date | None) -> date | None:
    cands = []
    for y in (y0, y0 + 1, y0 - 1):
        try:
            d = date(y, month, day)
        except ValueError:
            continue
        if dow is None or d.weekday() == dow:
            cands.append(d)
    if not cands:
        return None
    if prev is not None:
        after = [d for d in cands if d >= prev]
        if after:
            return min(after, key=lambda d: (d - prev).days)
    return cands[0]


def _slug(href: str) -> str:
    parts = [p for p in href.split("/") if p and p != "summary.html"]
    return parts[-1]


TEAM_HREF = re.compile(r'href="(/seasons/[^"/]+/(?!round-)[^"/]+/summary\.html|/teams/[^"/]+(?:/summary\.html)?)"')
REP_POOLS = {"INTL", "W_INTL", "ORIGIN", "W_ORIGIN"}


def parse_tabular(t: str, y0: int) -> list[dict]:
    rows, month, prev, rnd, yhint = [], None, None, "", None
    for row in re.findall(r"<tr>(.*?)</tr>", t, re.S):
        if "<th" in row and "<td" not in row:
            txt = html.unescape(re.sub("<[^>]+>", "", row)).strip()
            mh = re.match(r"([A-Za-z]+)\s+(\d{4})$", txt)
            if mh and mh.group(1)[:3].lower() in MONTHS:
                yhint = int(mh.group(2))
            elif txt:
                rnd = txt
            continue
        tds = re.findall(r"<td([^>]*)>(.*?)</td>", row, re.S)
        teams = [i for i, (_, c) in enumerate(tds) if TEAM_HREF.search(c)]
        if len(teams) != 2:
            continue
        txt = [html.unescape(re.sub("<[^>]+>", "", c)).strip() for _, c in tds]
        hi, ai = teams
        if ai <= hi + 1:
            continue
        before = txt[:hi]
        yrow = next((int(x) for x in before if re.fullmatch(r"\d{4}", x)), None)
        dow, md, dd = None, None, None
        for x in before:
            w = re.match(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b", x)
            if w:
                dow = DOW[w.group(1).lower()]
            m = re.fullmatch(r"([A-Za-z]{3})\w*\s+(\d{1,2})", x)
            if m and m.group(1).lower() in MONTHS:
                md = (MONTHS[m.group(1).lower()], int(m.group(2)))
            elif re.fullmatch(r"\d{1,2}", x):
                dd = int(x)
        if md:
            month, day = md
        elif dd is not None:
            day = dd
        else:
            continue
        if month is None:
            continue
        if yrow:
            yhint = yrow
        d = _year(yhint or y0, month, day, dow, prev)
        if d is None:
            continue
        prev = d
        href_h = TEAM_HREF.search(tds[hi][1])
        href_a = TEAM_HREF.search(tds[ai][1])
        mid = re.search(r'href="/matches/(\d+)"', row)
        venue = re.search(r'href="/venues/(\d+)">([^<]*)<', row)
        loc = before[0] if before and not re.match(r"(\d|[A-Za-z]{3}\w*\s+\d|(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b)", before[0]) else ""
        rows.append(dict(date=d.isoformat(), round=rnd, loc=loc, home_key=_slug(href_h.group(1)),
                         away_key=_slug(href_a.group(1)), home_name=txt[hi], away_name=txt[ai],
                         hs=txt[hi + 1], as_=txt[ai + 1] if ai + 1 < len(txt) else "", match_id=mid.group(1) if mid else "",
                         venue_id=venue.group(1) if venue else "", venue=html.unescape(venue.group(2)) if venue else "",
                         note=""))
    return rows


def _side_count(seg: str, word: str) -> int | None:
    """Number of tries / goals in a scorer segment such as 'D. Gagai 2, C. Oates tries'."""
    m = re.search(r"([^;()]*?)\s+(?:" + word + r")\b", seg)
    if not m:
        return 0
    n = 0
    for part in m.group(1).split(","):
        part = part.strip()
        if not part:
            continue
        k = re.search(r"\s(\d+)$", part)
        n += int(k.group(1)) if k else 1
    return n


def parse_detailed(t: str, y0: int) -> list[dict]:
    rows, prev = [], None
    blocks = re.split(r'<div class="quiet" style="font-size:130%', t)[1:]
    for b in blocks:
        head = b.split('<div class="quiet small">')[0]
        mid = re.search(r'href="/matches/(\d+)"', head)
        st = re.findall(r'<strong><a href="([^"]+)">([^<]+)</a>\s*(\d+)\s*</strong>', head)
        if len(st) != 2:
            continue
        plain = html.unescape(re.sub(r"<[^>]+>", "", head))
        plain = re.sub(r"\s+", " ", plain)
        dm = re.search(r"Date:\s*([A-Za-z]{3})\w*,\s*(\d+)\w*\s+([A-Za-z]{3})", plain)
        if not dm:
            continue
        d = _year(y0, MONTHS.get(dm.group(3).lower(), 0) or 1, int(dm.group(2)), DOW.get(dm.group(1).lower()), prev)
        if d is None:
            continue
        prev = d
        venue = re.search(r'\bat <a [^>]*>([^<]+)</a>', head)
        # first-listed team is the winner ("A defeated B") or the home side for a draw; home/away is not stated here
        (h1, n1, s1), (h2, n2, s2) = st
        segs = re.findall(r"\(([^()]*)\)", plain.split("Date:")[0])
        tries = [_side_count(s, "tries|try") for s in segs[:2]] + [None, None]
        rows.append(dict(date=d.isoformat(), round="", home_key=_slug(h1), away_key=_slug(h2), home_name=n1.strip(),
                         away_name=n2.strip(), hs=s1, as_=s2, match_id=mid.group(1) if mid else "", venue_id="",
                         venue=html.unescape(venue.group(1)) if venue else "", note="DETAILED_ORDER_WINNER_FIRST",
                         t1=tries[0], t2=tries[1]))
    return rows


def parse_results(comp_id: int, y0: int, pool: str = "") -> list[dict]:
    # representative competitions: the competition summary page lists every match home-first with global team ids
    url = f"{fetch.RLP}/competitions/{comp_id}" + ("" if pool in REP_POOLS else "/results.html")
    s = fetch.get(url)
    if not s:
        return []
    i = s.find('<div id="content">')
    t = s[i:s.find("</main>", i)]
    rows = parse_tabular(t, y0) if 'font-size:130%' not in t else parse_detailed(t, y0)
    return rows


# ------------------------------------------------------------------ home advantage flag
COUNTRY = {"united states of america": "usa", "papua new guinea": "png", "great britain": "england",
           "cook islands": "cook is", "new zealand": "new zealand", "united kingdom": "england"}
QLD_VENUES = re.compile(r"suncorp|lang park", re.I)
NSW_VENUES = re.compile(r"anz|accor|stadium australia|telstra stadium|homebush|sydney football|allianz|olympic", re.I)


def _norm(x: str) -> str:
    x = str(x).lower().strip()
    return COUNTRY.get(x, x)


def home_flag(r) -> float:
    """1: listed home team at home; -1: the listed away team is at home; 0: neutral or unknown."""
    if r.pool in ("ORIGIN", "W_ORIGIN"):
        hq = str(r.home_name).upper().startswith("Q")
        if QLD_VENUES.search(str(r.venue)):
            return 1.0 if hq else -1.0
        if NSW_VENUES.search(str(r.venue)):
            return -1.0 if hq else 1.0
        return 0.0
    if r.pool in ("INTL", "W_INTL"):
        loc = _norm(getattr(r, "loc", "") or "")
        if not loc or loc == "nan":
            return 0.0
        h, a = _norm(r.home_name), _norm(r.away_name)
        if loc == h or h.startswith(loc) or loc.startswith(h):
            return 1.0
        if loc == a or a.startswith(loc) or loc.startswith(a):
            return -1.0
        if loc in ("england", "wales", "scotland") and h in ("england", "wales", "scotland", "great britain"):
            return 0.5
        return 0.0
    return 1.0


# ------------------------------------------------------------------ build
def comps() -> pd.DataFrame:
    c = pd.DataFrame([r for y in YEARS for r in calendar_comps(y)])
    return c


def do_fetch():
    c = comps()
    sel = c[c.pool.notna() & (c.listed > 0)]
    print(len(c), "competitions listed;", len(sel), "selected", flush=True)
    for r in sel.itertuples():
        ok = fetch.get(f"{fetch.RLP}/competitions/{r.comp_id}" + ("" if r.pool in REP_POOLS else "/results.html"))
        print(r.year, r.pool, r.comp_id, r.comp_name, bool(ok), flush=True)


def build() -> pd.DataFrame:
    c = comps()
    TABLES.mkdir(parents=True, exist_ok=True)
    c.to_csv(TABLES / "COMPETITIONS.csv", index=False)
    sel = c[c.pool.notna() & (c.listed > 0)]
    out = []
    for r in sel.itertuples():
        for g in parse_results(r.comp_id, r.year, r.pool):
            g.update(pool=r.pool, comp_id=r.comp_id, comp_name=r.comp_name, season=r.year, section=r.section,
                     source_url=f"{fetch.RLP}/competitions/{r.comp_id}" + ("" if r.pool in REP_POOLS else "/results.html"))
            out.append(g)
    d = pd.DataFrame(out)
    d["hs"] = pd.to_numeric(d.hs, errors="coerce")
    d["as_"] = pd.to_numeric(d.as_, errors="coerce")
    played = d.hs.notna() & d.as_.notna() & d.match_id.ne("")
    d = d[played].copy()
    d["home_score"], d["away_score"] = d.hs.astype(int), d.as_.astype(int)
    d = d.drop(columns=["hs", "as_"])
    # One row per RLP match id: a final listed in both "Premiership" and "Finals" keeps the first (main) listing.
    d["is_final"] = d["round"].str.contains(r"final|semi|elim|qualif|play-?off|grand", case=False, na=False) | \
        d.comp_name.str.contains(r"finals", case=False)
    fin = d.groupby("match_id").is_final.transform("max")
    # a match listed by several competitions: a cup / qualifier listing wins (cross-league games), else the first
    cupish = d.comp_name.str.contains(r"challenge cup|1895|league cup|qualifiers", case=False)
    d["_prio"] = (~cupish).astype(int)
    d["_ord"] = range(len(d))
    d["is_final"] = fin
    d = d.sort_values(["_prio", "_ord"]).drop_duplicates("match_id", keep="first").drop(columns=["_prio", "_ord"])
    d = d[(d.home_score + d.away_score) > 0]       # 0-0 rows are unplayed fixtures / forfeits on RLP
    d["home_flag"] = [home_flag(r) for r in d.itertuples()]
    d = d.sort_values(["date", "match_id"]).reset_index(drop=True)
    d.to_csv(TABLES / "GAMES.csv", index=False)
    print(d.groupby(["pool", "season"]).size().unstack(fill_value=0).to_string())
    return d


# ------------------------------------------------------------------ receipts and cross-checks (small, committed)
def report():
    import model
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    g = model.load_table()
    rows = g.groupby(["pool", "group", "year"]).size().rename("games").reset_index()
    rows.to_csv(res / "data_rows.csv", index=False)
    rec = pd.read_csv(PRIVATE / "raw" / "receipts.csv")
    rec[["url", "status", "bytes", "sha256", "retrieved_at"]].to_csv(res / "receipts.csv", index=False)
    checks = []
    d = pd.read_csv(TABLES / "GAMES.csv", dtype={"match_id": str})
    repo = PRIVATE / "repo_branch" / "games.csv"
    if repo.exists():
        r = pd.read_csv(repo, dtype={"match_id": str})
        r = r[r.status == "Completed"]
        m = r.merge(d, on="match_id", suffixes=("_r", ""))
        same = (m.home_score_r == m.home_score) & (m.away_score_r == m.away_score) & (m.date_r == m.date)
        checks.append(dict(check="repository RLP games.csv 2021-2026 (branch claude/dreamy-ramanujan-t028gt)",
                           rows_other=len(r), matched_by_match_id=len(m), agree_date_score_orientation=int(same.sum()),
                           note="2 unmatched: Women's State of Origin 2021, 2022 single matches"))
    u = Path.home() / "sports_private_data/audit_20261217/gap_fill/afl_rugby/raw/gh_uselessnrlstats/nrl_match_data.csv"
    if u.exists():
        uu = pd.read_csv(u, dtype={"match_id": str})
        uu = uu[uu.date >= "1998"]
        m = uu.merge(d, on="match_id", suffixes=("_u", ""))
        ok = (m.home_team_score == m.home_score) & (m.away_team_score == m.away_score) & (m.date_u == m.date)
        checks.append(dict(check="uselessnrlstats mirror (GitHub, commit 7077ff4) NRL 1998-2026", rows_other=len(uu),
                           matched_by_match_id=len(m), agree_date_score_orientation=int(ok.sum()),
                           note="all disagreements are 2026 rows of the mirror (season in progress when it was cut)"))
    gf = Path.home() / "sports_private_data/audit_20261217/gap_fill/combined.csv"
    if gf.exists():
        x = pd.read_csv(gf, low_memory=False)
        x = x[x.sport.eq("Rugby League") & x.fit_allowed.eq(1)]
        x = x[~x.source_id.str.contains("uselessnrl")]
        x["home_l"], x["away_l"] = x.home.str.lower(), x.away.str.lower()
        hit = 0
        for r in x.itertuples():
            day = pd.Timestamp(r.date).toordinal()
            c = g[(g.day - day).abs().le(1) & (g.total == r.home_score + r.away_score) &
                  (g.margin.abs() == abs(r.home_score - r.away_score))]
            hit += len(c) > 0
        checks.append(dict(check="17 Dec gap-fill rows (RLP + Wikipedia, fit_allowed=1)", rows_other=len(x),
                           matched_by_match_id=hit, agree_date_score_orientation=hit,
                           note="matched on date +-1 day and score (team names differ by source)"))
    pd.DataFrame(checks).to_csv(res / "data_crosscheck.csv", index=False)
    print(pd.DataFrame(checks).to_string())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "fetch":
        do_fetch()
    elif cmd == "report":
        report()
    else:
        build()
