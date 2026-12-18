"""Offline: stats.swehockey.se pages (Svenska Ishockeyförbundet official statistics; source_type=original) in raw/ -> data/ tables:
  shl_games              one row per game: header of /Game/Events/<id> (teams, date/time, series, venue, final score, period scores, spectators,
                         shots / saves / PIM / PP per team with the per-period breakdown text as shown) + season/series from data/shl_games_index.jsonl
  shl_events             one row per action on /Game/Events/<id> (period label, game clock, event text, team, player, assists, extra text, +/- participants)
  shl_goalkeeper_summary goalkeeper summary block of /Game/Events/<id>
  shl_lineups            one row per player on /Game/LineUps/<id> (line label, row/slot as laid out, red marker as on page, extra players, coaches, officials)
  shl_player_stats       season scoring leaders per series (/Players/Statistics/ScoringLeaders/<series>)
  shl_goalie_stats       season goalie table per series (/Players/Statistics/LeadingGoaliesSVS/<series>)
Text values as shown (Swedish decimal commas kept). No derived fields. Games dated after 2026-12-09 are dropped.
Run: python3 -I scripts/extract_shl.py"""
import gzip, html as H, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
PRE = "stats.swehockey.se_"
PROV = ["source_type", "source_url", "retrieved_at"]


def prov(fn):
    url, ts = REC.get("raw/" + fn, ("", ""))
    return ["original", url, ts]


def read(fn):
    with gzip.open(os.path.join(RAW, fn), "rt", encoding="utf-8", errors="replace") as f:
        t = f.read()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    return t


def txt(x):
    x = re.sub(r"<br\s*/?>", " | ", x)
    x = re.sub(r"<[^>]+>", " ", x)
    x = H.unescape(x)
    return re.sub(r"\s+", " ", x).strip().strip("|").strip()


# The v1 crawl (before the 10 Dec fix noted in crawl_shl.py) stored the Play Out series 13348 / 14296 / 15791 / 17556 under the name "SHL";
# their own pages are titled "Play Out SHL", so the series name is corrected here by series id (series_label keeps the page text).
PLAYOUT_FIX = {13348: "Play Out SHL", 14296: "Play Out SHL", 15791: "Play Out SHL", 17556: "Play Out SHL"}
idx = {}
for l in open(os.path.join(DATA, "shl_games_index.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    r["series"] = PLAYOUT_FIX.get(r["series_id"], r["series"])
    idx[r["game_id"]] = r
series_season = {}
for r in idx.values():
    series_season[r["series_id"]] = (r["season"], r["series"])

# ---------------- game header
STAT_ROW = re.compile(r"<td class=\"tdOdd ?\">\s*(Shots|Saves|PIM|PP)\s*</td><td class=\"tdOdd ?\"><strong>([^<]*)</strong></td><td class=\"tdOdd\s*leftPad\">\s*([^<]*)</td>")


def header(t):
    h = {}
    m = re.search(r"<th class=\"tdTitle\" colspan=\"7\"[^>]*><h2>(.*?)</h2>", t, re.S)
    h["title"] = txt(m.group(1)) if m else ""
    subs = re.findall(r"<td class=\"tdSubTitle\"[^>]*><h3[^>]*>(.*?)</h3></td>", t, re.S)
    h["date_time"], h["series_label"], h["venue"] = (txt(subs[0]), txt(subs[1]), txt(subs[2])) if len(subs) >= 3 else ("", "", "")
    m = re.search(r"<td class=\"tdInfoArea\"[^>]*>(.*?)</td>", t, re.S)
    info = m.group(1) if m else ""
    divs = [txt(d) for d in re.findall(r"<div[^>]*>(.*?)</div>", info, re.S)]
    h["score"] = divs[0] if divs else ""
    h["period_scores"] = divs[1].strip("() ") if len(divs) > 1 else ""
    h["status"] = divs[2] if len(divs) > 2 else ""
    sp = [d for d in divs if d.startswith("Spectators")]
    h["spectators"] = sp[0].split(":", 1)[1].strip() if sp else ""
    # stats: first table only (before the Actions / Line Up section)
    top = t.split("Last update", 1)[0]
    stats = collections.defaultdict(list)
    for k, v, br in STAT_ROW.findall(top):
        stats[k].append((v.strip(), br.strip().strip("()")))
    pp = re.findall(r"<td class=\"tdOdd ?\">\s*PP\s*</td><td class=\"tdOdd ?\"><strong>([^<]*)</strong></td><td class=\"tdOdd\s*leftPad\">\s*([^<]*)</td>", top)
    stats["PP"] = [(a.strip(), b.strip().strip("()")) for a, b in pp]
    pct = re.findall(r"<td class=\"tdOddSlimPrc\" colspan=\"2\">\s*([^<]*?)\s*</td>", top)
    for side, i in (("home", 0), ("away", 1)):
        for k in ("Shots", "Saves", "PIM", "PP"):
            v = stats[k][i] if len(stats[k]) > i else ("", "")
            h[f"{side}_{k.lower()}"] = v[0]
            h[f"{side}_{k.lower()}_{'pp_time' if k == 'PP' else 'by_period'}"] = v[1]
    # percentage rows: order home shots%, away shots%, home saves%, away saves%
    h["home_shots_pct"], h["away_shots_pct"], h["home_saves_pct"], h["away_saves_pct"] = (pct + ["", "", "", ""])[:4]
    m = re.search(r"Last update:\s*([0-9:\- ]+)", t)
    h["last_update"] = m.group(1).strip() if m else ""
    return h


GH = ["game_id", "season", "series", "series_id", "title", "home_team", "away_team", "date_time", "date", "series_label", "venue", "score",
      "home_goals", "away_goals", "period_scores", "status", "spectators"]
for side in ("home", "away"):
    GH += [f"{side}_shots", f"{side}_shots_by_period", f"{side}_saves", f"{side}_saves_by_period", f"{side}_pim", f"{side}_pim_by_period",
           f"{side}_pp", f"{side}_pp_pp_time"]
GH += ["home_shots_pct", "away_shots_pct", "home_saves_pct", "away_saves_pct", "last_update", "has_lineups_page"] + PROV
EH = ["game_id", "season", "series", "seq", "period_label", "time", "event", "team", "player", "player_tournament_goals", "assist1",
      "assist1_tournament_assists", "assist2", "assist2_tournament_assists", "extra", "pos_participants", "neg_participants"] + PROV
KH = ["game_id", "season", "series", "team", "goalkeeper", "save_pct", "saves_shots"] + PROV

wg, we, wk = TableWriter(DATA, "shl_games", GH), TableWriter(DATA, "shl_events", EH), TableWriter(DATA, "shl_goalkeeper_summary", KH)
games = {}
ev_goals = collections.Counter()
for fn in sorted(glob.glob(os.path.join(RAW, PRE + "Game_Events_*.gz"))):
    fn = os.path.basename(fn)
    gid = re.search(r"_(\d+)\.gz$", fn).group(1)
    t = read(fn)
    h = header(t)
    date = h["date_time"][:10]
    if date > CUTOFF:
        continue
    ix = idx.get(gid, {})
    teams = h["title"].split(" - ", 1) if " - " in h["title"] else [h["title"], ""]
    sc = re.match(r"(\d+)\s*-\s*(\d+)", h["score"])
    pv = prov(fn)
    row = dict(h, game_id=gid, season=ix.get("season", ""), series=ix.get("series", ""), series_id=ix.get("series_id", ""), home_team=teams[0],
               away_team=teams[1], date=date, home_goals=sc.group(1) if sc else "", away_goals=sc.group(2) if sc else "",
               has_lineups_page=os.path.exists(os.path.join(RAW, f"{PRE}Game_LineUps_{gid}.gz")))
    wg.write([row.get(k, "") for k in GH[:-3]] + pv)
    games[gid] = row
    # actions
    body = t.split("<h2>Actions</h2>", 1)[1] if "<h2>Actions</h2>" in t else ""
    label = ""
    seq = 0
    for tr in re.split(r"<tr>", body)[1:]:
        m = re.search(r"<th class=\"tdSubTitle\"[^>]*><h3>(.*?)</h3>", tr, re.S)
        if m:
            label = txt(m.group(1))
            continue
        cells = re.split(r"<td\b[^>]*?(?:/>|>)", tr)[1:]
        if not cells:
            continue
        raw = cells
        c = [txt(x) for x in cells]
        if label == "Goalkeeper Summary":
            if len(c) >= 5:
                m2 = re.match(r"([\d,\.]+%)\s*(\(.*\))?", c[4])
                wk.write([gid, row["season"], row["series"], c[2], c[3], m2.group(1) if m2 else c[4], (m2.group(2) or "").strip("()") if m2 else ""] + pv)
            continue
        if len(c) < 4:
            continue
        seq += 1
        pc = raw[3]
        pm = re.match(r"\s*([^<]*)", pc)
        player = txt(pm.group(1)) if pm else ""
        tg = re.search(r"Total goals scored in tournament[^>]*>\s*\((\d+)\)", pc)
        ass = re.findall(r"title=\"[^\"]*?Assists in tournament:\s*(\d+)\">(.*?)</div>", pc, re.S)
        extra = c[4] if len(c) > 4 else ""
        pos = neg = ""
        mm = re.search(r"Pos\. Part\.:(.*?)(?:\||$)", extra)
        if mm:
            pos = re.sub(r"\s*,\s*", ",", mm.group(1).strip())
        mm = re.search(r"Neg\. Part\.:(.*)$", extra)
        if mm:
            neg = re.sub(r"\s*,\s*", ",", mm.group(1).strip())
        if pos or neg:
            extra = ""
        we.write([gid, row["season"], row["series"], seq, label, c[0], c[1], c[2], player, tg.group(1) if tg else "",
                  txt(ass[0][1]) if len(ass) > 0 else "", ass[0][0] if len(ass) > 0 else "", txt(ass[1][1]) if len(ass) > 1 else "",
                  ass[1][0] if len(ass) > 1 else "", extra, pos, neg] + pv)
        if re.match(r"\d+-\d+ \(", c[1]) and "shots" not in label.lower():
            ev_goals[(gid, c[2])] += 1
for w in (wg, we, wk):
    w.close()

# ---------------- lineups
LH = ["game_id", "season", "series", "team_section", "referees", "linesmen", "group", "row_in_group", "slot_in_row", "slots_in_row", "player",
      "class_red", "head_coach", "assistant_coach"] + PROV
wl = TableWriter(DATA, "shl_lineups", LH)
lu_games = 0
for fn in sorted(glob.glob(os.path.join(RAW, PRE + "Game_LineUps_*.gz"))):
    fn = os.path.basename(fn)
    gid = re.search(r"_(\d+)\.gz$", fn).group(1)
    if gid not in games:
        continue
    t = read(fn)
    pv = prov(fn)
    g = games[gid]
    ref = re.search(r"<strong>Referee\(s\)</strong></td><td[^>]*>(.*?)</td>", t, re.S)
    lin = re.search(r"<strong>Linesmen</strong></td><td[^>]*>(.*?)</td>", t, re.S)
    ref, lin = (txt(ref.group(1)) if ref else ""), (txt(lin.group(1)) if lin else "")
    body = t.split("<h2>Line Up</h2>", 1)[1] if "<h2>Line Up</h2>" in t else ""
    sections = re.split(r"<th class=\"tdSubTitle\"[^>]*><h3>", body)[1:]
    lu_games += 1
    for sec in sections:
        team = txt(sec.split("</h3>", 1)[0])
        hc = re.findall(r"<strong>\s*Head Coach:\s*</strong>(.*?)</td>", sec, re.S)
        ac = re.findall(r"<strong>\s*Assistant Coach:\s*</strong>(.*?)</td>", sec, re.S)
        hc = "; ".join(txt(x) for x in hc)
        ac = "; ".join(txt(x) for x in ac)
        group, rowi = "", 0
        for tr in re.split(r"<tr>", sec)[1:]:
            gm = re.search(r"<(?:th|td)[^>]*><strong>([^<:]+)</strong>", tr)
            if gm and "Coach" not in gm.group(1):
                group, rowi = gm.group(1).strip(), 0
            players = re.findall(r"<div class=\"lineUpPlayer( red)?\">(.*?)</div>", tr, re.S)
            slots = re.findall(r"<td colspan=\"[0-9]\" class=\"tdOdd\" style=\"text-align: (right|center|left)[^\"]*\"\s*(/>|>(.*?)</td>)", tr, re.S)
            if not players:
                if slots:
                    rowi += 1
                continue
            rowi += 1
            if slots:
                for si, (al, _, inner) in enumerate(slots, 1):
                    for red, p in re.findall(r"<div class=\"lineUpPlayer( red)?\">(.*?)</div>", inner or "", re.S):
                        wl.write([gid, g["season"], g["series"], team, ref, lin, group, rowi, al, len(slots), txt(p), "TRUE" if red else "FALSE", hc, ac] + pv)
            else:
                for red, p in players:
                    wl.write([gid, g["season"], g["series"], team, ref, lin, group, rowi, "", "", txt(p), "TRUE" if red else "FALSE", hc, ac] + pv)
wl.close()


# ---------------- season player / goalie tables per series
def leader_table(kind, name):
    w = None
    for fn in sorted(glob.glob(os.path.join(RAW, PRE + f"Players_Statistics_{kind}_*.gz"))):
        fn = os.path.basename(fn)
        sid = int(re.search(r"_(\d+)\.gz$", fn).group(1))
        t = read(fn)
        h1 = re.search(r"<h1>(.*?)</h1>", t, re.S)
        season, series = series_season.get(sid, ("", ""))
        lu = re.search(r"Last update:\s*([0-9:\- ]+)", t)
        body = t.split("RefreshContent", 1)[-1]
        hdr = [txt(x) for x in re.findall(r"<th class=\"tdHeader[^\"]*\">(.*?)</th>", body, re.S)]
        if w is None:
            cols = [re.sub(r"[^a-z0-9]+", "_", x.lower().replace("%", "_pct").replace("+/-", "plus_minus")).strip("_") for x in hdr]
            w = TableWriter(DATA, name, ["series_id", "series_page_title", "season", "series", "last_update"] + cols + ["team_name"] + PROV)
            ncol = len(cols)
        for tr in re.split(r"<tr>", body)[1:]:
            cells = re.findall(r"<td class=\"td(?:Odd|Normal)[^\"]*\"[^>]*>(.*?)</td>", tr, re.S)
            if len(cells) != ncol:
                continue
            tn = re.search(r"<span title=\"([^\"]*)\"", cells[3])
            w.write([sid, txt(h1.group(1)) if h1 else "", season, series, lu.group(1).strip() if lu else ""] + [txt(x) for x in cells]
                    + [H.unescape(tn.group(1)) if tn else ""] + prov(fn))
    w.close()
    return w


leader_table("ScoringLeaders", "shl_player_stats")
leader_table("LeadingGoaliesSVS", "shl_goalie_stats")

# ---------------- checks
sched = collections.Counter()
for fn in glob.glob(os.path.join(RAW, PRE + "ScheduleAndResults_Schedule_*.gz")):
    sid = int(re.search(r"_(\d+)\.gz$", fn).group(1))
    t = read(os.path.basename(fn))
    rows = re.findall(r"<tr>(.*?)</tr>", t, re.S)
    ids = set(re.findall(r"/Game/Events/(\d+)", t))
    sched[series_season.get(sid, (sid, ""))] += len(ids)
have = collections.Counter((g["season"], g["series"]) for g in games.values())
print("CHECK games per season/series (tabled vs ids on schedule page):")
for k in sorted(set(sched) | set(have), key=str):
    print("   ", k, have.get(k, 0), sched.get(k, 0))
mis = []
for gid, g in games.items():
    if not g["home_goals"]:
        continue
    hc = [k for k in ev_goals if k[0] == gid]
print("CHECK games without final score:", sum(1 for g in games.values() if not g["home_goals"]))
# goal events per game vs final score (shoot-out winner goal counts +1 in final score)
tot_ev = collections.Counter()
for (gid, team), n in ev_goals.items():
    tot_ev[gid] += n
diff = [(gid, tot_ev[gid], int(g["home_goals"]) + int(g["away_goals"])) for gid, g in games.items() if g["home_goals"] and tot_ev[gid] != int(g["home_goals"]) + int(g["away_goals"])]
print(f"CHECK goal actions vs final score total: {len(games) - len(diff)} equal, {len(diff)} differ (sample {diff[:5]})")
psum = []
for gid, g in games.items():
    ps = re.findall(r"(\d+)-(\d+)", g["period_scores"])
    if ps and g["home_goals"]:
        if (sum(int(a) for a, b in ps), sum(int(b) for a, b in ps)) != (int(g["home_goals"]), int(g["away_goals"])):
            psum.append(gid)
print("CHECK period-score sums != final score:", len(psum), "(expected for shoot-out games, where the final adds the winner goal)", psum[:5])
print("CHECK lineup pages tabled:", lu_games)
