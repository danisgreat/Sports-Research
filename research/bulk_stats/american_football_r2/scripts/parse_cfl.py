"""CFL 2021-2026 from Wikipedia team-season pages: games (both teams' schedule tables merged and cross-checked),
head coaches, coaching staff, end-of-season rosters; Grey Cup pages: officials and line score. python3 -I parse_cfl.py"""
import csv, gzip, os, re, sys, collections, html as H
from datetime import date
sys.path.insert(0, os.path.dirname(__file__))
import wikitables as W
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAMS = ["BC Lions", "Calgary Stampeders", "Edmonton Elks", "Saskatchewan Roughriders", "Winnipeg Blue Bombers",
         "Hamilton Tiger-Cats", "Toronto Argonauts", "Ottawa Redblacks", "Montreal Alouettes"]
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}


def page(url):
    r = rec.get(url)
    return gzip.open(os.path.join(ROOT, r["raw_path"])).read().decode("utf-8", "replace") if r else None


def team_of(s):
    s = s.replace("Tiger Cats", "Tiger-Cats")
    for t in TEAMS:
        if t.lower() in s.lower() or t.split()[-1].lower() in s.lower():
            return t
    return ""


def pdate(s, y):
    m = re.search(r"([A-Za-z]{3,})\.?\s+(\d{1,2})", s)
    if not m or m.group(1)[:3].lower() not in MON: return ""
    return date(y, MON[m.group(1)[:3].lower()], int(m.group(2))).isoformat()


def col(hdr, *names):
    for n in names:
        for i, h in enumerate(hdr):
            if h.lower() == n.lower(): return i
    return None


persp = []; coaches = []; staff = []; roster = []; issues = []
for y in range(2021, 2027):
    for team in TEAMS:
        url = "https://en.wikipedia.org/wiki/" + f"{y}_{team.replace(' ', '_')}_season"
        t = page(url)
        if not t:
            issues.append((y, team, "page missing")); continue
        hs = W.headings(t)
        # head coach (infobox)
        hc = ""
        for m in re.finditer(r'<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>', t[:t.find('id="mw', t.find('infobox')) + 60000], re.S):
            if W.clean(m.group(1)).lower() == "head coach":
                hc = W.clean(m.group(2)); break
        coaches.append(dict(competition="CFL", season=y, team=team, head_coach=hc, source_url=url))
        # coaching staff section lines "Role – Name"
        i = t.find('id="Coaching_staff"')
        if i > 0:
            j = t.find("<h2", i + 10); sec = t[i:j if j > 0 else i + 40000]
            txt = W.clean(re.sub(r"<(br|li|p|dd|dt)[^>]*>", "\n§", sec)).split("§")
            for ln in txt:
                mm = re.match(r"\s*([A-Z][^–—]{2,80}?)\s+[–—-]\s+([A-Z][^\n]{2,60}?)\s*$", ln)
                if mm and "Owner" not in mm.group(1) and "President" not in mm.group(1):
                    staff.append(dict(competition="CFL", season=y, team=team, role=mm.group(1).strip(), name=mm.group(2).strip(), source_url=url))
        # roster
        i = t.find('id="Roster"')
        if i > 0:
            j = t.find('<h2', i + 10); sec = t[i:j if j > 0 else len(t)]
            group = ""
            for mm in re.finditer(r'<b[^>]*>([^<]{3,40})</b>|"target":\{"wt":"CFL player"[^}]*\},"params":\{(.*?)\},"i"', sec):
                if mm.group(1):
                    group = H.unescape(mm.group(1)).strip(); continue
                ps = dict(re.findall(r'"(\d)":\{"wt":"((?:[^"\\]|\\.)*)"\}', mm.group(2)))
                nm = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", H.unescape(ps.get("3", "")))
                roster.append(dict(competition="CFL", season=y, team=team, group=group, jersey=ps.get("1", ""),
                                   designation={"N": "National", "I": "American/International", "G": "Global"}.get(ps.get("2", ""), ps.get("2", "")),
                                   player=nm.strip(), source_url=url))
            if not any(r["season"] == y and r["team"] == team for r in roster):   # rendered team-roster template
                sec2 = re.sub(r" data-mw='[^']*'", "", sec); group = ""
                for mm in re.finditer(r"<b>(.*?)</b>|<li>(.*?)</li>", sec2, re.S):
                    if mm.group(1) is not None:
                        tx = W.clean(mm.group(1))
                        if 2 < len(tx) < 60: group = tx
                        continue
                    li = mm.group(2)
                    num = re.search(r'monospace[^>]*>(.*?)</span>', li, re.S)
                    a = re.search(r"<a[^>]*>(.*?)</a>", li, re.S)
                    if not a: continue
                    roster.append(dict(competition="CFL", season=y, team=team, group=group,
                                       jersey=re.sub(r"\D", "", W.clean(num.group(1))) if num else "", designation="",
                                       player=W.clean(a.group(1)), source_url=url))
        # schedule tables
        for tb in W.tables(t):
            g = tb["grid"]
            if len(g) < 3: continue
            hdr = [c["text"] for c in g[1]] if g[0] and "Results" in [c["text"] for c in g[0]] else [c["text"] for c in g[0]]
            if col(hdr, "Opponent") is None or col(hdr, "Score") is None: continue
            sec = W.section_of(hs, tb["offset"]).get(2, "")
            phase = "preseason" if "pre" in sec.lower() and "post" not in sec.lower() else ("postseason" if ("post" in sec.lower() or "playoff" in sec.lower()) else "regular")
            start = 2 if g[0] and "Results" in [c["text"] for c in g[0]] else 1
            for r in g[start:]:
                cells = [c["text"] for c in r]
                if len(cells) < len(hdr) or "Bye" in cells[col(hdr, "Opponent")]: continue
                get = lambda *n: (cells[col(hdr, *n)] if col(hdr, *n) is not None else "")
                opp_txt = get("Opponent"); sc = get("Score")
                ms = re.match(r"([WLT])\s*(\d+)\s*[–-]\s*(\d+)(\s*\(OT\)|\s*OT)?", sc)
                if not ms: continue
                home = not re.match(r"\s*(at|@)\b", opp_txt) and "@" not in opp_txt[:2]
                persp.append(dict(season=y, phase=phase, week=get("Week"), game_label=get("Game"), date=pdate(get("Date"), y),
                                  kickoff=get("Kickoff"), team=team, opponent=team_of(opp_txt), home=home,
                                  neutral=opp_txt.strip().startswith("vs") and False, result=ms.group(1),
                                  team_score=int(ms.group(2)), opp_score=int(ms.group(3)), ot=bool(ms.group(4)),
                                  venue=get("Venue"), attendance=get("Attendance").replace(",", ""), tv=get("TV"), source_url=url))
# merge perspectives into games
games = {}; agree = collections.Counter()
for p in persp:
    h, a = (p["team"], p["opponent"]) if p["home"] else (p["opponent"], p["team"])
    hs_, as_ = (p["team_score"], p["opp_score"]) if p["home"] else (p["opp_score"], p["team_score"])
    k = (p["season"], p["date"], frozenset((p["team"], p["opponent"])))
    g = games.get(k)
    if g is None:
        games[k] = dict(competition="CFL", season=p["season"], phase=p["phase"], week=p["week"], game_label=p["game_label"] if p["phase"] == "postseason" else "",
                        date=p["date"], kickoff_local=p["kickoff"], home_team=h, away_team=a, home_score=hs_, away_score=as_, overtime=p["ot"],
                        venue=p["venue"], attendance=p["attendance"], home_away_conflict=False, score_conflict="", seen_from=p["team"],
                        source_url=p["source_url"], source_url_2="", _ts={p["team"]: (p["team_score"], p["opp_score"])})
    else:
        if g["home_team"] != h: g["home_away_conflict"] = True   # neutral site (Grey Cup, Touchdown Atlantic/Pacific) or page error
        mine = (p["team_score"], p["opp_score"])
        other = list(g["_ts"].values())[0]
        same = mine == (other[1], other[0])
        agree[same] += 1
        if not same:
            g["score_conflict"] = f'{list(g["_ts"])[0]} page {other[0]}-{other[1]}; {p["team"]} page {mine[0]}-{mine[1]}'
            issues.append((p["season"], p["team"], "score conflict " + g["score_conflict"]))
        g["_ts"][p["team"]] = mine
        g["seen_from"] += ";" + p["team"]; g["source_url_2"] = p["source_url"]
        if not g["attendance"]: g["attendance"] = p["attendance"]
# head coach per game
hc = {(c["season"], c["team"]): c["head_coach"] for c in coaches}
gl = sorted(games.values(), key=lambda g: (g["season"], g["date"], g["home_team"]))
for i, g in enumerate(gl, 1):
    g["game_id"] = f'CFL{g["season"]}-{g["date"]}-{g["away_team"].split()[-1]}-at-{g["home_team"].split()[-1]}'
    g["home_head_coach"] = hc.get((g["season"], g["home_team"]), ""); g["away_head_coach"] = hc.get((g["season"], g["away_team"]), "")
D = os.path.join(ROOT, "data"); os.makedirs(D, exist_ok=True)
def write(name, rows, fields=None):
    if not rows: return
    with open(os.path.join(D, name), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields or list(rows[0].keys()), extrasaction="ignore"); w.writeheader(); w.writerows(rows)
write("cfl_games.csv", gl, ["competition", "season", "game_id", "phase", "week", "game_label", "date", "kickoff_local", "home_team", "away_team",
                            "home_score", "away_score", "overtime", "venue", "attendance", "home_away_conflict", "score_conflict", "home_head_coach", "away_head_coach", "seen_from", "source_url", "source_url_2"])
write("cfl_team_schedules.csv", [dict(competition="CFL", **p) for p in persp])
write("cfl_coaches.csv", coaches); write("cfl_coaching_staff.csv", staff); write("cfl_rosters.csv", roster)
print("games", len(gl), collections.Counter((g["season"], g["phase"]) for g in gl))
print("both-sides agreement", agree, "issues", len(issues))
for x in issues[:20]: print(" ", x)
print("coaches missing", [ (c['season'], c['team']) for c in coaches if not c['head_coach']])
print("staff", len(staff), "roster", len(roster), collections.Counter(r['season'] for r in roster))
