"""Offline extractor: J. League Data Site (official) raw pages -> data/jleague_*_1212.csv.gz (matches, lineups, events).
Inputs: raw/jleague_1212 (list pages SFMS01/search?... and match pages SFMS02/?match_card_id=N, gzip) and its RECEIPTS.csv.
Rows with kick-off date > 2026-12-09 are dropped. Names are as printed (Japanese full-width spaces kept). source_type=original."""
import csv, glob, gzip, os, re, sys
from bs4 import BeautifulSoup
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
RAW = D + "/raw/jleague_1212"; CUT = "2026-12-09"
FRAME = {1: "J1", 2: "J2", 3: "J3", 11: "Levain Cup", 35: "J1 100 Year Vision League", 36: "J2/J3 100 Year Vision League", 12: "Championship",
         30: "Meiji Yasuda Championship", 13: "J1/J2 play-off", 28: "J1 entry play-off", 26: "J2/J3 play-off", 33: "J2 promotion play-off", 29: "J3/JFL play-off"}
rec = {}
for r in csv.DictReader(open(RAW + "/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] == "200" and r["raw_path"]: rec[r["url"]] = (r["raw_path"], r["retrieved_at"])
def txt(el): return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""
def opn(p): return gzip.open(os.path.join(D, p)).read().decode("utf-8", "replace")
# 1) list pages -> match_card_id context
ctx = {}
for url, (p, ra) in rec.items():
    m = re.search(r"competition_years=(\d+)&competition_frame_ids=(\d+)", url)
    if "SFMS01/search" not in url or not m: continue
    soup = BeautifulSoup(opn(p), "lxml")
    for tr in soup.select("table.search-table tbody tr"):
        a = tr.select_one("a[href*='SFMS02']")
        if not a: continue
        mid = re.search(r"match_card_id=(\d+)", a["href"]).group(1)
        td = [txt(x) for x in tr.find_all("td")]
        ctx[mid] = dict(list_year_param=m.group(1), frame_id=m.group(2), competition_name_en=FRAME.get(int(m.group(2)), ""), season_label=td[0], competition_ja=td[1],
                        round_ja=td[2], match_day_text=td[3], list_url=url, list_retrieved_at=ra)
def clock(s):
    m = re.match(r"\s*(\d+)'(?:\+(\d+))?", s or "")
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (None, None)
M, L, E = [], [], []
for url, (p, ra) in sorted(rec.items()):
    mm = re.search(r"SFMS02/\?match_card_id=(\d+)", url)
    if not mm: continue
    mid = mm.group(1); soup = BeautifulSoup(opn(p), "lxml")
    tl, tr_ = soup.select_one("#team-name-l"), soup.select_one("#team-name-r")
    if not tl: continue
    scores = [txt(x) for x in soup.select("td.score")]
    halves = [(txt(d.select_one("dd.left-area")), txt(d.select_one("dd.right-area"))) for d in soup.select(".score-board-main dl")]
    bottom = soup.select_one(".two-column-table-bottom")
    cells = [txt(x) for x in bottom.select("tbody td")] if bottom else []
    date = cells[0].replace("/", "-") if cells else ""
    if not date or date > CUT: continue
    refs = {txt(dl.select_one("dt")): txt(dl.select_one("dd")) for dl in bottom.select("dl")} if bottom else {}
    shots = {txt(dl.select_one("dt")): (txt(dl.select_one(".left-score")), txt(dl.select_one(".right-score"))) for dl in soup.select("dl.score-board-base")}
    home, away = txt(tl), txt(tr_)
    row = dict(match_card_id=mid, **ctx.get(mid, {}), title_ja=txt(soup.select_one("p.t-txt")), date=date, kickoff=cells[1] if len(cells) > 1 else "",
               home_team_ja=home, away_team_ja=away, home_goals=scores[0] if scores else "", away_goals=scores[1] if len(scores) > 1 else "",
               ht_home=halves[0][0] if halves else "", ht_away=halves[0][1] if halves else "", sh_home=shots.get("SH", ("", ""))[0], sh_away=shots.get("SH", ("", ""))[1],
               ck_home=shots.get("CK", ("", ""))[0], ck_away=shots.get("CK", ("", ""))[1], fk_home=shots.get("FK", ("", ""))[0], fk_away=shots.get("FK", ("", ""))[1],
               stadium=cells[2] if len(cells) > 2 else "", attendance=re.sub(r"[^\d]", "", cells[3]) if len(cells) > 3 else "", weather=cells[4] if len(cells) > 4 else "",
               temperature_c=cells[5] if len(cells) > 5 else "", humidity=cells[6] if len(cells) > 6 else "", referee=refs.get("主審", ""), assistant_referees=refs.get("副審", ""),
               fourth_official=refs.get("第4の審判員", ""), var_avar=refs.get("VAR／AVAR", ""),
               source_url=url, retrieved_at=ra, source_type="original", provider="J. League Data Site (J.LEAGUE)")
    # goals
    pk = soup.select_one(".score-board-pk")
    if pk:
        for side, cls in (("home", "left-area"), ("away", "right-area")):
            box = pk.select_one("td." + cls)
            for r in (box.select("tr") if box else []):
                c = [txt(x) for x in r.find_all("td")]
                if len(c) > 1 and "'" in c[0] and "'" not in c[1]: c = [c[1], c[0]]   # right-hand table prints minute first
                if c: E.append(dict(match_card_id=mid, date=date, side=side, event="goal", player_ja=c[0], minute_text=c[1] if len(c) > 1 else "", minute=clock(c[1] if len(c) > 1 else "")[0], stoppage=clock(c[1] if len(c) > 1 else "")[1],
                                    source_url=url, retrieved_at=ra, source_type="original"))
    coaches = {"home": "", "away": ""}
    for box in soup.select("div.two-column-table-box"):
        for side, sel in (("home", ".two-column-table-box-l"), ("away", ".two-column-table-box-r")):
            part = box.select_one(sel)
            if not part: continue
            h = part.select_one("h4"); head = txt(h) if h else ""
            rows = [[txt(td) for td in tr.find_all("td")] for tr in part.select(".two-column-table-base tr")]
            rows = [r for r in rows if r]
            if head in ("先発", "控え"):
                for r in rows:
                    L.append(dict(match_card_id=mid, date=date, side=side, team_ja=home if side == "home" else away, status="starter" if head == "先発" else "bench",
                                  position=r[0], shirt_number=r[1], player_ja=r[2], sub_in_minute="", sub_out_minute="", source_url=url, retrieved_at=ra, source_type="original"))
            elif head == "交代":
                out_name = None
                for r in rows:
                    mark = r[1] if len(r) > 1 else ""; name = r[2] if len(r) > 2 else ""; tm = r[3] if len(r) > 3 else ""
                    if "▽" in mark: out_name, out_t = name, tm
                    elif "▲" in mark and out_name is not None:
                        E.append(dict(match_card_id=mid, date=date, side=side, event="substitution", player_ja=name, related_player_ja=out_name, minute_text=out_t,
                                      minute=clock(out_t)[0], stoppage=clock(out_t)[1], source_url=url, retrieved_at=ra, source_type="original")); out_name = None
            elif head in ("警告", "退場"):
                for r in rows:
                    if len(r) > 2 and r[2]:
                        E.append(dict(match_card_id=mid, date=date, side=side, event="yellow_card" if head == "警告" else "red_card", player_ja=r[2], minute_text=r[3] if len(r) > 3 else "",
                                      minute=clock(r[3] if len(r) > 3 else "")[0], stoppage=clock(r[3] if len(r) > 3 else "")[1], source_url=url, retrieved_at=ra, source_type="original"))
            elif head == "監督":
                coaches[side] = " / ".join(r[2] for r in rows if len(r) > 2)
    row["home_manager_ja"], row["away_manager_ja"] = coaches["home"], coaches["away"]
    M.append(row)
# sub minutes into lineups
subs_in = {(e["match_card_id"], e["side"], e["player_ja"]): e["minute_text"] for e in E if e["event"] == "substitution"}
subs_out = {(e["match_card_id"], e["side"], e["related_player_ja"]): e["minute_text"] for e in E if e["event"] == "substitution"}
for l in L:
    k = (l["match_card_id"], l["side"], l["player_ja"]); l["sub_in_minute"] = subs_in.get(k, ""); l["sub_out_minute"] = subs_out.get(k, "")
def wr(name, rows):
    if not rows: print(name, 0); return
    cols = list(dict.fromkeys(k for r in rows for k in r))
    p = f"{D}/data/{name}.csv.gz"
    with gzip.open(p, "wt", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    print(name, len(rows), os.path.getsize(p))
wr("jleague_matches_1212", M); wr("jleague_lineups_1212", L); wr("jleague_events_1212", E)
