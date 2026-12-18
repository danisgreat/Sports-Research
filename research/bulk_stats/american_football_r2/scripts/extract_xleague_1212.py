"""X League (Japan) 2026 game pages (www.xleague.jp/score/<id>, raw/xleague_1212) -> xleague_games, xleague_scoring_plays, xleague_plays (play-by-play from the page's
'データ分析(試験中)' drive tables). Offline, re-runnable. Raw is parsed only (regex/json), never executed."""
import sys, os, csv, gzip, re, html, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import extract_common as ec
DATA = os.path.join(ROOT, "data"); RAW = os.path.join(ROOT, "raw", "xleague_1212")
def strip(x): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", "", x)))).strip()
G, S, P = [], [], []
for r in csv.DictReader(open(os.path.join(RAW, "RECEIPTS.csv"))):
    m = re.search(r"/score/([0-9A-Z]{26})$", r["url"])
    if not m or r["http_status"] != "200" or not r["raw_path"]: continue
    gid = m.group(1); t = gzip.open(os.path.join(ROOT, r["raw_path"])).read().decode("utf-8", "replace")
    tt = strip(t)
    hm = re.search(r"(\d{4}/\d{2}/\d{2})\([^)]\)\s*(.*?)\s*キックオフ\s*(\d{1,2}:\d{2})\s*(\S.*?)\s*XLEAGUE LIVE", tt)
    date, series, ko, venue = (hm.groups() if hm else ("", "", "", ""))
    d = date.replace("/", "-")
    if not d or d > ec.CUTOFF: continue
    nm = re.search(r'homeTeamId\\":\\"(\w+)\\",\\"homeTeamName\\":\\"([^"\\]+)\\".*?visitorTeamId\\":\\"(\w+)\\",\\"visitorTeamName\\":\\"([^"\\]+)\\"', t)
    jm = re.search(r"得点経過の原データ.*?<pre[^>]*>(.*?)</pre>", t, re.S)
    plays = json.loads(html.unescape(jm.group(1))) if jm else []
    hs = vs = ""
    if plays: hs, vs = plays[-1]["homeScore"], plays[-1]["visitorScore"]
    base = {"competition": "X League", "game_id": gid, "date": d}
    pv = {"source_url": r["url"], "retrieved_at": r["retrieved_at"], "source_type": "original"}
    G.append({**base, "series_round": series, "kickoff_local_jst": ko, "venue": venue, "home_team_id": nm.group(1) if nm else "", "home_team": nm.group(2) if nm else "",
              "visitor_team_id": nm.group(3) if nm else "", "visitor_team": nm.group(4) if nm else "", "home_score_last_scoring_play": hs, "visitor_score_last_scoring_play": vs,
              "n_scoring_plays": len(plays), **pv})
    for i, p in enumerate(plays):
        ex = p.get("extraPoint") or {}
        S.append({**base, "seq": i + 1, "period": p.get("period"), "clock": p.get("clock"), "team_id": p.get("teamId"), "team": p.get("teamName"), "score_type": p.get("scoreType"),
                  "kind": p.get("kind"), "points": p.get("point"), "yards": p.get("yards"), "drive_sequence": p.get("driveSequence"),
                  "players": "; ".join(f'{q.get("role")}:#{q.get("uniformNo")} {q.get("playerName")}' for q in p.get("players", [])),
                  "extra_point_type": ex.get("scoreType", ""), "extra_point_made": ex.get("made", ""), "extra_point_players": "; ".join(f'{q.get("role")}:#{q.get("uniformNo")} {q.get("playerName")}' for q in ex.get("players", [])),
                  "home_score_after": p.get("homeScore"), "visitor_score_after": p.get("visitorScore"), "description": p.get("description"), **pv})
    for di, det in enumerate(re.findall(r"<details.*?</details>", t, re.S)):
        if "<table" not in det or "ボール位置" not in det: continue
        sm = re.search(r"<summary.*?</summary>", det, re.S); summ = strip(sm.group(0)) if sm else ""
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", det, re.S):
            c = [strip(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(c) >= 8:
                P.append({**base, "drive_index": di, "drive_summary": summ, "play_no": c[0], "period": c[1], "down_distance": c[2], "ball_position": c[3], "play_type": c[4], "gain": c[5],
                          "players_involved": c[6], "description": c[7], **pv})
def hdr(rows):
    h = []
    for r in rows:
        for k in r:
            if k not in h: h.append(k)
    pr = ["source_url", "retrieved_at", "source_type"]
    return [k for k in h if k not in pr] + pr
for name, rows in (("xleague_games", G), ("xleague_scoring_plays", S), ("xleague_plays", P)):
    h = hdr(rows); ec.write_table(DATA, name, h, [[r.get(k, "") for k in h] for r in rows])
print(len(G), len(S), len(P))
