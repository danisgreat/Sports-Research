"""Parse rugbyleagueproject.org match summary pages (from raw/, via RECEIPTS.csv) into tidy CSVs."""
import csv, gzip, html, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BASE = "https://www.rugbyleagueproject.org"

CITY_TZ = {}
for tz, cities in {
    "Australia/Sydney": "Sydney Newcastle Wollongong Gosford Penrith Parramatta Campbelltown Canberra Wagga Wagga Bathurst Mudgee Tamworth Coffs Harbour Port Macquarie Dubbo Orange Albury Leichhardt Kogarah Cronulla Brookvale Melbourne Geelong Hobart Launceston Terrigal Mackay? Bega Kingscliff Mount Druitt Belmore Redfern Moore Park Homebush Penrith Sydney Olympic Park North Sydney Lismore Leeton Wellington NSW Tumut Cessnock Maitland Forster Taree Queanbeyan Ballarat Bendigo".split(),
    "Australia/Brisbane": "Brisbane Gold Coast Townsville Cairns Toowoomba Rockhampton Mackay Sunshine Coast Redcliffe Ipswich Bundaberg Robina Kawana Caloundra Gladstone Logan".split(),
    "Australia/Adelaide": "Adelaide".split(), "Australia/Perth": "Perth".split(), "Australia/Darwin": "Darwin".split(),
    "Pacific/Auckland": "Auckland Wellington Christchurch Hamilton Rotorua Napier Dunedin Whangarei New Plymouth Palmerston North Tauranga Mount Maunganui Nelson Invercargill Queenstown".split(),
    "Pacific/Port_Moresby": "Port Moresby Lae Goroka Kokopo Mount Hagen".split(), "Pacific/Fiji": "Suva Lautoka Nadi".split(),
    "Pacific/Tongatapu": "Nuku'alofa".split(), "Pacific/Apia": "Apia".split(), "America/Los_Angeles": "Las Vegas".split(),
    "Europe/Paris": "Perpignan Toulouse Paris Avignon Carcassonne Albi Lezignan Limoux Montpellier Narbonne Villeneuve-sur-Lot Toulon Lyon Nice Marseille Bordeaux Lille".split(),
    "Europe/London": "Wigan Leeds St Helens Warrington Hull Castleford Wakefield Huddersfield Salford Leigh Catalans? London Bradford Halifax Widnes Featherstone York Manchester Liverpool Newcastle-upon-Tyne Doncaster Batley Dewsbury Barrow Whitehaven Workington Swinton Rochdale Oldham Keighley Hunslet Sheffield Bolton Coventry Cardiff Wrexham Edinburgh Glasgow Middlesbrough Preston Bristol Exeter Coventry Brentford Twickenham Kingston upon Hull Cornwall Newcastle upon Tyne Leicester Northampton Gloucester Reading Elland Brighouse".split(),
}.items():
    for c in cities:
        CITY_TZ[c.rstrip("?")] = tz
for c in ["Gold Coast", "Sunshine Coast", "Wagga Wagga", "Coffs Harbour", "Port Macquarie", "Mount Druitt", "Moore Park",
          "Sydney Olympic Park", "North Sydney", "Port Moresby", "Mount Hagen", "New Plymouth", "Palmerston North",
          "Mount Maunganui", "Las Vegas", "St Helens", "Newcastle upon Tyne", "Kingston upon Hull"]:
    pass
MULTI = {"Gold Coast": "Australia/Brisbane", "Sunshine Coast": "Australia/Brisbane", "Wagga Wagga": "Australia/Sydney",
         "Coffs Harbour": "Australia/Sydney", "Port Macquarie": "Australia/Sydney", "Mount Druitt": "Australia/Sydney",
         "Moore Park": "Australia/Sydney", "Sydney Olympic Park": "Australia/Sydney", "North Sydney": "Australia/Sydney",
         "Port Moresby": "Pacific/Port_Moresby", "Mount Hagen": "Pacific/Port_Moresby", "New Plymouth": "Pacific/Auckland",
         "Palmerston North": "Pacific/Auckland", "Mount Maunganui": "Pacific/Auckland", "Las Vegas": "America/Los_Angeles",
         "St Helens": "Europe/London", "Newcastle upon Tyne": "Europe/London", "Kingston upon Hull": "Europe/London"}
CITY_TZ.update(MULTI)
CITY_TZ.update({"Newcastle-Maitland": "Australia/Sydney", "Eccles": "Europe/London", "Trafford": "Europe/London",
                "Leigh": "Europe/London", "Gravesend": "Europe/London", "Accra": "Africa/Accra", "Pretoria": "Africa/Johannesburg",
                "Rotterdam": "Europe/Amsterdam", "Amsterdam": "Europe/Amsterdam", "Essen": "Europe/Berlin",
                "Colomiers": "Europe/Paris", "Castres": "Europe/Paris"})
COMP_DEFAULT_TZ = {"Super League": "Europe/London"}


def clean(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def player(cell):
    m = re.search(r'href="/players/(\d+)"[^>]*>(.*?)</a>', cell, re.S)
    if not m:
        return None, clean(cell)
    return m.group(1), clean(m.group(2))


def tbody(t, ident):
    m = re.search(r'<tbody id="%s">(.*?)</tbody>' % ident, t, re.S)
    return m.group(1) if m else ""


def rows(block):
    return re.findall(r"<tr[^>]*>(.*?)</tr>", block, re.S)


def cells(row):
    return re.findall(r"<(t[hd])([^>]*)>(.*?)</t[hd]>", row, re.S)


def parse(t, url):
    out = {}
    info = {}
    for row in rows(tbody(t, "match_info")):
        c = cells(row)
        if len(c) >= 2:
            info[clean(c[0][2])] = c[1][2]
    m = re.search(r"/matches/(\d+)", info.get("Match URL", ""))
    out["match_id"] = m.group(1) if m else ""
    out["status"] = clean(info.get("Status"))
    d = clean(info.get("Date"))
    try:
        dd = datetime.strptime(re.sub(r"(\d+)(st|nd|rd|th)", r"\1", d), "%A, %d %B, %Y").date()
        out["date"] = dd.isoformat()
    except ValueError:
        dd = None; out["date"] = ""
    ko = clean(info.get("Kick Off"))
    out["kickoff_local"] = ko.replace("(local time)", "").strip()
    v = info.get("Venue", "")
    vm = re.search(r'href="/venues/(\d+)"[^>]*>(.*?)</a>\s*(?:\(([^)]*)\))?', v, re.S)
    out["venue_id"], out["venue"], out["venue_city"] = (vm.group(1), clean(vm.group(2)), clean(vm.group(3) or "")) if vm else ("", clean(v), "")
    out["crowd"] = clean(info.get("Crowd")).replace(",", "")
    rm = re.search(r'href="/officials/(\d+)"[^>]*>(.*?)</a>', info.get("Referee", ""), re.S)
    out["referee_id"], out["referee"] = (rm.group(1), clean(rm.group(2))) if rm else ("", clean(info.get("Referee")))
    out["touch_judges"] = clean(info.get("Touch Judges") or info.get("Touch Judge"))
    # 12 Dec 2026: the pages label this row "Video Ref" / "Video Refs" (61 pages); earlier builds only looked for
    # "Video Referee" / "Sr. Review", so the column was always blank.
    out["video_referee"] = clean(info.get("Sr. Review") or info.get("Video Referee") or info.get("Video Ref") or info.get("Video Refs") or "")
    # 12 Dec 2026: pages with more than one referee use the row label "Referees" (the single "Referee" row is absent there)
    out["referees_all"] = clean(info.get("Referees") or "")
    pm = re.search(r'href="/players/(\d+)"[^>]*>(.*?)</a>', info.get("Official Player of the Match", ""), re.S)
    out["player_of_match_id"], out["player_of_match"] = (pm.group(1), clean(pm.group(2))) if pm else ("", "")
    # header
    h2 = re.search(r'<div id="content"><h2>(.*?)</h2>', t, re.S)
    out["round"] = clean(h2.group(1)) if h2 else ""
    heads = re.findall(r'<span style="font-weight:600;">(.*?)</span></span>', t, re.S)
    names = [clean(re.sub(r"<br>", " ", x)) for x in heads[:2]]
    scores = re.findall(r'font-size:xx-large;font-weight:700;[^"]*">([^<]*)</span>', t)
    out["home_team"], out["away_team"] = (names + ["", ""])[:2]
    out["home_score"], out["away_score"] = ([s.strip() for s in scores] + ["", ""])[:2]
    tinfo = re.findall(r'<h4><a href="(/competitions/\d+/([^/]+)/summary\.html)">(.*?)</a></h4>', t)
    out["home_team_slug"] = tinfo[0][1] if len(tinfo) > 0 else ""
    out["away_team_slug"] = tinfo[1][1] if len(tinfo) > 1 else ""
    out["home_short"] = clean(tinfo[0][2]) if len(tinfo) > 0 else ""
    out["away_short"] = clean(tinfo[1][2]) if len(tinfo) > 1 else ""
    # match stats
    stats = {}
    for row in rows(tbody(t, "match_stats")):
        c = cells(row)
        if len(c) >= 4:
            stats[clean(c[0][2])] = (clean(c[1][2]), clean(c[3][2]))
    out["ht_home"], out["ht_away"] = stats.get("Halftime Score", ("", ""))
    out["_stats"] = stats
    part = t.split("This match is a part of the following")[-1][:3000] if "This match is a part of" in t else ""
    part = part.split("</ul>")[0]
    out["part_of_ids"] = ";".join(re.findall(r'<li><a href="/competitions/(\d+)">', part))
    out["part_of"] = "; ".join(clean(x) for x in re.findall(r'<li><a href="/competitions/\d+">(.*?)</a>', part))
    # utc
    out["kickoff_utc"] = ""
    tz = CITY_TZ.get(out["venue_city"])
    km = re.match(r"(\d{1,2}):(\d{2})\s*([ap]m)", out["kickoff_local"])
    if dd and km and tz:
        h = int(km.group(1)) % 12 + (12 if km.group(3) == "pm" else 0)
        loc = datetime(dd.year, dd.month, dd.day, h, int(km.group(2)), tzinfo=ZoneInfo(tz))
        out["kickoff_utc"] = loc.astimezone(ZoneInfo("UTC")).isoformat()
    out["kickoff_tz_assumed"] = tz or ""
    # scoresheet
    score = {"home": {}, "away": {}}
    events = []
    cat = None
    for row in rows(tbody(t, "match_scoresheet")):
        c = cells(row)
        if len(c) != 5:
            continue
        ab = re.search(r'<abbr title="([^"]+)">([^<]+)</abbr>', c[2][2])
        if ab:
            cat = ab.group(2)
        elif clean(c[2][2]) == "" and not re.search(r"/players/", c[0][2] + c[4][2]):
            continue
        for side, pc, vc in (("home", c[0][2], c[1][2]), ("away", c[4][2], c[3][2])):
            pid, pname = player(pc)
            val = clean(vc)
            if not pid and not pname:
                continue
            if cat in ("PT",) and not pid:
                pid = ""
            made, att = (val.split("/") + [""])[:2] if "/" in val else ((val or "1"), "")
            events.append({"side": side, "event": cat, "player_id": pid or "", "player": pname, "count": made, "attempts": att})
            if pid:
                score[side].setdefault(pid, []).append((cat, made, att))
    # teams
    players = []
    coaches = []
    for row in rows(tbody(t, "match_teams")):
        c = cells(row)
        if len(c) != 5:
            continue
        ab = re.search(r'<abbr title="([^"]+)">([^<]+)</abbr>', c[2][2])
        role = clean(c[2][2])
        if ab:
            for side, pc, nc in (("home", c[0][2], c[1][2]), ("away", c[4][2], c[3][2])):
                pid, pname = player(pc)
                if not pid and not pname:
                    continue
                players.append({"side": side, "player_id": pid or "", "player": pname, "jersey": clean(nc),
                                "position": ab.group(1), "position_code": ab.group(2),
                                "captain": "1" if "(c)" in clean(pc) else "0"})
        elif "/coaches/" in c[0][2] + c[4][2]:
            for side, pc in (("home", c[0][2]), ("away", c[4][2])):
                m2 = re.search(r'href="/coaches/(\d+)"[^>]*>(.*?)</a>', pc, re.S)
                if m2:
                    coaches.append({"side": side, "coach_id": m2.group(1), "coach": clean(m2.group(2)), "role": role})
    for p in players:
        p["player"] = p["player"].replace("(c)", "").strip()
        ev = score[p["side"]].get(p["player_id"], [])
        def tot(code, i=1):
            s = 0
            for e in ev:
                if e[0] == code and e[i]:
                    try: s += int(e[i])
                    except ValueError: pass
            return s
        p["tries"] = tot("T"); p["goals"] = tot("G"); p["goal_attempts"] = tot("G", 2) if any(e[0] == "G" and e[2] for e in ev) else ""
        p["field_goals"] = tot("FG"); p["field_goals_2pt"] = tot("FG-2"); p["sin_bins"] = tot("SB"); p["send_offs"] = tot("SO")
        p["interchange"] = "1" if p["position_code"] == "B" else "0"
    return out, players, coaches, events


def main():
    idx = {r["match_id"]: r for r in csv.DictReader(open(os.path.join(DATA, "_match_index.csv")))}
    pages = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
        if r["http_status"] == "200" and (r["url"].endswith("/summary.html") or "/matches/" in r["url"]):
            pages[r["url"]] = r["raw_path"]
    G, P, C, E, T = [], [], [], [], []
    done = set()
    for url, rp in pages.items():
        t = gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace")
        if 'id="match_teams"' not in t and 'id="match_info"' not in t:
            continue
        g, players, coaches, events = parse(t, url)
        mid = g["match_id"]
        if mid not in idx or mid in done:
            continue
        done.add(mid)
        ix = idx[mid]
        season = ix["season"] if ix["competition"] == "NRLW" or not g["date"] else g["date"][:4]
        if int(season) < 2021:
            continue
        base = {"competition": ix["competition"], "season": season, "match_id": mid}
        src = {"source_url": url}
        stats = g.pop("_stats")
        ref_all = g.pop("referees_all")
        G.append({**base, **g, "home_penalties": stats.get("Penalties", ("", ""))[0], "away_penalties": stats.get("Penalties", ("", ""))[1],
                  "home_scrums": stats.get("Scrums", ("", ""))[0], "away_scrums": stats.get("Scrums", ("", ""))[1], **src,
                  "referees_all": ref_all})  # extra column (12 Dec 2026), after source_url
        for side in ("home", "away"):
            team = g[side + "_team"]
            i = 0 if side == "home" else 1
            T.append({**base, "side": side, "team": team, "team_slug": g[side + "_team_slug"], "points": g[side + "_score"],
                      "halftime_points": g["ht_" + side],
                      **{k.lower().replace(" ", "_"): v[i] for k, v in stats.items() if k != "Halftime Score"}, **src})
        for p in players:
            P.append({**base, "team": g[p["side"] + "_team"], **p, **src})
        for c in coaches:
            C.append({**base, "team": g[c["side"] + "_team"], **c, **src})
        for e in events:
            E.append({**base, "team": g[e["side"] + "_team"], **e, **src})
    missing = [m for m in idx if m not in done]
    def w(name, rows_):
        if not rows_:
            return
        keys = []
        for r in rows_:
            for k in r:
                if k not in keys: keys.append(k)
        if "source_url" in keys:
            keys.remove("source_url"); keys.append("source_url")
        if "referees_all" in keys:   # extra columns appended after source_url so existing column order is unchanged
            keys.remove("referees_all"); keys.append("referees_all")
        with open(os.path.join(DATA, name), "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=keys); wr.writeheader(); wr.writerows(rows_)
        print(name, len(rows_))
    G.sort(key=lambda r: (r["competition"], r["date"], r["match_id"]))
    w("games.csv", G); w("team_game_stats.csv", T); w("player_game_stats.csv", P); w("coaches.csv", C); w("scoresheet_events.csv", E)
    print("index matches", len(idx), "parsed", len(done), "missing", len(missing))


if __name__ == "__main__":
    main()
