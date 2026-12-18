"""Offline: raw wikitext (gz) -> tidy CSVs. Games from Ice hockey box / IceHockeybox / NHLPlayoffs / Sports results matrices /
Football box, and NCAA team-season schedule tables (parsed by build_ncaa_sched in the same run)."""
import csv, gzip, json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from wikiparse import find_templates, split_params, clean, expand_lists
from fetch import raw_name
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
DASH = re.compile(r"\s*[–—−-]\s*")
MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
from html2wt import convert
def load(url):
    with gzip.open(os.path.join(ROOT, raw_name(url))) as f: return convert(f.read().decode("utf-8", "replace"))
def load_old(url):
    with gzip.open(os.path.join(ROOT, raw_name(url))) as f: return f.read().decode("utf-8", "replace")
def headings(t):
    return [(m.start(), len(m.group(1)), clean(m.group(2))) for m in re.finditer(r"(?m)^(=+)\s*(.+?)\s*\1\s*$", t)]
def stage_at(hs, pos):
    st = {}
    for p, lvl, name in hs:
        if p > pos: break
        st = {k: v for k, v in st.items() if k < lvl}; st[lvl] = name
    return " / ".join(st[k] for k in sorted(st) if k >= 2)
def parse_date(s, season, playoff_hint=True):
    s = clean(s)
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m: return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    y0 = int(season[:4])
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\.?,?\s*(\d{4})?", s)
    m2 = re.search(r"([A-Za-z]+)\.?\s+(\d{1,2}),?\s*(\d{4})?", s)
    day = mon = yr = None
    if m and m.group(2).lower()[:3] in [k[:3] for k in MONTHS]:
        day, mon, yr = int(m.group(1)), m.group(2).lower()[:3], m.group(3)
    elif m2 and m2.group(1).lower()[:3] in [k[:3] for k in MONTHS]:
        day, mon, yr = int(m2.group(2)), m2.group(1).lower()[:3], m2.group(3)
    if mon is None: return ""
    mi = [v for k, v in MONTHS.items() if k.startswith(mon)][0]
    y = int(yr) if yr else (y0 if mi >= 7 else y0 + 1)
    return f"{y:04d}-{mi:02d}-{day:02d}"
def parse_score(s):
    raw = s
    s = clean(re.sub(r"\{\{\s*efn\s*\|\s*name\s*=\s*(OT|SO|PS)\b[^{}]*\}\}", r" \1 ", s, flags=re.I))
    m = re.search(r"(\d+)\s*[–—−-]\s*(\d+)", s)
    if not m: return None, None, ""
    dec = "SO" if re.search(r"\b(SO|PS|shootout|GWS)\b", s, re.I) else ("OT" if re.search(r"\b(\d?OT|overtime)\b", s, re.I) else "")
    return int(m.group(1)), int(m.group(2)), dec
STR = re.compile(r"\b(PP|PPG|SH|SHG|EN|ENG|PS|GW|GWG|5[x-]?3|4[x-]?4|5/4|5/3|4/5|3/5|6/5|5/6|ET|IG|PEN)\b", re.I)
def parse_goals(s, team, ctx):
    out = []
    s = re.sub(r"<br\s*/?>", "\n", expand_lists(s or ""), flags=re.I)
    items = [x for x in re.split(r"\n|\s/\s|/\s*\n|(?<=\d\d)\s*/", s) if x.strip()]
    for it in items:
        c = clean(it)
        if not c or re.search(r"no scoring", c, re.I): continue
        tm = re.findall(r"\b(\d{1,3}:\d{2})\b", c)
        tags = sorted(set(x.upper() for x in STR.findall(c)))
        groups = re.findall(r"\(([^()]*)\)", c)
        assists = []
        for g in groups:
            if "unassisted" in g.lower(): continue
            toks = [a.strip() for a in re.split(r"[,;/]", g) if a.strip()]
            assists += [a for a in toks if re.search(r"[A-Za-zÀ-ž]", a) and not STR.fullmatch(a) and not re.fullmatch(r"\d+", a)]
        rest = re.sub(r"\([^()]*\)", " ", c)
        rest = re.sub(r"\b\d{1,3}:\d{2}\b", " ", rest); rest = STR.sub(" ", rest)
        scorer = re.sub(r"\s+", " ", re.sub(r"[–—−\-:,]+", " ", rest)).strip()
        per = ""
        if tm and not ctx.get("_in_period"):
            mm = int(tm[-1].split(":")[0]); per = str(min(mm // 20 + 1, 4)) if mm < 80 else "OT"
            per = {"4": "OT"}.get(per, per)
        out.append(dict(ctx, period=per, team_side=team, scorer=scorer, assists="; ".join(assists), time=tm[-1] if tm else "", tags=" ".join(tags), raw_text=c))
    return out
games, goals, goalies, officials, series = [], [], [], [], []
def gid(page, n): return f"wiki:{page}#{n}"
def add_game(**g): games.append(g)
pages = [json.loads(l) for l in open(os.path.join(D, "wiki_pages.jsonl"))]
seen_urls = set()
for P in pages:
    if not P["found"] or P["url"] in seen_urls or P["kind"] != "league": continue
    seen_urls.add(P["url"])
    comp, season, title, url = P["competition"], P["season"], P["title"], P["url"]
    t = load(url); hs = headings(t); n = 0
    src = url.replace("?action=raw", "")
    # 1) single-game boxes
    for pos, name, body in find_templates(t, ["Ice hockey box", "IceHockeybox", "Hockeybox", "Hockeybox2", "Football box"]):
        p = split_params(body); n += 1
        h, a, dec = parse_score(p.get("score", ""))
        per = clean(p.get("periods", "")).strip("() ")
        pers = [x for x in re.split(r"\s*,\s*", per) if re.search(r"\d", x)]
        if not dec and len(pers) > 3: dec = "SO" if re.search(r"SO|shootout", per + p.get("score", ""), re.I) else "OT"
        g = dict(competition=comp, season=season, game_id=gid(title, n), source_url=src, template=name, stage=stage_at(hs, pos),
                 date=parse_date(p.get("date", ""), season), time=clean(p.get("time", "")), team1=clean(p.get("team1", "")),
                 team2=clean(p.get("team2", "")), team1_score=h, team2_score=a, decision=dec, periods=per,
                 venue=clean(p.get("stadium", "")), attendance=re.sub(r"[^\d]", "", clean(p.get("attendance", ""))),
                 team1_pim=clean(p.get("penalties1", "")), team2_pim=clean(p.get("penalties2", "")),
                 team1_shots=clean(p.get("shots1", "")), team2_shots=clean(p.get("shots2", "")),
                 home_side="team1 (box template lists the home team first unless neutral site)", reference=clean(p.get("reference", "")))
        add_game(**g)
        ctx = dict(competition=comp, season=season, game_id=g["game_id"], source_url=src)
        for side in ("1", "2"):
            goals.extend(parse_goals(p.get("goals" + side, ""), "team" + side, ctx))
            gl = clean(expand_lists(p.get("goalie" + side, "")))
            for gn in [x.strip() for x in re.split(r"\n|,|/", gl) if x.strip()]:
                goalies.append(dict(ctx, team_side="team" + side, goalie=gn, saves="", shots_against="", raw_text=gl))
        for k in ("official", "official2", "referee", "referee2", "linesman", "linesman2", "linesmen"):
            if p.get(k): officials.append(dict(ctx, role="linesman" if "lines" in k else "referee", name=clean(p[k])))
    # 2) playoff series templates (per-game rows)
    for pos, name, body in find_templates(t, ["NHLPlayoffs"]):
        p = split_params(body); n += 1
        t1, t2 = clean(p.get("team1", "")), clean(p.get("team2", ""))
        series.append(dict(competition=comp, season=season, series_id=gid(title, n), source_url=src, stage=stage_at(hs, pos),
                           team1=t1, team2=t2, result=clean(p.get("series", ""))))
        k = 1
        while p.get(f"date{k}") or p.get(f"score{k}"):
            sc = p.get(f"score{k}", ""); x, y, dec = parse_score(sc)
            won = clean(p.get(f"won{k}", "")); home = clean(p.get(f"home{k}", ""))
            if p.get(f"ot{k}"):
                o = clean(p.get(f"ot{k}"))
                dec = dec or ("SO" if re.search(r"SO|shoot", o, re.I) else "OT")
            gg = gid(title, n) + f"-g{k}"; ctx = dict(competition=comp, season=season, game_id=gg, source_url=src)
            ev = []
            for per in range(1, 9):
                for side in ("1", "2"):
                    v = p.get(f"{k}-{per}-{side}")
                    if v:
                        for e in parse_goals(v, "team" + side, dict(ctx, _in_period=1)):
                            e.pop("_in_period", None)
                            e["period"] = per if per <= 3 else f"OT{per-3}" if per <= 7 else "SO"; ev.append(e)
            c1 = sum(1 for e in ev if e["team_side"] == "team1" and e["period"] != "SO")
            c2 = sum(1 for e in ev if e["team_side"] == "team2" and e["period"] != "SO")
            s1 = s2 = None
            if x is not None:
                hi, lo = max(x, y), min(x, y)
                if won in ("1", "2"): s1, s2 = (hi, lo) if won == "1" else (lo, hi)
                elif (c1, c2) in ((x, y), (y, x)): s1, s2 = c1, c2
            add_game(competition=comp, season=season, game_id=gg, source_url=src, template=name, stage=stage_at(hs, pos) + f" / game {k}",
                     date=parse_date(p.get(f"date{k}", ""), season), time="", team1=t1, team2=t2, team1_score=s1, team2_score=s2,
                     decision=dec, periods="", venue=clean(p.get("stadium1" if home == "1" else "stadium2", "")) if home else "",
                     attendance="", team1_pim="", team2_pim="", team1_shots="", team2_shots="",
                     home_side={"1": "team1", "2": "team2"}.get(home, ""), reference=clean(p.get(f"recap{k}", "")),
                     goal_events_team1=c1 if ev else "", goal_events_team2=c2 if ev else "")
            goals.extend(ev)
            for side in ("1", "2"):
                gl = expand_lists(p.get(f"goalie{k}-{side}", ""))
                for part in [q for q in re.split(r"<br\s*/?>|\n", gl, flags=re.I) if q.strip()]:
                    c = clean(part)
                    nm = re.sub(r"\(.*?\)", "", c).strip(" ,")
                    m1 = re.search(r"(\d+)\s*saves?\s*/\s*(\d+)\s*shots?", c, re.I); m2 = re.search(r"(\d+)\s*shots?\s*/\s*(\d+)\s*saves?", c, re.I)
                    sv, sa = (m1.group(1), m1.group(2)) if m1 else ((m2.group(2), m2.group(1)) if m2 else ("", ""))
                    goalies.append(dict(ctx, team_side="team" + side, goalie=nm, saves=sv, shots_against=sa, raw_text=c))
            k += 1
    # 3) results matrices (no dates): row team = home
    for pos, name, body in find_templates(t, ["#invoke:Sports results"]):
        p = split_params(body)
        names = {k[5:]: clean(v) for k, v in p.items() if k.startswith("name_")}
        for key, v in p.items():
            m = re.fullmatch(r"match(\d*)_(.+?)_(.+)", key)
            if not m: continue
            leg, hk, ak = m.group(1) or "1", m.group(2), m.group(3)
            res = p.get(f"result{m.group(1)}_{hk}_{ak}", "")
            x, y, dec = parse_score(v + " " + res)
            if x is None: continue
            n += 1
            add_game(competition=comp, season=season, game_id=gid(title, n), source_url=src, template="Sports results matrix",
                     stage=stage_at(hs, pos), date="", time="", team1=names.get(hk, hk), team2=names.get(ak, ak), team1_score=x,
                     team2_score=y, decision=dec, periods="", venue="", attendance="", team1_pim="", team2_pim="", team1_shots="",
                     team2_shots="", home_side="team1 (matrix row = home team)", reference=f"leg {leg}")
# NCAA team-season schedules
import build_ncaa
games.extend(build_ncaa.games(pages, load, parse_date, parse_score))
def write(name, rows):
    if not rows: return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys: keys.append(k)
    with open(os.path.join(D, name), "w", newline="") as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
write("games.csv", games); write("goal_events.csv", goals); write("goalie_lines.csv", goalies)
write("officials.csv", officials); write("playoff_series.csv", series)
