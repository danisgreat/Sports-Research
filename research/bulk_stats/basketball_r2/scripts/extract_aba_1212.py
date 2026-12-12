"""Offline extractor: ABA League (www.aba-liga.com, source_type=original) match Overview pages in raw/aba_1212 (dl_aba_1212.py).
The page's server-rendered boxscore tables are parsed as text/HTML only (nothing executed). Values as printed (percent columns are the source's printed
percentages and are kept with the suffix _pct_printed; 'val' = the site's printed 'Val - rank Value'). No computed columns.
Tables (data/): aba_games, aba_player_box, aba_team_box. Games dated after 2026-12-09 are dropped.
Run: python3 -I scripts/extract_aba_1212.py"""
import glob, gzip, html, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWD = os.path.join(ROOT, "raw", "aba_1212"); DATA = os.path.join(ROOT, "data")
REC = load_receipts(RAWD)
def txt(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
def cells(row): return re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
def rows(tbl): return re.findall(r"<tr[^>]*>(.*?)</tr>", tbl, re.S)
STAT = ["min", "pts", "fg_pct_printed", "fg2_made", "fg2_att", "fg2_pct_printed", "fg3_made", "fg3_att", "fg3_pct_printed", "ft_made", "ft_att", "ft_pct_printed",
        "reb_def", "reb_off", "reb_tot", "assists", "steals", "turnovers", "blocks_favour", "blocks_against", "fouls_committed", "fouls_received",
        "pts_paint", "pts_second_chance", "pts_fast_break", "plus_minus", "val"]
PROV = ["source_file", "source_url", "retrieved_at", "source_type"]
GH = ["match_id", "season_code", "competition_code", "season_label", "round_text", "game_date", "game_time_cet", "attendance", "venue", "home_team", "home_city", "home_team_id", "home_score",
      "away_team", "away_city", "away_team_id", "away_score", "q_scores_home_away", "commissioner", "referees"] + PROV
PH = ["match_id", "season_code", "competition_code", "season_label", "game_date", "side", "team_name", "team_id", "player_id", "player_name", "shirt_number", "is_starter", "dnp"] + STAT + PROV
TH = ["match_id", "season_code", "competition_code", "season_label", "game_date", "side", "team_name", "row_kind"] + STAT + PROV
wg, wp, wt = TableWriter(DATA, "aba_games", GH), TableWriter(DATA, "aba_player_box", PH), TableWriter(DATA, "aba_team_box", TH)
checks = collections.Counter(); bad = []
for p in sorted(glob.glob(os.path.join(RAWD, "www.aba-liga.com_match_*_Overview.gz"))):
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]
    m = re.search(r"/match/(\d+)/(\d+)/(\d+)/Overview", url)
    mid, sc, cc = m.groups()
    t = gzip.open(p).read().decode("utf-8", "replace")
    info = re.search(r'id="basic_match_info".*?<span class="roundNumber">(.*?)</span>.*?dateAndVenue_container">(.*?)</div>', t, re.S)
    sm = re.search(r'<td class="gameScore">\s*(\d+)\s*:\s*(\d+)\s*</td>', t)
    if not info or not sm: checks["no_result_page"] += 1; continue
    rd = txt(info.group(1)); dv = info.group(2)
    dm = re.search(r"(\d{2})\.(\d{2})\.(\d{4})(?: (\d{2}:\d{2}))?", dv)
    date = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}" if dm else ""
    if date > CUTOFF: checks["after_cutoff"] += 1; continue
    att = re.search(r"fa-users\"></i>\s*(\d+)", dv); ven = re.search(r"Venue:\s*(.*)", txt(dv))
    clubs = re.findall(r'<span class="club"><a href="/team/(\d+)/[^"]*">(.*?)</a></span>\s*<span class="city">(.*?)</span>', t, re.S)
    if len(clubs) < 2: checks["no_clubs"] += 1; continue
    (hid, hn, hc), (aid, an, ac) = clubs[0], clubs[1]
    qt = re.search(r'id="match_cetrtine_rezultat".*?</table>', t, re.S)
    qs = " | ".join(re.sub(r"\s+", "", c) for c in cells(rows(qt.group(0))[1])) if qt and len(rows(qt.group(0))) > 1 else ""
    comm = re.search(r"Commissioner:\s*(.*?)\s*(?:Referees:|$)", txt(t[t.find("Commissioner:"):t.find("Commissioner:") + 600]) if "Commissioner:" in t else "")
    refs = re.search(r"Referees:\s*(.*?)\s+Match Preview", txt(t[t.find("Referees:"):t.find("Referees:") + 800]) if "Referees:" in t else "")
    season_label = re.search(r"Season (\d{4}/\d{2})", rd)
    hs, as_ = int(sm.group(1)), int(sm.group(2))
    wg.write([mid, sc, cc, season_label.group(1) if season_label else "", rd, date, dm.group(4) if dm and dm.group(4) else "", att.group(1) if att else "", ven.group(1).strip() if ven else "",
              html.unescape(hn), html.unescape(hc), hid, hs, html.unescape(an), html.unescape(ac), aid, as_, qs, comm.group(1) if comm else "", refs.group(1) if refs else ""] +
             [os.path.basename(p), url, ts, "original"])
    checks["games"] += 1
    prov = [os.path.basename(p), url, ts, "original"]
    sl = season_label.group(1) if season_label else ""
    # player tables: the two match_boxscore_team_table, home first (same order as the clubs)
    tbls = re.findall(r'<table[^>]*match_boxscore_team_table[^>]*>.*?</table>', t, re.S)
    for side, tb, (tid, tn, _), score in zip(("home", "away"), tbls[:2], (clubs[0], clubs[1]), (hs, as_)):
        psum = 0; n = 0
        for r in rows(tb):
            cs = cells(r)
            if len(cs) < 3 or not re.search(r"/player/(\d+)/", cs[1]): continue
            pid = re.search(r"/player/(\d+)/", cs[1]).group(1)
            star = 1 if "*" in re.sub(r"<[^>]+>", "", cs[1]) else 0
            vals = [txt(c) for c in cs[2:]]
            dnp = 1 if len(vals) < len(STAT) else 0
            vals = vals + [""] * (len(STAT) - len(vals)) if dnp else vals[:len(STAT)]
            wp.write([mid, sc, cc, sl, date, side, html.unescape(tn), tid, pid, txt(re.sub(r"\*", "", cs[1])), txt(cs[0]), star, dnp] + vals + prov); n += 1
            if not dnp and vals[1].isdigit(): psum += int(vals[1])
        checks["sides"] += 1
        if psum == score: checks["players_sum_eq_final"] += 1
        else: bad.append((mid, sc, cc, side, psum, score))
    ct = re.search(r'<table[^>]*match_boxscore_teams_compare_table[^>]*>.*?</table>', t, re.S)
    if ct:
        k = 0
        for r in rows(ct.group(0)):
            cs = [txt(c) for c in cells(r)]
            if len(cs) >= 20 and re.match(r"\d+:\d{2}$", cs[1]) and not cs[0].isdigit():
                vals = (cs[1:] + [""] * len(STAT))[:len(STAT)]
                wt.write([mid, sc, cc, sl, date, ("home", "away")[k] if k < 2 else "", html.unescape(cs[0]), "total"] + vals + prov); k += 1
for w in (wg, wp, wt): w.close()
print(dict(checks)); print("discrepancies (kept as recorded):", len(bad), bad[:8])
