"""Historical team lists for rugby league from rugbyleagueproject.org (RLP) match pages (best model, 18 Dec 2026).

    python lineups.py fetch NRL 2014 2026      # match pages for every table game of the pool and seasons (cached)
    python lineups.py parse                    # private lineups table: one row per (game, team, player)
    python lineups.py features                 # private per-game team-list features (see features())

RLP match pages (/matches/<id>) carry the 17 players who took the field with jersey numbers and positions, the
referee, the kick-off time and an "Out / In / Changes" list against each team's previous game. They are the
FINAL team lists (who played), which is what is known about an hour before kick-off, when the final changes are
announced; they are not the Tuesday-named 1-17. The Tuesday lists are archived free as NRL.com news articles
(/news/topic/team-lists/, paginated back to at least 2016, structured "teamsheet" HTML with names and jersey numbers),
but the articles carry no version history (some are re-published as "updated" lists after the 24-hour changes), so
the exact Tuesday-afternoon state cannot be recovered reliably; they were checked (3 pages, 18 Dec 2026) but not parsed.

Every request goes through ml.source_access.fetch (robots checked), at least 1.2 s apart, cached gzip in the private
folder with receipts (url, status, bytes, sha256, time). No odds, prices or tips are on these pages.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import html
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
BASE_PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
PRIV = BASE_PRIV / "best"
RAW = PRIV / "raw_matches"
RLP = "https://www.rugbyleagueproject.org"
UA = "sports-results-research/1.0"
_last = [0.0]


def games() -> pd.DataFrame:
    return pd.read_csv(BASE_PRIV / "tables" / "GAMES.csv")


def get(mid: int) -> str | None:
    p = RAW / f"m{mid}.html.gz"
    if p.exists():
        return gzip.decompress(p.read_bytes()).decode("utf-8", "replace")
    from ml import source_access
    RAW.mkdir(parents=True, exist_ok=True)
    wait = 1.2 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    url = f"{RLP}/matches/{mid}"
    status, body, final = "200", b"", ""
    try:
        body, final = source_access.fetch(url, user_agent=UA, timeout=90)
    except Exception as exc:  # refusal / 404 / timeout: recorded, never retried round a block
        status = "ERR:" + type(exc).__name__ + ":" + str(exc)[:120].replace("\n", " ")
    rec = PRIV / "receipts.csv"
    new = not rec.exists()
    with rec.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "final_url", "status", "bytes", "sha256", "retrieved_at"])
        w.writerow([url, final, status, len(body), hashlib.sha256(body).hexdigest() if body else "",
                    datetime.now(timezone.utc).isoformat(timespec="seconds")])
    if not body:
        if "403" in status or "429" in status or "REFUSED" in status:
            raise SystemExit("stopped: " + status)
        return None
    p.write_bytes(gzip.compress(body, mtime=0))
    return body.decode("utf-8", "replace")


def fetch(pool: str, y0: int, y1: int):
    g = games()
    sel = g[(g.pool == pool) & g.season.between(y0, y1)].sort_values("date", ascending=False)
    n = 0
    for mid in sel.match_id.astype(int):
        if get(mid) is not None:
            n += 1
        if n % 100 == 0:
            print(pool, n, "of", len(sel), flush=True)
    print("done", pool, n, len(sel), flush=True)


PLAYER = re.compile(r'<a href="/players/(\d+)">(.*?)</a>', re.S)


def _txt(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def parse_page(t: str) -> dict:
    out = dict(left=[], right=[], referee="", kickoff="", left_name="", right_name="", left_score=None, right_score=None)
    m = re.search(r'<tbody id="match_teams">(.*?)</tbody>', t, re.S)
    if m:
        for tr in re.findall(r"<tr>(.*?)</tr>", m.group(1), re.S):
            tds = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
            if len(tds) < 5:
                continue
            pos = _txt(tds[2])
            for side, cell, num in (("left", tds[0], tds[1]), ("right", tds[4], tds[3])):
                pm = PLAYER.search(cell)
                if pm:
                    nm = _txt(pm.group(2))
                    try:
                        jn = int(_txt(num))
                    except ValueError:
                        jn = None
                    out[side].append((int(pm.group(1)), nm, jn, pos))
    hm = re.search(r'data-section="match_teams"', t)
    if hm:
        seg = t[max(0, hm.start() - 400): hm.start() + 400]
        names = re.findall(r'class="boldshade invis"[^>]*>(.*?)</th>', seg, re.S)
        if len(names) >= 2:
            out["left_name"], out["right_name"] = _txt(names[0]), _txt(names[-1])
    rf = re.search(r">Referee</th>\s*<td[^>]*>(.*?)</td>", t, re.S)
    if rf:
        out["referee"] = _txt(rf.group(1))
    ko = re.search(r">Kick Off</th>\s*<td[^>]*>(.*?)</td>", t, re.S)
    if ko:
        out["kickoff"] = _txt(ko.group(1))
    sc = re.search(r"<title>.*?</title>", t, re.S)
    return out


def canon(k):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import model
    return model.canon(str(k))


def parse():
    g = games().set_index("match_id")
    rows, meta = [], []
    for p in sorted(RAW.glob("m*.html.gz")):
        mid = int(p.name[1:].split(".")[0])
        if mid not in g.index:
            continue
        r = g.loc[mid]
        if isinstance(r, pd.DataFrame):
            r = r.iloc[0]
        d = parse_page(gzip.decompress(p.read_bytes()).decode("utf-8", "replace"))
        if not d["left"] or not d["right"]:
            meta.append(dict(match_id=mid, ok=0, referee=d["referee"], kickoff=d["kickoff"], swap=np.nan))
            continue
        # which column is the table's home team: compare the column header to the table's names
        import difflib
        def sim(a, b):
            return difflib.SequenceMatcher(None, str(a).lower(), str(b).lower()).ratio()
        s_keep = sim(d["left_name"], r.home_name) + sim(d["right_name"], r.away_name)
        s_swap = sim(d["left_name"], r.away_name) + sim(d["right_name"], r.home_name)
        swap = s_swap > s_keep
        for side, team in (("left", "away" if swap else "home"), ("right", "home" if swap else "away")):
            for pid, nm, jn, pos in d[side]:
                rows.append(dict(match_id=mid, date=r.date, pool=r.pool, season=r.season, side=team,
                                 team=canon(r[f"{team}_key"]), player_id=pid, player=nm, jersey=jn, pos=pos))
        meta.append(dict(match_id=mid, ok=1, referee=d["referee"], kickoff=d["kickoff"], swap=int(swap),
                         left_name=d["left_name"], right_name=d["right_name"]))
    L = pd.DataFrame(rows)
    M = pd.DataFrame(meta)
    L.to_csv(PRIV / "lineups_private.csv", index=False)
    M.to_csv(PRIV / "lineup_pages_private.csv", index=False)
    print("players rows", len(L), "pages", len(M), "ok", int(M.ok.sum()) if len(M) else 0)


SPINE = {"FB", "FE", "HB", "HK"}       # fullback, five-eighth, halfback, hooker


def features(window: int = 5, min_share: int = 3):
    """Per game and team, using only the team's EARLIER games in the lineup table (no look-ahead):
    out_reg    regulars missing: players with >= min_share appearances in the team's previous `window` games who are
               not in today's 17 (spine positions counted double, by the position they last played)
    out_spine  spine regulars missing (fullback, five-eighth, halfback, hooker)
    exp17      mean number of earlier games in the table (all pools in the table, capped at 100) of today's 17
    new_spine  today's spine players with no game in the team's previous `window` games
    Home minus away differences are what the score-model residual test uses."""
    L = pd.read_csv(PRIV / "lineups_private.csv")
    L = L.sort_values(["date", "match_id"])
    team_hist: dict = {}
    player_n: dict = {}
    out = []
    for (mid, date), G in L.groupby(["match_id", "date"], sort=False):
        rec = dict(match_id=mid, date=date)
        for side, T in G.groupby("side"):
            team = T.team.iloc[0]
            hist = team_hist.get(team, [])[-window:]
            today = set(T.player_id)
            cnt, lastpos = {}, {}
            for ids_pos in hist:
                for pid, pos in ids_pos:
                    cnt[pid] = cnt.get(pid, 0) + 1
                    lastpos[pid] = pos
            reg = [pid for pid, c in cnt.items() if c >= min_share]
            miss = [pid for pid in reg if pid not in today]
            rec[f"{side}_out_reg"] = sum(2 if lastpos[p] in SPINE else 1 for p in miss) if hist else np.nan
            rec[f"{side}_out_spine"] = sum(lastpos[p] in SPINE for p in miss) if hist else np.nan
            spine_today = T[T.pos.isin(SPINE) & (T.jersey.fillna(99) <= 13)].player_id
            rec[f"{side}_new_spine"] = sum(cnt.get(p, 0) == 0 for p in spine_today) if hist else np.nan
            rec[f"{side}_exp17"] = float(np.mean([min(player_n.get(p, 0), 100) for p in today]))
            rec[f"{side}_n_hist"] = len(hist)
        for side, T in G.groupby("side"):
            team = T.team.iloc[0]
            team_hist.setdefault(team, []).append(list(zip(T.player_id, T.pos)))
            for p in set(T.player_id):
                player_n[p] = player_n.get(p, 0) + 1
        out.append(rec)
    F = pd.DataFrame(out)
    F.to_csv(PRIV / "lineup_features_private.csv", index=False)
    print("games with features", len(F))
    return F


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "fetch":
        fetch(a[0], int(a[1]), int(a[2]))
    elif cmd == "parse":
        parse()
    elif cmd == "features":
        features()
