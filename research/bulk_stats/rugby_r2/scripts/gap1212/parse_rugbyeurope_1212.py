"""Parse saved Rugby Europe match pages (raw/reurope_1212) -> gap_1212/data/reurope_*.csv. Offline, rerunnable.
Run: cd rugby_r2 && python3 -I scripts/gap1212/parse_rugbyeurope_1212.py
Tables: reurope_games, reurope_lineups (one row per listed squad member: shirt 1-15 starter, 16-23 bench; the site gives
no substitution minutes), reurope_team_stats (long format: stat key, home, away as printed), reurope_staff_officials.
Cutoff 2026-12-09 (games kicking off later are dropped). Fields as printed; nothing derived."""
import os, re, csv, gzip, html, hashlib, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "raw", "reurope_1212"); OUT = os.path.join(ROOT, "gap_1212", "data")
if len(sys.argv) > 2: RAW, OUT = sys.argv[1], sys.argv[2]
CUT = "2026-12-09T23:59:59"
def tx(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
def rows():
    with open(os.path.join(RAW, "RECEIPTS.csv"), newline="") as fh:
        for r in csv.DictReader(fh): yield r
def main():
    G, L, S, O = [], [], [], []
    for r in rows():
        url = r["url"]
        if not re.search(r"/competitions/[^/]+/(?:[^/]+/)?[^/]+/[^/]*-v-[^/]+/?$", url) and "-v-" not in url.rstrip("/").rsplit("/", 1)[-1]: continue
        if r["http_status"] != "200": continue
        raw = gzip.open(os.path.join(ROOT, r["raw_path"])).read() if not os.path.isabs(r["raw_path"]) else gzip.open(r["raw_path"]).read()
        t = raw.decode("utf8", "replace")
        if "c-match-banner" not in t: continue
        parts = url.split("/competitions/")[1].strip("/").split("/")
        season, comp, slug = parts[0], parts[-2], parts[-1]
        m = re.search(r'data-date-convert="(\d{4}),(\d\d),(\d\d),(\d\d),(\d\d),(\d\d)"', t)
        ko = "%s-%s-%sT%s:%s:%sZ" % m.groups() if m else ""
        if ko and ko[:19] > CUT: continue
        h1 = tx(re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S).group(1)) if "<h1" in t else ""
        abbr = re.findall(r'c-match-banner__team" data-abbr="([^"]*)"[^>]*>\s*<span[^>]*>([^<]*)<', t)
        if len(abbr) < 2: continue
        sc = re.search(r"data-game-score-home>([^<]*)</span>\s*-\s*<span data-game-score-away>([^<]*)<", t)
        status = tx(re.search(r'c-match-banner__fulltime-title">([^<]*)<', t).group(1)) if "fulltime-title" in t else ""
        compname = tx(re.search(r'c-match-banner__competition[^>]*>([^<]*)<', t).group(1)) if "banner__competition" in t else ""
        venue = tx(re.search(r'c-match-banner__venue">([^<]*)<', t).group(1)) if "banner__venue" in t else ""
        rnd = re.findall(r'<p class="c-match-detail__details__line">([^<]*)</p>', t)
        rnd = [tx(x) for x in rnd if tx(x)]
        rnd = [x for x in rnd if x != venue and not re.match(r"\d\d/\d\d/\d{4}", x)]
        gid = f"{season}/{comp}/{slug}"
        # squad table
        i = t.find("<h2 class=\"u-visuallyhidden\">Squad</h2>")
        sq = t[i:t.find("<h2 class=\"u-visuallyhidden\">Stats</h2>", i)] if i >= 0 else ""
        tabs = re.findall(r"<table.*?</table>", sq, re.S)
        n_l = 0
        if tabs:
            for tr in re.findall(r"<tr>(.*?)</tr>", tabs[0], re.S):
                tds = re.findall(r"<td>(.*?)</td>", tr, re.S)
                for side, td in zip(("home", "away"), tds):
                    mm = re.search(r'count__number">([^<]*)<.*?count__text">([^<]*)<', td, re.S)
                    if not mm: continue
                    num = int(mm.group(1)) if mm.group(1).strip().isdigit() else ""
                    name = tx(mm.group(2))
                    team = abbr[0 if side == "home" else 1]
                    L.append(dict(game_id=gid, side=side, team=tx(team[1]), team_abbr=team[0], shirt_number=num, player=name,
                                  role=("" if num == "" else ("starter" if num <= 15 else "bench")), source_url=url, retrieved_at=r["retrieved_at"], source_type="original"))
                    n_l += 1
            for tb in tabs[1:]:
                head = re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)
                if "Coaching" in tx(" ".join(head)):
                    for tr in re.findall(r"<tr>(.*?)</tr>", tb, re.S):
                        for side, td in zip(("home", "away"), re.findall(r"<td>(.*?)</td>", tr, re.S)):
                            s = tx(td); k, _, v = s.partition(":")
                            O.append(dict(game_id=gid, kind="staff", side=side, role=k.strip(), name=v.strip(), source_url=url, retrieved_at=r["retrieved_at"], source_type="original"))
                elif "Match officials" in tx(" ".join(head)):
                    for tr in re.findall(r"<tr>(.*?)</tr>", tb, re.S):
                        tds = re.findall(r"<td>(.*?)</td>", tr, re.S)
                        if len(tds) == 2:
                            O.append(dict(game_id=gid, kind="official", side="", role=tx(tds[1]), name=tx(tds[0]), source_url=url, retrieved_at=r["retrieved_at"], source_type="original"))
        stats = {}
        for side, k, v in re.findall(r'data-stats-text-(home|away)="([^"]+)">([^<]*)<', t):
            stats.setdefault(k, {})[side] = v.strip()
        for k, d in stats.items():
            S.append(dict(game_id=gid, stat=k, home=d.get("home", ""), away=d.get("away", ""), source_url=url, retrieved_at=r["retrieved_at"], source_type="original"))
        G.append(dict(game_id=gid, season_path=season, competition_path=comp, competition=compname, round_or_stage="; ".join(dict.fromkeys(rnd)), kickoff_utc=ko, venue=venue,
                      home=tx(abbr[0][1]), home_abbr=abbr[0][0], away=tx(abbr[1][1]), away_abbr=abbr[1][0],
                      home_score=sc.group(1).strip() if sc else "", away_score=sc.group(2).strip() if sc else "", status_label=status,
                      n_squad_rows=n_l, has_game_sheet_pdf=int("Game sheet" in t), source_url=url, retrieved_at=r["retrieved_at"], source_type="original",
                      source_sha256=hashlib.sha256(raw).hexdigest()))
    os.makedirs(OUT, exist_ok=True)
    for name, rs in (("reurope_games", G), ("reurope_lineups", L), ("reurope_team_stats", S), ("reurope_staff_officials", O)):
        if not rs: continue
        with open(os.path.join(OUT, name + ".csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rs[0])); w.writeheader(); w.writerows(rs)
        print(name, len(rs))
main()
