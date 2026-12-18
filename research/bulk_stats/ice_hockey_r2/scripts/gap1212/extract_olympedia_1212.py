"""Olympic ice hockey 2022 and 2026 (men, women) from olympedia.org raw pages (offline). Rerunnable: python3 -I scripts/gap1212/extract_olympedia_1212.py
Reads raw/olympedia_1212 (event pages + one page per match, saved by dl_olympedia_1212.py / dl_olympedia_matches_1212.py).
Writes data/: oly_hockey_matches, oly_hockey_team_tournament, oly_hockey_player_tournament, oly_hockey_player_games,
oly_hockey_match_events (goals, goalkeeper changes, penalties, shoot-out attempts), oly_hockey_match_officials."""
import sys, os, re, gzip, html, csv, collections
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import extract_common as ec
ec.PART_LIMIT = 30_000_000
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(ROOT, "raw", "olympedia_1212")
EVENTS = {"19020200": ("2022", "Ice Hockey, Men"), "19020240": ("2022", "Ice Hockey, Women"),
          "15000700": ("2026", "Ice Hockey, Men"), "15000740": ("2026", "Ice Hockey, Women")}
MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
rec = ec.load_receipts(ROOT, files=("raw/olympedia_1212/RECEIPTS.csv",))


def load(eid):
    p = os.path.join(RAW, f"www.olympedia.org_results_{eid}.gz")
    if not os.path.exists(p):
        return None
    return gzip.open(p).read().decode("utf-8", "replace")


def prov(eid):
    rp = f"raw/olympedia_1212/www.olympedia.org_results_{eid}.gz"
    u, t = rec.get(rp, (f"https://www.olympedia.org/results/{eid}", ""))
    return u, t


def txt(x):
    x = re.sub(r"<[^>]+>", "", x)
    return re.sub(r"\s+", " ", html.unescape(x)).strip()


def cells(row):
    out = []
    for m in re.finditer(r"<td([^>]*)>(.*?)</td>", row, re.S):
        out.append((txt(m.group(2)), re.findall(r'href="([^"]+)"', m.group(2)), m.group(1)))
    return out


def rows_of(tb):
    return [r for r in re.findall(r"<tr[^>]*>.*?</tr>", tb, re.S) if "<td" in r]


def heads(tb):
    h = re.search(r"<thead>(.*?)</thead>", tb, re.S)
    return [txt(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", h.group(1), re.S)] if h else []


def aid(hrefs):
    for h in hrefs:
        m = re.match(r"/athletes/(\d+)", h)
        if m:
            return m.group(1)
    return ""


def dash(v):
    return "" if v in ("–", "-") else v


def sections(page):
    """Ordered list of (kind, text|table_html) for h1/h2/h3 headings and tables."""
    page = re.sub(r"<img[^>]*>", "", page)
    page = page.split("Did you know?")[0]
    return [(("H", txt(m.group(0))) if m.group(0).startswith("<h") else ("T", m.group(0)))
            for m in re.finditer(r"<h[1-3][^>]*>.*?</h[1-3]>|<table.*?</table>", page, re.S)]


def parse_dt(s, year):
    """'10 Feb 21:10' -> ('2022-02-10', '21:10'); full 'dd Month yyyy — hh:mm' also handled."""
    m = re.match(r"(\d{1,2}) (\w{3})\w* (\d{4})(?: — (\d{1,2}:\d{2}))?", s)
    if m:
        return f"{m.group(3)}-{MON[m.group(2)[:3]]:02d}-{int(m.group(1)):02d}", m.group(4) or ""
    m = re.match(r"(\d{1,2}) (\w{3}) (\d{1,2}:\d{2})", s)
    if m:
        return f"{year}-{MON[m.group(2)]:02d}-{int(m.group(1)):02d}", m.group(3)
    return "", ""


def main():
    os.makedirs(DATA, exist_ok=True)
    W = {}
    def tw(name, header):
        W[name] = ec.TableWriter(DATA, name, header)
        return W[name]
    base = ["edition", "event_id", "event"]
    provc = ["source_url", "retrieved_at", "source_type"]
    t_match = tw("oly_hockey_matches", base + ["round", "group", "match_label", "match_page_id", "date_local", "time_local",
                 "home_team", "home_noc", "home_score", "away_team", "away_noc", "away_score", "score_text", "period_scores_home",
                 "period_scores_away", "venue", "match_page_date_text"] + provc)
    t_team = tw("oly_hockey_team_tournament", base + ["pos", "team", "noc", "gp", "goals", "assists", "points", "pim", "plus_minus", "saves",
                 "save_pct", "gaa", "shots_on_goal", "time_played", "medal"] + provc)
    t_pl = tw("oly_hockey_player_tournament", base + ["team_pos", "team", "noc", "position", "number", "athlete_id", "athlete", "gp", "goals",
                 "assists", "points", "pim", "plus_minus", "saves", "save_pct", "gaa", "shots_on_goal", "time_played", "did_not_start"] + provc)
    t_pg = tw("oly_hockey_player_games", base + ["match_page_id", "match_label", "round", "date_local", "team", "noc", "position", "number",
                 "athlete_id", "athlete", "goals", "assists", "pim", "plus_minus", "saves", "save_pct", "shifts", "shots_on_goal",
                 "time_played", "extra_time_1", "shootout"] + provc)
    t_ev = tw("oly_hockey_match_events", base + ["match_page_id", "match_label", "kind", "time_text", "athlete_id", "athlete", "assist_ids",
                 "assists", "result", "notes"] + provc)
    t_of = tw("oly_hockey_match_officials", base + ["match_page_id", "match_label", "role", "athlete_id", "official", "noc"] + provc)

    match_rows = {}   # page id -> context from event page
    for eid, (yr, ev) in EVENTS.items():
        page = load(eid)
        if page is None:
            print("missing event page", eid); continue
        url, ret = prov(eid)
        P = [url, ret, "original"]
        secs = sections(page)
        cur_round, cur_group = "", ""
        ntab = 0
        for kind, val in secs:
            if kind == "H":
                if val.startswith("Ice Hockey"):
                    continue
                if val.startswith("Group "):
                    cur_group = val
                else:
                    cur_round, cur_group = val, ""
                continue
            h = heads(val)
            if "Match" in h and "Date/Time" in h:
                for r in rows_of(val):
                    c = cells(r)
                    if len(c) < 7:
                        continue
                    mid = ""
                    for hr in c[0][1]:
                        m = re.match(r"/results/(\d+)", hr)
                        if m:
                            mid = m.group(1)
                    d, t = parse_dt(c[1][0], yr)
                    sc = c[4][0].replace("–", "-")
                    ms = re.match(r"(\d+)\s*-\s*(\d+)", sc)
                    match_rows[mid or f"{eid}:{c[0][0]}"] = dict(eid=eid, yr=yr, ev=ev, rnd=cur_round, grp=cur_group, label=c[0][0], mid=mid,
                        date=d, time=t, home=c[2][0], hnoc=c[3][0], hs=ms.group(1) if ms else "", away=c[5][0], anoc=c[6][0],
                        asc=ms.group(2) if ms else "", sc=c[4][0], P=P)
            elif "GP" in h and "Team" in h:
                ntab += 1
                team = {}
                for r in rows_of(val):
                    c = cells(r)
                    if "team-members" in r.split(">")[0] or len(c) > 3 and c[3][1] and aid(c[3][1]):
                        # player row: ['', Pos, No, name, '', GP, G, A, P, PIM, +/-, saves, sv%, gaa, SOG, TP, ...]
                        v = [x[0] for x in c]
                        t_pl.writedict(dict(zip(t_pl.header, [yr, eid, ev, team.get("pos", ""), team.get("team", ""), team.get("noc", ""), v[1], dash(v[2]),
                            aid(c[3][1]), re.sub(r" DNS$", "", v[3])] + [dash(x) for x in v[5:16]] + ["yes" if v[3].endswith(" DNS") else ""] + P)))
                    else:
                        v = [x[0] for x in c]
                        medal = v[16] if len(v) > 16 else ""
                        team = dict(pos=v[1], team=v[3], noc=v[4])
                        t_team.writedict(dict(zip(t_team.header, [yr, eid, ev, v[1], v[3], v[4]] + [dash(x) for x in v[5:16]] + [medal] + P)))
    # per match pages
    n_pages = 0
    for mid, mr in match_rows.items():
        page = load(mid) if mr["mid"] else None
        url, ret = prov(mid) if mr["mid"] else ("", "")
        P = [url, ret, "original"]
        yr, eid, ev = mr["yr"], mr["eid"], mr["ev"]
        b = [yr, eid, ev]
        venue = dtxt = ""
        ps_h = ps_a = ""
        if page:
            n_pages += 1
            secs = sections(page)
            first_roster = True
            team_name = noc = ""
            part = ""
            for i, (kind, val) in enumerate(secs):
                if kind == "H":
                    if val in ("Goals", "Goalkeepers", "Penalties", "Shoot Outs", "Penalty Shots"):
                        part = val
                    elif not val.startswith("Ice Hockey"):
                        team_name, part = val, "roster"
                    continue
                h = heads(val)
                if h[:2] == ["Date", "Location"] or (h and h[0] in ("Referee", "Linesperson")) or "Date" in h[:1] or not h:
                    for r in re.findall(r"<tr[^>]*>.*?</tr>", val, re.S):
                        th = re.findall(r"<th[^>]*>(.*?)</th>", r, re.S)
                        c = cells(r)
                        if not th:
                            continue
                        k = txt(th[0])
                        if k == "Date":
                            dtxt = c[0][0]
                        elif k == "Location":
                            venue = c[0][0]
                        elif k in ("Referee", "Linesperson"):
                            nc = c[1][0] if len(c) > 1 else ""
                            t_of.writedict(dict(zip(t_of.header, b + [mid, mr["label"], k, aid(c[0][1]), c[0][0], nc] + P)))
                    continue
                if h[:3] == ["Number", "Competitor", "NOC"] and "Goals" in h:
                    rr = rows_of(val)
                    for r in rr[:2]:
                        c = cells(r)
                        per = [x[0] for x in c[4:7]]
                    sc = [cells(r) for r in rr]
                    if len(sc) >= 2:
                        ps_h = "|".join(x[0] for x in sc[0][4:8] if x[0] != "")
                        ps_a = "|".join(x[0] for x in sc[1][4:8] if x[0] != "")
                    continue
                if "Pos" in h and "Competitor" in h:
                    hmap = {x: j for j, x in enumerate(h)}
                    nm_noc = mr["hnoc"] if team_name == mr["home"] else mr["anoc"] if team_name == mr["away"] else ""
                    for r in rows_of(val):
                        c = cells(r)
                        v = [x[0] for x in c]
                        if v and v[0] == "Team Totals":      # first cell spans the 4 leading columns: pad so the indexes line up with the header
                            v = ["Team Totals", "", "", ""] + v[1:]; c = [(x, [], "") for x in v]
                        g = lambda k: dash(v[hmap[k]]) if k in hmap and hmap[k] < len(v) else ""
                        et = [dash(v[j]) for j, x in enumerate(h) if x.startswith("Extra-time") and j < len(v)]
                        coach = v[0] == "Coach"   # coach rows: the name sits in the 2nd cell (no number column value)
                        t_pg.writedict(dict(zip(t_pg.header, b + [mid, mr["label"], mr["rnd"], mr["date"], team_name, nm_noc, v[0], "" if coach else dash(v[1]),
                            aid(c[hmap["Competitor"]][1]) if not coach else "", (v[1] if coach else v[hmap["Competitor"]]), g("Goals"), g("Assists"), g("Penalties in Minutes (PIM)"),
                            g("+/-"), g("Saves"), g("Save %"), g("Shift #"), g("Shots-on-Goal"), g("TP"), ";".join(et), g("Shoot-out")] + P)))
                    continue
                if h[:2] == ["Time", "Athlete(s)"] and part:
                    kindname = {"Goals": "goal", "Goalkeepers": "goalkeeper", "Penalties": "penalty", "Shoot Outs": "shootout", "Penalty Shots": "penalty_shot"}[part]
                    for r in rows_of(val):
                        c = cells(r)
                        if len(c) < 5:
                            continue
                        ids = re.findall(r"/athletes/(\d+)", r)
                        names = re.findall(r'<a href="/athletes/\d+">(.*?)</a>', r, re.S)
                        names = [txt(x) for x in names]
                        t_ev.writedict(dict(zip(t_ev.header, b + [mid, mr["label"], kindname, c[0][0], ids[0] if ids else "", names[0] if names else "",
                            ";".join(ids[1:]), ";".join(names[1:]), c[3][0], c[4][0] if len(c) > 4 else ""] + P)))
            # fix: for goal rows c[3] is 'Result' (score) and c[4] the notes (EQ/PP1); for penalties c[3] is minutes, c[4] offence
        d2, _ = parse_dt(dtxt, yr) if dtxt else ("", "")
        t_match.writedict(dict(zip(t_match.header, [yr, eid, ev, mr["rnd"], mr["grp"], mr["label"], mr["mid"], mr["date"], mr["time"], mr["home"],
            mr["hnoc"], mr["hs"], mr["away"], mr["anoc"], mr["asc"], mr["sc"], ps_h, ps_a, venue, dtxt] + mr["P"])))
    for w in W.values():
        w.close()
    print("match pages parsed:", n_pages, "of", len(match_rows))


if __name__ == "__main__":
    main()
