"""NRL.com team-list and late-mail articles, 2016-2026 (NRL, NRLW, Origin, State championship, World Cup).

    python teamlists_nrlcom.py fetch          # topic index pages + every team-list / late-mail article (cached, receipts)
    python teamlists_nrlcom.py parse          # private tables: tl_articles_private.csv, tl_players_private.csv

Source: www.nrl.com/news/topic/team-lists/?page=N (index) and the linked /news/YYYY/MM/DD/<slug>/ articles. robots.txt
allows these paths; ml.source_access checks each one. No odds or tips are read.

TIMING WARNING (why every row carries `possibly_updated`): the articles have no version history. In the widget era
(about 2020 on) the "Team Lists" block of an article is drawn from the match centre and the page shows a
"Last updated" time that can fall after kick-off (the 2026 grand final article: published 29 Sep 10:04Z, last updated
4 Oct 23:44Z, after the game). Older articles (2016-2019) are hand-written text and some were re-published as
"updated" lists after the 24-hour changes. So a parsed list is the article's state WHEN FETCHED (18 Dec 2026), which may
be the Tuesday list, the 24-hour list or the final 17. Flags kept per article:
  published_utc, modified_utc (JSON-LD), widget_updated_utc ("Last updated"), first_kickoff_utc (in the article),
  possibly_updated = 1 unless the article shows no edit after publication AND (no widget, or the widget's last update is
  before the first kick-off it lists). Even possibly_updated = 0 is not a guarantee.
"""
from __future__ import annotations

import gzip
import hashlib
import html
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402

NRL = "https://www.nrl.com"
SUB_IDX, SUB_ART = "nrlcom_index", "nrlcom_articles"
KEEP = re.compile(r"team-list|teamlist|late-mail|team-news|teams-for|named", re.I)


def fetch(max_page: int = 80):
    urls, empty = {}, 0
    for p in range(1, max_page + 1):
        b = net.get(f"{NRL}/news/topic/team-lists/?page={p}", SUB_IDX, f"p{p:03d}", refetch=(p <= 2))
        t = (b or b"").decode("utf-8", "replace")
        L = sorted(set(re.findall(r'href="(/news/20\d\d/\d\d/\d\d/[^"#?]+/)"', t)))
        L = [u for u in L if KEEP.search(u)]
        if not L:
            empty += 1
            if empty >= 2:
                break
            continue
        empty = 0
        for u in L:
            urls.setdefault(u, p)
        print("index page", p, "articles", len(urls), L[0][6:16], flush=True)
    pd.DataFrame(sorted(urls.items()), columns=["url", "index_page"]).to_csv(net.PRIV / "tl_index_private.csv",
                                                                              index=False)
    n = 0
    for u in sorted(urls):
        name = hashlib.sha1(u.encode()).hexdigest()[:16]
        if net.get(NRL + u, SUB_ART, name) is not None:
            n += 1
        if n % 50 == 0:
            print("articles", n, "of", len(urls), flush=True)
    print("done", n, len(urls))


def fetch_extra():
    """Articles found in NRL.com's sitemap (robots names it) that the topic index misses: 2014-2021 'updated team
    lists <match>', 'late mail', 'squad announcements' (2021) and per-match previews '<a>-v-<b>---round-N' (2020-21)."""
    extra = [u for u in (net.PRIV / "sitemap_extra_urls.txt").read_text().split() if u]
    idx = pd.read_csv(net.PRIV / "tl_index_private.csv")
    add = pd.DataFrame(dict(url=[u for u in extra if u not in set(idx.url)], index_page=-1))
    pd.concat([idx, add], ignore_index=True).to_csv(net.PRIV / "tl_index_private.csv", index=False)
    n = 0
    for u in add.url:
        if net.get(NRL + u, SUB_ART, hashlib.sha1(u.encode()).hexdigest()[:16]) is not None:
            n += 1
        if n % 100 == 0:
            print("extra articles", n, "of", len(add), flush=True)
    print("done extra", n, len(add))


# ------------------------------------------------------------------ parsing
def _txt(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _jsonld(t: str, key: str):
    m = re.search(r'"%s"\s*:\s*"([^"]+)"' % key, t)
    return m.group(1) if m else None


ROLE = re.compile(r'u-visually-hidden">\s*([^<]*?) for ([^<]*?) is number (\d+)\s*</span>(.*?)</div>', re.S)


def parse_widget(t: str):
    """Widget-era match blocks: one block per match with home/away nicknames, kick-off and the teamsheet."""
    out = []
    starts = [m.start() for m in re.finditer(r'<h3 class="u-visually-hidden">Match: ', t)]
    starts.append(len(t))
    for a, b in zip(starts[:-1], starts[1:]):
        seg = t[a:b]
        mt = re.search(r'Match: ([^<]+)</h3>', seg)
        ko = re.search(r'datetime="(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)"', seg)
        hm = re.search(r'match-team__name--home">([^<]+)<', seg)
        aw = re.search(r'match-team__name--away">([^<]+)<', seg)
        upd = re.search(r'Last updated:\s*<time[^>]*datetime="([^"]+)"', seg, re.S)
        mdraw = re.search(r'href="(/draw/[^"]+)"', seg)
        players = []
        slot = {"home": 0, "away": 0}
        parts = re.split(r'<h4 class="teamsheet-group__title[^"]*">\s*([^<]*?)\s*</h4>', seg)
        secs = [("", parts[0])] + [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
        lis = [(sec, li) for sec, body in secs for li in re.findall(r'<li class="team-list[^"]*">(.*?)</li>', body, re.S)]
        for sec, li in lis:
            if re.search(r"official", sec, re.I):
                continue
            for side in ("home", "away"):
                pm = re.search(r'team-list-profile--%s">(.*?)(?:<div class="team-list-position|</li>|$)' % side, li + "</li>", re.S)
                if not pm:
                    continue
                r = ROLE.search(pm.group(1) + "</div>")
                if not r:
                    continue
                role, team, num, rest = r.groups()
                name = _txt(rest)
                slot[side] += 1
                players.append(dict(side=side, team_label=_txt(team), jersey=int(num), role=_txt(role), player=name,
                                    slot=slot[side], section=_txt(sec).lower()))
        if players or (hm and aw):
            out.append(dict(match_title=_txt(mt.group(1)) if mt else "", kickoff_utc=ko.group(1) if ko else None,
                            home=_txt(hm.group(1)) if hm else "", away=_txt(aw.group(1)) if aw else "",
                            widget_updated_utc=upd.group(1) if upd else None, draw_url=mdraw.group(1) if mdraw else "",
                            players=players))
    return out


TEAMS = ["Broncos", "Raiders", "Bulldogs", "Sharks", "Titans", "Sea Eagles", "Storm", "Knights", "Cowboys", "Eels",
         "Panthers", "Rabbitohs", "Dragons", "Roosters", "Warriors", "Wests Tigers", "Tigers", "Dolphins", "Blues",
         "Maroons", "New South Wales", "Queensland", "NSW", "QLD", "Jillaroos", "Kangaroos", "Kiwis", "Kiwi Ferns"]
_full = r"(?:[A-Z][A-Za-z\-\.']+\s){0,3}"
TEAM_RE = re.compile(r"^(" + _full + "(?:" + "|".join(re.escape(t) for t in sorted(TEAMS, key=len, reverse=True)) +
                     r")(?:\s(?:Women|NRLW))?)\s*(?::|$)\s*(.*)$")
PTOK = re.compile(r"^(\d{1,2})\.?\s+([A-Z][^\d,;:()]{1,40}?)(?:\s*\((?:c|cc|vc|captain)\))?\.?$")
SECTION = re.compile(r"^(Interchange|Bench|Reserves?|Extended (?:bench|squad)|18th man)\s*:?\s*(.*)$", re.I)


def _lines(t: str):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>|</div>|</tr>|<h\d[^>]*>", "\n", t)
    out = []
    for l in t.split("\n"):
        l = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", l))).replace("\xa0", " ").strip()
        if l:
            out.append(l)
    return out


def parse_text(t: str):
    """Text-era lists (2012-2019): a team label line or 'Label: 1 Name, 2 Name ...', players as 'N Name' (one per line
    or comma separated), 'Interchange'/'Reserves' markers. The order of a player in the list is his slot (1-13
    starters, then bench, then reserves); `jersey` is the number printed (it can differ from the slot)."""
    teams, cur, header = [], None, ""
    for l in _lines(t):
        if re.search(r"\s v\.?\s", l) and (re.search(r"\d(?:[:.]\d\d)?\s?[ap]m|\||Stadium|Oval|Park", l)):
            header, cur = l[:160], None
            continue
        m = TEAM_RE.match(l)
        if m and not PTOK.match(l):
            cur = dict(team_label=m.group(1).strip(), header=header, players=[], section="start")
            teams.append(cur)
            l = m.group(2)
            if not l:
                continue
        if cur is None:
            continue
        s = SECTION.match(l)
        if s:
            cur["section"] = "reserve" if re.match(r"res|ext|18", s.group(1), re.I) else "bench"
            l = s.group(2)
        toks = [x.strip() for x in re.split(r",|;", l) if x.strip()]
        got = [PTOK.match(x) for x in toks]
        if toks and all(got):
            for g in got:
                cur["players"].append((int(g.group(1)), g.group(2).strip(), cur["section"]))
                if cur["section"] == "start" and len([p for p in cur["players"] if p[2] == "start"]) >= 13:
                    cur["section"] = "bench"
    out = []
    for tm in teams:
        if len(tm["players"]) >= 13:
            out.append(tm)
    return out


def parse():
    idx = pd.read_csv(net.PRIV / "tl_index_private.csv")
    arts, prow = [], []
    for u in idx.url:
        name = hashlib.sha1(u.encode()).hexdigest()[:16]
        p = net.cache_path(SUB_ART, name)
        if not p.exists():
            continue
        raw = gzip.decompress(p.read_bytes())
        t = raw.decode("utf-8", "replace")
        title = re.search(r"<title>(.*?)</title>", t, re.S)
        pub, mod = _jsonld(t, "datePublished"), _jsonld(t, "dateModified")
        kind = ("late_mail" if "late-mail" in u else "preview" if re.search(r"-v-[a-z-]+---round", u) else "team_list")
        comp = ("NRLW" if re.search(r"nrlw|women", u) else "ORIGIN" if "origin" in u else
                "STATE" if "state-championship" in u else "WC" if "world-cup" in u else
                "WHEELCHAIR" if "wheelchair" in u else "NRL")
        W = parse_widget(t)
        T = [] if any(w["players"] for w in W) else parse_text(t)
        ko = sorted(w["kickoff_utc"] for w in W if w["kickoff_utc"])
        wu = sorted(w["widget_updated_utc"] for w in W if w["widget_updated_utc"])
        edited = bool(pub and mod and mod[:16] != pub[:16]) or bool(re.search(r"updated", u + (title.group(1) if title else ""), re.I))
        widget_after = bool(wu and ko and wu[-1] > ko[0])
        possibly = int(edited or widget_after or not pub)
        art = dict(url=u, kind=kind, comp=comp, title=_txt(title.group(1)) if title else "", published_utc=pub,
                   modified_utc=mod, widget_updated_utc_max=wu[-1] if wu else None,
                   first_kickoff_utc=ko[0] if ko else None, n_widget_matches=len(W),
                   n_widget_players=sum(len(w["players"]) for w in W), n_text_teams=len(T),
                   edited_after_publish=int(edited), widget_updated_after_kickoff=int(widget_after),
                   possibly_updated=possibly, sha256=hashlib.sha256(raw).hexdigest(), retrieved="2026-12-18")
        arts.append(art)
        for mi, w in enumerate(W):
            for pl in w["players"]:
                prow.append(dict(url=u, comp=comp, kind=kind, era="widget", match_no=mi, match_title=w["match_title"],
                                 kickoff_utc=w["kickoff_utc"], home=w["home"], away=w["away"], draw_url=w["draw_url"],
                                 widget_updated_utc=w["widget_updated_utc"], published_utc=pub, possibly_updated=possibly,
                                 widget_updated_after_kickoff=int(bool(w["widget_updated_utc"] and w["kickoff_utc"] and
                                                                       w["widget_updated_utc"] > w["kickoff_utc"])),
                                 **pl))
        for ti, tm in enumerate(T):
            for slot, (n, pl, sec) in enumerate(tm["players"], start=1):
                prow.append(dict(url=u, comp=comp, kind=kind, era="text", match_no=ti // 2, match_title=tm["header"],
                                 kickoff_utc=None, home="", away="", draw_url="", widget_updated_utc=None,
                                 published_utc=pub, possibly_updated=possibly, widget_updated_after_kickoff=0,
                                 side="home" if ti % 2 == 0 else "away", team_label=tm["team_label"], jersey=n,
                                 slot=slot, role=sec, player=pl))
    A, P = pd.DataFrame(arts), pd.DataFrame(prow)
    A.to_csv(net.PRIV / "tl_articles_private.csv", index=False)
    P.to_csv(net.PRIV / "tl_players_private.csv", index=False)
    print("articles", len(A), "player rows", len(P))
    if len(A):
        print(A.groupby(["comp", "kind"]).agg(n=("url", "size"), widget=("n_widget_players", lambda s: int((s > 0).sum())),
                                              text=("n_text_teams", lambda s: int((s > 0).sum())),
                                              possibly=("possibly_updated", "sum")).to_string())


if __name__ == "__main__":
    {"fetch": fetch, "fetch_extra": fetch_extra, "parse": parse}[sys.argv[1]]()
