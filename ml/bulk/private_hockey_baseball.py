"""Private, local-only copies (8 December 2026): German DEL (penny-del.org) and extra Lahman (CRAN) tables.

    python -I ml/bulk/private_hockey_baseball.py del-download      download what is missing (resumable, one process only)
    python -I ml/bulk/private_hockey_baseball.py del-build         rebuild the DEL tables from the cache (no network)
    python -I ml/bulk/private_hockey_baseball.py lahman            extract the cached or CRAN Lahman package and build tables
    python -I ml/bulk/private_hockey_baseball.py report            COVERAGE, RECEIPTS and checks

Run from the repository root. ``-I`` is used because the Lahman archive is downloaded, untrusted data.

Everything is written to ~/sports_private_data/hockey_baseball/, never inside the repository.
Terms relied on: penny-del.org/intern/impressum, "Downloads und Kopien dieser Seiten sind ausschliesslich fuer den privaten,
nichtkommerziellen Gebrauch zulaessig" (copies for private, non-commercial use only; no redistribution). Lahman: CRAN package,
licence GPL-2 | GPL-3. Rows captured now are history, never point-in-time evidence for an earlier forecast. No prices are read.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import tarfile
import time
import urllib.error
import urllib.parse
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:               # python -I does not add the working directory
    sys.path.append(str(ROOT))

from bs4 import BeautifulSoup  # noqa: E402

from ml.bulk_history import fetch  # noqa: E402

BASE = (Path.home() / "sports_private_data/hockey_baseball")
RAW = BASE / "raw"
TABLES = BASE / "tables"
SITE = "https://www.penny-del.org"
COMP = "Ice Hockey/DEL"
SEASONS = ("2025-26", "2026-27")
TODAY = date(2026, 12, 8)                    # games on or after this date had not been played at capture
LAHMAN_URL = "https://cran.r-project.org/src/contrib/Lahman_14.0-0.tar.gz"
OLD_LAHMAN_CACHE = (Path.home() / "sports_bulk_cache/baseball")
SOURCE = "penny-del.org (official league site; private non-commercial copy)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean(s) -> str:
    return re.sub(r"\s+", " ", s or "").replace(" ,", ",").strip()


def text(el) -> str:
    return clean(el.get_text(" ", strip=True)) if el is not None else ""


def write_csv(path: Path, rows: list, fields=None) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = []
        for r in rows:
            fields += [k for k in r if k not in fields]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fields), lineterminator="\n", extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def read_csv(path: Path) -> list:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ====================================================================================== cached, polite fetcher
class Cache:
    """URL-indexed cache over ml.bulk_history.fetch: one request per URL ever, 1.6 s apart, 3 tries on 429/5xx."""

    def __init__(self, index_name: str = "url_index.json", gap: float = 1.6, offline: bool = False):
        RAW.mkdir(parents=True, exist_ok=True)
        self.path = RAW / index_name
        self.index = json.loads(self.path.read_text("utf-8")) if self.path.exists() else {}
        self.gap, self.offline, self.last, self.new = gap, offline, 0.0, 0

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.index, indent=0), "utf-8")
        tmp.replace(self.path)

    def get(self, url: str, dataset: str, refresh_before: str = ""):
        hit = self.index.get(url)
        if hit and "sha256" in hit and (self.offline or hit["retrieved_at"] >= refresh_before):
            return (RAW / hit["sha256"]).read_bytes()
        if self.offline or (hit and "failed" in hit):
            return None
        for pause in (30, 120, 0):
            wait = self.gap - (time.monotonic() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            receipts = []
            try:
                raw = fetch(url, RAW, dataset, receipts)
            except urllib.error.HTTPError as exc:
                if (exc.code == 429 or exc.code >= 500) and pause:
                    time.sleep(pause)
                    continue
                self._fail(url, dataset, f"HTTP {exc.code}")
                return None
            except Exception as exc:                    # refusals are final; network errors are retried
                msg = str(exc)[:200]
                if "SOURCE_ACCESS_REFUSED" not in msg and isinstance(exc, (urllib.error.URLError, OSError)) and pause:
                    time.sleep(pause)
                    continue
                self._fail(url, dataset, msg)
                return None
            r = receipts[-1]
            self.index[url] = dict(sha256=r["sha256"], retrieved_at=r["retrieved_at"], bytes=r["bytes"], dataset=dataset)
            self.new += 1
            if self.new % 10 == 0:
                self.save()
            return raw
        return None

    def _fail(self, url, dataset, error):
        print("FAILED", url, error, flush=True)
        with open(BASE / "failures.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(url=url, dataset=dataset, error=error, at=_now())) + "\n")
        if error.startswith("HTTP 404"):
            self.index[url] = dict(failed=error, retrieved_at=_now(), dataset=dataset)

    def soup(self, url: str, dataset: str, **kw):
        raw = self.get(url, dataset, **kw)
        return BeautifulSoup(raw.decode("utf-8", "replace"), "lxml") if raw else None


# ====================================================================================== DEL: discovery
def full(href: str) -> str:
    return urllib.parse.urljoin(SITE, href)


def links(soup, pattern: str) -> list:
    out = []
    for a in soup.find_all("a", href=True):
        if re.search(pattern, a["href"]) and a["href"] not in out:
            out.append(a["href"])
    return out


def slug_date(href: str) -> str:
    m = re.search(r"/spieldetails/(\d{2})(\d{2})(\d{4})_", href)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def game_no(href: str) -> str:
    m = re.search(r"/spieldetails/[^/]*_(\d+)(?:/|$)", href)
    return m.group(1) if m else ""


def parse_schedule(soup) -> list:
    """Rows of a month schedule table -> one dict per game that links a detail page."""
    games = []
    for tr in soup.select("table tr"):
        a = tr.find("a", href=re.compile(r"/spieldetails/"))
        date_cell = tr.find("td", class_="team-schedule__date")
        if a is None or date_cell is None:
            continue
        teams = [text(td) for td in tr.find_all("td", class_="team-schedule__versus")]
        m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", text(date_cell))
        games.append(dict(href=a["href"], game_id=game_no(a["href"]),
                          date=f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else slug_date(a["href"]),
                          start_time_local=text(tr.find("td", class_="team-schedule__time")),
                          matchday=text(tr.find("td", class_="team-schedule__compet")),
                          home_team=teams[0] if teams else "", away_team=teams[1] if len(teams) > 1 else ""))
    return games


def season_pages(c: Cache, season: str, phase: str) -> list:
    """The statistics sub-pages the site links for one season and phase (never guessed)."""
    prefix = f"/statistik/saison-{season}/{phase}/"
    top = c.soup(full(prefix + "top-spieler"), "del-season")
    if top is None:
        return []
    first = links(top, "^" + re.escape(prefix))
    pages = [h for h in first if not h.endswith("top-spieler")]
    for h in list(pages):
        section = h[len(prefix):].split("/")[0]
        if section in ("teamstats", "playerstats", "goaliestats"):
            s = c.soup(full(h), "del-season")
            if s is not None:
                pages += [x for x in links(s, "^" + re.escape(prefix + section + "/")) if x not in pages]
    return pages


def discover(c: Cache) -> list:
    """Every played game of both seasons, from the schedule pages. The playoffs are included when the site links them."""
    home = c.soup(SITE + "/", "del-nav")
    games = {}
    for season in SEASONS:
        for phase in ("hauptrunde", "playoffs"):
            prefix = f"/statistik/saison-{season}/{phase}/"
            if phase == "playoffs" and not links(home, "^" + re.escape(prefix)):
                continue
            pages = season_pages(c, season, phase)
            sched = prefix + "spielplan"
            if sched not in pages:
                continue
            first = c.soup(full(sched), "del-schedule")
            months = [o["value"] for o in first.select("select#select-month option") if "/monat/" in o.get("value", "")]
            if months:
                for value, label in [(o["value"], text(o)) for o in first.select("select#select-month option")]:
                    if value not in months or _month_start(label) > TODAY:
                        continue
                    s = c.soup(full(value), "del-schedule")
                    for g in parse_schedule(s) if s is not None else []:
                        games[g["game_id"]] = dict(g, season=season, phase=phase)
            else:
                for h in links(first, r"/spieldetails/[^/]+_\d+$"):
                    games[game_no(h)] = dict(href=h, game_id=game_no(h), date=slug_date(h), start_time_local="", matchday="",
                                             home_team="", away_team="", season=season, phase=phase)
    return sorted((g for g in games.values() if g["date"] < TODAY.isoformat()), key=lambda g: (g["date"], int(g["game_id"])))


GERMAN_MONTHS = ("januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november",
                 "dezember")


def _month_start(label: str) -> date:
    m = re.match(r"(\S+)\s+(\d{4})", label or "")
    if not m or m.group(1).lower() not in GERMAN_MONTHS:
        return date.min
    return date(int(m.group(2)), GERMAN_MONTHS.index(m.group(1).lower()) + 1, 1)


def season_phases(home) -> list:
    """(season, phase) pairs: the playoffs only where the site links them."""
    return [(season, phase) for season in SEASONS for phase in ("hauptrunde", "playoffs")
            if phase == "hauptrunde" or links(home, "^" + re.escape(f"/statistik/saison-{season}/{phase}/"))]


def team_pages(c: Cache) -> list:
    home = c.soup(SITE + "/", "del-nav")
    return links(home, r"^/teams/[a-z0-9-]+/(kader|infos)$") + links(home, r"^/teams/schiedsrichter$")


def del_download() -> None:
    c = Cache()
    try:
        games = discover(c)
        print("games to hold:", len(games), flush=True)
        for h in team_pages(c):
            c.get(full(h), "del-teams")
        home = c.soup(SITE + "/", "del-nav")
        for season, phase in season_phases(home):
            for h in season_pages(c, season, phase):
                c.get(full(h), "del-season")
        for n, g in enumerate(games, 1):
            for tail in ("", "/lineup", "/boxscore"):
                c.get(full(g["href"] + tail), "del-game")
            if n % 25 == 0:
                c.save()
                print(f"{n}/{len(games)} games, {c.new} new requests, {_now()}", flush=True)
        print("done:", len(games), "games,", c.new, "new requests", flush=True)
    finally:
        c.save()


# ====================================================================================== DEL: parsers
TEAM_STAT_LABELS = {
    "Schüsse auf Tor": "shots_on_goal", "Schusseffizienz": "shooting_pct", "Schüsse gesamt": "shot_attempts",
    "Strafminuten": "penalty_minutes", "Powerplays": "powerplays", "Powerplaytore": "powerplay_goals",
    "Powerplayquote": "powerplay_pct", "Unterzahltore": "shorthanded_goals", "Bullies gewonnen": "faceoffs_won",
}
SKATER_COLS = {"G": "goals", "A": "assists", "PTS": "points", "+/-": "plus_minus", "PIM": "pim", "SOG": "shots_on_goal",
               "BLKS": "blocks", "FOW": "faceoffs_won", "FOL": "faceoffs_lost", "FO%": "faceoff_pct", "Shifts": "shifts",
               "TOI": "toi", "PP TOI": "pp_toi", "SH TOI": "sh_toi"}
GOALIE_COLS = {"GT": "goals_against", "Saves": "saves", "SV%": "save_pct", "Min": "minutes"}


def player_id(a) -> str:
    if a is None:
        return ""
    m = re.search(r"-(\d+)/details", a.get("href", ""))
    return m.group(1) if m else ""


def parse_scoreboard(soup) -> dict:
    t = soup.find("table", class_="alc-event-box-score__scoreboard-table")
    if t is None:
        return {}
    rows = [[text(c) for c in tr.find_all(["td", "th"])] for tr in t.find_all("tr")]
    if len(rows) < 3:
        return {}
    cols = rows[0][1:]
    return dict(columns=cols, home=rows[1][0], away=rows[2][0], home_line=dict(zip(cols, rows[1][1:])),
                away_line=dict(zip(cols, rows[2][1:])))


def line_fields(sb: dict) -> dict:
    """Period-by-period goals from the scoreboard; the total column T is the site's final (it includes OT / shoot-out)."""
    out, extra = {}, [c for c in sb["columns"] if c not in ("1", "2", "3", "T")]
    for side in ("home", "away"):
        line = sb[f"{side}_line"]
        out[f"{side}_score"] = line.get("T", "")
        for p in ("1", "2", "3"):
            out[f"p{p}_{side}"] = line.get(p, "")
        ot = [line[c] for c in extra if c.upper().startswith("OT") and line.get(c, "").isdigit()]
        out[f"ot_{side}"] = str(sum(map(int, ot))) if ot else ""
        so = [line[c] for c in extra if c.upper() in ("SO", "PS", "PEN") and line.get(c, "") != ""]
        out[f"so_{side}"] = so[0] if so else ""
    out["decided_in"] = ("SO" if out["so_home"] not in ("", "0") or out["so_away"] not in ("", "0")
                         else "OT" if any(c.upper().startswith("OT") for c in extra) else "REG")
    out["scoreboard_columns"] = "|".join(sb["columns"])
    return out


def parse_overview(soup) -> dict:
    """Result, event information, team match statistics and the play-by-play of one game page."""
    sb = parse_scoreboard(soup)
    if not sb:
        return {}
    info = {text(li.find(class_="alc-event-info__title")): text(li.find(class_="alc-event-info__value"))
            for li in soup.find_all(class_="alc-event-info__item")}
    heads = [text(d) for d in soup.find_all(class_="alc-event-box-score__section-info")]
    game = dict(home_team=sb["home"], away_team=sb["away"], **line_fields(sb))
    game.update(round_label=heads[0] if heads else "", venue=info.get("Ort", ""), start_time_local=info.get("Zeit", ""),
                attendance=info.get("Zuschauer", "").replace(".", ""), referees=info.get("Schiedsrichter", ""),
                linespersons=info.get("Linesperson", ""), date_text=info.get("Datum", ""),
                game_title=text(soup.title))
    stats = {"home": {}, "away": {}}
    for item in soup.find_all(class_="alc-event-box-score__statistics-item"):
        label = text(item.find(class_="progress-labels__title"))
        values = [text(v) for v in item.find_all(class_="progress-labels__value")]
        if label in TEAM_STAT_LABELS and len(values) == 2:
            stats["home"][TEAM_STAT_LABELS[label]], stats["away"][TEAM_STAT_LABELS[label]] = values
    events = []
    table = soup.find(class_="alc-table-stats__play-by-play")
    for tr in table.find_all("tr") if table else []:
        cells = tr.find_all("td", recursive=False)
        if len(cells) < 5:
            continue
        img = cells[1].find("img")
        desc = cells[2].find(class_="alc-player-info__name") or cells[2].find(class_="alc-desc") or cells[2]
        what = text(desc)
        kind = ("goal" if re.match(r"Tor\b", what) else "penalty" if "Strafe" in what else
                "goalie_in" if what.startswith("Torhüter ins Tor") else "goalie_out" if what.startswith("Torhüter aus") else
                "period_start" if what.startswith("Drittelstart") else "period_end" if what.startswith("Drittelende") else
                "timeout" if what.startswith("Auszeit") else "other")
        strength = re.match(r"Tor \(([^)]*)\)", what)
        events.append(dict(time=text(cells[0]), team=img.get("alt", "") if img else "", event_type=kind,
                           strength=strength.group(1) if strength else "", description=what,
                           score_home=text(cells[3]), score_away=text(cells[4])))
    events.reverse()                                  # the page lists the newest first
    for i, e in enumerate(events, 1):
        e["seq"] = i
    return dict(game=game, team_stats=stats, events=events)


def parse_boxscore(soup) -> tuple:
    """(skaters, goalies): the two stat tables are the home team's, then the away team's."""
    skaters, goalies = [], []
    tables = soup.find_all("table", class_="alc-table-stats--compact-sm")
    names = [text(h) for h in soup.select("#gamedetail-content h6.team-meta__name")]
    for i, table in enumerate(tables[:2]):
        side, team = ("home", "away")[i], names[i] if i < len(names) else ""
        group, head = "", []
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"], recursive=False)
            values = [text(c) for c in cells]
            if len(values) == 1:
                group = values[0]
                continue
            if values and values[0] == "#":
                head = values
                continue
            if len(values) < 3 or not head:
                continue
            name = values[2]
            row = dict(side=side, team=team, group=group, number=values[0],
                       player=clean(name.replace("*", "").replace("(C)", "").replace("(A)", "")),
                       player_id=player_id(tr.find("a", href=True)), marked_star="1" if "*" in name else "0",
                       captain="C" if "(C)" in name else "A" if "(A)" in name else "")
            cols = GOALIE_COLS if group == "Torhüter" else SKATER_COLS
            for label, value in zip(head[3:], values[3:]):
                if label in cols:
                    row[cols[label]] = value
            (goalies if group == "Torhüter" else skaters).append(row)
    return skaters, goalies


def parse_lineup(soup) -> list:
    """Each line tab holds six rows: home goalie, defence, forwards, then away forwards, defence, goalie."""
    names = [text(h) for h in soup.select("#gamedetail-content h6.team-meta__name")]
    out = []
    for pane in soup.select("#gamedetail-content div.tab-pane"):
        m = re.match(r"tab-line-(\d+)", pane.get("id", ""))
        if not m:
            continue
        rows = pane.find_all("div", class_="row", recursive=False)
        if len(rows) != 6:
            raise ValueError(f"lineup tab with {len(rows)} rows: layout changed")
        for k, row in enumerate(rows):
            side = "home" if k < 3 else "away"
            unit = ("G", "D", "F", "F", "D", "G")[k]
            for item in row.find_all(class_="lineupitem"):
                a = item.find("a", href=True)
                label = text(a) if a else ""
                num = re.search(r"\(#(\d+)\)", label)
                img = item.find("img")
                pos = [text(s) for s in item.find_all("span", class_="position")]
                name = clean(img.get("alt", "")) if img is not None else ""
                if not name:
                    name = clean(re.sub(r"\(#\d+\)", "", label))
                if not name:
                    continue
                out.append(dict(side=side, team=(names[0] if side == "home" else names[-1]) if names else "", line=m.group(1),
                                unit=unit, position=pos[0] if pos else "", position_short=pos[1] if len(pos) > 1 else "",
                                number=num.group(1) if num else "", player=name, player_id=player_id(a)))
    return out


def parse_stat_table(soup) -> list:
    """Every statistics table of a season page: header-keyed rows (a repeated '#' is the shirt number)."""
    out = []
    for table in soup.find_all("table", class_="table-standings"):
        head = []
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"], recursive=False)
            if tr.parent.name == "thead" or (tr.find("th") is not None and not tr.find("td")):
                head = []
                for c in cells:
                    label = text(c) or "col"
                    if label == "#":
                        label = "rank" if "rank" not in head else "number"
                    n, base = 2, label
                    while label in head:
                        label, n = f"{base}_{n}", n + 1
                    head.append(label)
                continue
            if not head or not cells:
                continue
            row, team_id = {}, ""
            for label, cell in zip(head, cells):
                value = text(cell)
                if not value and cell.find("img") is not None:
                    value = clean(cell.find("img").get("alt", ""))
                logo = cell.find("img")
                m = re.search(r"team_(\d+)", logo.get("src", "")) if logo is not None else None
                if m:                                   # player tables show only a logo: keep the site's team number
                    team_id = m.group(1)
                row[label] = value
            row = {k: v for k, v in row.items() if v or not re.fullmatch(r"col(_\d+)?", k)}      # spacer columns
            if team_id:
                row["team_id"] = team_id
            a = tr.find("a", href=re.compile(r"spielerdetails"))
            if a is not None:
                row["player_id"] = player_id(a)
            out.append(row)
    return out


def team_names(soup) -> dict:
    """Team number -> name, from the team selector of a season schedule page."""
    out = {}
    for o in soup.select("select#select-team option") if soup is not None else []:
        m = re.search(r"/team/(\d+)$", o.get("value", ""))
        if m:
            out[m.group(1)] = text(o)
    return out


def parse_roster(soup) -> list:
    out = []
    for table in soup.find_all("table"):
        h = table.find_previous(["h4", "h5"])
        head = [text(c) for c in table.find("tr").find_all("th")] if table.find("tr") else []
        if "Nat" not in head or "Name" not in head:
            continue
        for tr in table.find_all("tr")[1:]:
            v = dict(zip(head, [text(c) for c in tr.find_all("td")]))
            if v.get("Name"):
                out.append(dict(position_group=text(h), number=v.get("#", ""), player=v["Name"],
                                player_id=player_id(tr.find("a", href=True)), nationality=v.get("Nat", ""),
                                shoots=v.get("Seite", ""), age=v.get("Alter", ""), height_cm=v.get("Gr.", ""),
                                weight_kg=v.get("Gew.", ""), birthplace=v.get("Geb.ort", "")))
    return out


STAFF_KEYS = {"Trainer": "head coach", "Co-Trainer": "assistant coach", "Torwarttrainer": "goaltending coach",
              "Torwart-Trainer": "goaltending coach", "Sportlicher Leiter": "sporting director",
              "Sportdirektor": "sporting director", "Manager": "manager"}
VENUE_KEYS = {"Spielort": "venue", "Spielort Kapazität": "venue_capacity"}


def parse_team_info(soup) -> tuple:
    staff, venue = [], {}
    for tr in soup.find_all("tr"):
        th, td = tr.find("th"), tr.find("td")
        if th is None or td is None:
            continue
        key = text(th).rstrip(":")
        if key in STAFF_KEYS and text(td):
            staff.append(dict(role=STAFF_KEYS[key], role_as_written=key, person=text(td)))
        if key in VENUE_KEYS:
            venue[VENUE_KEYS[key]] = text(td)
    return staff, venue


def parse_referees(soup) -> list:
    out = []
    for card in soup.select("div.alc-player-featured"):
        first = text(card.select_one(".alc-player-featured__primary-body-meta-fname"))
        last = text(card.select_one(".alc-player-featured__primary-body-meta-lname"))
        if first or last:
            out.append(dict(number=text(card.select_one(".alc-player-featured__primary-body-meta-number")),
                            name=clean(f"{first} {last}"),
                            role=text(card.select_one(".alc-player-featured__primary-body-meta-value"))))
    return out


# ====================================================================================== DEL: build
PRICE_HEADER = re.compile(r"(?i)\bodds\b|moneyline|spread|wettquote|\bprice\b|implied")
SECTIONS = {"teamstats": "del_team_season_stats", "playerstats": "del_player_season_stats",
            "goaliestats": "del_goalie_season_stats", "tabelle": "del_standings", "zuschauer": "del_season_attendance"}


def del_build() -> dict:
    c = Cache(offline=True)
    games, team_stats, skaters, goalies, lineups, events, missing = [], [], [], [], [], [], []
    for g in discover(c):
        url = full(g["href"])
        key = dict(competition=COMP, season=g["season"], phase=g["phase"], game_id=f"DEL-{g['game_id']}", date=g["date"])
        tail = dict(source=SOURCE, source_url=url)
        over, box, line = (c.soup(url + t, "del-game") for t in ("", "/boxscore", "/lineup"))
        parsed = parse_overview(over) if over is not None else {}
        if not parsed:
            missing.append(dict(**key, part="overview/result", source_url=url))
            continue
        game = parsed["game"]
        games.append(dict(**key, matchday=g["matchday"], **game, **tail))
        for side, other in (("home", "away"), ("away", "home")):
            team_stats.append(dict(**key, side=side, team=game[f"{side}_team"], opponent=game[f"{other}_team"],
                                   goals=game[f"{side}_score"], goals_against=game[f"{other}_score"],
                                   **parsed["team_stats"][side], source=SOURCE, source_url=url))
        if not parsed["team_stats"]["home"]:
            missing.append(dict(**key, part="team match statistics", source_url=url))
        for e in parsed["events"]:
            events.append(dict(**key, **e, **tail))
        if not parsed["events"]:
            missing.append(dict(**key, part="play-by-play", source_url=url))
        s, gk = parse_boxscore(box) if box is not None else ([], [])
        skaters += [dict(**key, **r, source=SOURCE, source_url=url + "/boxscore") for r in s]
        goalies += [dict(**key, **r, source=SOURCE, source_url=url + "/boxscore") for r in gk]
        if not s:
            missing.append(dict(**key, part="player statistics", source_url=url + "/boxscore"))
        lu = parse_lineup(line) if line is not None else []
        lineups += [dict(**key, **r, source=SOURCE, source_url=url + "/lineup") for r in lu]
        if not lu:
            missing.append(dict(**key, part="lineup", source_url=url + "/lineup"))

    tables = dict(del_games=games, del_team_game_stats=team_stats, del_player_game_stats=skaters,
                  del_goalie_game_stats=goalies, del_lineups=lineups, del_events=events)

    season_tables = {v: [] for v in SECTIONS.values()}
    home = c.soup(SITE + "/", "del-nav")
    for season, phase in season_phases(home):
        prefix = f"/statistik/saison-{season}/{phase}/"
        names = team_names(c.soup(full(f"/statistik/saison-{season}/hauptrunde/spielplan"), "del-schedule"))
        for href in season_pages(c, season, phase):
            parts = href[len(prefix):].split("/")
            if parts[0] not in SECTIONS:
                continue
            soup = c.soup(full(href), "del-season")
            if soup is None:
                missing.append(dict(competition=COMP, season=season, phase=phase, part=href, source_url=full(href)))
                continue
            as_of = c.index[full(href)]["retrieved_at"]
            for row in parse_stat_table(soup):
                if any(PRICE_HEADER.search(k) for k in row):
                    raise ValueError(f"price-like header on {href}")
                if row.get("team_id") in names:
                    row["team_name"] = names[row["team_id"]]
                season_tables[SECTIONS[parts[0]]].append(dict(
                    competition=COMP, season=season, phase=phase, tab=parts[1] if len(parts) > 1 else parts[0],
                    as_of=as_of, **row, source=SOURCE, source_url=full(href)))
    tables.update(season_tables)

    rosters, staff, refs = [], [], []
    for href in team_pages(c):
        url = full(href)
        soup = c.soup(url, "del-teams")
        if soup is None:
            missing.append(dict(competition=COMP, season="2026-27", part=href, source_url=url))
            continue
        key = dict(competition=COMP, season="2026-27", as_of=c.index[url]["retrieved_at"])
        tail = dict(source=SOURCE, source_url=url)
        if href.endswith("schiedsrichter"):
            refs += [dict(**key, **r, **tail) for r in parse_referees(soup)]
            continue
        team = href.split("/")[2]
        if href.endswith("kader"):
            rosters += [dict(**key, team=team, **r, **tail) for r in parse_roster(soup)]
        else:
            people, venue = parse_team_info(soup)
            staff += [dict(**key, team=team, **p, **venue, **tail) for p in people]
    tables.update(del_rosters=rosters, del_team_staff=staff, del_referees=refs)

    counts = {name: write_csv(TABLES / f"{name}.csv", rows) for name, rows in tables.items()}
    write_csv(BASE / "DEL_MISSING.csv", missing, ("competition", "season", "phase", "game_id", "date", "part", "source_url"))
    counts["missing_parts"] = len(missing)
    return counts


# ====================================================================================== Lahman
LAHMAN_TABLES = {  # output name -> (RData table, year column or None for a static table)
    "mlb_parks": ("Parks", None), "mlb_home_games_by_park": ("HomeGames", "year.key"),
    "mlb_postseason_series": ("SeriesPost", "yearID"), "mlb_postseason_batting": ("BattingPost", "yearID"),
    "mlb_postseason_pitching": ("PitchingPost", "yearID"), "mlb_postseason_fielding": ("FieldingPost", "yearID"),
    "mlb_fielding_outfield_splits": ("FieldingOFsplit", "yearID"), "mlb_team_franchises": ("TeamsFranchises", None),
    "mlb_all_star_appearances": ("AllstarFull", "yearID"), "mlb_awards_players": ("AwardsPlayers", "yearID"),
    "mlb_awards_managers": ("AwardsManagers", "yearID"),
}
FIRST_YEAR = 2021


def lahman_archive() -> bytes:
    """The package tarball: from this cache, else the earlier repository cache (same URL, hash checked), else CRAN."""
    c = Cache("url_index_lahman.json")
    if LAHMAN_URL not in c.index:
        old = OLD_LAHMAN_CACHE / "url_index.json"
        hit = json.loads(old.read_text("utf-8")).get(LAHMAN_URL) if old.exists() else None
        if hit and (OLD_LAHMAN_CACHE / hit["sha256"]).exists():
            import hashlib
            body = (OLD_LAHMAN_CACHE / hit["sha256"]).read_bytes()
            if hashlib.sha256(body).hexdigest() == hit["sha256"]:
                shutil.copyfile(OLD_LAHMAN_CACHE / hit["sha256"], RAW / hit["sha256"])
                c.index[LAHMAN_URL] = dict(hit, note="copied from the 6 December repository cache; not downloaded again")
    raw = c.get(LAHMAN_URL, "lahman")
    c.save()
    if raw is None:
        raise SystemExit("Lahman package not available")
    return raw


def extract_lahman(raw: bytes) -> Path:
    """Only data/*.RData, DESCRIPTION and NEWS are extracted, into their own directory under raw/."""
    import io
    target = RAW / "lahman_extract"
    target.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        members = [m for m in tf.getmembers()
                   if m.isfile() and re.fullmatch(r"Lahman/(data/[A-Za-z0-9_]+\.RData|DESCRIPTION|NEWS\.md|NEWS)", m.name)]
        tf.extractall(target, members=members, filter="data")
    return target / "Lahman"


def lahman_value(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def lahman() -> dict:
    from ml.bulk.baseball import read_rdata, _rows
    folder = extract_lahman(lahman_archive())

    def load(name):
        return _rows(read_rdata((folder / "data" / f"{name}.RData").read_bytes())[name])

    teams = load("Teams")
    names = {(int(t["yearID"]), t["teamID"]): t["name"] for t in teams}
    latest = max(int(t["yearID"]) for t in teams)
    people = {p["playerID"]: clean(f"{p.get('nameFirst') or ''} {p.get('nameLast') or ''}") for p in load("People")}
    counts = {}
    for out_name, (table, year_col) in LAHMAN_TABLES.items():
        path = folder / "data" / f"{table}.RData"
        if not path.exists():
            counts[out_name] = "table not in package"
            continue
        rows = []
        for r in load(table):
            year = None
            if year_col:
                col = year_col if year_col in r else "year_key" if "year_key" in r else "yearID"
                year = int(r[col])
                if year < FIRST_YEAR:
                    continue
            row = dict(competition="Baseball/MLB", season=year if year else "", game_id="", date="")
            for k, v in r.items():
                row[k] = lahman_value(v)
            if "playerID" in r:
                row["player_name"] = people.get(r["playerID"], "")
            team = r.get("teamID") or r.get("team.key")
            if year and team and (year, team) in names:
                row["team_name"] = names[(year, team)]
            row.update(source=f"Lahman 14.0-0 (CRAN), seasons to {latest}", source_url=LAHMAN_URL)
            rows.append(row)
        counts[out_name] = write_csv(TABLES / f"{out_name}.csv", rows)
    counts["latest_season_in_package"] = latest
    return counts


# ====================================================================================== report
def report() -> dict:
    receipts = []
    for name in ("url_index.json", "url_index_lahman.json"):
        p = RAW / name
        for url, hit in (json.loads(p.read_text("utf-8")).items() if p.exists() else []):
            if "sha256" in hit:
                receipts.append(dict(dataset=hit.get("dataset", ""), url=url, retrieved_at=hit["retrieved_at"],
                                     bytes=hit["bytes"], sha256=hit["sha256"], cache_file=hit["sha256"]))
    write_csv(BASE / "RECEIPTS.csv", sorted(receipts, key=lambda r: r["retrieved_at"]),
              ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"))

    expected = {("2025-26", "hauptrunde"): 364, ("2025-26", "playoffs"): 42}
    games = read_csv(TABLES / "del_games.csv")
    gids = [g["game_id"] for g in games]
    checks = dict(receipts=len(receipts), games=len(games), duplicate_game_ids=len(gids) - len(set(gids)))
    coverage = []
    for path in sorted(TABLES.glob("*.csv")):
        rows = read_csv(path)
        groups = {}
        for r in rows:
            comp = r.get("competition", "")
            season = r.get("season", "")
            groups.setdefault((comp, season, r.get("phase", "")), []).append(r)
        for (comp, season, phase), rs in sorted(groups.items()):
            found = len({r["game_id"] for r in rs if r.get("game_id")})
            want = expected.get((season, phase), "") if comp == COMP and found else ""
            if comp == COMP and found and season == "2026-27":
                want = sum(1 for g in games if g["season"] == season)
            note = phase
            if path.stem == "del_games" and season == "2026-27":
                note = f"{phase}; played games before {TODAY.isoformat()} listed by the site's month schedules"
            coverage.append(dict(competition=comp, season=season, table=path.stem, rows=len(rs), games_expected=want,
                                 games_found=found or "", note=note))
    write_csv(BASE / "COVERAGE.csv", coverage,
              ("competition", "season", "table", "rows", "games_expected", "games_found", "note"))

    bad_sum, bad_goals, bad_att = [], [], 0
    for g in games:
        for side in ("home", "away"):
            parts = [g[f"p1_{side}"], g[f"p2_{side}"], g[f"p3_{side}"], g[f"ot_{side}"] or "0", g[f"so_{side}"] or "0"]
            if all(x.isdigit() for x in parts) and g[f"{side}_score"].isdigit():
                total = sum(map(int, parts))
                if total != int(g[f"{side}_score"]):
                    bad_sum.append((g["game_id"], side, parts, g[f"{side}_score"]))
            else:
                bad_sum.append((g["game_id"], side, parts, g[f"{side}_score"]))
        bad_att += not g["attendance"].isdigit()
    skater_goals = {}
    for r in read_csv(TABLES / "del_player_game_stats.csv"):
        k = (r["game_id"], r["side"])
        skater_goals[k] = skater_goals.get(k, 0) + int(r.get("goals") or 0)
    for g in games:
        for side in ("home", "away"):
            have = skater_goals.get((g["game_id"], side))
            if have is not None and g[f"{side}_score"].isdigit():
                want = int(g[f"{side}_score"])
                if have != want and not (g["decided_in"] == "SO" and have == want - 1):
                    bad_goals.append((g["game_id"], side, have, want))
    checks.update(period_sum_mismatches=bad_sum[:15], n_period_sum_mismatches=len(bad_sum),
                  player_goal_mismatches=bad_goals[:15], n_player_goal_mismatches=len(bad_goals), games_without_attendance=bad_att,
                  decided_in={k: sum(g["decided_in"] == k for g in games) for k in ("REG", "OT", "SO")})
    logged = Counter((e["game_id"], e["team"]) for e in read_csv(TABLES / "del_events.csv") if e["event_type"] == "goal")
    checks["n_event_goal_mismatches"] = sum(str(logged[(g["game_id"], g[f"{side}_team"])]) != g[f"{side}_score"]
                                            for g in games for side in ("home", "away"))
    checks["second_source"] = second_source(games)
    return checks


def second_source(games: list) -> dict:
    """Compare with the Hockey Archives results already in the repository (read only): full score lines per season and
    phase, without relying on team spellings or dates."""
    path = ROOT / "research" / "bulk_history" / "ice_hockey" / "v30.1" / "GAMES.csv"
    if not path.exists():
        return dict(note="no second source")
    keys = ("home_score", "away_score", "p1_home", "p1_away", "p2_home", "p2_away", "p3_home", "p3_away")
    other = read_csv(path)
    out = dict(source="hockeyarchives.info rows already in the repository")
    for season, phase in (("2025-26", "hauptrunde"), ("2025-26", "playoffs"), ("2026-27", "hauptrunde")):
        mine = Counter(tuple(g[k] for k in keys) for g in games if g["season"] == season and g["phase"] == phase)
        theirs = Counter(tuple(r[k] for k in keys) for r in other
                         if r["competition"] == COMP and r["season"] == season and (r["stage"] == "regular") == (phase == "hauptrunde"))
        out[f"{season} {phase}"] = dict(penny_del=sum(mine.values()), hockey_archives=sum(theirs.values()),
                                        identical_score_lines=sum((mine & theirs).values()))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("del-download", "del-build", "lahman", "report"))
    args = p.parse_args(argv)
    result = {"del-download": del_download, "del-build": del_build, "lahman": lahman, "report": report}[args.command]()
    if result is not None:
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(result, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
