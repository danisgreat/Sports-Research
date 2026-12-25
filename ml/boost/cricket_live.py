"""Get the toss, the pitch report and the line-ups for a cricket request before the game, with nothing for the owner to paste.

    python -m ml.boost <request.txt> --free --live            fetch now, then forecast
    python -m ml.boost <request.txt> --free --live --wait      keep checking until the toss is known (or the game starts), then forecast
    python -m ml.boost.cricket_live <request.txt> [--wait]    only fetch: writes <request>.live.txt and a receipt

What is collected
  toss      six live scoreboards (Cricket Australia, SuperSport, myKhel, SportzWiki, CREX, ESPN) and dated news pages. Used when a scoreboard states
            it and nothing disagrees, or when two different news sites state the same. One news page alone, or a disagreement that the
            scoreboards do not settle, is shown and NOT used (two news sites reported opposite tosses for the first game of BBL 2026-27).
  pitch     dated previews of this fixture, and CREX's record of the ground (average first innings, chasing record, pace and spin). Turned into fixed fields by cricket_reports.py.
  line-ups  SportzWiki's playing-eleven page once the toss is known. Shown, not used.
No price, tip or prediction is read. A page's rules (robots.txt) are checked for this reader AND for the AI agent running it, so any
agent can use the framework and a site that refuses that agent is skipped and reported. A rules file that cannot be read counts as a
refusal, except for ESPN, which the owner approved. Set the agent with --agent or SPORTS_AGENT. The source list, with the refused sites, is
research/model_boost_2026_12_17/cricket/pregame/PREGAME_SOURCES_CRICKET_TOSS_PITCH.csv."""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ml.boost import cricket_reports as reports

READER = "sports-research-reader"
# ESPN's rules file cannot be read (it answers 403). The owner approved ESPN for the cricket toss check on 23 December 2026, so these two
# addresses are read all the same. A rules file that can be read is obeyed, and a refused page is not tried again. SPORTS_USE_ESPN=0 turns ESPN off.
ESPN = "https://site.web.api.espn.com/apis/personalized/v2/scoreboard/header?sport=cricket&region=us&lang=en&dates={day}"
ESPN_MATCH = "https://site.api.espn.com/apis/site/v2/sports/cricket/{league}/summary?event={event}"
CA = "https://www.cricket.com.au/matches"
SUPERSPORT = "https://supersport.com/cricket/fixtures"
MYKHEL = "https://www.mykhel.com/cricket/live-scores/"
SPORTZWIKI = "https://livescore.sportzwiki.com/"
CREX = "https://crex.com/fixtures/match-list"
IST = timezone(timedelta(hours=5, minutes=30))
NEWS = {  # site: its public list of new pages
    "CREX": "https://crex.com/crex_sitemap/news_sitemap.xml",
    "CricketAddictor": "https://cricketaddictor.com/googlenews-sitemap.xml",
    "CricTracker": "https://www.crictracker.com/news-sitemap.xml",
    "myKhel": "https://www.mykhel.com/sitemap_news.xml",
    "Crictoday": "https://crictoday.com/news-sitemap.xml",
    "Cricketnmore": "https://www.cricketnmore.com/news-sitemap-1.xml",
    "Business Standard": "https://www.business-standard.com/sitemap/news-sitemap.xml",
    "Hindustan Times": "https://www.hindustantimes.com/sitemap/news.xml",
    "Mint": "https://www.livemint.com/sitemap/today.xml",
    "Free Press Journal": "https://www.freepressjournal.in/news-sitemap.xml",
    "Asianet Newsable": "https://newsable.asianetnews.com/news/sitemap.xml",
    "Telangana Today": "https://telanganatoday.com/news-sitemap.xml",
    "India Today": "https://www.indiatoday.in/news-it-sitemap.xml",
    "The Daily Star": "https://www.thedailystar.net/googlenews.xml",
    "Geo Super": "https://www.geosuper.tv/assets/uploads/google_news_latest.xml",
}
PITCH_PAGE = re.compile(r"pitch|dream11|preview|weather", re.I)
TOSS_PAGE = re.compile(r"toss|playing[- ](?:xi|11)", re.I)
NOT_CRICKET = re.compile(r"kabaddi|football|tennis|hockey|basketball", re.I)
MAX_PAGES = 8          # article pages opened per site and run


def agent_name(given: str | None = None) -> str:
    return given or os.environ.get("SPORTS_AGENT") or ("Claude-User" if os.environ.get("CLAUDECODE") else "unnamed-agent")


class Reader:
    """Plain, honest page reader: it says who it is, obeys each site's rules, and never retries a refusal."""

    def __init__(self, agent: str, opener=None):
        self.agent, self.rules, self.pages, self.log = agent, {}, {}, []
        self.opener = opener or self._open

    def _open(self, url):
        ask = urllib.request.Request(url, headers={"User-Agent": f"Mozilla/5.0 (compatible; {READER}; {self.agent})"})
        with urllib.request.urlopen(ask, timeout=20) as r:  # noqa: S310 - https addresses from this file or a site's own list
            return r.read(8_000_000).decode("utf8", "replace")

    def allowed(self, url):
        host = urlsplit(url).netloc
        if host not in self.rules:
            rp = urllib.robotparser.RobotFileParser()
            try:
                rp.parse(self.opener(f"https://{host}/robots.txt").splitlines())
            except urllib.error.HTTPError as e:
                # no such file: the site publishes no rules. Any other answer (403, 429, a server error) is a refusal: stay out
                free = e.code in (404, 410) or (e.code in (401, 403) and host in OWNER_APPROVED and espn_on())
                rp.allow_all, rp.disallow_all = free, not free
            except Exception:  # noqa: BLE001
                rp.disallow_all = True
            self.rules[host] = rp
        rp = self.rules[host]
        if not (rp.disallow_all or rp.allow_all):
            rp.modified()
        return rp.can_fetch(READER, url) and rp.can_fetch(self.agent, url)

    def get(self, url, fresh=False):
        if url in self.pages and not fresh:
            return self.pages[url]
        try:
            if not self.allowed(url):
                body, why = None, "refused: the site's rules shut this agent out or could not be read"
            else:
                body, why = self.opener(url), "ok"
        except urllib.error.HTTPError as e:
            body, why = None, f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001 - one dead site must not stop the others
            body, why = None, type(e).__name__
        self.log.append({"url": url, "result": why, "at": now().isoformat(timespec="seconds")})
        self.pages[url] = body
        return body


OWNER_APPROVED = {"site.web.api.espn.com", "site.api.espn.com"}


def espn_on():
    return os.environ.get("SPORTS_USE_ESPN", "1") != "0"


def now():
    return datetime.now(timezone.utc)


def _when(text):
    try:
        d = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _gender(name):
    return bool(re.search(r"\bwomen|\(w\)|\bw\b|wbbl|wpl|wcpl|wncl", str(name), re.I))


def _pairs(a, b, game):
    """'home' / 'away' names in the order (a, b) when the two teams are this fixture's, else None."""
    def same(x, y):
        p, q = reports.words(x), reports.words(y)
        return bool(p and q) and (p == q or set(p) <= set(q) or set(q) <= set(p))
    straight, crossed = same(a, game["home"]) and same(b, game["away"]), same(a, game["away"]) and same(b, game["home"])
    return None if straight == crossed else ("home", "away") if straight else ("away", "home")


def _women(game):
    return _gender(" ".join(str(game.get(k, "")) for k in ("home", "away", "competition")))


# --------------------------------------------------------------------------------------------------- scoreboards
def espn(game, start, read):
    """Toss, elevens, ground and status from ESPN. The odds blocks of that answer are never touched."""
    seen = {}
    for day in sorted({(start + timedelta(hours=h)).strftime("%Y%m%d") for h in (-12, 0, 12)}):
        raw = read.get(ESPN.format(day=day), fresh=True)
        if not raw:
            continue
        for sp in json.loads(raw).get("sports", []):
            for lg in sp.get("leagues", []):
                for ev in lg.get("events", []):
                    seen[ev.get("id")] = (lg.get("id"), ev)
    hits = []
    for eid, (league, ev) in seen.items():
        t, name = _when(ev.get("date")), str(ev.get("name", ""))
        two = re.split(r"\s+(?:v|vs|at)\.?\s+", name)
        if t and len(two) == 2 and abs((t - start).total_seconds()) <= 6 * 3600 and _gender(name + " " + str(ev.get("leagueName", ""))) == _women(game) and _pairs(*two, game):
            hits.append((abs((t - start).total_seconds()), league, eid, t))
    if not hits:
        return None
    _, league, eid, t = min(hits)
    url = ESPN_MATCH.format(league=league, event=eid)
    raw = read.get(url, fresh=True)
    if not raw:
        return None
    d = json.loads(raw)
    out = {"source": "ESPN scoreboard", "url": url, "start": t.isoformat(), "seen_at": now().isoformat(timespec="seconds")}
    out["state"] = (((d.get("header") or {}).get("competitions") or [{}])[0].get("status") or {}).get("type", {}).get("state")
    for n in d.get("notes") or []:
        m = re.fullmatch(r"\s*(.+?)\s*,\s*elected to (bat|bowl|field)\b.*", str(n.get("text", "")), re.I) if n.get("type") == "toss" else None
        side = _side_of(m[1], game) if m else None
        if side:
            out["toss"] = (side, "bat" if m[2].lower() == "bat" else "bowl")
            out["said"] = n["text"].strip()
    v = (d.get("gameInfo") or {}).get("venue") or {}
    out["venue"] = str(v.get("fullName") or "").split(",")[0].strip()
    out["city"] = str((v.get("address") or {}).get("city") or "")
    xi = {}
    for r in d.get("rosters") or []:
        side = _side_of((r.get("team") or {}).get("displayName", ""), game)
        names = [(p.get("athlete") or {}).get("displayName") for p in r.get("roster") or [] if p.get("starter", True)]
        if side and len(names) >= 11 and all(names):
            xi[side] = names[:12]
    if len(xi) == 2:
        out["xi"] = xi
    return out


def _side_of(name, game):
    p = set(reports.words(name))
    hit = [s for s in ("home", "away") if p and (q := set(reports.words(game[s]))) and (p <= q or q <= p)]
    return hit[0] if len(hit) == 1 else None


def cricket_australia(game, start, read):
    """Toss from cricket.com.au's own match list: Australian competitions and most internationals."""
    raw = read.get(CA, fresh=True)
    m = re.search(r"FIXTURES_DATA\s*=\s*JSON\.parse\('(.*?)'\)\s*;?\s*(?:\n|</script>)", raw or "", re.S)
    if not m:
        return None
    try:
        rows = json.loads(re.sub(r"\\(['\"/\\])", r"\1", m[1]) if '\\"' in m[1] else m[1])
    except ValueError:
        try:
            rows = json.loads(json.loads('"' + m[1].replace("\\'", "'") + '"'))
        except ValueError:
            return None
    for r in rows if isinstance(rows, list) else rows.get("fixtures", []):
        t = _when(r.get("startDateTime"))
        a, b = (r.get("homeTeam") or {}).get("name", ""), (r.get("awayTeam") or {}).get("name", "")
        if not t or abs((t - start).total_seconds()) > 6 * 3600 or bool(r.get("isWomensMatch")) != _women(game) or not _pairs(a, b, game):
            continue
        out = {"source": "Cricket Australia", "url": CA, "start": t.isoformat(), "seen_at": now().isoformat(timespec="seconds"), "venue": (r.get("venue") or {}).get("name", "")}
        w = re.match(r"\s*(.+?)\s+won the toss and (?:elected|chose|opted|decided) to (bat|bowl|field)", str(r.get("tossResult") or ""), re.I)
        side = _side_of(w[1], game) if w else None
        if side:
            out["toss"], out["said"] = (side, "bat" if w[2].lower() == "bat" else "bowl"), r["tossResult"].strip()
        return out
    return None


_SAID = re.compile(r"\s*(.+?)\s+(?:won the toss and )?(?:elected|chose|opted|decided|opt|elect) to (bat|bowl|field)\b", re.I)


def _toss(text, game, short=None):
    """(side, 'bat' / 'bowl') out of a scoreboard's line; short: {scoreboard abbreviation: side}."""
    m = _SAID.match(str(text or ""))
    side = ((short or {}).get(m[1].strip().upper()) or _side_of(m[1], game)) if m else None
    return (side, "bat" if m[2].lower() == "bat" else "bowl") if side else None


def _board(source, url, start, line, toss, venue):
    out = {"source": source, "url": url, "start": start.isoformat() if start else None, "seen_at": now().isoformat(timespec="seconds"), "venue": venue.split(",")[0].strip()}
    if "," in venue:
        out["city"] = venue.split(",")[-1].strip()
    if toss:
        out["toss"], out["said"] = toss, line.strip()
    return out


def supersport(game, start, read):
    """Toss from SuperSport's fixture list: internationals, South African cricket and the big leagues."""
    raw = read.get(SUPERSPORT, fresh=True) or ""
    text = "".join(json.loads(f'"{part}"') for part in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', raw, re.S))
    i = text.find('"fixturesData":[')
    for r in json.JSONDecoder().raw_decode(text[i + 15:])[0] if i >= 0 else []:
        t, two = _when(r.get("eventDateStart")), [(x.get("team") or {}) for x in r.get("scores") or []]
        if not t or len(two) != 2 or abs((t - start).total_seconds()) > 6 * 3600:
            continue
        a, b = (x.get("name", "") for x in two)
        if _gender(f"{a} {b} {(r.get('tour') or {}).get('name', '')}") != _women(game) or not _pairs(a, b, game):
            continue
        said = str((r.get("toss") or {}).get("description") or "")
        return _board("SuperSport", SUPERSPORT, t, said, _toss(said, game), str((r.get("venue") or {}).get("venueName") or ""))
    return None


def mykhel(game, start, read):
    """Toss from myKhel's live list. Its card has no date once the toss is made, so only its live panel close to the start counts."""
    raw = read.get(MYKHEL, fresh=True) or ""
    panel = raw[raw.find('data-panel="live"'):raw.find('data-panel="upcoming"')]
    for card in re.split(r'class="match-card"', panel)[1:]:
        link = re.search(r'href="/cricket/([a-z0-9-]+?)-vs-([a-z0-9-]+?)-20\d\d-', card)
        text = reports.plain(card)
        if not link or not _pairs(link[1].replace("-", " "), link[2].replace("-", " "), game) or _gender(link[0].replace("-", " ")) != _women(game):
            continue
        day = re.search(r"(\d{1,2} \w{3} 20\d\d), \w{3} - (\d{1,2}:\d\d [AP]M)", text)
        t = datetime.strptime(f"{day[1]} {day[2]}", "%d %b %Y %I:%M %p").replace(tzinfo=IST) if day else None
        if abs(((t or now()) - start).total_seconds()) > 6 * 3600:
            continue
        said = re.search(r"Toss\s*:\s*([^\n📍]+)", text)
        place = re.search(r'class="venue">\s*<span>[^<]*</span>\s*([^<]+)', card)
        return _board("myKhel", MYKHEL, t, said[1] if said else "", _toss(said[1], game) if said else None, html.unescape(place[1]).strip() if place else "")
    return None


def sportzwiki(game, start, read):
    """Toss from SportzWiki's match list: internationals, leagues and most domestic cricket worldwide. Times there are Indian time."""
    raw, today = read.get(SPORTZWIKI, fresh=True) or "", now().astimezone(IST).date()
    for link, card in re.findall(r'(?s)<a class="match-row[^"]*"\s+href=\s*"([^"]+)"\s*>(.*?)</a>', raw):
        def cell(name):
            m = re.search(rf'(?s)class="{name}">\s*(?:<span[^>]*>)?([^<]*)', card)
            return html.unescape(m[1]).strip() if m else ""
        names, short = re.findall(r'class="teamName">([^<]*)', card), re.findall(r'class="teamAbbr">([^<]*)', card)
        shift = {"yesterday": -1, "today": 0, "tomorrow": 1}.get(cell("day").lower())
        if len(names) < 2 or shift is None or not (sides := _pairs(names[0], names[1], game)) or _gender(f"{names[0]} {names[1]} {cell('title')}") != _women(game):
            continue
        clock = re.search(r'class="time">\s*(\d{1,2}:\d\d [AP]M)', card)
        t = datetime.combine(today + timedelta(days=shift), datetime.strptime(clock[1], "%I:%M %p").time(), IST) if clock else None
        if not t or abs((t - start).total_seconds()) > 6 * 3600:
            continue
        said = re.search(r'class="status_note[^"]*">([^<]*)', card)
        said = html.unescape(said[1]) if said else ""
        out = _board("SportzWiki", SPORTZWIKI, t, said, _toss(said, game, dict(zip((x.strip().upper() for x in short), sides))), cell("venue"))
        out["match_page"] = link
        if "teamScore" in card:
            out["state"] = "in"
        if out.get("toss") and urlsplit(link).netloc == urlsplit(SPORTZWIKI).netloc and (page := read.get(link.rstrip("/") + "/squads/", fresh=True)):
            lists = [[html.unescape(n) for n in re.findall(r'class="player-name">([^<]+)', part)] for part in re.split(r'class="tab-content" id="team\d+-players"', page)[1:3]]
            if len(lists) == 2 and all(len(x) >= 11 for x in lists):
                out["eleven_shown"] = {side: x[:11] for side, x in zip(sides, lists)}
        return out
    return None


def _fits(code, name):
    """RAR fits Rawalpindi Rams: the code's letters stand in the name in that order, starting with its first letter."""
    letters, rest = re.sub(r"-W$", "", code).lower(), iter("".join(reports.words(name)))
    return bool(letters) and "".join(reports.words(name))[:1] == letters[0] and all(c in rest for c in letters)


def crex(game, start, read):
    """Toss, ground record and weather from CREX: its fixture list holds nearly every match worldwide, domestic cricket included."""
    raw, best = read.get(CREX, fresh=True) or "", None
    for m in re.finditer(r'"@type":"SportsEvent","name":"([^"]+?) vs ([^"]+?)","startDate":"([^"]+)","url":"(https://crex\.com/cricket-live-score/([a-z0-9-]+?)-vs-([a-z0-9-]+?)-[^"]*)"', raw):
        t, sides = _when(m[3]), _pairs(m[1], m[2], game)
        if t and sides and abs((t - start).total_seconds()) <= 6 * 3600 and _gender(f"{m[1]} {m[2]} {m[4].replace('-', ' ')}") == _women(game):
            best = min(filter(None, (best, (abs((t - start).total_seconds()), t, sides, m[4], m[1], m[2]))))
    if not best:
        return None
    _, t, sides, url, first, second = best
    text = re.sub(r"\s*\n\s*", "\n", reports.plain(read.get(url + "/match-details", fresh=True) or ""))
    said = re.search(r"(?mi)^([A-Z0-9-]{2,8}) opt(?:ed)? to (?:bat|bowl|field)$", text)
    codes = {}
    if said:                # the page shows short codes only: use them when they fit the two names in exactly one order
        one, other = (c.upper() for c in re.search(r"/cricket-live-score/([a-z0-9-]+?)-vs-([a-z0-9]+(?:-w)?)-", url).groups())
        straight, crossed = _fits(one, first) and _fits(other, second), _fits(one, second) and _fits(other, first)
        if straight != crossed:
            codes = dict(zip((one, other), sides if straight else sides[::-1]))
    place = re.search(r"(?m)^\w+, \d{1,2} \w+, \d{1,2}:\d\d [AP]M\n(.+)$", text)
    out = _board("CREX", url, t, said[0] if said else "", _toss(said[0], game, codes) if codes else None, place[1] if place else "")
    ground = {}
    if m := re.search(r"Avg 1st Inns\s(\d{2,3})\b", text):
        ground["avg_first"] = float(m[1])
    if m := re.search(r"Win Bowl first\s(\d{1,3})%", text):
        ground["chase_win_pct"] = float(m[1])
    if m := re.search(r"Pace\s\d+ Wkt\s(\d{1,3})%\s\d{1,3}%\sSpin", text):
        ground["pace_wicket_pct"] = float(m[1])
        ground["suited"] = "pace" if ground["pace_wicket_pct"] >= 60 else "spin" if ground["pace_wicket_pct"] <= 40 else "both"
    if ground:
        out["ground"] = ground
    if m := re.search(r"Weather in .{5,300}?chance", text):
        out["weather"] = m[0]
    return out


# --------------------------------------------------------------------------------------------------- news pages
def _listing(raw):
    for block in re.findall(r"(?s)<url>(.*?)</url>", raw or ""):
        block = re.sub(r"<!\[CDATA\[|\]\]>", " ", block)
        loc, day = re.search(r"<loc>\s*([^<\s]+)", block), re.search(r"<news:publication_date>\s*([^<\s]+)", block) or re.search(r"<lastmod>\s*([^<\s]+)", block)
        title = re.search(r"(?s)<news:title>\s*(.*?)\s*</news:title>", block)
        if loc and day and (t := _when(day[1])):
            yield html.unescape(loc[1]), t, html.unescape(title[1]) if title else ""


def _initials(team):
    w = reports.words(team)
    return {"".join(x[0] for x in w), *(x[:3] for x in w), *(x for x in w if len(x) > 3)}


def pages(game, start, read, want):
    """Pages of this fixture on every news site: [{site, url, published, title, text}], newest first."""
    def site(item):
        name, listing = item
        host, out = urlsplit(listing).netloc, []
        rows = [r for r in _listing(read.get(listing, fresh=True)) if urlsplit(r[0]).netloc == host and r[0].startswith("https://")
                and want.search(r[0] + " " + r[2]) and not NOT_CRICKET.search(r[0]) and start - timedelta(hours=60) <= r[1] <= start + timedelta(hours=1)]
        # the likeliest pages first: those whose address or title carries the teams' names or short names
        def score(r):
            w = set(re.findall(r"[a-z0-9]+", (r[0] + " " + r[2]).lower()))
            return -sum(bool(w & _initials(game[s])) for s in ("home", "away")), -r[1].timestamp()
        for url, day, title in [r for r in sorted(rows, key=score) if score(r)[0] < 0][:MAX_PAGES]:
            raw = read.get(url)
            text = reports.plain(raw) if raw else ""
            top = text[:9000]
            if reports.named(top, game["home"]) and reports.named(top, game["away"]) and _gender(title + " " + url.replace("-", " ")) == _women(game):
                out.append({"site": name, "url": url, "published": day.isoformat(), "title": title, "text": text})
        return out
    with ThreadPoolExecutor(len(NEWS)) as ex:
        found = [p for ps in ex.map(site, NEWS.items()) for p in ps]
    return sorted(found, key=lambda p: p["published"], reverse=True)


def settle_toss(boards, news):
    """(toss or None, status in words). boards / news: [(source, (winner, choice), said, url)]. The same sentence on two news sites is one report."""
    seen, own = set(), []
    for x in news:
        key = re.sub(r"\W+", " ", x[2]).strip().lower()
        if not key or key not in seen:
            own.append(x)
        seen.add(key)
    b, n = {x[1] for x in boards}, {x[1] for x in news}
    if len(b) > 1:
        return None, "NOT USED: the scoreboards disagree"
    if len(b) == 1:
        t = next(iter(b))
        if n - {t} and len(boards) < 2:
            return None, "NOT USED: the only scoreboard and a news page disagree"
        k = len({x[0] for x in boards} | {x[0] for x in own if x[1] == t})
        return t, (f"confirmed by {k} sources" if k > 1 else "one scoreboard only, not yet confirmed by a second source") + ("; a news page disagrees" if n - {t} else "")
    if len(n) > 1:
        return None, "NOT USED: news pages disagree and no scoreboard shows the toss"
    if len({x[0] for x in own}) >= 2:
        return next(iter(n)), "confirmed by 2 or more news sites"
    return None, "NOT USED: one news report only" if n else "not announced yet"


def collect(game, read, *, toss_only=False, earlier=None):
    """Everything known now about one parsed cricket game."""
    start, overs = _when(game["scheduled_start"]), 50 if re.search(r"\bodi\b|one[- ]day|50[- ]over|vijay hazare|wncl", f"{game.get('competition')} {' '.join(game.get('lines', []))}", re.I) else 20
    out = dict(earlier or {}, checked_at=now().isoformat(timespec="seconds"), start=start.isoformat(), agent=read.agent)
    asked = (cricket_australia, supersport, mykhel, sportzwiki, crex) + ((espn,) if espn_on() else ())
    with ThreadPoolExecutor(len(asked)) as ex:
        got = [f.result() for f in [ex.submit(_safe, f, game, start, read) for f in asked]]
    boards = [g for g in got if g]
    out["scoreboards"] = boards
    # while waiting, two agreeing scoreboards are enough: the news sites are not asked again every two minutes
    news = [] if toss_only and len({g["toss"] for g in boards if g.get("toss")}) == 1 and sum("toss" in g for g in boards) > 1 else pages(game, start, read, TOSS_PAGE)
    said = []
    for p in news:
        t = reports.read_toss(p["text"], game["home"], game["away"])
        if t:
            said.append((p["site"], t[:2], t[2], p["url"]))
    toss, status = settle_toss([(g["source"], g["toss"], g["said"], g["url"]) for g in boards if g.get("toss")], said)
    out.update(toss=toss, toss_status=status, toss_evidence=[{"source": a, "says": c, "url": u} for a, _, c, u in
               [(g["source"], 0, g["said"], g["url"]) for g in boards if g.get("toss")] + said])
    out["started"] = now() >= start or any(g.get("state") in ("in", "post") for g in boards)
    for g in boards:
        for k in ("xi", "eleven_shown", "venue", "city", "weather"):
            if g.get(k):
                out.setdefault(k, g[k])
    if not toss_only:
        found = []
        for p in pages(game, start, read, PITCH_PAGE):
            r = reports.read_pitch(p["text"], overs)
            if reports.usable(r) and p["site"] not in {f["site"] for f in found} and _when(p["published"]) < start:
                found.append({"site": p["site"], "url": p["url"], "published": p["published"], "fields": r, "says": reports.pitch_sentences(p["text"], 4)})
        ground = next((g for g in boards if g.get("ground")), None)
        if ground:
            found.append({"site": "CREX ground record", "url": ground["url"] + "/match-details", "published": ground["seen_at"], "fields": ground["ground"], "says": []})
        out["pitch"] = found
    out["reads"] = read.log[:]
    return out


def _safe(f, *a):
    try:
        return f(*a)
    except Exception as e:  # noqa: BLE001 - a changed page layout must not stop the other sources
        a[-1].log.append({"url": f.__name__, "result": f"page not understood: {type(e).__name__}", "at": now().isoformat(timespec="seconds")})
        return None


def merge_pitch(found):
    """One set of fields from up to five sites: the middle number, the commonest word. Input of the forecast's pitch step."""
    if not found:
        return {}
    out, F = {"n": len(found)}, [f["fields"] for f in found]
    for k in ("avg_first", "par", "chase_win_pct", "bat_words", "bowl_words", "spin_words", "seam_words", "slow_words", "dew"):
        v = sorted(f[k] for f in F if f.get(k) is not None)
        if v:
            out[k] = v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    for k in ("behaviour", "suited"):
        v = [f[k] for f in F if f.get(k)]
        if v:
            out[k] = max(sorted(set(v)), key=v.count)
    return out


def why(game, got):
    """The likely reason for the toss choice, only from what the pitch reports say. A reading aid; never moves a probability."""
    if not got.get("toss"):
        return ""
    side, choice = got["toss"]
    f = merge_pitch(got.get("pitch", []))
    if choice == "bat":
        r = [w for ok, w in ((f.get("slow_words", 0) >= 1 or f.get("suited") == "spin", "the surface is expected to slow down or take spin later"),
                             (f.get("chase_win_pct", 50) < 45, f"chasing sides win only {f.get('chase_win_pct', 0):.0f}% there"),
                             (f.get("behaviour") == "batting", "it is described as good for batting")) if ok]
    else:
        r = [w for ok, w in ((f.get("dew", 0) >= 0.5, "dew is expected, which makes chasing easier"),
                             (f.get("seam_words", 0) >= 1, "the new ball is expected to move early"),
                             (f.get("chase_win_pct", 50) > 55, f"chasing sides win {f.get('chase_win_pct', 0):.0f}% there")) if ok]
    return f"{game[side]} chose to {choice}. " + ("Pitch reports that fit: " + "; ".join(r) + "." if r else "The pitch reports found do not explain it." if f else "No pitch report was found to explain it.")


def info_lines(game, got):
    """The request lines (REQ-v7) that carry what was found into the forecast and the card."""
    out, have = [], {k for k, v in (game.get("info") or {}).items() if v}
    if got.get("toss") and not have & {"toss", "batting first"}:
        side, choice = got["toss"]
        out.append(f"Toss: {game[side]} won the toss and chose to {choice}")
    if got.get("venue") and "venue" not in have:
        out.append(f"Venue: {got['venue']}")
    if got.get("city") and "city" not in have:
        out.append(f"City: {got['city']}")
    if got.get("pitch") and not have & {"pitch", "pitch report"}:
        out.append("Pitch: " + reports.write_line(merge_pitch(got["pitch"])))
    if got.get("xi") and not have & {"lineups", "lineup"}:
        out.append("Lineups: " + "; ".join(f"{game[s]} = {', '.join(got['xi'][s])}" for s in ("home", "away")))
    return out


def fill(text, read, *, wait=False, every=120, sleep=time.sleep, say=print):
    """(request text with the found lines added, one receipt per cricket game). Other sports pass through untouched."""
    from ml.one_chat_ops import parse_message, split_messages

    out, receipts = [], []
    for msg in split_messages(text):
        try:
            game = parse_message(msg)
        except Exception:  # noqa: BLE001 - the forecast step reports an unreadable game
            game = None
        if not game or game["sport"] != "Cricket":
            out.append(msg)
            continue
        got = collect(game, read)
        while wait and not got.get("toss") and not got["started"]:
            left = (_when(game["scheduled_start"]) - now()).total_seconds()
            # nothing is announced long before the start: check every 10 minutes until an hour before, then every 2 minutes
            pause = min(max(every, 600 if left > 3600 else 0), max(left, 1))
            say(f"   waiting for the toss of {game['home']} v {game['away']}: {got['toss_status']}; next check in {pause / 60:.0f} min", flush=True)
            sleep(pause)
            got = collect(game, read, toss_only=True, earlier=got)
        got["request"], got["why"], got["pitch_fields"] = msg.strip().splitlines()[0], why(game, got), merge_pitch(got.get("pitch", []))
        got["completed_at"] = now().isoformat(timespec="microseconds")
        got["started"] = got["started"] or _when(got["completed_at"]) >= _when(game["scheduled_start"])
        got["lines_added"] = [] if got["started"] else info_lines(game, got)
        out.append("\n".join([msg.rstrip(), *got["lines_added"]]))
        receipts.append(got)
    return "\n\n".join(out) + "\n", receipts


def report(got):
    """What was found, in plain lines."""
    yield f"TOSS: {got['why'] or got['toss_status']}" + (f" ({got['toss_status']})" if got["why"] else "")
    if got["started"]:
        yield "LATE: the game had already started at this check, so this is not a pre-game forecast"
    for e in got["toss_evidence"]:
        yield f"   {e['source']}: {e['says'][:140]}"
    for p in got.get("pitch", []):
        f = p["fields"]
        bits = [f"behaviour {f['behaviour']}" if "behaviour" in f else "", f"suits {f['suited']}" if "suited" in f else "", f"average first innings {f['avg_first']:g}" if "avg_first" in f else "",
                f"par {f['par']:g}" if "par" in f else "", f"chasing sides won {f['chase_win_pct']:g}%" if "chase_win_pct" in f else "",
                f"{f['pace_wicket_pct']:g}% of wickets to pace" if "pace_wicket_pct" in f else "", "dew expected" if f.get("dew") else ""]
        yield f"PITCH ({p['site']}, {p['published'][:16]}): " + ("; ".join(b for b in bits if b) or "words only")
        for s in p["says"][:2]:
            yield f"   \"{s[:220]}\""
    if not got.get("pitch"):
        yield "PITCH: no report found for this fixture"
    if got.get("weather"):
        yield "WEATHER: " + got["weather"]
    eleven = got.get("xi") or got.get("eleven_shown")
    yield "LINE-UPS: " + ("; ".join(f"{side} side: {', '.join(names)}" for side, names in eleven.items()) + " (one source; check late changes)" if eleven else "not announced yet")
    bad = sorted({f"{urlsplit(r['url']).netloc or r['url']} ({r['result']})" for r in got["reads"] if r["result"] != "ok"})
    if bad:
        yield "NOT READ: " + ", ".join(bad)


def save(path, text, got):
    """The completed request, and the receipt: what was read, when, from where."""
    # Keep the first filenames compatible. A retry must never rewrite a prior observation.
    stamp = now().strftime("%Y%m%dT%H%M%S%fZ")
    for index in range(1000):
        suffix = ".live" if not index else f".{stamp}-{index}.live"
        request = path.with_suffix(suffix + ".txt")
        receipt = path.with_suffix(suffix + ".json")
        if request.exists() or receipt.exists():
            continue
        try:
            with receipt.open("x", encoding="utf8") as out:
                json.dump(got, out, indent=1, default=str)
        except FileExistsError:
            continue
        with request.open("x", encoding="utf8") as out:
            out.write(text)
        print("saved", request, "and", receipt)
        return request, receipt
    raise FileExistsError("No unused receipt name available")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ml.boost.cricket_live", description="Toss, pitch report and line-ups for cricket requests")
    ap.add_argument("request")
    ap.add_argument("--wait", action="store_true", help="keep checking until the toss is known or the game starts")
    ap.add_argument("--agent", default=None, help="name of the AI agent running this, as sites know it (Claude-User, ChatGPT-User, ...)")
    a = ap.parse_args(argv)
    path = Path(a.request)
    text, got = fill(path.read_text(encoding="utf-8-sig"), Reader(agent_name(a.agent)), wait=a.wait)
    for g in got:
        print(g["request"])
        for line in report(g):
            print("  ", line)
    save(path, text, got)


if __name__ == "__main__":
    sys.exit(main())
