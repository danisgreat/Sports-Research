#!/usr/bin/env python3
"""Flat raw-extract tables from the saved superleague.co.uk match-centre report pages (source_type=original).
Reads only files already on disk (no network) under official_1210/ (raw/ + RECEIPTS.csv), written by
scripts/fetch_superleague.py. Values are kept as the page shows them ("-" in the player table stays "-").
NOT parsed: the "Live Stats"/"Key Stats" team panel (a live widget that shows zeros on saved pages) and anything
from fan-prediction / predictor / fantasy widgets or links.
Writes data/superleague_{matches,lineups,events,player_stats}.csv[.gz]. Re-runnable.
Run: python3 -I scripts/extract_superleague.py"""
import os, re, csv, gzip, glob, html, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "official_1210")
OUT = os.path.join(ROOT, "data")
SEASONS = {2026: 565, 2025: 528, 2024: 485, 2023: 445, 2022: 405, 2021: 354}
STAT_NAMES = {"T": "tries", "TA": "try_assists", "TK": "tackles", "MT": "marker_tackles", "MI": "missed_tackles",
              "TB": "tackle_busts", "AT": "attacking_kicks", "C": "carries", "M": "metres", "AG": "av_gain",
              "CB": "clean_breaks", "DR": "runs_from_dummy_half", "E": "errors", "FT": "forty_twenty", "G": "goals",
              "MG": "missed_goals", "OF": "offloads", "P": "penalties", "DG": "drop_goals",
              "KGP": "kicks_in_general_play", "YC": "yellow_cards", "RC": "red_cards"}


def write_table(name, cols, rows):
    for old in glob.glob(os.path.join(OUT, name + ".csv*")) + glob.glob(os.path.join(OUT, name + "_part*.csv*")):
        os.remove(old)
    plain = os.path.join(OUT, name + ".csv")
    with open(plain, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if r.get(c) is None else r.get(c) for c in cols])
    if os.path.getsize(plain) <= 3_000_000:
        return plain
    with open(plain, "rb") as fi, gzip.open(plain + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(plain)
    assert os.path.getsize(plain + ".gz") < 90_000_000
    return plain + ".gz"


# receipts: url -> (raw_path, retrieved_at), last 200 wins
REC = {}
with open(os.path.join(SRC, "RECEIPTS.csv"), newline="") as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200" and r["raw_path"]:
            REC[r["url"]] = (r["raw_path"], r["retrieved_at"])
S = "https://www.superleague.co.uk"


def read(url):
    if url not in REC:
        return None
    p = os.path.join(SRC, REC[url][0])
    if not os.path.exists(p):
        return None
    return gzip.open(p).read().decode("utf8", "ignore")


def txt(x):
    x = re.sub(r"<br\s*/?>", "\n", x or "")
    x = html.unescape(re.sub(r"<[^>]+>", "", x))
    return "\n".join(re.sub(r"\s+", " ", l).strip() for l in x.split("\n")).strip()


def img_id(s):
    m = re.search(r'cloudfront\.net/images/(\d+)\.png', s or "")
    return m.group(1) if m else ""


# ---- match lists (season page + week pages, as the downloader built them)
listed, list_missing = {}, []
for y, sid in SEASONS.items():
    t = read(f"{S}/match-centre?compId=1&seasonId={sid}&teamId=&filter=matches&cat=men")
    if t is None:
        list_missing.append((y, "season page"))
        continue
    rs = set(re.findall(r'href="/match-centre/report/(\d+)"', t))
    for w in re.findall(r'data-week="(\d+)"', t):
        tw = read(f"{S}/match-centre?week={w}&cat=men&compId=1&seasonId={sid}")
        if tw is None:
            list_missing.append((y, f"week {w}"))
            continue
        rs |= set(re.findall(r'href="/match-centre/report/(\d+)"', tw))
    for r in rs:
        listed.setdefault(r, y)

# ---- reports
report_urls = sorted((u for u in REC if re.fullmatch(re.escape(S) + r"/match-centre/report/\d+", u)),
                     key=lambda u: int(u.rsplit("/", 1)[1]))
matches, lineups, events, pstats, problems = [], [], [], [], []
for url in report_urls:
    rid = url.rsplit("/", 1)[1]
    raw_path, ret = REC[url]
    t = read(url)
    prov = {"source_url": url, "source_file": "official_1210/" + raw_path, "retrieved_at": ret}
    hs = t.find("<!-- start match report header"); he = t.find("<!-- end match report header")
    head = t[hs:he]
    comp = re.search(r'<h3 class="competition[^"]*">(.*?)</h3>', head, re.S)
    comp_t = txt(comp.group(1)) if comp else ""
    rd = re.search(r"RD:\s*(.*)$", comp_t, re.S)
    det = re.search(r'<p class="detail d-block text-center">(.*?)</p>', head, re.S)
    det_t = html.unescape(re.sub(r"\s+", " ", det.group(1))).replace("\xa0", " ").strip() if det else ""
    dparts = [x.strip() for x in det_t.split("|")]
    date_text = dparts[0] if dparts else ""
    time_text = dparts[1] if len(dparts) > 1 else ""
    try:
        date_iso = dt.datetime.strptime(re.sub(r"(\d+)(st|nd|rd|th)", r"\1", date_text), "%a %d %b %Y").date().isoformat()
    except ValueError:
        date_iso = ""
    badges = re.findall(r'class="teambadge[^"]*"[^>]*src="[^"]*/(\d+)_full\.png"', head) or \
        re.findall(r'src="[^"]*/(\d+)_full\.png"[^>]*class="teambadge', head)
    scores = re.findall(r'<p class="score">([^<]*)</p>', head)
    status = re.search(r'<p class="full-time">([^<]*)</p>', head)
    ht = re.search(r'<p class="half-time">(.*?)</p>', head, re.S)
    venue = re.search(r'<p class="venue[^"]*">(.*?)</p>', head, re.S)
    hname = re.search(r'<h2 class="home[^"]*">(.*?)</h2>', head, re.S)
    aname = re.search(r'<h2 class="[^"]*away[^"]*">(.*?)</h2>', head, re.S)
    scorers = {}
    for blk in re.findall(r'<p class="score-type p-2">(.*?)</p>\s*</div>\s*<div class="col-6 text-end pr-2">(.*?)</div>\s*'
                          r'<div class="col-6 text-left pl-2">(.*?)</div>', head, re.S):
        kind = txt(blk[0])
        scorers[kind] = ("; ".join(x for x in txt(blk[1]).split("\n") if x),
                         "; ".join(x for x in txt(blk[2]).split("\n") if x))
    season = listed.get(rid) or (int(date_iso[:4]) if date_iso else "")
    m = {"report_id": rid, "season": season, "in_match_list": int(rid in listed), "competition": re.sub(r"\s+", " ", comp_t.split("RD:")[0]).strip(),
         "round": rd.group(1).strip() if rd else "", "date_text": date_text, "date": date_iso, "kickoff_local": time_text,
         "home_team_badge_id": badges[0] if badges else "", "away_team_badge_id": badges[1] if len(badges) > 1 else "",
         "home_team": txt(hname.group(1)) if hname else "", "away_team": txt(aname.group(1)) if aname else "",
         "home_score": scores[0] if scores else "", "away_score": scores[1] if len(scores) > 1 else "",
         "status": status.group(1).strip() if status else "",
         "half_time_score": txt(ht.group(1)).replace("Half Time", "").strip() if ht else "",
         "venue": txt(venue.group(1)) if venue else "",
         "home_try_scorers": scorers.get("Tries", ("", ""))[0], "away_try_scorers": scorers.get("Tries", ("", ""))[1],
         "home_goal_kickers": scorers.get("Goals", ("", ""))[0], "away_goal_kickers": scorers.get("Goals", ("", ""))[1],
         "home_drop_goals": scorers.get("D.G.", ("", ""))[0], "away_drop_goals": scorers.get("D.G.", ("", ""))[1]}
    m.update(prov)
    if set(scorers) - {"Tries", "Goals", "D.G."}:
        problems.append((rid, "unknown scorer block", sorted(scorers)))
    # line-ups
    ls, le = t.find("<!-- start lineup"), t.find("<!-- end lineup")
    lu = t[ls:le]
    nlu = {}
    for side in ("home", "away"):
        a = re.search(r'<div class="col-6 col-sm-6 col-md-6 %s">(.*?)</ul>' % side, lu, re.S)
        items = re.findall(r"<li[^>]*>(.*?)</li>", a.group(1), re.S) if a else []
        nlu[side] = len(items)
        for i, li in enumerate(items, 1):
            pos = re.search(r'<div class="position">\s*<p[^>]*><span>(.*?)</span></p>\s*<h3[^>]*>(.*?)</h3>', li, re.S)
            nm = re.search(r'<p class="player-name[^"]*">(.*?)<br\s*/?>\s*<span>(.*?)</span>', li, re.S)
            lineups.append(dict({"report_id": rid, "season": season, "side": side,
                                 "team": m["home_team"] if side == "home" else m["away_team"], "list_order": i,
                                 "position": txt(pos.group(1)) if pos else "", "shirt_number": txt(pos.group(2)) if pos else "",
                                 "first_name": txt(nm.group(1)) if nm else "", "last_name": txt(nm.group(2)) if nm else "",
                                 "player_image_id": img_id(li)}, **prov))
    # events: only the "Events" tab pane (the Live Stats pane reuses the same comment marker and is skipped)
    cs = t.find('id="commentary" role="tabpanel"')
    ce = t.find('id="player-stats" role="tabpanel"')
    com = t[cs:ce] if cs >= 0 else ""
    blocks = com.split('<div class="row hold')[1:]
    n_ev = len(blocks)
    for i, blk in enumerate(reversed(blocks), 1):  # page lists newest first; event_seq 1 = first on the clock
        mins = re.search(r"<span>([^<]*)</span>\s*mins", blk)
        badge = re.search(r'badge mb-2 badge-\w+">([^<]*)<', blk)
        sc = re.findall(r'<p class="d-block score"><span>([^<]*)</span>([^<]*)</p>', blk)
        d = re.search(r'<p class="py-3">(.*?)</p>', blk, re.S)
        detail = txt(d.group(1)) if d else ""
        lines = detail.split("\n")
        mt = re.match(r"(.*?) for (.*?)(?: by\b\s*(.*))?$", lines[0])
        player, suffix = "", ""
        if mt and mt.group(3):
            player = mt.group(3).strip()
        if len(lines) > 1:
            ms = re.match(r"(.*?)\s+(ON|OFF|Sin Bin|Sent Off)$", lines[1])
            player, suffix = (ms.group(1), ms.group(2)) if ms else (lines[1], "")
        events.append(dict({"report_id": rid, "season": season, "event_seq": i, "minute": mins.group(1) if mins else "",
                            "event_label": badge.group(1).strip() if badge else "",
                            "home_score_after": sc[0][0] if sc else "", "home_team": sc[0][1].strip() if sc else "",
                            "away_score_after": sc[1][0] if len(sc) > 1 else "", "away_team": sc[1][1].strip() if len(sc) > 1 else "",
                            "detail_text": detail.replace("\n", " | "),
                            "detail_action": mt.group(1) if mt else lines[0],
                            "detail_team": (mt.group(2) if mt else "").strip(), "detail_player": player,
                            "detail_suffix": suffix, "head_shot_image_id": img_id(blk)}, **prov))
    # player stats (home and away tabs)
    ps = t[ce:t.find("<!-- end match overview", ce)] if ce >= 0 else ""
    nps = {}
    for side in ("home", "away"):
        tb = re.search(r'<table class="table table-striped table-sm %s-team">(.*?)</table>' % side, ps, re.S)
        if not tb:
            nps[side] = 0
            continue
        hdr = [txt(x) for x in re.findall(r'<th class="text-center">(.*?)</th>', tb.group(1), re.S)]
        rows = re.findall(r"<tr>(.*?)</tr>", tb.group(1).split("<tbody>", 1)[-1], re.S)
        nps[side] = len(rows)
        for i, tr in enumerate(rows, 1):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            nm = txt(tds[1]).split("\n") if len(tds) > 1 else ["", ""]
            vals = [txt(x) for x in tds[2:]]
            if len(vals) != len(hdr):
                problems.append((rid, f"{side} stats row {i}: {len(vals)} values vs {len(hdr)} headers"))
            r = {"report_id": rid, "season": season, "side": side,
                 "team": m["home_team"] if side == "home" else m["away_team"], "row_order": i,
                 "first_name": nm[0] if nm else "", "last_name": nm[1] if len(nm) > 1 else "",
                 "player_image_id": img_id(tds[0]) if tds else ""}
            for h, v in zip(hdr, vals):
                r[STAT_NAMES.get(h, h.lower())] = v
            pstats.append(dict(r, **prov))
    m.update({"n_lineup_home": nlu.get("home", 0), "n_lineup_away": nlu.get("away", 0), "n_events": n_ev,
              "n_player_stats_home": nps.get("home", 0), "n_player_stats_away": nps.get("away", 0)})
    matches.append(m)

PROV = ["source_url", "source_file", "retrieved_at"]
mcols = ["report_id", "season", "in_match_list", "competition", "round", "date_text", "date", "kickoff_local",
         "home_team_badge_id", "home_team", "away_team_badge_id", "away_team", "home_score", "away_score", "status",
         "half_time_score", "venue", "home_try_scorers", "away_try_scorers", "home_goal_kickers", "away_goal_kickers",
         "home_drop_goals", "away_drop_goals", "n_lineup_home", "n_lineup_away", "n_events",
         "n_player_stats_home", "n_player_stats_away"] + PROV
lcols = ["report_id", "season", "side", "team", "list_order", "position", "shirt_number", "first_name", "last_name",
         "player_image_id"] + PROV
ecols = ["report_id", "season", "event_seq", "minute", "event_label", "home_team", "home_score_after", "away_team",
         "away_score_after", "detail_text", "detail_action", "detail_team", "detail_player", "detail_suffix",
         "head_shot_image_id"] + PROV
pcols = ["report_id", "season", "side", "team", "row_order", "first_name", "last_name", "player_image_id"] + \
    list(STAT_NAMES.values())
extra = sorted({k for r in pstats for k in r} - set(pcols) - set(PROV))
pcols += extra + PROV
for name, cols, rows in (("superleague_matches", mcols, matches), ("superleague_lineups", lcols, lineups),
                         ("superleague_events", ecols, events), ("superleague_player_stats", pcols, pstats)):
    out = write_table(name, cols, rows)
    print(name, len(rows), "rows ->", os.path.relpath(out, ROOT))

print("\nCHECKS")
from collections import Counter
lc = Counter(listed.values())
pc = Counter(m["season"] for m in matches)
for y in sorted(SEASONS):
    miss = sorted(r for r, s in listed.items() if s == y and not any(x["report_id"] == r for x in matches))
    print(y, "listed", lc.get(y, 0), "parsed", pc.get(y, 0), "listed but no saved page:", miss)
print("list pages missing:", list_missing)
print("pages not in any list:", [m["report_id"] for m in matches if not m["in_match_list"]])
print("no events:", [m["report_id"] for m in matches if not m["n_events"]])
print("no player stats (either side):", [m["report_id"] for m in matches if not (m["n_player_stats_home"] and m["n_player_stats_away"])])
print("lineup sizes:", Counter((m["n_lineup_home"], m["n_lineup_away"]) for m in matches))
print("no date:", [m["report_id"] for m in matches if not m["date"]])
print("no score:", [m["report_id"] for m in matches if not (m["home_score"] and m["away_score"])])
print("status values:", Counter(m["status"] for m in matches))
print("extra stat columns:", extra)
print("problems:", problems[:20], len(problems))
