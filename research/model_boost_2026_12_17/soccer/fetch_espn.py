"""ESPN site API soccer scoreboards, one request per league and calendar year (dates=YYYY&limit=1000), for corners,
shots and first-half goals (from goal-event clocks) in competitions football-data.co.uk does not cover.

Robots: site.api.espn.com answers 403 to robots.txt (rules unknown). Applied under the owner's typed override of
17 Dec 2026 for reliable data, with a measured cross-check against football-data.co.uk in data.py (corners, HT goals).
Pages answer normally; never retried past 403/429; >= 1.2 s between requests.

Allow-list only: event id, date, status, team names/ids, final score, wonCorners, totalShots, shotsOnTarget,
foulsCommitted, first-half goals per side (goal clocks), and whether extra time/penalties were played. The response
also carries an "odds" block: it is never read or written.

Usage: python fetch_espn.py OUTDIR [first_year last_year]
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={year}&limit=1000"
SLUGS = {
    # domestic leagues (football-data.co.uk main leagues included for the cross-check and recent seasons)
    "eng.1": "Premier League", "eng.2": "EFL Championship", "esp.1": "La Liga", "ger.1": "Bundesliga",
    "ger.2": "2. Bundesliga", "ita.1": "Serie A", "fra.1": "Ligue 1", "ned.1": "Eredivisie", "bel.1": "Belgium First Division A",
    "por.1": "Primeira Liga", "tur.1": "Super Lig", "sco.1": "Scottish Premiership", "aut.1": "Austrian Bundesliga",
    "sui.1": "Swiss Super League", "den.1": "Denmark Superliga", "swe.1": "Allsvenskan", "nor.1": "Eliteserien",
    "usa.1": "MLS", "mex.1": "Liga MX", "bra.1": "Brasileirao Serie A", "arg.1": "Argentina Liga Profesional",
    "chn.1": "Chinese Super League", "jpn.1": "J1 League", "kor.1": "K League 1", "ksa.1": "Saudi Pro League",
    "aus.1": "A-League Men", "ind.1": "Indian Super League", "ven.1": "Venezuela Primera Division",
    "gua.1": "Guatemala Liga Nacional", "uae.1": "UAE Pro League", "egy.1": "Egyptian Premier League",
    "fra.3": "France Ligue 3", "usa.nwsl": "NWSL", "mex.w.1": "Liga MX Femenil", "col.1": "Colombia Primera A",
    "chi.1": "Chile Primera Division", "rus.1": "Russian Premier League", "gre.1": "Greek Super League",
    # cups and international club competitions
    "uefa.champions": "UEFA Champions League", "uefa.europa": "UEFA Europa League",
    "uefa.europa.conf": "UEFA Conference League", "uefa.champions_qual": "UEFA Champions League Qualifying",
    "uefa.europa_qual": "UEFA Europa League Qualifying", "uefa.europa.conf_qual": "UEFA Conference League Qualifying",
    "uefa.wchampions": "UEFA Women's Champions League", "uefa.wchampions_qual": "UEFA Women's Champions League Qualifying",
    "uefa.w.europa": "UEFA Women's Europa Cup", "uefa.nations": "UEFA Nations League",
    "conmebol.libertadores": "Copa Libertadores", "conmebol.sudamericana": "Copa Sudamericana",
    "afc.champions": "AFC Champions League Elite", "afc.cup": "AFC Champions League Two",
    "concacaf.leagues.cup": "Leagues Cup", "concacaf.champions": "CONCACAF Champions Cup",
    "eng.league_cup": "EFL Cup", "eng.fa": "FA Cup", "ita.coppa_italia": "Coppa Italia", "esp.copa_del_rey": "Copa del Rey",
    "ger.dfb_pokal": "DFB Pokal", "fra.coupe_de_france": "Coupe de France", "club.friendly": "Men's club friendly",
    "fifa.friendly": "Men's international friendly", "fifa.intercontinental_cup": "FIFA Intercontinental Cup",
    "fifa.cwc": "FIFA Club World Cup", "jpn.league_cup": "J.League Levain Cup", "chn.fa_cup": "China FA Cup",
    "aff.championship": "ASEAN Cup",
}
FIELDS = ["slug", "comp", "event_id", "date_utc", "status", "home", "away", "home_id", "away_id", "ft_h", "ft_a",
          "ht_h", "ht_a", "goals_listed", "c_h", "c_a", "s_h", "s_a", "st_h", "st_a", "fouls_h", "fouls_a", "neutral"]
MIN = re.compile(r"^(\d+)'(?:\+(\d+)')?")


def get(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "sports-research-batch/1.0", "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=90) as r:
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip" or b[:2] == b"\x1f\x8b":
                b = gzip.decompress(b)
            return r.status, b
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return -1, b""


def stat(team, name):
    for s in team.get("statistics", []) or []:
        if s.get("name") == name:
            try:
                return float(s.get("displayValue"))
            except (TypeError, ValueError):
                return ""
    return ""


def rows_from(slug, payload):
    out = []
    for ev in payload.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        st = comp.get("status", {}).get("type", {}).get("name", "")
        if not comp.get("status", {}).get("type", {}).get("completed"):
            continue
        teams = {c.get("homeAway"): c for c in comp.get("competitors", [])}
        if "home" not in teams or "away" not in teams:
            continue
        h, a = teams["home"], teams["away"]
        hid, aid = h.get("team", {}).get("id"), a.get("team", {}).get("id")
        fh = {"h": 0, "a": 0}
        n_goals = 0
        ok_clock = True
        for d in comp.get("details", []) or []:
            if not d.get("scoringPlay"):
                continue
            n_goals += 1
            m = MIN.match(str(d.get("clock", {}).get("displayValue", "")))
            if not m:
                ok_clock = False
                continue
            base = int(m[1])
            side = "h" if d.get("team", {}).get("id") == hid else "a" if d.get("team", {}).get("id") == aid else None
            if side is None:
                ok_clock = False
                continue
            if base <= 45:
                fh[side] += 1
        try:
            fth, fta = int(h.get("score")), int(a.get("score"))
        except (TypeError, ValueError):
            continue
        ht_ok = ok_clock and n_goals == fth + fta and "AET" not in st and "PEN" not in st
        out.append(dict(slug=slug, comp=SLUGS[slug], event_id=ev.get("id"), date_utc=ev.get("date"), status=st,
                        home=h.get("team", {}).get("displayName"), away=a.get("team", {}).get("displayName"),
                        home_id=hid, away_id=aid, ft_h=fth, ft_a=fta,
                        ht_h=fh["h"] if ht_ok else "", ht_a=fh["a"] if ht_ok else "", goals_listed=n_goals,
                        c_h=stat(h, "wonCorners"), c_a=stat(a, "wonCorners"), s_h=stat(h, "totalShots"),
                        s_a=stat(a, "totalShots"), st_h=stat(h, "shotsOnTarget"), st_a=stat(a, "shotsOnTarget"),
                        fouls_h=stat(h, "foulsCommitted"), fouls_a=stat(a, "foulsCommitted"),
                        neutral=int(bool(comp.get("neutralSite")))))
    return out


def main(outdir, y0=2016, y1=2026):
    os.makedirs(outdir, exist_ok=True)
    rec = os.path.join(outdir, "receipts.csv")
    done = set()
    if os.path.exists(rec):
        done = {(r["slug"], r["year"]) for r in csv.DictReader(open(rec))}
    new = not os.path.exists(rec)
    with open(rec, "a", newline="") as fr, open(os.path.join(outdir, "games.csv"), "a", newline="") as fg:
        wr, wg = csv.writer(fr), csv.DictWriter(fg, fieldnames=FIELDS)
        if new:
            wr.writerow(["slug", "year", "url", "retrieved_at", "status", "bytes", "sha256", "events_kept"])
            wg.writeheader()
        for year in range(int(y1), int(y0) - 1, -1):
            for slug in SLUGS:
                if (slug, str(year)) in done:
                    continue
                url = BASE.format(slug=slug, year=year)
                status, body = get(url)
                kept = 0
                if status == 200 and body:
                    try:
                        rows = rows_from(slug, json.loads(body))
                    except ValueError:
                        rows = []
                    wg.writerows(rows)
                    kept = len(rows)
                wr.writerow([slug, year, url, datetime.now(timezone.utc).isoformat(timespec="seconds"), status, len(body),
                             hashlib.sha256(body).hexdigest() if body else "", kept])
                fr.flush(); fg.flush()
                if status == 429:
                    print("429: stop", flush=True)
                    return
                time.sleep(1.2)
    print("done", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
