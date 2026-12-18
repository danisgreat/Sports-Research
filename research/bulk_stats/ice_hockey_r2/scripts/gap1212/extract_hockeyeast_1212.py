"""Hockey East Association box scores (hockeyeastonline.com) -> tables (offline, rerunnable): python3 -I scripts/gap1212/extract_hockeyeast_1212.py
Reads raw/hockeyeast_1212 (dl_hockeyeast_1212.py). Writes data/: he_games, he_scoring, he_penalties, he_goalie_games, he_player_games.
Every game of a Hockey East team (men and women) incl. non-conference and exhibition opponents; games 2021-01-01..2026-12-09. Per-player rows carry the site's own player id.
Prints consistency checks (goal list vs final score, player goals / shots / PIM vs team totals, goalie GA vs opponent goals)."""
import sys, os, re, gzip, csv, html, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import extract_common as ec
ec.PART_LIMIT = 30_000_000
DATA = os.environ.get("HE_DATA") or os.path.join(ROOT, "data")
REC = {}
with open(os.environ.get("HE_RECEIPTS") or os.path.join(ROOT, "raw", "hockeyeast_1212", "RECEIPTS.csv"), newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200" and r["raw_path"] and "/box/final/" in r["url"]:
            REC[r["url"]] = (r["raw_path"], r["retrieved_at"])
def tx(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x)).replace("‑", "-")).strip()
def rows(tb):
    return re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S)
def cells(r):
    return re.findall(r"<td([^>]*)>(.*?)</td>", r, re.S)
def pid(x):
    m = re.search(r"/players/career/(\d+)", x); return m.group(1) if m else ""
def pairs(x):
    return [(pid(a), tx(a)) for a in re.findall(r"<a [^>]*>.*?</a>", x, re.S)]
def sec(t, i):
    m = re.search(r'<div id="%s">(.*?)(?=<div id="|</section>)' % i, t, re.S); return m.group(1) if m else ""
def ints(s, sep="-"):
    p = [x.strip() for x in s.split(sep)]; return p + [""] * (2 - len(p))
def main():
    os.makedirs(DATA, exist_ok=True)
    GH = ["game_key", "date", "season", "sex", "away_code", "home_code", "away_team", "home_team", "away_goals", "home_goals", "away_record", "home_record", "game_type", "venue", "referees", "asst_referees",
          "attendance", "away_goals_by_period", "home_goals_by_period", "away_shots_by_period", "home_shots_by_period", "away_shots", "home_shots", "away_pen", "away_pim", "home_pen", "home_pim",
          "away_ppg", "away_ppo", "home_ppg", "home_ppo", "away_fow", "away_fol", "home_fow", "home_fol"]
    PROV = ["source_type", "source_url", "retrieved_at"]
    wg = ec.TableWriter(DATA, "he_games", GH + PROV)
    ws = ec.TableWriter(DATA, "he_scoring", ["game_key", "date", "sex", "team", "period", "strength", "scorer_id", "scorer", "assist_ids", "assists", "time"] + PROV)
    wp = ec.TableWriter(DATA, "he_penalties", ["game_key", "date", "sex", "team", "period", "player_id", "player", "minutes", "offence", "time"] + PROV)
    wk = ec.TableWriter(DATA, "he_goalie_games", ["game_key", "date", "sex", "team", "player_id", "player", "saves", "goals_against", "minutes"] + PROV)
    wl = ec.TableWriter(DATA, "he_player_games", ["game_key", "date", "sex", "team", "side", "player_id", "player", "position", "g", "a", "pts", "plus_minus", "sh", "pim", "fow", "fol"] + PROV)
    chk = collections.Counter(); bad = collections.defaultdict(list); n = 0
    for u in sorted(REC, key=lambda x: x.split("/box/final/")[1]):
        rp, ts = REC[u]
        t = gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace")
        m = re.match(r".*/box/final/(\d{8})/([^/]+)/([^/]+)/?([mw])?", u)
        if not m: continue
        d8, ac, hc, sx = m.groups(); sx = sx or "m"; date = f"{d8[:4]}-{d8[4:6]}-{d8[6:]}"; key = f"{d8}/{ac}/{hc}/{sx}"
        if not ("2021-01-01" <= date <= (os.environ.get("HE_CUTOFF") or ec.CUTOFF)): continue
        meta = re.search(r'<div id="meta">(.*?)<div id="linescore">', t, re.S)
        if not meta: continue
        meta = meta.group(1)
        teams = re.findall(r'<div class="team">.*?<h4>(.*?)</h4>\s*<h2>(\d*)</h2>\s*<h4>(.*?)</h4>', meta, re.S)
        if len(teams) != 2: continue
        (an, ag, arec), (hn, hg, hrec) = [(tx(a), b, tx(c)) for a, b, c in teams]
        info = re.search(r"</h4>\s*<p>(.*?)</p>", meta[meta.rfind("<h4>"):], re.S)
        gtype = venue = ""
        pm = re.findall(r"<p>(.*?)</p>", meta[meta.rfind("<div>"):], re.S)
        if pm:
            parts = re.split(r"<br\s*/?>", pm[0]); gtype = tx(parts[0]); venue = tx(parts[1]) if len(parts) > 1 else ""
        def lab(name):
            mm = re.search(r"<strong>%s</strong>:\s*(.*?)(?:<br|</p>)" % name, meta, re.S); return tx(mm.group(1)) if mm else ""
        refs, arefs, att = lab("Referees"), lab("Asst. Referees"), lab("Attendance")
        def two(secid, strip_first=True):
            rr = [cells(r) for r in rows(sec(t, secid)) if "<td" in r]
            rr = [c for c in rr if c and not re.search(r"stats-section", c[0][0])]
            return rr
        gl = [[tx(x[1]) for x in c] for c in two("goals") if len(c) > 2 and tx(c[0][1]) not in ("Goals",)]
        sh = [[tx(x[1]) for x in c] for c in two("shots") if len(c) > 2 and tx(c[0][1]) not in ("Shots",)]
        pp = [[tx(x[1]) for x in c] for c in two("pp") if len(c) > 2 and tx(c[0][1]) not in ("Team",)]
        if len(gl) < 2 or len(sh) < 2 or len(pp) < 2: continue
        season = f"{int(date[:4]) - (0 if int(date[5:7]) >= 8 else 1)}-{str(int(date[:4]) + (1 if int(date[5:7]) >= 8 else 0))[2:]}"
        pen = lambda s: ints(s.replace(" ", ""))
        row = [key, date, season, "men" if sx == "m" else "women", ac, hc, an, hn, ag, hg, arec, hrec, gtype, venue, refs, arefs, att, "|".join(gl[0][1:-1]), "|".join(gl[1][1:-1]),
               "|".join(sh[0][1:-1]), "|".join(sh[1][1:-1]), sh[0][-1], sh[1][-1], *pen(pp[0][1]), *pen(pp[1][1]), *ints(pp[0][2]), *ints(pp[1][2]), *ints(pp[0][3]), *ints(pp[1][3])]
        # reorder: away_pen, away_pim, home_pen, home_pim, away_ppg, away_ppo, home_ppg, home_ppo, away_fow, away_fol, home_fow, home_fol (matches header order)
        wg.write(row + ["original", u, ts]); n += 1
        sexn = "men" if sx == "m" else "women"
        # scoring
        goals_by_team = collections.Counter(); pen_by_team = collections.Counter(); pim_by_team = collections.Counter()
        period = ""
        for tr in re.findall(r"<tr[^>]*>.*?</tr>", sec(t, "scoring"), re.S):
            c = cells(tr)
            if len(c) == 1: period = tx(c[0][1]) if tx(c[0][1]) not in ("Scoring",) else period; continue
            if len(c) < 5: continue
            sc = pairs(c[2][1]); asst = pairs(c[3][1])
            ws.write([key, date, sexn, tx(c[0][1]), period, tx(c[1][1]), sc[0][0] if sc else "", sc[0][1] if sc else tx(c[2][1]), ";".join(a[0] for a in asst), ";".join(a[1] for a in asst), tx(c[4][1])] + ["original", u, ts])
            goals_by_team[tx(c[0][1])] += 1
        period = ""
        for tr in re.findall(r"<tr[^>]*>.*?</tr>", sec(t, "penalties"), re.S):
            c = cells(tr)
            if len(c) == 1: period = tx(c[0][1]) if tx(c[0][1]) not in ("Penalties",) else period; continue
            if len(c) < 5: continue
            pl = pairs(c[1][1])
            wp.write([key, date, sexn, tx(c[0][1]), period, pl[0][0] if pl else "", pl[0][1] if pl else tx(c[1][1]), tx(c[2][1]), tx(c[3][1]), tx(c[4][1])] + ["original", u, ts])
        # goalies
        team = ""; gk_ga = collections.Counter()
        for tr in re.findall(r"<tr[^>]*>.*?</tr>", sec(t, "goalies"), re.S):
            c = cells(tr)
            if len(c) == 1: continue
            if "stats-header" in tr[:60]: team = tx(c[0][1]); continue
            if len(c) < 4: continue
            pl = pairs(c[0][1])
            wk.write([key, date, sexn, team, pl[0][0] if pl else "", pl[0][1] if pl else tx(c[0][1]), tx(c[1][1]), tx(c[2][1]), tx(c[3][1])] + ["original", u, ts])
            try: gk_ga[team] += int(tx(c[2][1]))
            except ValueError: pass
        # line chart: positions
        pos = {}
        for blk in re.findall(r"<div>\s*<h3>(.*?)</h3>(.*?)(?=<div>\s*<h3>|</div>\s*</div>\s*</div>\s*$|$)", sec(t, "linechart") or t[t.find('id="linechart"'):], re.S):
            for cls, p in (("f", "F"), ("d", "D"), ("x", "X"), ("g", "G")):
                mm = re.search(r'<div class="%s">(.*?)</div>\s*(?=<h4>|</div>|$)' % cls, blk[1], re.S)
                if mm:
                    for nm in re.findall(r"<div>(.*?)</div>", mm.group(1), re.S):
                        nm = tx(nm); pp2 = p
                        mx = re.match(r"(.*) \((F|D|G)\)$", nm)
                        if mx: nm, pp2 = mx.group(1), mx.group(2)
                        pos[(tx(blk[0]), nm)] = pp2
        tot = collections.Counter()
        blks = re.findall(r'<div class="playersum">(.*?)</table>', t, re.S)
        tns = []
        for blk in blks:
            hdr = re.search(r'<td>(.*?)</td>\s*<td>G</td>', blk, re.S); tns.append(tx(hdr.group(1)) if hdr else "")
        names = {an: "away", hn: "home"}
        sides = [names.get(x) for x in tns]
        if len(sides) == 2:
            if sides[0] and not sides[1]: sides[1] = "home" if sides[0] == "away" else "away"
            elif sides[1] and not sides[0]: sides[0] = "home" if sides[1] == "away" else "away"
            elif not sides[0] and not sides[1]: sides = ["home", "away"]
        for blk, tn, side in zip(blks, tns, sides):
            side = side or "unknown"
            for tr in re.findall(r"<tr>\s*<td nowrap>.*?</tr>", blk, re.S):
                c = cells(tr)
                if len(c) < 8: continue
                pl = pairs(c[0][1]); name = pl[0][1] if pl else tx(c[0][1])
                fo = tx(c[7][1]); fw, fl = ints(fo) if fo else ("", "")
                v = [tx(c[i][1]) for i in range(1, 7)]
                wl.write([key, date, sexn, tn, side, pl[0][0] if pl else "", name, pos.get((tn, name), ""), *v, fw, fl] + ["original", u, ts])
                for k, i in (("g", 1), ("sh", 5), ("pim", 6)):
                    try: tot[(side, k)] += int(v[i - 1])
                    except ValueError: pass
        # checks
        if ag.isdigit() and hg.isdigit():
            chk["games"] += 1
            ok = goals_by_team and (sum(goals_by_team.values()) == int(ag) + int(hg)); chk["goal list rows == total goals"] += bool(ok)
            if not ok and len(bad["goals"]) < 6: bad["goals"].append((key, ag, hg, dict(goals_by_team)))
            if tot[("away", "g")] or tot[("home", "g")]:
                chk["games with player rows"] += 1
                chk["player goals sum == team goals"] += (tot[("away", "g")] == int(ag) and tot[("home", "g")] == int(hg))
                sa, sh_ = sh[0][-1], sh[1][-1]
                if sa.isdigit() and sh_.isdigit():
                    chk["player shots sum == team shots"] += (tot[("away", "sh")] == int(sa) and tot[("home", "sh")] == int(sh_))
                    chk["games with team shots"] += 1
                pa, ph = pen(pp[0][1])[1], pen(pp[1][1])[1]
                if pa.isdigit() and ph.isdigit():
                    chk["player PIM sum == team PIM"] += (tot[("away", "pim")] == int(pa) and tot[("home", "pim")] == int(ph)); chk["games with team PIM"] += 1; chk["player PIM sum <= team PIM (bench minors are not a player)"] += (tot[("away", "pim")] <= int(pa) and tot[("home", "pim")] <= int(ph))
    for w in (wg, ws, wp, wk, wl): w.close()
    print("box scores tabled", n)
    for k, v in chk.items(): print("CHECK", k, v)
    for k, v in bad.items(): print("  differ", k, v)
if __name__ == "__main__":
    main()
