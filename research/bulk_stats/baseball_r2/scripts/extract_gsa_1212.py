"""Offline extractor: Global Sports Archive baseball match pages (CPBL 2021-26, Premier12 2024). source_type=workaround.
Rate columns (AVG/OPS/ERA) and win-loss season records are NOT kept (derived)."""
import sys, os, re, csv, gzip, glob, html, json
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
CUT = "2026-12-09"
rec = {}
for r in csv.DictReader(open("raw/gsa_1212/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] == "200" and "/match/baseball/" in r["url"]: rec[r["url"]] = r
def txt(s): return html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").strip()
def num(s):
    s = s.strip()
    return s if re.fullmatch(r"\d+(\.\d+)?", s) else ""
games, bat, pit, team, notes, ums = [], [], [], [], [], []
for url, r in sorted(rec.items()):
    m = re.search(r"/match/baseball/(\d{4}-\d\d-\d\d)/([^/]+)/(\d+)/", url)
    date, slug, mid = m.groups()
    if date > CUT: continue
    t = gzip.open(r["raw_path"]).read().decode("utf8", "replace")
    t = re.sub(r"<script.*?</script>", "", t, flags=re.S); t = re.sub(r"<style.*?</style>", "", t, flags=re.S); t = re.sub(r"\s+", " ", t)
    prov = dict(source_url=url, retrieved_at=r["retrieved_at"], source_type="workaround", provider="Global Sports Archive (Data Sports Group)")
    title = txt(re.search(r"<title>(.*?)</title>", t).group(1))
    comp = re.search(r'<b>Competition:</b></div><div class="info_2"><a href="([^"]+)">([^<]+)</a>', t)
    ven = re.search(r"<b>Venue:</b></div><div class=\"info_2\">([^<]*)<", t)
    att = re.search(r"<b>Attendance:</b></div><div class=\"info_2\">([^<]*)<", t)
    # scoreboard rows
    sb = re.findall(r'<span class="full_name">([^<]*)</span>.*?(?=<span class="full_name">|<div class="loader">)', t)
    rows = re.findall(r'<span class="full_name">([^<]*)</span>(.*?)(?=<span class="full_name">|<div class="loader">)', t)
    lines = []
    for nm, rest in rows[:2]:
        vals = re.findall(r'<div class="bas_scores( bold)?"[^>]*>([^<]*)</div>', rest)
        bi = next((i for i, v in enumerate(vals) if v[0]), None)
        if bi is None: lines.append((nm, [], "", "", "")); continue
        inn = [v[1] for v in vals[:bi]]; rest = [v[1] for v in vals[bi + 1:] if v[1] != ""]
        lines.append((nm, inn, vals[bi][1], rest[0] if rest else "", rest[1] if len(rest) > 1 else ""))
    away = lines[0][0] if len(lines) > 0 else ""; home = lines[1][0] if len(lines) > 1 else ""
    ump = {}
    for k, nm in re.findall(r"<b>(Umpire [^:<]+):</b></div> <div class=\"info_2\">(.*?)</div> </div>", t):
        ump[k] = txt(nm)
    conts = t.split('class="boxscore_team_container"')[1:]
    nb = 0
    for ci, c in enumerate(conts):
        tm_ = re.search(r'<span[^>]*><img src="[^"]*clubs/30x30/(\d+)\.png"[^>]*/?>(.*?)</span>', c)
        tname, tid = (txt(tm_.group(2)), tm_.group(1)) if tm_ else ("", "")
        order = {"batting": 0, "pitching": 0}
        for kind, hdr, body in re.findall(r'<div class="bxs_stats_(batting|pitching)( bxs_stats_header)?"[^>]*>(.*?)</div>', c):
            if hdr: continue
            spans = re.findall(r"<span[^>]*>(.*?)</span>", body)
            if not spans: continue
            first = spans[0]
            vals = [txt(s) for s in spans[1:]]
            if "clubs/30x30" in first:
                tname = txt(first); tid = (re.search(r"clubs/30x30/(\d+)", first) or [None, ""])[1]
                d = dict(match_id=mid, date=date, container=ci + 1, team=tname, team_id=tid, kind=kind)
                if kind == "batting": d.update(ab=num(vals[0]), r=num(vals[1]), h=num(vals[2]), rbi=num(vals[3]), bb=num(vals[4]), so=num(vals[5]), lob=num(vals[6]))
                else: d.update(ip=num(vals[0]), h=num(vals[1]), r=num(vals[2]), er=num(vals[3]), bb=num(vals[4]), so=num(vals[5]), hr=num(vals[6]))
                d.update(prov); team.append(d); continue
            pid = re.search(r"/people/baseball/[^/]+/(\d+)/", first)
            name = txt(re.sub(r"<i>.*?</i>", "", first)); order[kind] += 1
            if kind == "batting":
                pos = re.search(r"<i>,?\s*(.*?)</i>", first); pos = txt(pos.group(1)) if pos else ""
                if len(vals) < 7: continue
                bat.append(dict(match_id=mid, date=date, container=ci + 1, team=tname, line_no=order[kind], player_id=pid.group(1) if pid else "",
                                player=re.sub(r"\s*\(.*$", "", name), pos=pos.strip("() "), ab=num(vals[0]), r=num(vals[1]), h=num(vals[2]), rbi=num(vals[3]),
                                bb=num(vals[4]), so=num(vals[5]), lob=num(vals[6]), **prov)); nb += 1
            else:
                dec = re.search(r"\(([WLSH]|BS)\b", name); 
                if len(vals) < 7: continue
                pit.append(dict(match_id=mid, date=date, container=ci + 1, team=tname, line_no=order[kind], player_id=pid.group(1) if pid else "",
                                player=re.sub(r"\s*\(.*$", "", name), decision=dec.group(1) if dec else "", ip=num(vals[0]), h=num(vals[1]), r=num(vals[2]),
                                er=num(vals[3]), bb=num(vals[4]), so=num(vals[5]), hr=num(vals[6]), **prov))
        for lab, who in re.findall(r"<b>([A-Z0-9]+):\s*</b>([^<]*)</div>", c):
            notes.append(dict(match_id=mid, date=date, team=tname, label=lab, players=who.strip(), **prov))
    games.append(dict(match_id=mid, date=date, slug=slug, title=title, competition=comp.group(2) if comp else "", competition_url=comp.group(1) if comp else "",
                      away_team=away, home_team=home, away_runs=lines[0][2] if lines else "", home_runs=lines[1][2] if len(lines) > 1 else "",
                      away_innings="|".join(lines[0][1]) if lines else "", home_innings="|".join(lines[1][1]) if len(lines) > 1 else "",
                      away_hits=lines[0][3] if lines else "", away_errors=lines[0][4] if lines else "", home_hits=lines[1][3] if len(lines) > 1 else "", home_errors=lines[1][4] if len(lines) > 1 else "",
                      venue=txt(ven.group(1)) if ven else "", attendance=txt(att.group(1)) if att else "",
                      umpire_hp=ump.get("Umpire HP", ""), umpire_1b=ump.get("Umpire 1B", ""), umpire_2b=ump.get("Umpire 2B", ""), umpire_3b=ump.get("Umpire 3B", ""),
                      n_batting_rows=nb, **prov))
# QA flag: do the printed batting team runs equal the scoreboard runs?  (0 = the source page itself is internally inconsistent / partial box)
tr = {(t["match_id"], t["team"]): t["r"] for t in team if t["kind"] == "batting"}
for g in games:
    a, h = tr.get((g["match_id"], g["away_team"])), tr.get((g["match_id"], g["home_team"]))
    g["box_runs_match_scoreboard"] = "" if a is None or h is None or g["away_runs"] == "" else int(a == g["away_runs"] and h == g["home_runs"])
os.makedirs("data", exist_ok=True)
def w(name, rows):
    if not rows: print(name, 0); return
    keys = []
    for e in rows:
        for k in e:
            if k not in keys: keys.append(k)
    with gzip.open(f"data/{name}.csv.gz", "wt", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=keys, restval=''); wr.writeheader(); wr.writerows(rows)
    print(name, len(rows))
w("gsa_baseball_games", games); w("gsa_baseball_batting_box", bat); w("gsa_baseball_pitching_box", pit)
w("gsa_baseball_team_box", team); w("gsa_baseball_box_notes", notes)
