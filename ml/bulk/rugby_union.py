"""Rugby union bulk stats, 2021 to 2025-26 (BULK-v2, repo release v30.1).

Usage (run from the repository root; the cache must sit OUTSIDE the repository):

    python -m ml.bulk.rugby_union --cache ~/sports_bulk_cache/rugby_union download-wiki
    python -m ml.bulk.rugby_union --cache ~/sports_bulk_cache/rugby_union download-urc     (URC stats feed)
    python -m ml.bulk.rugby_union --cache ~/sports_bulk_cache/rugby_union build            (offline rebuild)

Every request goes through ``ml.bulk_history.fetch`` via ``ml.bulk.rugby_league.Fetcher`` (url->sha index in the cache, >=1 s
between requests to one host, back-off on 429/5xx, refusals logged).

Sources and terms decisions (read through the fetcher, 6 Dec 2026) are in research/bulk_history/rugby_union/v30.1/PROVENANCE.md:

- English Wikipedia season articles (``/wiki/`` pages only; ``/w/`` paths including api.php and action=raw are BLOCKED_FOR_AI and
  are never used). Text is CC BY-SA 4.0 (Wikimedia Terms of Use): reuse with attribution and share-alike -> USED. Each match is a
  {{Rugbybox}} template whose parameters the rendered page carries in its ``data-mw`` attribute: date, kick-off, teams, score,
  bonus points, try / conversion / penalty / drop-goal scorers with minutes, stadium, attendance, referee, official report link.
  Team tables give the head coach / director of rugby per team-season.
- United Rugby Championship feed (https://www.unitedrugby.com/graphql, GET, the query documents copied verbatim from the URC stats
  site's own bundle): team stats, line-ups, officials and the event timeline for every URC match 2021-22 to 2025-26. robots
  ALLOWED; the only published terms cover MY URC membership.
- World Rugby / RWC (incl. api.wr-rims-prod.pulselive.com): refused on terms (no spidering; data and statistics named).
- Refused on terms: itsrugby.com/.co.uk (terms ban robots/scrapers and substantial extraction), rugbypass.com (terms ban
  scraping/crawling/spidering). Refused on robots: espn.com (incl. scrum), bbc.com/sport, skysports.com, rugbydatabase.co.nz,
  statbunker.com. Ultimate Rugby: no terms page published, but match statistics are app-only and past seasons are not linked,
  so it adds nothing the permitted sources lack.

Union scoring: try 5, conversion 2, penalty goal 3, drop goal 3, penalty try 7. Knockout extra time is flagged when the source
says so (a.e.t. / extra time). Captured today means known today: history for future cards and studies, never point-in-time
evidence for a past forecast.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import time
import urllib.parse
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from ml.bulk.rugby_league import Fetcher, clean, num, write_csv

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "bulk_history" / "rugby_union" / "v30.1"
DEFAULT_CACHE = (Path.home() / "sports_bulk_cache/rugby_union")
WIKI = "https://en.wikipedia.org/wiki/"


def _nh(y: int) -> str:            # northern-hemisphere season label 2021 -> "2021–22"
    return f"{y}\u2013{str(y + 1)[2:]}"


NH = (2021, 2022, 2023, 2024, 2025, 2026)      # 2026 = 2026-27, in progress
SH = (2021, 2022, 2023, 2024, 2025, 2026)
# competition -> list of (season label, [candidate article titles]); first title that exists is the seed
SEEDS: dict[str, list] = {
    "Rugby Union/Premiership": [(_nh(y), [f"{_nh(y)} Premiership Rugby"]) for y in NH],
    "Rugby Union/Top 14": [(_nh(y), [f"{_nh(y)} Top 14 season"]) for y in NH],
    "Rugby Union/United Rugby Championship": [(_nh(y), [f"{_nh(y)} United Rugby Championship"]) for y in NH],
    "Rugby Union/Champions Cup": [(_nh(y), [f"{_nh(y)} European Rugby Champions Cup"]) for y in NH],
    "Rugby Union/Challenge Cup": [(_nh(y), [f"{_nh(y)} EPCR Challenge Cup"]) for y in NH],
    "Rugby Union/Pro D2": [(_nh(y), [f"{_nh(y)} Rugby Pro D2 season"]) for y in NH],
    "Rugby Union/Super Rugby": [("2021", ["2021 Super Rugby Aotearoa season", "2021 Super Rugby AU season",
                                          "2021 Super Rugby Trans-Tasman season", "List of 2021 Super Rugby Aotearoa matches",
                                          "List of 2021 Super Rugby AU matches", "List of 2021 Super Rugby Trans-Tasman matches"])]
                                 + [(str(y), [f"{y} Super Rugby Pacific season", f"List of {y} Super Rugby Pacific matches"])
                                    for y in SH[1:]],
    "Rugby Union/Six Nations": [(str(y), [f"{y} Six Nations Championship"]) for y in SH],
    "Rugby Union/The Rugby Championship": [(str(y), [f"{y} Rugby Championship"]) for y in SH],
    "Rugby Union/Rugby World Cup": [("2023", ["2023 Rugby World Cup"])],
    "Rugby Union/Japan League One": [("2021", ["2021 Top League"]), ("2022", ["2022 Japan Rugby League One – Division 1"])]
                                    + [(_nh(y), [f"{_nh(y)} Japan Rugby League One – Division 1"]) for y in (2022, 2023, 2024, 2025, 2026)],
    "Rugby Union/NPC": [(str(y), [f"{y} Bunnings NPC season", f"{y} National Provincial Championship"]) for y in SH],
    "Rugby Union/Currie Cup": [(str(y), [f"{y} Currie Cup Premier Division", f"{y} Currie Cup"]) for y in SH],
    "Rugby Union/Other Tests": [(str(y), [f"{y} mid-year rugby union tests", f"{y} July rugby union tests",
                                          f"{y} end-of-year rugby union internationals", f"{y} end-of-year rugby union tests"]
                                          + (["2023 Rugby World Cup warm-up matches"] if y == 2023 else [])
                                          + (["2026 men's rugby union internationals"] if y == 2026 else []))
                                for y in SH],
    "Rugby Union/Nations Championship": [("2026", ["2026 Nations Championship", "2026 Nations Championship Southern Hemisphere Series",
                                                    "2026 Nations Championship Northern Hemisphere Series"])],
}
ALL_TITLES = {"Rugby Union/Super Rugby", "Rugby Union/Other Tests", "Rugby Union/NPC", "Rugby Union/Nations Championship"}     # every candidate title is its own seed, not alternates


def wurl(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'\u2013-").replace("%E2%80%93", "%E2%80%93")


def _subpages(page: str, title: str) -> list[str]:
    """Links in an article to its own sub-articles (pool stage, knockout stage, Pool A ...): same title prefix."""
    pref = title.replace(" ", "_")
    out = []
    for href in re.findall(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"', page):
        t = urllib.parse.unquote(href)
        if (t != pref and t.startswith(pref + "_") and ":" not in t and t not in out
                and re.search(r"pool|stage|knockout|play-?off|final|round|conference|group|division|_[A-H]$", t[len(pref):], re.I)
                and not re.search(r"qualif|warm-up|bids|squads|statistic|repechage", t[len(pref):], re.I)):
            out.append(t)
    return out[:20]


def season_pages(f: Fetcher, comp: str, candidates: list[str]) -> list[tuple[str, str]]:
    pages = []
    for title in candidates:
        u = wurl(title)
        t = f.text(u)
        if not t:
            continue
        pages.append((u, t))
        for sub in _subpages(t, title):
            su = WIKI + urllib.parse.quote(sub, safe="()_,'-")
            st = f.text(su)
            if st:
                pages.append((su, st))
        if comp not in ALL_TITLES:
            break
    return pages


def download_wiki(f: Fetcher, log=print) -> dict:
    n = 0
    for comp, seasons in SEEDS.items():
        for season, cands in seasons:
            pages = season_pages(f, comp, cands)
            log(f"{comp} {season}: {len(pages)} page(s) {[p[0].rsplit('/', 1)[1] for p in pages]}")
            n += len(pages)
        f.close()
    for comp, seasons in FR_SEEDS.items():
        for season, cands in seasons:
            u, _ = fr_pages(f, cands)
            log(f"fr {comp} {season}: {u}")
            n += bool(u)
    f.close()
    return dict(pages=n, fetched=f.fetched)


# ------------------------------------------------------------------ French Wikipedia round tables (Top 14 / Pro D2)
FRWIKI = "https://fr.wikipedia.org/wiki/"
FR_SEEDS = {
    "Rugby Union/Top 14": [(_nh(y), [f"Championnat de France de rugby à XV {y}-{y + 1}"]) for y in NH],
    "Rugby Union/Pro D2": [(_nh(y), [f"Pro D2 {y}-{y + 1}", f"Championnat de France de rugby à XV de Pro D2 {y}-{y + 1}"])
                           for y in NH],
}
FR_MONTHS = {m: i for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                                          "octobre", "novembre", "décembre"], 1)}
BOLD = "'" * 3
ITAL = "'" * 2


def frurl(title: str) -> str:
    return FRWIKI + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'-")


def _wikitext(page: str) -> str:
    """Rebuild the wikitext of every transclusion block (the round tables sit inside collapsible-box templates)."""
    out = []
    for m in re.finditer(r"data-mw='(\{.*?\})'", page, re.S):
        try:
            d = json.loads(html.unescape(m.group(1)))
        except ValueError:
            continue
        buf = []
        for part in d.get("parts", []):
            if isinstance(part, str):
                buf.append(part)
            elif isinstance(part, dict) and "template" in part:
                tp = part["template"]
                name = (tp.get("target") or {}).get("wt", "").strip()
                params = "|".join(v.get("wt", "") if k.isdigit() else f"{k}={v.get('wt', '')}"
                                  for k, v in (tp.get("params") or {}).items())
                buf.append("{{" + name + ("|" + params if params else "") + "}}")
        text = "".join(buf)
        if "journée" in text:
            out.append(html.unescape(text))
    return "\n".join(out)


def _fr_date(txt: str, season: str) -> str:
    low = txt.lower()
    dm = re.search(r"(\d{1,2})", low)
    mm = re.search(r"\b(" + "|".join(FR_MONTHS) + r")\b", low)
    if not dm or not mm:
        return ""
    mon = FR_MONTHS[mm.group(1)]
    year = int(season[:4]) + (0 if mon >= 7 else 1)
    try:
        return date(year, mon, int(dm.group(1))).isoformat()
    except ValueError:
        return ""


def _fr_score(cell: str):
    b = re.search(r"\{\{bonus\|(?:left|right)\|?([od]*)\}\}", cell, re.I)
    n = re.search(r"(\d+)\s*$", cell.replace(BOLD, "").strip())
    return (int(n.group(1)) if n else ""), (b.group(1) if b else "")


def parse_fr_rounds(page: str, url: str, comp: str, season: str) -> list[dict]:
    games = []
    rnd, rdates = "", ""
    for line in _wikitext(page).split("\n"):
        h = re.search(r"\{\{(\d+)(?:re|e|er)\|journée\}\}", line)
        if h:
            rnd, rdates = f"Journée {h.group(1)}", ""
            continue
        pt = re.search(r"\{\{Petit\|([^}]*)\}\}", line)
        if pt and rnd and not rdates:
            rdates = pt.group(1).replace(ITAL, "").strip()
            continue
        if not rnd or "||" not in line or not line.startswith("|") or line.startswith("|}"):
            continue
        cells = [c.strip() for c in line[1:].split("||")]
        if len(cells) != 6:
            continue
        (hs, hb), (as_, ab) = _fr_score(cells[2]), _fr_score(cells[3])
        home = _wt_text(cells[1]).replace(BOLD, "").strip()
        away = _wt_text(cells[4]).replace(BOLD, "").strip()
        if hs == "" or as_ == "" or not home or not away:
            continue
        bp = {"o": 1, "d": 1, "od": 2, "do": 2}
        btype = {"o": "offensive", "d": "defensive", "od": "both", "do": "both"}
        gid = "frwiki:" + re.sub(r"\W+", "_", f"{comp.split('/')[1]}_{season}_{rnd}_{home}_{away}").strip("_")
        games.append(dict(competition=comp, season=season, game_id=gid, round=rnd, date=_fr_date(rdates, season),
                          date_precision="first day of round", round_dates=rdates, home_team=home, away_team=away, home_score=hs,
                          away_score=as_, home_tries=num(cells[0]), away_tries=num(cells[5]), home_bonus_points=bp.get(hb, ""),
                          away_bonus_points=bp.get(ab, ""), home_bonus_type=btype.get(hb, ""), away_bonus_type=btype.get(ab, ""),
                          status="played", source="Wikipedia fr (CC BY-SA 4.0)", source_url=url))
    return games


def fr_pages(f: Fetcher, cands: list[str]):
    for title in cands:
        u = frurl(title)
        t = f.text(u)
        if t:
            return u, t
    return None, None


# ------------------------------------------------------------------ Rugbybox parsing
BOX = re.compile(r"rugby ?box", re.I)


def _wt_text(wt: str) -> str:
    wt = re.sub(r"<!--.*?-->", "", wt or "", flags=re.S)
    wt = re.sub(r"\{\{(?:flagicon|flag)[^}]*\}\}", "", wt, flags=re.I)
    wt = re.sub(r"\{\{(?:sortname)\|([^|}]*)\|([^|}]*)[^}]*\}\}", r"\1 \2", wt, flags=re.I)
    wt = re.sub(r"\{\{(?:nowrap|small)\|([^}]*)\}\}", r"\1", wt, flags=re.I)
    wt = re.sub(r"\{\{(?:rut|ru|ru-rt|rut-rt|rugby union team)\|([^}|]*)[^}]*\}\}", r"\1", wt, flags=re.I)
    wt = re.sub(r"\{\{[^}]*\}\}", "", wt)
    wt = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", wt)
    wt = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", wt)
    wt = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", wt, flags=re.S)
    wt = wt.replace("&apos;", "'").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return html.unescape(wt)


def _team(wt: str) -> tuple[str, str]:
    raw = _wt_text(wt)
    bp = ""
    m = re.search(r"\((\d)\s*BP\)", raw, re.I)
    if m:
        bp = int(m.group(1))
    name = re.sub(r"\(\d\s*BP\)", "", raw, flags=re.I)
    name = re.sub(r"<[^>]+>", " ", name)
    return re.sub(r"\s+", " ", name).strip(), bp


def _entries(wt: str) -> list[str]:
    s = re.sub(r"<!--.*?-->", "", (wt or "").replace("&lt;", "<").replace("&gt;", ">"), flags=re.S)
    parts = re.split(r"<br[^>]*>|\n\*|\n", s, flags=re.I)
    return [p.strip() for p in parts if _wt_text(p).strip()]


def _scorer(entry: str) -> tuple[str, str]:
    m = re.search(r"\[\[([^|\]]*)(?:\|([^\]]*))?\]\]", entry)
    if m:
        return (m.group(2) or m.group(1)).strip(), m.group(1).strip()
    txt = _wt_text(entry)
    name = re.split(r"\(|\d+'|\d+\u2032", txt)[0].strip()
    return name, ""


def parse_scoring(kind: str, wt: str) -> list[dict]:
    """try/con/pen/drop parameter -> one row per scoring player, with counts and minutes."""
    out = []
    for e in _entries(wt):
        txt = _wt_text(e)
        name, link = _scorer(e)
        if not name and "penalty try" not in txt.lower():
            continue
        if "penalty try" in txt.lower() or name.lower().startswith("penalty try"):
            name, kind2 = "Penalty try", "penalty_try"
        else:
            kind2 = kind
        mins = [int(x) for x in re.findall(r"(\d+)(?:\+\d+)?\s*['\u2032]", txt)]
        flags = re.findall(r"\d+(?:\+\d+)?\s*['\u2032]\s*([cm])\b", txt)
        m = re.search(r"\((\d+)\s*/\s*(\d+)\)", txt)
        if m:
            made, att = int(m.group(1)), int(m.group(2))
        else:
            m2 = re.search(r"\((\d+)\)", txt)
            made, att = (int(m2.group(1)) if m2 else max(1, len(mins))), ""
        out.append(dict(kind=kind2, player=name, wiki_title=link, made=made, attempts=att, minutes=mins, conv_flags=flags))
    return out


def parse_boxes(page: str, url: str) -> list[dict]:
    games = []
    heads = [(m.start(), clean(m.group(1))) for m in re.finditer(r"<h[234][^>]*>(.*?)</h[234]>", page, re.S)]
    for m in re.finditer(r"data-mw='(\{.*?\})'", page, re.S):
        try:
            d = json.loads(html.unescape(m.group(1)))
        except ValueError:
            continue
        for part in d.get("parts", []):
            tpl = part.get("template") if isinstance(part, dict) else None
            if not tpl:
                continue
            target = (tpl.get("target") or {}).get("wt", "")
            if not BOX.search(target):
                continue
            p = {}
            for k, v in (tpl.get("params") or {}).items():
                v = v.get("wt", "") if isinstance(v, dict) else str(v)
                kv = re.match(r"\s*([A-Za-z_]+\d?)\s*=\s*(.*)$", v, re.S) if k.isdigit() else None
                if kv:                                   # {{#invoke:rugby box|main|date = ...}}: named values passed positionally
                    p[kv.group(1).strip()] = kv.group(2).strip()
                else:
                    p[k] = v
            window = page[m.end():m.end() + 12000]
            nxt = re.search(r"data-mw='\{\"parts\"", window) or re.search(r"class=\"vevent", window)
            vc = [clean(x) for x in re.findall(r'<td class="vcard"[^>]*>(.*?)</td>', window[:nxt.start()] if nxt else window, re.S)]
            heading = ""
            for pos, h in heads:
                if pos < m.start():
                    heading = h
            games.append(dict(params=p, heading=re.sub(r"\[edit\]|edit$", "", heading).strip(), page_url=url,
                              template=target.strip(), pos=m.start(), rendered_teams=vc[:2]))
    return games


def _date(s: str) -> str:
    s = _wt_text(s)
    m = re.search(r"(\d{4})\|(\d{1,2})\|(\d{1,2})", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", s) or None
    months = {mm: i for i, mm in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                            "september", "october", "november", "december"], 1)}
    if m and m.group(2).lower() in months:
        return date(int(m.group(3)), months[m.group(2).lower()], int(m.group(1))).isoformat()
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and m.group(1).lower() in months:
        return date(int(m.group(3)), months[m.group(1).lower()], int(m.group(2))).isoformat()
    return ""


def _status(sm, hs, as_, alltxt: str) -> str:
    if not sm:
        return "postponed" if "postpon" in alltxt else ("cancelled" if "cancel" in alltxt else "not played / no score")
    if hs == 0 and as_ == 0 and ("cancel" in alltxt or "not played" in alltxt or "awarded" in alltxt):
        return "cancelled (0-0 recorded)"
    if "awarded" in alltxt or "forfeit" in alltxt:
        return "awarded"
    return "played"


def game_rows(box: dict, comp: str, season: str):
    p = box["params"]
    raw_date = p.get("date", "")
    d = _date(raw_date)
    if not d and re.match(r"\d{4}", season):          # "17 November" without a year: the season fixes it
        y0 = int(season[:4])
        for y in ((y0,) if len(season) == 4 else (y0, y0 + 1)):
            dd = _date(f"{_wt_text(raw_date).strip()} {y}")
            if dd and (len(season) == 4 or (int(dd[5:7]) >= 7) == (y == y0)):
                d = dd
                break
    home, hbp = _team(p.get("home", "") or p.get("team1", ""))
    away, abp = _team(p.get("away", "") or p.get("team2", ""))
    rt = box.get("rendered_teams") or []
    if len(rt) == 2 and all(rt):                       # displayed names resolve {{ru|FRA}} / {{Rut|Blues}} templates
        home, away = re.sub(r"\(\d\s*BP\)", "", rt[0]).strip(), re.sub(r"\(\d\s*BP\)", "", rt[1]).strip()
    home, away = (re.sub(r"^\(\d+\)\s*|\s*\(\d+\)$", "", x).strip() for x in (home, away))     # play-off seeds "(2) Bulls"
    score = _wt_text(p.get("score", ""))
    sm = re.search(r"(\d+)\s*[\u2013\-\u2014]\s*(\d+)", score)
    hs, as_ = (int(sm.group(1)), int(sm.group(2))) if sm else ("", "")
    alltxt = " ".join(_wt_text(v) for v in p.values()).lower()
    et = "Y" if re.search(r"a\.?e\.?t|extra[- ]time", alltxt) else ""
    rep = re.search(r"\[(https?://\S+)", p.get("report", "") or "")
    gid = "wiki:" + re.sub(r"\W+", "_", f"{comp.split('/')[1]}_{season}_{d}_{home}_{away}").strip("_")
    g = dict(competition=comp, season=season, game_id=gid, round=box["heading"], date=d, kickoff_local=_wt_text(p.get("time", "")).strip(),
             home_team=home, away_team=away, home_score=hs, away_score=as_, home_bonus_points=hbp, away_bonus_points=abp,
             extra_time=et, venue=_wt_text(p.get("stadium", "") or p.get("venue", "")).strip(),
             attendance=num(re.sub(r"[^\d,]", "", _wt_text(p.get("attendance", "")).split("(")[0])),
             referee=re.sub(r"\s*\(.*$", "", _wt_text(p.get("referee", ""))).strip(),
             referee_union=(re.search(r"\(([^)]*)\)", _wt_text(p.get("referee", ""))) or [None, ""])[1],
             notes=_wt_text(p.get("notes", "") or p.get("note", ""))[:300].strip(), report_url=rep.group(1) if rep else "",
             status=_status(sm, hs, as_, alltxt), source="Wikipedia (CC BY-SA 4.0)",
             source_url=box["page_url"])
    events, players, teams = [], [], []
    for side, n, team, opp in (("home", "1", home, away), ("away", "2", away, home)):
        tot = Counter()
        att = Counter()
        per = defaultdict(Counter)
        for kind, key in (("try", "try"), ("conversion", "con"), ("penalty_goal", "pen"), ("drop_goal", "drop")):
            for r in parse_scoring(kind, p.get(key + n, "")):
                k = r["kind"]
                tot[k] += r["made"]
                if r["attempts"] != "":
                    att[k] += r["attempts"]
                if k != "penalty_try":
                    per[(r["player"], r["wiki_title"])][k] += r["made"]
                    if r["attempts"] != "":
                        per[(r["player"], r["wiki_title"])][k + "_attempts"] += r["attempts"]
                for i, mnt in enumerate(r["minutes"]):
                    events.append(dict(competition=comp, season=season, game_id=gid, team=team, side=side, event=k, player=r["player"],
                                       minute=mnt, converted={"c": "Y", "m": "N"}.get(r["conv_flags"][i], "") if k == "try" and
                                       i < len(r["conv_flags"]) else "", source="Wikipedia (CC BY-SA 4.0)",
                                       source_url=box["page_url"]))
        listed = any(p.get(k + n, "").strip() and _wt_text(p.get(k + n, "")).strip() for k in ("try", "con", "pen", "drop"))
        pts = hs if side == "home" else as_
        derived = tot["try"] * 5 + tot["conversion"] * 2 + tot["penalty_goal"] * 3 + tot["drop_goal"] * 3 + tot["penalty_try"] * 7
        teams.append(dict(competition=comp, season=season, game_id=gid, team=team, opponent=opp, side=side, points=pts,
                          bonus_points=hbp if side == "home" else abp, tries=tot["try"], penalty_tries=tot["penalty_try"],
                          conversions=tot["conversion"], conversion_attempts=att.get("conversion", ""),
                          penalty_goals=tot["penalty_goal"], penalty_goal_attempts=att.get("penalty_goal", ""),
                          drop_goals=tot["drop_goal"], drop_goal_attempts=att.get("drop_goal", ""),
                          scoring_listed="Y" if listed or pts == 0 else "N",
                          scoring_reconciles="Y" if pts != "" and derived == pts else ("N" if listed else ""),
                          source="Wikipedia (CC BY-SA 4.0)", source_url=box["page_url"]))
        for (name, link), c in per.items():
            players.append(dict(competition=comp, season=season, game_id=gid, team=team, opponent=opp, player_name=name,
                                player_wiki=link, tries=c["try"], conversions=c["conversion"],
                                conversion_attempts=c.get("conversion_attempts", ""), penalty_goals=c["penalty_goal"],
                                penalty_goal_attempts=c.get("penalty_goal_attempts", ""), drop_goals=c["drop_goal"],
                                points=c["try"] * 5 + c["conversion"] * 2 + c["penalty_goal"] * 3 + c["drop_goal"] * 3,
                                source="Wikipedia (CC BY-SA 4.0)", source_url=box["page_url"]))
    return g, teams, players, events


ICON = re.compile(r'<img[^>]*?src="[^"]*/([A-Za-z_]+?)\.svg[^>]*>')


def parse_lineups(seg: str) -> dict:
    """Team-details block after a test-match box: 2 inner tables (home, away) of position / number / player / sub and card
    icons with minutes, then 'Replacements:' and 'Coach:'; afterwards officials and player of the match."""
    seg = re.sub(r"data-mw='[^']*'", "", seg)
    seg = ICON.sub(lambda m: f"[ICON:{m.group(1)}]", seg)
    inner = [x for x in re.findall(r"<table[^>]*>((?:(?!<table).)*?)</table>", seg, re.S)
             if "Replacements" in x or re.search(r"<b>\s*1[05]\s*</b>", x)]
    out = dict(players=[], coaches=[], officials=[], potm="")
    for side, tbl in zip(("home", "away"), inner[:2]):
        role, coach_next = "starter", False
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tbl, re.S):
            cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
            text = clean(" ".join(cells))
            if "Replacements" in text:
                role = "replacement"
                continue
            if re.search(r"Coach", text) and len(cells) == 1:
                coach_next = True
                continue
            if coach_next:
                if text:
                    out["coaches"].append(dict(side=side, coach_name=re.sub(r"\(.*?\)", "", text).strip()))
                continue
            if len(cells) < 3 or not clean(cells[2]):
                continue
            pos, num_ = clean(cells[0]), clean(cells[1])
            if not re.fullmatch(r"\d{1,2}", num_ or ""):
                continue
            rest = " ".join(cells[3:])
            evs = re.findall(r"\[ICON:([A-Za-z_]+)\]\s*(?:<[^>]+>\s*)*(?:&#160;|\s)*(?:<[^>]+>\s*)*(\d+)(?:\+(\d+))?\s*['\u2032]", rest)
            name = clean(re.sub(r"\[ICON:[^\]]*\]", "", cells[2]))
            cap = bool(re.search(r"\(\s*c\s*\)|\(captain\)", name, re.I))
            name = re.sub(r"\(\s*(?:c|captain|vc)\s*\)", "", name, flags=re.I).strip()
            row = dict(side=side, position=pos, jersey=int(num_), player_name=name, role=role, captain="Y" if cap else "",
                       sub_off="", sub_on="", yellow_cards="", red_cards="", card_minutes="")
            ycs, rcs = [], []
            for icon, mnt, extra in evs:
                mm = int(mnt)
                low = icon.lower()
                if "sub_off" in low:
                    row["sub_off"] = mm
                elif "sub_on" in low:
                    row["sub_on"] = mm if row["sub_on"] == "" else row["sub_on"]
                elif "yellow" in low:
                    ycs.append(mm)
                elif "red" in low:
                    rcs.append(mm)
            row["yellow_cards"], row["red_cards"] = len(ycs), len(rcs)
            row["card_minutes"] = " ".join([f"Y{m}" for m in ycs] + [f"R{m}" for m in rcs])
            out["players"].append(row)
    tail = clean(seg[seg.rfind("</table>", 0, seg.find("Player of the Match")) if "Player of the Match" in seg else 0:])
    m = re.search(r"Player of the Match:\s*(.+?)(?:\(|Assistant|Touch|Television|$)", tail)
    if m:
        out["potm"] = m.group(1).strip()
    for label, key in (("Assistant referees:", "assistant referee"), ("Touch judges:", "assistant referee"),
                       ("Television match official:", "TMO"), ("Foul play review officer:", "foul play review officer")):
        mm = re.search(re.escape(label) + r"\s*(.+?)(?:Assistant referees:|Touch judges:|Television match official:|Foul play review officer:|Notes:|$)", tail)
        if mm:
            for nm in re.findall(r"([^()\[\]]+?)\s*\(([^)]*)\)", mm.group(1)):
                out["officials"].append(dict(role=key, name=nm[0].strip(" ,"), union=nm[1].strip()))
    return out


def parse_coaches(page: str, url: str, comp: str, season: str) -> list[dict]:
    out = []
    for tbl in re.findall(r"<table[^>]*class=\"[^\"]*wikitable[^\"]*\"[^>]*>(.*?)</table>", page, re.S):
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", tbl, re.S)
        if not rows:
            continue
        head = [clean(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", rows[0], re.S)]
        ci = next((i for i, h in enumerate(head) if re.search(r"coach|director of rugby|manager", h, re.I)), None)
        ti = next((i for i, h in enumerate(head) if re.search(r"^(team|club|nation|province|union|franchise)", h, re.I)), None)
        if ci is None or ti is None:
            continue
        role = head[ci]
        roles = [x.strip().lower() for x in re.split(r"/", role)]
        for r in rows[1:]:
            raw = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", re.sub(r"<sup.*?</sup>", "", r, flags=re.S), re.S)
            if len(raw) != len(head):
                continue
            names = [clean(x) for x in re.split(r"<br[^>]*>", raw[ci]) if clean(x)]
            team = re.sub(r"\[\w+\]", "", clean(raw[ti])).strip()
            for i, coach in enumerate(names):
                coach = re.sub(r"\[\w+\]|\(.*?\)", "", coach).strip()
                if coach and team:
                    out.append(dict(competition=comp, season=season, team=team, coach_name=coach,
                                    role=roles[i] if i < len(roles) else roles[-1], listed_order=i + 1,
                                    source="Wikipedia (CC BY-SA 4.0)", source_url=url))
    return out


def build_wiki(f: Fetcher, *, seeds=None, french_seeds=None):
    games, teams, players, events, coaches, attempts = [], [], [], [], [], []
    lists, coach_games, officials = [], [], []
    seen = set()
    fr_last = {}
    for comp, seasons in (FR_SEEDS if french_seeds is None else french_seeds).items():
        for season, cands in seasons:
            u, page = fr_pages(f, cands)
            if not page:
                attempts.append(dict(competition=comp, season=season, titles=" | ".join(cands), status="NO_FR_ARTICLE"))
                continue
            for g in parse_fr_rounds(page, u, comp, season):
                games.append(g)
                fr_last[(comp, season)] = max(fr_last.get((comp, season), ""), g["date"])
                for side, team, opp in (("home", g["home_team"], g["away_team"]), ("away", g["away_team"], g["home_team"])):
                    teams.append(dict(competition=comp, season=season, game_id=g["game_id"], team=team, opponent=opp, side=side,
                                      points=g[f"{side}_score"], bonus_points=g[f"{side}_bonus_points"], tries=g[f"{side}_tries"],
                                      scoring_listed="tries only", source=g["source"], source_url=u))
    for comp, seasons in (SEEDS if seeds is None else seeds).items():
        for season, cands in seasons:
            pages = season_pages(f, comp, cands)
            if not pages:
                attempts.append(dict(competition=comp, season=season, titles=" | ".join(cands), status="NO_ARTICLE"))
                continue
            for url, page in pages:
                coaches += parse_coaches(page, url, comp, season)
                boxes = parse_boxes(page, url)
                for bi, box in enumerate(boxes):
                    g, t, pl, ev = game_rows(box, comp, season)
                    end = boxes[bi + 1]["pos"] if bi + 1 < len(boxes) else len(page)
                    nxt = re.search(r"<h[23][ >]", page[box["pos"]:end])
                    lu = parse_lineups(page[box["pos"]:box["pos"] + nxt.start()] if nxt else page[box["pos"]:end])
                    if not g["home_team"] or not g["away_team"]:
                        continue
                    if (comp, season) in fr_last and g["date"] and g["date"] <= fr_last[(comp, season)]:
                        continue          # regular season already taken from the French round tables (team names differ)
                    key = (comp, g["date"], g["home_team"], g["away_team"])
                    if key in seen:
                        continue
                    seen.add(key)
                    team_of = {"home": g["home_team"], "away": g["away_team"]}
                    for r in lu["players"]:
                        lists.append(dict(competition=comp, season=season, game_id=g["game_id"], team=team_of[r["side"]], **r,
                                          source="Wikipedia (CC BY-SA 4.0)", source_url=url))
                    for c in lu["coaches"]:
                        coach_games.append(dict(competition=comp, season=season, game_id=g["game_id"], date=g["date"],
                                                team=team_of[c["side"]], coach_name=c["coach_name"]))
                    for o in lu["officials"]:
                        officials.append(dict(competition=comp, season=season, game_id=g["game_id"], **o,
                                              source="Wikipedia (CC BY-SA 4.0)", source_url=url))
                    g["player_of_match"] = lu["potm"]
                    g["lineups_listed"] = "Y" if lu["players"] else ""
                    games.append(g)
                    teams += t
                    players += pl
                    events += ev
    # a test listed both in a window article ("Other Tests") and in its own competition keeps the competition row only
    main_keys = {(g["date"], g["home_team"], g["away_team"]) for g in games if g["competition"] != "Rugby Union/Other Tests"}
    drop = {g["game_id"] for g in games if g["competition"] == "Rugby Union/Other Tests"
            and (g["date"], g["home_team"], g["away_team"]) in main_keys}
    games = [g for g in games if g["game_id"] not in drop]
    teams, players, events = ([r for r in x if r["game_id"] not in drop] for x in (teams, players, events))
    lists, coach_games, officials = ([r for r in x if r["game_id"] not in drop] for x in (lists, coach_games, officials))
    # de-duplicate coaches (same team-season-coach listed on several pages)
    cseen, cout = set(), []
    for c in coaches:
        k = (c["competition"], c["season"], c["team"], c["coach_name"], c["role"])
        if k not in cseen:
            cseen.add(k)
            cout.append(c)
    return dict(games=games, teams=teams, players=players, events=events, coaches=cout, attempts=attempts, lists=lists,
                coach_games=coach_games, officials=officials)


# ------------------------------------------------------------------ United Rugby Championship (stats.unitedrugby.com)
# The URC stats site (a script app) reads https://www.unitedrugby.com/graphql with GET requests. The query documents below are
# copied verbatim from the site's own bundle (https://stats.unitedrugby.com/assets/js/index-BM_wvU-t.js, read 6 Dec 2026); no
# query is invented. robots ALLOWED; the only published terms (https://www.unitedrugby.com/terms-cons/) cover MY URC membership.
URC_GQL = "https://www.unitedrugby.com/graphql"
URC_SEASONS = {_nh(y): int(f"{y}01") for y in NH}          # 202101 = 2021-22 ... 202601 = 2026-27
URC_QUERIES = {
    'GetRoundsData': '\n  query GetRoundsData($seasonId: [Int]) {\n    matchstats(season_id: $seasonId) {\n      match_id\n      match_datetime\n      match_status\n      match_period\n      stats_data {\n        tbc\n        dateTime\n        id\n        matchWinner\n        round\n        season {\n          id\n        }\n        homeTeam {\n          team {\n            id\n            name\n          }\n          score {\n            currentScore\n            finalScore\n          }\n        }\n        awayTeam {\n          team {\n            id\n            name\n          }\n          score {\n            currentScore\n            finalScore\n          }\n        }\n        venue {\n          timezone\n          name\n        }\n        events {\n          display\n        }\n      }\n    }\n  }\n',
    'GetHomeTeamStatsQuery': '\n  query GetHomeTeamStatsQuery($match_id: [Int]!) {\n    matchstats(match_id: $match_id) {\n      stats_data {\n        homeTeam {\n          teamStats {\n            attack {\n              offload\n              defenderBeaten\n              metresMade\n              cleanBreak\n              totalTurnovers\n            }\n            defence {\n              percentTackleMade\n              totalSuccessfulTackles\n              turnoverWon\n              missedTackle\n            }\n            discipline {\n              penaltyConceded\n              scrumOffence\n              penaltyDefence\n              yellowCard\n              redCard\n              penaltyOffence\n            }\n            kicking {\n              retainedKick\n              kicksInPlay\n              kickMetres\n            }\n            possession {\n              percentPossession\n              percentTerritory\n            }\n            scoring {\n              tryScored\n              points\n              percentGoals\n            }\n            lineout {\n              lineoutThrowsWon\n              lineoutThrowsLost\n              percentLineoutsWon\n              lineoutSteals\n            }\n            scrum {\n              percentScrumsWon\n              scrumsLost\n              scrumsWon\n            }\n          }\n        }\n      }\n    }\n  }\n',
    'GetAwayTeamStatsQuery': '\n  query GetAwayTeamStatsQuery($match_id: [Int]!) {\n    matchstats(match_id: $match_id) {\n      stats_data {\n        awayTeam {\n          teamStats {\n            attack {\n              offload\n              defenderBeaten\n              metresMade\n              cleanBreak\n              totalTurnovers\n            }\n            defence {\n              percentTackleMade\n              totalSuccessfulTackles\n              turnoverWon\n              missedTackle\n            }\n            discipline {\n              penaltyConceded\n              scrumOffence\n              penaltyDefence\n              yellowCard\n              redCard\n              penaltyOffence\n            }\n            kicking {\n              retainedKick\n              kicksInPlay\n              kickMetres\n            }\n            possession {\n              percentPossession\n              percentTerritory\n            }\n            scoring {\n              tryScored\n              points\n              percentGoals\n            }\n            lineout {\n              lineoutThrowsWon\n              lineoutThrowsLost\n              percentLineoutsWon\n              lineoutSteals\n            }\n            scrum {\n              percentScrumsWon\n              scrumsLost\n              scrumsWon\n            }\n          }\n        }\n      }\n    }\n  }\n',
    'GetPostLineupData': '\n  query GetPostLineupData($match_id: [Int]) {\n    matchstats(match_id: $match_id) {\n      home_team_id\n      away_team_id\n      stats_data {\n        awayTeam {\n          team {\n            id\n            name\n          }\n          players {\n            id\n            firstName\n            lastName\n            position {\n              name\n              shirtNumber\n            }\n          }\n        }\n        homeTeam {\n          team{\n            id\n            name\n          }\n          players {\n            id\n            firstName\n            lastName\n            position {\n              shirtNumber\n              name\n            }\n          }\n        }\n        officials {\n          id\n          name\n          role\n        }\n      }\n    }\n  }\n',
    'GetMatchEventsByTeamsQuery': '\n  query GetMatchEventsByTeamsQuery($match_id: [Int]!) {\n    matchstats(match_id: $match_id) {\n      season_id\n      home_team_id\n      away_team_id\n      match_status\n      stats_data {\n        dateTime\n        homeTeam {\n          team {\n            id\n            name\n          }\n          score {\n            currentScore\n          }\n        }\n        awayTeam {\n          team {\n            id\n            name\n          }\n          score {\n            currentScore\n          }\n        }\n        venue {\n          name\n          country {\n            name\n          }\n        }\n        events {\n          id\n          display\n          time\n          timestamp\n          period {\n            name\n          }\n          player {\n            name\n          }\n          team {\n            id\n            name\n          }\n          playerOff {\n            name\n          }\n          playerOn {\n            name\n          }\n          type {\n            name\n          }\n          properties {\n            name\n            value\n          }\n        }\n      }\n    }\n  }\n',
}


def urc_url(name: str, variables: dict) -> str:
    return URC_GQL + "?" + urllib.parse.urlencode({"operationName": name, "query": URC_QUERIES[name],
                                                   "variables": json.dumps(variables, separators=(",", ":"))})


def _urc(f: Fetcher, name: str, variables: dict):
    d = f.json(urc_url(name, variables))
    try:
        return d["data"]["matchstats"]
    except (TypeError, KeyError):
        return None


def urc_matches(f: Fetcher, season: str) -> list[dict]:
    ms = _urc(f, "GetRoundsData", {"seasonId": [URC_SEASONS[season]]}) or []
    return [m for m in ms if (m.get("match_status") or "").lower() == "result"]


def download_urc(f: Fetcher, log=print) -> dict:
    n = 0
    for season in URC_SEASONS:
        ms = urc_matches(f, season)
        log(f"URC {season}: {len(ms)} results")
        for m in ms:
            v = {"match_id": [m["match_id"]]}
            for name in ("GetHomeTeamStatsQuery", "GetAwayTeamStatsQuery", "GetPostLineupData", "GetMatchEventsByTeamsQuery"):
                f.get(urc_url(name, v))
            n += 1
        f.close()
    return dict(matches=n, fetched=f.fetched)


def _flat(d, prefix: str = "") -> dict:
    """{'attack': {'metresMade': 302}} -> {'attack_metres_made': 302}"""
    out = {}
    for k, v in (d or {}).items():
        key = prefix + re.sub(r"(?<!^)(?=[A-Z])", "_", k).lower()
        if isinstance(v, dict):
            out.update(_flat(v, key + "_"))
        else:
            out[key] = v
    return out


def _ukey(name: str, ident) -> str:
    """Short source key for a URC GraphQL request; the full request URL (query text included) is in RECEIPTS.csv."""
    return f"{URC_GQL}#{name}:{ident}"


def build_urc(f: Fetcher) -> dict:
    games, teamstats, lists, events, officials = [], [], [], [], []
    comp = "Rugby Union/United Rugby Championship"
    for season in URC_SEASONS:
        for m in urc_matches(f, season):
            mid = m["match_id"]
            sd = m.get("stats_data") or {}
            gid = f"urc:{mid}"
            src = _ukey("GetMatchEventsByTeamsQuery", mid)
            h, a = sd.get("homeTeam") or {}, sd.get("awayTeam") or {}
            ev = (_urc(f, "GetMatchEventsByTeamsQuery", {"match_id": [mid]}) or [{}])[0].get("stats_data") or {}
            ht = {"home": 0, "away": 0}
            pts = {"try": 5, "conversion": 2, "penalty goal": 3, "drop goal": 3, "penalty try": 7}
            tid = {(h.get("team") or {}).get("id"): "home", (a.get("team") or {}).get("id"): "away"}
            ht_seen = False
            for e in ev.get("events") or []:
                period = ((e.get("period") or {}).get("name") or "")
                disp = (e.get("display") or "").lower()
                side = tid.get((e.get("team") or {}).get("id"), "")
                if period == "first half" and side and disp in pts:
                    ht[side] += pts[disp]
                if period and period != "first half":
                    ht_seen = True
                events.append(dict(competition=comp, season=season, game_id=gid, event_id=e.get("id"), minute=e.get("time"),
                                   period=period, event=disp, event_type=(e.get("type") or {}).get("name", ""),
                                   team=(e.get("team") or {}).get("name", ""), side=side,
                                   player=(e.get("player") or {}).get("name", ""), player_off=(e.get("playerOff") or {}).get("name", ""),
                                   player_on=(e.get("playerOn") or {}).get("name", ""),
                                   properties="|".join(p.get("name", "") for p in e.get("properties") or []),
                                   source="United Rugby Championship (unitedrugby.com GraphQL)", source_url=src))
            et = "Y" if any("extra" in ((e.get("period") or {}).get("name") or "").lower() for e in ev.get("events") or []) else "N"
            ven = sd.get("venue") or {}
            games.append(dict(competition=comp, season=season, game_id=gid, round=sd.get("round", ""), date=(m.get("match_datetime") or "")[:10],
                              kickoff_local=(m.get("match_datetime") or "")[11:16], kickoff_utc=sd.get("dateTime", ""),
                              home_team=(h.get("team") or {}).get("name", ""), away_team=(a.get("team") or {}).get("name", ""),
                              home_score=(h.get("score") or {}).get("finalScore", ""), away_score=(a.get("score") or {}).get("finalScore", ""),
                              ht_home=ht["home"] if ht_seen else "", ht_away=ht["away"] if ht_seen else "", extra_time=et,
                              venue=ven.get("name", ""), status=m.get("match_status", ""),
                              source="United Rugby Championship (unitedrugby.com GraphQL)",
                              source_url=_ukey("GetRoundsData", URC_SEASONS[season])))
            for side, name in (("home", "GetHomeTeamStatsQuery"), ("away", "GetAwayTeamStatsQuery")):
                r = _urc(f, name, {"match_id": [mid]})
                tsd = ((r or [{}])[0].get("stats_data") or {}).get(f"{side}Team") or {}
                flat = _flat(tsd.get("teamStats") or {})
                if flat:
                    teamstats.append(dict(dict(competition=comp, season=season, game_id=gid, side=side,
                                               team=(h if side == "home" else a).get("team", {}).get("name", "")), **flat,
                                          source="United Rugby Championship (unitedrugby.com GraphQL)",
                                          source_url=_ukey(name, mid)))
            lu = (_urc(f, "GetPostLineupData", {"match_id": [mid]}) or [{}])[0].get("stats_data") or {}
            subs_on = {e["player_on"] for e in events if e["game_id"] == gid and e["player_on"]}
            for side in ("home", "away"):
                tm = lu.get(f"{side}Team") or {}
                for p in tm.get("players") or []:
                    pos = p.get("position") or {}
                    nm = f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()
                    num_ = pos.get("shirtNumber")
                    lists.append(dict(competition=comp, season=season, game_id=gid, team=(tm.get("team") or {}).get("name", ""), side=side,
                                      position=pos.get("name", ""), jersey=num_, player_name=nm, player_id=f"urc:{p.get('id', '')}",
                                      role="starter" if isinstance(num_, int) and num_ <= 15 else "replacement",
                                      came_on="Y" if nm in subs_on else "",
                                      source="United Rugby Championship (unitedrugby.com GraphQL)",
                                      source_url=_ukey("GetPostLineupData", mid)))
            for o in lu.get("officials") or []:
                officials.append(dict(competition=comp, season=season, game_id=gid, role=o.get("role", ""), name=o.get("name", ""),
                                      union="", source="United Rugby Championship (unitedrugby.com GraphQL)",
                                      source_url=_ukey("GetPostLineupData", mid)))
    return dict(games=games, teamstats=teamstats, lists=lists, events=events, officials=officials)


# ------------------------------------------------------------------ build
GAME_FIELDS = ("competition", "season", "game_id", "round", "date", "date_precision", "round_dates", "kickoff_local", "home_team", "away_team", "home_score", "away_score",
               "ht_home", "ht_away", "home_bonus_points", "away_bonus_points", "extra_time", "status", "venue", "attendance", "referee",
               "referee_union", "player_of_match", "lineups_listed", "urc_game_id", "notes", "report_url", "source", "source_url")


def _pct(rows, key) -> str:
    return f"{100 * sum(1 for r in rows if str(r.get(key, '')).strip() != '') / len(rows):.0f}" if rows else ""


def build(cache: Path = DEFAULT_CACHE, out: Path = OUT) -> dict:
    f = Fetcher(cache, "rugby_union", offline=True)
    w = build_wiki(f)
    u = build_urc(f)
    # join URC feed games to the Wikipedia rows (same season, date within a day, same score): adds HT score and the feed id
    from datetime import date as _d
    wiki_urc = defaultdict(list)
    for g in w["games"]:
        if g["competition"] == "Rugby Union/United Rugby Championship" and g["date"]:
            wiki_urc[(g["season"], g["home_score"], g["away_score"])].append(g)
    urc_to_wiki = {}
    for ug in u["games"]:
        for g in wiki_urc.get((ug["season"], ug["home_score"], ug["away_score"]), []):
            if ug["date"] and abs((_d.fromisoformat(g["date"]) - _d.fromisoformat(ug["date"])).days) <= 1:
                urc_to_wiki[ug["game_id"]] = g["game_id"]
                g["ht_home"], g["ht_away"] = ug["ht_home"], ug["ht_away"]
                g["urc_game_id"] = ug["game_id"]
                if ug["extra_time"] == "Y":
                    g["extra_time"] = "Y"
                break
    for rows in (u["games"], u["teamstats"], u["lists"], u["events"], u["officials"]):
        for r in rows:
            r["wiki_game_id"] = urc_to_wiki.get(r["game_id"], "")
    games = sorted(w["games"], key=lambda g: (g["competition"], g["season"], g["date"], g["home_team"]))
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "URC_GAMES.csv", u["games"])
    write_csv(out / "URC_TEAM_GAME_STATS.csv", u["teamstats"])
    write_csv(out / "URC_MATCH_EVENTS.csv", u["events"])
    write_csv(out / "URC_TEAM_LISTS.csv", u["lists"])
    w["officials"] += u["officials"]
    write_csv(out / "GAMES.csv", games, GAME_FIELDS)
    write_csv(out / "TEAM_GAME_STATS.csv", sorted(w["teams"], key=lambda r: (r["competition"], r["season"], r["game_id"], r["side"])),
              TEAM_FIELDS)
    write_csv(out / "PLAYER_GAME_STATS.csv", sorted(w["players"], key=lambda r: (r["competition"], r["season"], r["game_id"], r["team"])))
    write_csv(out / "SCORING_EVENTS.csv", sorted(w["events"], key=lambda r: (r["competition"], r["season"], r["game_id"], r["minute"])))
    write_csv(out / "TEAM_LISTS.csv", w["lists"])
    write_csv(out / "MATCH_OFFICIALS.csv", w["officials"], ("competition", "season", "game_id", "wiki_game_id", "role", "name", "union",
                                                             "source", "source_url"))
    # head coach per team-season: Wikipedia team tables, plus the coach named in each test's team details
    coaches = list(w["coaches"])
    cg = defaultdict(Counter)
    for c in w["coach_games"]:
        cg[(c["competition"], c["season"], c["team"])][c["coach_name"]] += 1
    for (comp, season, team), cnt in sorted(cg.items()):
        for name, n in cnt.most_common():
            coaches.append(dict(competition=comp, season=season, team=team, coach_name=name, role="head coach (named in team details)",
                                listed_order="", games=n, source="Wikipedia (CC BY-SA 4.0)", source_url=""))
    write_csv(out / "COACHES.csv", coaches, ("competition", "season", "team", "coach_name", "role", "listed_order", "games", "source",
                                             "source_url"))
    players = defaultdict(lambda: dict(games=0, teams=set(), comps=set(), positions=Counter(), first="9999", last=""))
    gdate = {g["game_id"]: g["date"] for g in games}
    for r in w["lists"]:
        k = (r["player_name"], r["team"])
        p = players[k]
        p["games"] += 1
        p["comps"].add(r["competition"])
        p["positions"][r["position"]] += 1
        d = gdate.get(r["game_id"], "")
        p["first"], p["last"] = min(p["first"], d or "9999"), max(p["last"], d)
    write_csv(out / "PLAYERS.csv", [dict(player_name=k[0], team=k[1], games_listed=v["games"],
                                         main_position=v["positions"].most_common(1)[0][0], first_game=v["first"], last_game=v["last"],
                                         competitions="|".join(sorted(v["comps"])), source="Wikipedia (CC BY-SA 4.0) team details")
                                    for k, v in sorted(players.items())])
    write_csv(out / "RECEIPTS.csv", f.receipts(), ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"))
    cov = []
    by, tby = defaultdict(list), defaultdict(list)
    for g in games:
        by[(g["competition"], g["season"])].append(g)
    for t in w["teams"]:
        tby[(t["competition"], t["season"])].append(t)
    cby = Counter((c["competition"], c["season"]) for c in coaches)
    urc_stats = {r["game_id"] for r in u["teamstats"]}
    seasons_all = sorted({(c, s) for c, ss in SEEDS.items() for s, _ in ss} | {(c, s) for c, ss in FR_SEEDS.items() for s, _ in ss})
    for comp, season in seasons_all:
        gs, ts = by.get((comp, season), []), tby.get((comp, season), [])
        played = [g for g in gs if g["home_score"] != ""]
        n = len(ts) or 1
        cov.append(dict(competition=comp, season=season, table="GAMES", rows=len(gs), games_expected=EXPECTED.get((comp, season), ""),
                        games_found=len(played), pct_score=_pct(gs, "home_score"), pct_exact_date=f"{100 * sum(1 for g in gs if g['date'] and not g.get('date_precision')) / len(gs):.0f}" if gs else "",
                        pct_kickoff=_pct(gs, "kickoff_local"), pct_venue=_pct(gs, "venue"), pct_attendance=_pct(gs, "attendance"),
                        pct_referee=_pct(gs, "referee"), pct_ht_score=_pct(gs, "ht_home"),
                        pct_tries=f"{100 * sum(1 for t in ts if t.get('tries', '') != '') / n:.0f}" if ts else "",
                        pct_scorers_with_minutes=f"{100 * sum(t['scoring_listed'] == 'Y' for t in ts) / n:.0f}" if ts else "",
                        pct_scoring_reconciles=f"{100 * sum(t.get('scoring_reconciles') == 'Y' for t in ts) / n:.0f}" if ts else "",
                        pct_lineups=(f"{100 * sum(1 for g in gs if g.get('urc_game_id') or g.get('lineups_listed')) / len(gs):.0f}" if gs else ""),
                        pct_team_stats=(f"{100 * sum(1 for g in gs if g.get('urc_game_id') in urc_stats) / len(gs):.0f}" if gs else ""),
                        pct_player_stats_beyond_scoring="0",
                        coach_rows=cby.get((comp, season), 0),
                        completeness_note=COV_NOTE.get(comp, "Wikipedia season article(s); team/player box stats have no permitted source")))
    write_csv(out / "COVERAGE.csv", cov)
    write_csv(out / "SOURCE_GAPS.csv", w["attempts"], ("competition", "season", "titles", "status"))
    write_csv(out / "SOURCE_ATTEMPTS.csv", source_attempts(f), ("url_or_host", "status", "note"))
    return dict(games=len(games), team_rows=len(w["teams"]), player_rows=len(w["players"]), events=len(w["events"]),
                lineup_rows=len(w["lists"]), officials=len(w["officials"]), coaches=len(coaches), players=len(players),
                missing_articles=len(w["attempts"]))


TEAM_FIELDS = ("competition", "season", "game_id", "team", "opponent", "side", "points", "bonus_points", "tries", "penalty_tries",
               "conversions", "conversion_attempts", "penalty_goals", "penalty_goal_attempts", "drop_goals", "drop_goal_attempts",
               "scoring_listed", "scoring_reconciles", "source", "source_url")
# games a full season holds (regular season + play-offs/knock-outs), from each competition's format; "" when the format varied
EXPECTED = {}
for _s in ("2023\u201324", "2024\u201325", "2025\u201326"):
    EXPECTED[("Rugby Union/Premiership", _s)] = 93
    EXPECTED[("Rugby Union/Top 14", _s)] = 189
    EXPECTED[("Rugby Union/United Rugby Championship", _s)] = 151
EXPECTED[("Rugby Union/Top 14", "2021\u201322")] = 189
EXPECTED[("Rugby Union/Top 14", "2022\u201323")] = 189
EXPECTED[("Rugby Union/United Rugby Championship", "2021\u201322")] = 151
EXPECTED[("Rugby Union/United Rugby Championship", "2022\u201323")] = 151
for _y in range(2021, 2027):
    EXPECTED[("Rugby Union/Six Nations", str(_y))] = 15
EXPECTED[("Rugby Union/Rugby World Cup", "2023")] = 48
COV_NOTE = {
    "Rugby Union/Top 14": "regular season from fr.wikipedia round tables (scores, tries, bonus points; date = first day of round); "
                          "play-offs from en.wikipedia boxes; lnr.fr stats are private-use only (CGU)",
    "Rugby Union/Pro D2": "regular season from fr.wikipedia round tables; play-offs from en.wikipedia; lnr.fr private-use only",
    "Rugby Union/Six Nations": "en.wikipedia boxes + full team details (lineups, subs, cards, coaches, officials); sixnationsrugby.com "
                               "terms ban scraping/TDM",
    "Rugby Union/The Rugby Championship": "en.wikipedia boxes + team details; world.rugby / SANZAAR terms ban spidering/reproduction",
    "Rugby Union/Rugby World Cup": "en.wikipedia boxes + team details; rugbyworldcup.com terms ban spidering",
}


SOURCE_LOG = (
    ("en.wikipedia.org/wiki/", "ALLOWED", "USED: season articles (Rugbybox templates, team details, coach tables); CC BY-SA 4.0 "
     "(Wikimedia Terms of Use) allows reuse with attribution and share-alike"),
    ("fr.wikipedia.org/wiki/", "ALLOWED", "USED: Top 14 and Pro D2 round tables (scores, tries, bonus points); CC BY-SA 4.0"),
    ("en.wikipedia.org/w/ (api.php, index.php?action=raw)", "BLOCKED_FOR_AI", "robots; never used"),
    ("itsrugby.com / itsrugby.co.uk", "TERMS_REFUSED", "https://itsrugby.com/terms-of-use/: no robots/scrapers/automated scripts, no "
     "substantial extraction of the database"),
    ("www.rugbypass.com", "TERMS_REFUSED", "https://www.rugbypass.com/terms-of-use/: no extract/harvest/scrape/crawl, no spidering"),
    ("www.world.rugby + api.wr-rims-prod.pulselive.com", "TERMS_REFUSED", "https://www.world.rugby/terms-and-conditions: no spidering; "
     "prohibition names data and statistics (API robots NO_RULES_FILE, not used)"),
    ("www.rugbyworldcup.com", "TERMS_REFUSED", "https://www.rugbyworldcup.com/en/terms-and-conditions: same spidering ban"),
    ("www.sixnationsrugby.com", "TERMS_REFUSED", "https://www.sixnationsrugby.com/en/terms-and-conditions: text/data mining and "
     "web scraping reserved (Art. 4(3) DSM Directive)"),
    ("super.rugby (SANZAAR)", "TERMS_REFUSED", "https://super.rugby/general/terms-of-use/: no reproduction without written permission"),
    ("www.lnr.fr", "TERMS_REFUSED", "https://www.lnr.fr/page/cgu: reproduction only for personal private use (results and stats named)"),
    ("www.premiershiprugby.com", "RULES_UNKNOWN", "robots ALLOWED; terms page (/about/digital-services-terms-conditions) renders "
     "by script, text not readable -> unread terms are not permission; not used"),
    ("www.unitedrugby.com/graphql (URC stats feed)", "ALLOWED", "USED: robots ALLOWED; only published terms "
     "(https://www.unitedrugby.com/terms-cons/) cover MY URC membership; queries copied from the site's own bundle"),
    ("www.epcrugby.com", "ALLOWED", "robots ALLOWED; no terms page (/terms-and-conditions/, /terms-of-use/ 404); match data come "
     "from feeds.incrowdsports.com"),
    ("feeds.incrowdsports.com (EPCR / Premiership data feeds)", "RULES_UNKNOWN", "robots.txt answered 502 -> not permission; not used"),
    ("historical-stats.epcrugby.com", "ALLOWED", "robots ALLOWED; /legal/ = address + privacy only; tables load via script "
     "widgets - not integrated in this run (lead for EPCR box stats)"),
    ("www.ultimaterugby.com", "NO_DATA", "robots ALLOWED; no terms page published; match stats are app-only (web /stats tab empty), "
     "past seasons not linked"),
    ("www.superrugby.co.nz", "NO_DATA", "robots ALLOWED; only a privacy policy; not integrated"),
    ("www.leagueone.jp", "NO_DATA", "robots ALLOWED; not integrated (Japanese-language site)"),
    ("www.espn.com (incl. scrum)", "BLOCKED_FOR_AI", "robots"),
    ("www.bbc.com/sport", "BLOCKED_FOR_AI", "robots"),
    ("www.skysports.com", "BLOCKED_FOR_AI", "robots (GPTBot)"),
    ("www.statbunker.com", "BLOCKED_FOR_AI", "robots"),
    ("www.rugbydatabase.co.nz", "BLOCKED_FOR_AI", "lead's audit 6 Dec 2026"),
    ("www.sanzaarrugby.com / www.therugbychampionship.com / www.nzr.co.nz / www.rugbyarchive.net", "RULES_UNKNOWN",
     "robots unreachable (URLError)"),
)


def source_attempts(f: Fetcher) -> list[dict]:
    rows = [dict(url_or_host=h, status=s, note=n) for h, s, n in SOURCE_LOG]
    agg = Counter()
    for a in f.attempts():
        if f.cached(a["url"]) is not None:     # a transient failure that a later run fetched
            continue
        host = urllib.parse.urlparse(a["url"]).hostname or a["url"]
        agg[(host, a["status"])] += 1
    for (host, raw), n in sorted(agg.items()):
        st = "BLOCKED_FOR_AI" if raw == "REFUSED" else ("TECHNICAL_FAILURE" if raw == "TECHNICAL_FAILURE" else "NO_DATA")
        rows.append(dict(url_or_host=host, status=st, note=f"{n} request(s) ended {raw} (missing article titles tried are HTTP404)"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("stage", choices=("download-wiki", "download-urc", "build"))
    a = ap.parse_args(argv)
    t0 = time.time()
    if a.stage == "download-wiki":
        f = Fetcher(a.cache, "rugby_union", delay=2.0, index_name="url_index_wiki.json")
        print(download_wiki(f, log=lambda s: print(s, flush=True)), flush=True)
        f.close()
    if a.stage == "download-urc":
        f = Fetcher(a.cache, "rugby_union", delay=1.5, index_name="url_index_urc.json")
        print(download_urc(f, log=lambda s: print(s, flush=True)), flush=True)
        f.close()
    if a.stage == "build":
        print(build(a.cache, a.out), flush=True)
    print(f"elapsed {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
