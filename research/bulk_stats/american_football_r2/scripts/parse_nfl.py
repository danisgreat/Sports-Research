"""NFL from Wikipedia: draft picks 2023-2026 (cross-checked with round one's nfldata draft_picks.csv),
end-of-season ("final"/"current") rosters 2021-2026 and head coach per team-season. python3 -I parse_nfl.py"""
import csv, gzip, os, re, sys, collections, html as H, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
import wikitables as W
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R1 = os.path.join(os.path.dirname(ROOT), "american_football", "data")
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}
WK = "https://en.wikipedia.org/wiki/"
import ast
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "crawl_wiki.py")).read()
NFL = ast.literal_eval(re.search(r"NFL = (\[.*?\])", _src, re.S).group(1))


def page(url):
    r = rec.get(url)
    return gzip.open(os.path.join(ROOT, r["raw_path"])).read().decode("utf-8", "replace") if r else None


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    return re.sub(r"[^a-z]", "", s)


picks = []
for y in (2023, 2024, 2025, 2026):
    url = WK + f"{y}_NFL_draft"; t = page(url)
    if not t: print("missing", url); continue
    for tb in W.tables(t):
        g = tb["grid"]
        if not g: continue
        hdr = [c["text"] for c in g[0]]
        if "Pick" in hdr and "Player" in hdr and "Team" in hdr:
            ix = {h: i for i, h in enumerate(hdr) if h}
            for r in g[1:]:
                c = [x["text"] for x in r]
                if len(c) < len(hdr) or not c[ix["Pick"]].isdigit(): continue
                picks.append(dict(competition="NFL", season=y, round=c[ix.get("Rnd.", ix.get("Round", 1))], pick=int(c[ix["Pick"]]),
                                  team=c[ix["Team"]], player=re.sub(r"[*†‡^#§¤+]+$", "", c[ix["Player"]]).strip(),
                                  position=c[ix.get("Pos.", ix.get("Position", 0))], college=c[ix.get("College", 0)], source_url=url))
seenp = set(); p2 = []
for p in picks:
    k = (p["season"], p["pick"])
    if k in seenp: continue
    seenp.add(k); p2.append(p)
picks = p2
# cross-check with nfldata draft_picks (round one)
chk = collections.Counter()
try:
    r1 = {(int(r["season"]), int(r["pick"])): r for r in csv.DictReader(open(os.path.join(R1, "draft_picks.csv"))) if r.get("pick", "").isdigit()}
    for p in picks:
        o = r1.get((p["season"], p["pick"]))
        if o:
            nm = o.get("pfr_name") or o.get("full_name") or o.get("player_name") or ""
            chk[(p["season"], norm(nm) == norm(p["player"]))] += 1
except Exception as e:
    print("crosscheck skipped", e)
print("draft picks", collections.Counter(p["season"] for p in picks), "vs nfldata (season, name agrees):", dict(chk))

roster = []; coaches = []
POS_RE = re.compile(r"\(([A-Z/]{1,6})\)")
for y in range(2021, 2027):
    for t_ in NFL:
        team = t_
        if t_ == "Washington_Commanders" and y == 2021: team = "Washington_Football_Team"
        url = WK + f"{y}_{team}_season"; t = page(url)
        if not t:
            print("missing", url); continue
        hc = ""
        for m in re.finditer(r'<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>', t[:250000], re.S):
            if W.clean(m.group(1)).lower() == "head coach":
                hc = W.clean(m.group(2)); break
        coaches.append(dict(competition="NFL", season=y, team=team.replace("_", " "), head_coach=hc, source_url=url))
        hs = W.headings(t)
        sid = next((h for h in hs if re.search(r"(final|current|active)\s+roster|^roster$", h[3], re.I)), None) or \
              next((h for h in hs if re.search(r"roster", h[3], re.I) and not re.search(r"transaction|change|cut|move", h[3], re.I)), None)
        if not sid: continue
        i = sid[0]; j = min([h[0] for h in hs if h[0] > i and h[1] <= sid[1]] or [len(t)])
        sec = re.sub(r" data-mw='[^']*'", "", t[i:j])
        group = ""; grp_pos = ""
        for m in re.finditer(r"<b>(.*?)</b>|<li>(.*?)</li>", sec, re.S):
            if m.group(1) is not None:
                txt = W.clean(m.group(1))
                if 2 < len(txt) < 60:
                    group = txt; pm = POS_RE.search(txt); grp_pos = pm.group(1) if pm else ""
                continue
            li = m.group(2)
            num = re.search(r'monospace[^>]*>(.*?)</span>', li, re.S)
            num = re.sub(r"\D", "", W.clean(num.group(1))) if num else ""
            a = re.search(r"<a[^>]*>(.*?)</a>(.*)$", li, re.S)
            if not a: continue
            name = W.clean(a.group(1)); tail = W.clean(a.group(2))
            if not name or name.lower() in ("view", "talk", "edit"): continue
            roster.append(dict(competition="NFL", season=y, team=team.replace("_", " "), roster_section=sid[3], group=group,
                               position=(tail.split()[0] if tail and re.fullmatch(r"[A-Z/]{1,5}", tail.split()[0]) else grp_pos),
                               jersey=num, player=name, rookie_italic="<i>" in li, source_url=url))
D = os.path.join(ROOT, "data")
def write(name, rows):
    with open(os.path.join(D, name), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
write("nfl_draft_picks_2023_2026.csv", picks); write("nfl_rosters_2021_2026.csv", roster); write("nfl_head_coaches_wiki.csv", coaches)
print("rosters", collections.Counter(r["season"] for r in roster))
print("teams without roster", [(c["season"], c["team"]) for c in coaches if not any(r["season"] == c["season"] and r["team"] == c["team"] for r in roster)][:40])
print("coach missing", [(c["season"], c["team"]) for c in coaches if not c["head_coach"]])
