"""Extra fields (12 Dec 2026) from the saved Wikipedia pages (raw/wikipedia, basketballbox templates).  Reuses the helpers of parse_wiki.py (not modified).
Writes two NEW tables, wiki_games.csv / wiki_grid_results.csv are untouched:
 1. data/wiki_games_extra.csv      same comps as wiki_games.csv, rebuilt from the CURRENT raw pages with the same parse and dedupe key (3,548 rows vs 3,398 in
    wiki_games.csv, which was built 6 Dec before the NBL pages were refreshed: 159 games are only here, 9 differ in a team name).  Carries the template parameters
    parse_wiki.py drops (location, round, tv, note, efficiency lines, other-stat lines, half-time text, overtime text, duration, full series text).
    Join to wiki_games.csv on (competition, date, home_team, away_team, home_pts, away_pts).
 2. data/wiki_games_other_comps.csv   basketballbox games on pages whose competition code is not in parse_wiki.COMPNAME (Greek Basket League, G League, NBA,
    WNBA, NCAA, FIBA events) plus the 'Women' pages of EuroLeague/FIBA, which parse_wiki.py skips.  Same columns as wiki_games.csv + the extra columns + page_title.
Values are the template text as recorded (wiki markup, links and references stripped), nothing computed.  Cutoff: dates after 2026-12-09 dropped.
Skipped on purpose: bg/class/stack/nobars (display); pointsa/b, reboundsa/b, assista/b (always empty); 'score' (6 rows, 'Annulled', no numeric score).
Rerun: cd <this folder> && python3 -I scripts/extract_wiki_extra.py"""
import csv, gzip, html, json, os, re, sys, urllib.parse
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUTOFF = "2026-12-09"
src = open(os.path.join(D, "scripts", "parse_wiki.py"), encoding="utf-8").read()
ns = {}
exec(src[:src.index("rows = []")].replace('D = "', 'D0 = "'), ns)      # trusted: our own helper code (clean, num, qpair, pdate, COMPNAME)
clean, num, qpair, pdate, COMPNAME = ns["clean"], ns["num"], ns["qpair"], ns["pdate"], ns["COMPNAME"]
OTHER = {"GRE": "Greece Basket League", "GLG": "NBA G League", "NBA": "NBA", "WNBA": "WNBA", "NCAA": "NCAA", "FIBA": "FIBA", "BLG": "Japan B.League", "KBL": "Korea KBL"}
BASE = ["competition", "season", "date", "time", "home_team", "away_team", "home_pts", "away_pts", "home_q1", "away_q1", "home_q2", "away_q2", "home_q3", "away_q3",
        "home_q4", "away_q4", "ot_periods", "home_ot", "away_ot", "home_top_points", "home_top_rebounds", "home_top_assists", "home_top_pir", "away_top_points",
        "away_top_rebounds", "away_top_assists", "away_top_pir", "arena", "place", "attendance", "officials", "stage_hint", "report_url", "source_url", "page_kind"]
EXTRA = ["location", "round", "tv", "note", "home_top_efficiency", "away_top_efficiency", "home_other_stat", "away_other_stat", "half1_score_text", "half2_score_text",
         "overtime_text", "duration", "series_text"]
PROV = ["source_file", "retrieved_at"]
pages = [l.rstrip("\n").split("\t") for l in open(os.path.join(D, "wiki_pages.tsv"), encoding="utf-8")]
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(D, "RECEIPTS.csv"), encoding="utf-8"))}
A, B, seenA, seenB = [], [], set(), set()
for comp, season, kind, st, url in pages:
    if st != "200" or url not in rec: continue
    women = "Women" in url
    mine = comp in COMPNAME and not women              # these rows exist in wiki_games.csv
    if not mine and comp not in COMPNAME and comp not in OTHER: continue
    title = urllib.parse.unquote(url.rsplit("/wiki/", 1)[-1]).replace("_", " ")
    cname = (COMPNAME.get(comp) or OTHER.get(comp)) + (" Women" if women and comp in COMPNAME else "")
    t = gzip.open(os.path.join(D, rec[url]["raw_path"])).read().decode("utf-8", "replace")
    for m in re.finditer(r"""data-mw=(?:'([^']*)'|"([^"]*)")""", t):
        try: j = json.loads(html.unescape(m.group(1) or m.group(2)))
        except Exception: continue
        for p in j.get("parts", []):
            if not isinstance(p, dict) or "template" not in p: continue
            if not p["template"]["target"].get("wt", "").strip().lower().startswith("basketballbox"): continue
            P = {k: v.get("wt", "") for k, v in p["template"]["params"].items()}
            g = {k.lower(): clean(v) for k, v in P.items()}
            sa, sb = num(g.get("scorea") or g.get("score1")), num(g.get("scoreb") or g.get("score2"))
            if sa is None or sb is None: continue
            r = dict(competition=cname, season=season.replace("–", "-"), date=pdate(g.get("date", "")), time=g.get("time", ""),
                     home_team=g.get("teama", "") or g.get("team1", ""), away_team=g.get("teamb", "") or g.get("team2", ""), home_pts=sa, away_pts=sb)
            for q in ("q1", "q2", "q3", "q4"):
                h, a = qpair(g.get(q)); r[f"home_{q}"], r[f"away_{q}"] = h, a
            ots = [k for k in sorted(g) if re.fullmatch(r"ot\d?", k) and g[k]]
            r["ot_periods"] = len(ots)
            r["home_ot"] = sum(qpair(g[k])[0] or 0 for k in ots) if ots else None
            r["away_ot"] = sum(qpair(g[k])[1] or 0 for k in ots) if ots else None
            for side, n in (("home", "1"), ("away", "2")):
                r[f"{side}_top_points"] = g.get("points" + n, ""); r[f"{side}_top_rebounds"] = g.get("rebounds" + n, "")
                r[f"{side}_top_assists"] = g.get("assist" + n, "") or g.get("assists" + n, "")
                r[f"{side}_top_pir"] = g.get("rating" + n, "")
            r["arena"] = g.get("arena", "") or g.get("stadium", ""); r["place"] = g.get("place", "") or g.get("city", "")
            r["attendance"] = num(g.get("attendance", "").replace(",", "").replace(".", "")) if g.get("attendance") else None
            r["officials"] = g.get("referee", "") or g.get("referees", "")
            r["stage_hint"] = (g.get("series", "") or "")[:80]
            r["report_url"] = P.get("report", "").strip()
            r["source_url"] = url + ("#" + g["id"].strip('"').replace(" ", "_") if g.get("id") else "")
            r["page_kind"] = kind
            x = dict(location=g.get("location", ""), round=g.get("round", ""), tv=g.get("tv", ""), note=g.get("note", ""),
                     home_top_efficiency=g.get("efficiency1", ""), away_top_efficiency=g.get("efficiency2", ""),
                     home_other_stat=g.get("otherstat1", ""), away_other_stat=g.get("otherstat2", ""),
                     half1_score_text=g.get("h1", ""), half2_score_text=g.get("h2", ""), overtime_text=g.get("overtime", ""),
                     duration=g.get("duration", ""), series_text=g.get("series", ""))
            k = (r["competition"], r["date"], r["home_team"], r["away_team"], r["home_pts"], r["away_pts"])
            pv = dict(source_file=rec[url]["raw_path"], retrieved_at=rec[url]["retrieved_at"])
            if mine:
                if k in seenA: continue
                seenA.add(k)
                if not (r["date"] and r["date"] > CUTOFF): A.append([r[c] for c in BASE[:8]] + [r["source_url"]] + [x[c] for c in EXTRA] + [pv[c] for c in PROV])
            else:
                if k in seenB: continue
                seenB.add(k)
                if not (r["date"] and r["date"] > CUTOFF):
                    B.append([("" if r[c] is None else r[c]) for c in BASE] + [x[c] for c in EXTRA] + [title] + [pv[c] for c in PROV])
def wr(name, head, rows):
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(["" if v is None else v for v in r] for r in rows)
    print(name, "rows", len(rows))
    for i, c in enumerate(head):
        if c in EXTRA: print("   ", c, "non-blank", sum(1 for r in rows if r[i] not in ("", None)))
wr("wiki_games_extra.csv", BASE[:8] + ["source_url"] + EXTRA + PROV, A)
wr("wiki_games_other_comps.csv", BASE + EXTRA + ["page_title"] + PROV, B)
import collections
print(sorted(collections.Counter((r[0], r[1]) for r in B).items())[:80])
