"""Soccer results from openfootball (public domain) -> data/games.csv, data/goals.csv. Resumable via RECEIPTS.csv."""
import csv, gzip, json, os, re, sys, unicodedata
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher

D = sys.argv[1]
F = Fetcher(D)
R = "https://raw.githubusercontent.com/openfootball"
SEASONS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
TXT = [("ENG-PL", "English Premier League", "england/master/{s}/1-premierleague.txt"),
       ("GER-BL", "Bundesliga", "deutschland/master/{s}/1-bundesliga.txt"),
       ("ESP-LL", "La Liga", "espana/master/{s}/1-liga.txt"),
       ("ITA-SA", "Serie A", "italy/master/{s}/1-seriea.txt"),
       ("UEFA-CL", "UEFA Champions League", "champions-league/master/{s}/cl.txt")]
JSON = [("FRA-L1", "Ligue 1", "football.json/master/{s}/fr.1.json"),
        ("AUS-AL", "A-League Men", "football.json/master/{s}/au.1.json")]
MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
TODAY = date(2026, 12, 6)


def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def gid(code, season, d, t1, t2):
    return f"{code}-{season}-{d}-{slug(t1)}-vs-{slug(t2)}"


SCORE = re.compile(r"(?:(?P<p1>\d+)-(?P<p2>\d+) pen\.\s+)?(?P<f1>\d+)-(?P<f2>\d+)(?P<aet> a\.e\.t\.)?"
                   r"(?:\s*\((?P<a1>\d+)-(?P<a2>\d+)(?:,\s*(?P<b1>\d+)-(?P<b2>\d+))?\))?")
DATE = re.compile(r"^\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+(?P<mon>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})(?:\s+(?P<year>\d{4}))?\s*(?P<rest>.*)$")
TIME = re.compile(r"^\s*(?P<time>\d{1,2}[:.]\d{2})\s+(?P<rest>.*)$")
GOAL = re.compile(r"([^,;()]+?)\s+((?:\d+(?:\+\d+)?'(?:\s*\((?:p|og|pen\.?|o\.g\.)\))?(?:,\s*)?)+)")
MIN = re.compile(r"(\d+)(?:\+(\d+))?'\s*(?:\((p|og|pen\.?|o\.g\.)\))?")


def parse_match(rest):
    """returns (team1, team2, score_match or None, trailing) for both 'A v B  1-0 (0-0)' and 'A  1-0 (0-0)  B'."""
    rest = rest.split(" @ ")[0].rstrip()
    flag = ""
    m = re.search(r"\[([^\]]+)\]", rest)
    if m:
        flag = m.group(1)
        rest = (rest[:m.start()] + rest[m.end():]).rstrip()
    if re.search(r"\s+v\s+", rest):
        t1, after = re.split(r"\s+v\s+", rest, maxsplit=1)
        sm = re.search(r"\s{2,}" + SCORE.pattern + r"\s*$", after) or re.search(r"\s+" + SCORE.pattern + r"\s*$", after)
        if sm:
            t2 = after[:sm.start()].strip()
            sm = SCORE.search(after, sm.start())
        else:
            t2 = after.strip()
        return t1.strip(), t2, sm, flag
    sm = re.search(r"\s{2,}(" + SCORE.pattern + r")\s{2,}", rest)
    if not sm:
        sm = re.search(r"\s+(" + SCORE.pattern + r")\s+", rest)
    if sm:
        t1 = rest[:sm.start()].strip(); t2 = rest[sm.end():].strip()
        return t1, t2, SCORE.search(rest, sm.start()), flag
    return None


def parse_goals(text, side_names):
    out = []
    parts = text.split(";")
    for side, part in zip(("home", "away"), parts[:2] if len(parts) >= 2 else [parts[0], ""]):
        if len(parts) == 1:
            side = "unknown"
        for gm in GOAL.finditer(part):
            player = gm.group(1).strip()
            for mm in MIN.finditer(gm.group(2)):
                kind = (mm.group(3) or "").replace(".", "")
                out.append(dict(side=side, player=player, minute=mm.group(1), added_time=mm.group(2) or "",
                                penalty="1" if kind in ("p", "pen") else "0", own_goal="1" if kind in ("og",) else "0"))
    return out


def parse_txt(text, code, comp, season, url):
    games, goals = [], []
    start = int(season[:4])
    rnd, cur, title = "", None, ""
    pending = None  # (game dict, buffer)
    lines = text.splitlines()
    i = 0
    gbuf = ""
    def flush():
        nonlocal pending, gbuf
        if pending is not None and gbuf:
            for g in parse_goals(gbuf.strip().strip("()"), None):
                if g["side"] == "unknown" and pending["home_ft"] != "":
                    if pending["away_ft"] == "0" and pending["home_ft"] != "0":
                        g["side"] = "home"
                    elif pending["home_ft"] == "0" and pending["away_ft"] != "0":
                        g["side"] = "away"
                g.update(competition=comp, competition_code=code, season=season, game_id=pending["game_id"],
                         team=pending["home_team"] if g["side"] == "home" else pending["away_team"] if g["side"] == "away" else "",
                         source_url=url)
                goals.append(g)
        gbuf = ""
    for line in lines:
        s = line.rstrip()
        if not s.strip():
            continue
        st = s.strip()
        if st.startswith("#"):
            continue
        if st.startswith("="):
            title = st.strip("= ").strip(); continue
        if st.startswith("▪") or st.startswith("»"):
            flush(); pending = None
            rnd = st.lstrip("▪» ").strip(); continue
        if st.startswith("(") or (gbuf and pending is not None and not DATE.match(s) and not TIME.match(s) and re.search(r"\d'", st)):
            gbuf += " " + st
            continue
        dm = DATE.match(s)
        if dm:
            y = int(dm.group("year")) if dm.group("year") else (start if MON[dm.group("mon")] >= 7 else start + 1)
            cur = date(y, MON[dm.group("mon")], int(dm.group("day")))
            s = dm.group("rest")
            if not s.strip():
                continue
        kt = ""
        tm = TIME.match(s)
        if tm:
            kt = tm.group("time").replace(".", ":"); s = tm.group("rest")
        pm = parse_match(s.strip())
        if not pm or cur is None:
            continue
        flush()
        t1, t2, sc, flag = pm
        g = dict(competition=comp, competition_code=code, season=season, source_title=title, round=rnd,
                 date=cur.isoformat(), kickoff_local_as_written=kt, home_team=t1, away_team=t2,
                 home_ft="", away_ft="", home_ht="", away_ht="", home_90="", away_90="", extra_time="0",
                 home_pens="", away_pens="", status="", note=flag)
        if sc:
            g["home_ft"], g["away_ft"] = sc.group("f1"), sc.group("f2")
            if sc.group("aet"):
                g["extra_time"] = "1"
                g["home_90"], g["away_90"] = sc.group("a1") or "", sc.group("a2") or ""
                g["home_ht"], g["away_ht"] = sc.group("b1") or "", sc.group("b2") or ""
            else:
                g["home_ht"], g["away_ht"] = sc.group("a1") or "", sc.group("a2") or ""
                g["home_90"], g["away_90"] = g["home_ft"], g["away_ft"]
            if sc.group("p1"):
                g["home_pens"], g["away_pens"] = sc.group("p1"), sc.group("p2")
            g["status"] = "played"
        else:
            g["status"] = "scheduled" if cur >= TODAY else (flag or "no_result")
        g["game_id"] = gid(code, season, g["date"], t1, t2)
        g["source_url"] = url
        games.append(g)
        pending = g
    flush()
    return games, goals


def parse_json(d, code, comp, season, url):
    games = []
    for m in d.get("matches", []):
        sc = m.get("score")
        ft = ht = et = p = None
        if isinstance(sc, dict):
            ft, ht, et, p = sc.get("ft"), sc.get("ht"), sc.get("et"), sc.get("p")
        elif isinstance(sc, list) and len(sc) == 2:
            ft = sc
        dt = m.get("date", "")
        g = dict(competition=comp, competition_code=code, season=season, source_title=d.get("name", ""), round=m.get("round", ""),
                 date=dt, kickoff_local_as_written=m.get("time", ""), home_team=m.get("team1", ""), away_team=m.get("team2", ""),
                 home_ft="", away_ft="", home_ht="", away_ht="", home_90="", away_90="", extra_time="0", home_pens="", away_pens="",
                 status="", note=m.get("status", "") or "")
        if et:
            g["home_ft"], g["away_ft"] = et; g["extra_time"] = "1"
            if ft: g["home_90"], g["away_90"] = ft
        elif ft:
            g["home_ft"], g["away_ft"] = ft; g["home_90"], g["away_90"] = ft
        if ht: g["home_ht"], g["away_ht"] = ht
        if p: g["home_pens"], g["away_pens"] = p
        if g["home_ft"] != "":
            g["status"] = "played"
        else:
            g["status"] = "scheduled" if dt >= TODAY.isoformat() else (g["note"] or "no_result")
        g["game_id"] = gid(code, season, dt, g["home_team"], g["away_team"])
        g["source_url"] = url
        games.append(g)
    return games


GF = ["competition", "competition_code", "season", "game_id", "round", "date", "kickoff_local_as_written", "home_team", "away_team",
      "home_ft", "away_ft", "home_ht", "away_ht", "home_90", "away_90", "extra_time", "home_pens", "away_pens", "status", "note",
      "source_title", "source_url"]
GOF = ["competition", "competition_code", "season", "game_id", "team", "side", "player", "minute", "added_time", "penalty", "own_goal",
       "source_url"]

allg, allgo, files = [], [], []
for s in SEASONS:
    for code, comp, path in TXT:
        url = f"{R}/{path.format(s=s)}"
        st, body = F.get(url, "openfootball/" + path.format(s=s).replace("/master/", "/"))
        files.append((code, s, url, st))
        if st == 200:
            g, go = parse_txt(body.decode("utf-8"), code, comp, s, url)
            allg += g; allgo += go
    for code, comp, path in JSON:
        url = f"{R}/{path.format(s=s)}"
        st, body = F.get(url, "openfootball/" + path.format(s=s).replace("/master/", "/"))
        files.append((code, s, url, st))
        if st == 200:
            allg += parse_json(json.loads(body), code, comp, s, url)

allg = [g for g in allg if g["date"] and g["date"] <= "2026-12-05"]  # season to date only
for g in allg:
    if g["status"] == "no_result":
        g["status"] = "no_result_in_source"
# de-duplicate ids (replayed fixtures same day are rare); suffix if needed
seen = {}
for g in allg:
    k = g["game_id"]
    if k in seen:
        seen[k] += 1; g["game_id"] = f"{k}-{seen[k]}"
    else:
        seen[k] = 1
os.makedirs(os.path.join(D, "data"), exist_ok=True)
with open(os.path.join(D, "data", "games.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=GF, extrasaction="ignore"); w.writeheader(); w.writerows(allg)
with open(os.path.join(D, "data", "goals.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=GOF, extrasaction="ignore"); w.writeheader(); w.writerows(allgo)
with open(os.path.join(D, "data", "_results_files.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["competition_code", "season", "url", "http_status"]); w.writerows(files)
print(len(allg), "games", len(allgo), "goals")
