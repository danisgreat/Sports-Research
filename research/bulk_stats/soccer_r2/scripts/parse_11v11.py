"""Parse saved www.11v11.com match pages (raw/11v11/matches) -> tidy CSVs in data/. Usage: parse_11v11.py DIR
Tables: m11_matches, m11_lineups (starters + bench with position), m11_subs, m11_goals, m11_cards.
Team names are kept as 11v11 writes them; mapped to openfootball/round-one names only where verified on shared games."""
import csv, glob, gzip, html, os, re, sys
from collections import defaultdict
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from namemap import build
D = os.path.abspath(sys.argv[1])
ROOT = os.path.dirname(D.rstrip("/"))
COMP = {"premier-league": ("ENG-PL", "Premier League"), "league-championship": ("ENG-CH", "EFL Championship"),
        "uefa-champions-league": ("UEFA-CL", "UEFA Champions League")}
B = "https://www.11v11.com"
def clean(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()
def sect(t, cls):
    m = re.search(r'<div class="%s">(.*?)<!-- end \.%s' % (cls, cls), t, flags=re.S)
    return m.group(1) if m else ""
def halves(s):
    h = re.search(r'<div class="home">(.*?)(?=<div class="away">)', s, flags=re.S)
    a = re.search(r'<div class="away">(.*)', s, flags=re.S)
    return (h.group(1) if h else ""), (a.group(1) if a else "")
def players(s):
    return [(clean(m.group(1)), clean(m.group(2))) for m in re.finditer(r'<span class="position">(.*?)</span>\s*<a href="[^"]*">(.*?)</a>', s, flags=re.S)]
M, L, S, G, C = [], [], [], [], []
for p in sorted(glob.glob(os.path.join(D, "raw/11v11/matches/*/*.html.gz"))):
    comp_slug, y = os.path.basename(os.path.dirname(p)).rsplit("_", 1)
    if comp_slug not in COMP: continue  # Europa League / WC / Euro / Copa pages are raw only (tgt_11v11)
    code, cname = COMP[comp_slug]
    season = f"{int(y)-1}-{str(y)[2:]}"
    fn = os.path.basename(p)[:-8]
    mid = fn.rsplit("-", 1)[1]
    url = f"{B}/matches/{fn}/"
    t = gzip.open(p).read().decode("utf-8", "replace")
    t = re.sub(r"[ \t]*\n[ \t\n]*", "\n", t)
    h1 = re.search(r"<h1>(.*?)</h1>", t, flags=re.S)
    if not h1: continue
    title = clean(h1.group(1))
    dm = re.search(r"(\d{1,2} \w+ \d{4})$", title)
    date = datetime.strptime(dm.group(1), "%d %B %Y").date().isoformat() if dm else ""
    basic = {clean(a): clean(b) for a, b in re.findall(r"<tr><td><b>(.*?)</b></td><td>(.*?)</td></tr>", t, flags=re.S)}
    hd = re.search(r'<div class="headers">(.*?)<!-- end \.headers', t, flags=re.S)
    if not hd: continue
    hh, aa = halves(hd.group(1))
    def team(x):
        sc = re.search(r'<span class="score">(.*?)</span>', x, flags=re.S); nm = re.search(r'<a [^>]*>(.*?)</a>', x, flags=re.S) or re.search(r'</span>(.*?)</h2>', x, flags=re.S)
        mg = re.search(r"Manager:\s*<b>(.*?)</b>", x, flags=re.S)
        return (clean(nm.group(1)) if nm else ""), (clean(sc.group(1)) if sc else ""), (clean(mg.group(1)) if mg else "")
    ht, hs, hm = team(hh); at, as_, am = team(aa)
    kick = re.search(r"Kick-off:\s*([^\n]*)", t)
    comments = re.search(r'<div class="comments match">(.*?)</div>', t, flags=re.S)
    M.append(dict(competition_code=code, competition=cname, season=season, source_game_id=mid, date=date, kickoff_as_written=clean(kick.group(1)) if kick else "",
                  home_team=ht, away_team=at, home_score=hs, away_score=as_, home_manager=hm, away_manager=am, referee=basic.get("Referee", ""),
                  venue=basic.get("Venue", ""), attendance=basic.get("Attendance", "").replace(",", ""), score_as_written=basic.get("Score", ""),
                  competition_as_written=basic.get("Competition", ""), source_url=url))
    gk = dict(competition_code=code, season=season, source_game_id=mid, date=date, source_url=url)
    # starters / bench
    for m in re.finditer(r'<div class="lineup">(.*?)</div>\s*</div>\s*(?:</div>|<!--)', t, flags=re.S): pass
    for lm in re.finditer(r'<div class="lineup">(.*?)<!-- end \.lineup[^>]*-->', t, flags=re.S):
        blk = lm.group(1); kind = "starter" if "Starting lineup" in blk else "bench"
        a, b = halves(blk)
        for side, part, tm in (("home", a, ht), ("away", b, at)):
            for i, (pos, nm) in enumerate(players(part), 1):
                L.append(dict(gk, team=tm, side=side, role=kind, order=i, player=nm, position=pos))
    ss = sect(t, "substitutions")
    a, b = halves(ss)
    for side, part, tm in (("home", a, ht), ("away", b, at)):
        for m in re.finditer(r'<span class="substitute">(.*?)</span>\s*for\s*<span class="substituted">(.*?)</span>.*?<td class="time">(.*?)</td>', part, flags=re.S):
            S.append(dict(gk, team=tm, side=side, player_on=clean(m.group(1)), player_off=clean(m.group(2)), minute=clean(m.group(3))))
    gs = sect(t, "goals")
    a, b = halves(gs)
    for side, part, tm in (("home", a, ht), ("away", b, at)):
        for m in re.finditer(r"<tr>\s*<td>(.*?)</td>\s*<td class=\"goal-qualifiers\">(.*?)</td>\s*<td class=\"time\">(.*?)</td>\s*<td class=\"type\">(.*?)</td>", part, flags=re.S):
            G.append(dict(gk, team=tm, side=side, player=clean(m.group(1)), qualifier=clean(m.group(2)), minute=clean(m.group(3)),
                          type_title=",".join(re.findall(r'title="([^"]*)"', m.group(4)))))
    cs = sect(t, "cards")
    a, b = halves(cs)
    for side, part, tm in (("home", a, ht), ("away", b, at)):
        for m in re.finditer(r"<tr>\s*<td>(.*?)</td>\s*<td class=\"time\">(.*?)</td>\s*<td class=\"type\">(.*?)</td>", part, flags=re.S):
            C.append(dict(gk, team=tm, side=side, player=clean(m.group(1)), minute=clean(m.group(2)), card=clean(m.group(3))))
# ---- link to openfootball / round-one game ids (verified team maps)
of = []
for f in (os.path.join(ROOT, "soccer/data/games.csv"), os.path.join(D, "data/games_openfootball_r2.csv")):
    of += [r for r in csv.DictReader(open(f, encoding="utf-8")) if r["competition_code"] in ("ENG-PL", "ENG-CH", "UEFA-CL")]
byc = defaultdict(list)
for r in of: byc[(r["competition_code"], r["season"])].append(r)
maps, tm = [], {}
grp = defaultdict(list)
for m in M: grp[(m["competition_code"], m["season"])].append(m)
agree = defaultdict(lambda: [0, 0])
for (code, season), ms in sorted(grp.items()):
    ofl = byc.get((code, season), [])
    if not ofl: continue
    mp = build([(g["home_team"], g["away_team"], g["home_score"], g["away_score"], g["date"]) for g in ms],
               [(r["home_team"], r["away_team"], r["home_ft"], r["away_ft"], r["date"]) for r in ofl])
    for s, e in sorted(mp.items()):
        maps.append(dict(competition_code=code, season=season, source="11v11", source_team=s, openfootball_team=e["openfootball_team"],
                         shared_games=e["shared"], agreeing_games=e["agree"], how="verified_this_season" if e["verified"] else "unverified (proposed: %s)" % e["proposed"]))
    idx = defaultdict(list)
    for r in ofl: idx[(r["home_team"], r["away_team"])].append(r)
    for g in ms:
        oh, oa = mp[g["home_team"]]["openfootball_team"], mp[g["away_team"]]["openfootball_team"]
        c = [r for r in idx.get((oh, oa), []) if abs((datetime.fromisoformat(r["date"]) - datetime.fromisoformat(g["date"])).days) <= 2]
        r = c[0] if len(c) == 1 else None
        g["openfootball_game_id"] = r["game_id"] if r else ""; g["home_team_openfootball"] = oh; g["away_team_openfootball"] = oa
        if r and r["home_ft"] != "" and g["home_score"] != "":
            agree[(code, season)][1] += 1; agree[(code, season)][0] += (g["home_score"], g["away_score"]) == (r["home_ft"], r["away_ft"])
gid = {(m["competition_code"], m["season"], m["source_game_id"]): m.get("openfootball_game_id", "") for m in M}
for tb in (L, S, G, C):
    for r in tb: r["openfootball_game_id"] = gid.get((r["competition_code"], r["season"], r["source_game_id"]), "")
def wr(name, rows):
    if not rows: return
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
for n, r in (("m11_matches.csv", M), ("m11_lineups.csv", L), ("m11_subs.csv", S), ("m11_goals.csv", G), ("m11_cards.csv", C), ("_team_map_11v11.csv", maps)):
    wr(n, r)
wr("_xcheck_11v11_vs_openfootball.csv", [dict(competition_code=k[0], season=k[1], matches=len(grp[k]), shared_with_score=v[1], agree=v[0]) for k, v in sorted(agree.items())])
