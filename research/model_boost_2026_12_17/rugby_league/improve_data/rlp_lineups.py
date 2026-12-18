"""Final team lists (who took the field) from rugbyleagueproject.org match pages, beyond the NRL set of best/lineups.py.

    python rlp_lineups.py fetch NRLW,W_ORIGIN,ORIGIN 2014 2026
    python rlp_lineups.py fetch SL 2014 2026          # Super League (UK pool, Super League competitions incl. Super 8s)
    python rlp_lineups.py parse                       # private rlp_players_private.csv / rlp_pages_private.csv

NRL pages already cached by best/lineups.py (best/raw_matches) are READ from there (never written); every other page is
fetched into this agent's private folder through net.get (robots-checked, 1.2 s apart, receipts). RLP match pages list the
17 players who took the field with jersey numbers and positions, the referee and the kick-off (local time). They are the
FINAL 17 (known about an hour before kick-off), not the Tuesday 1-17. No odds are on these pages.
"""
from __future__ import annotations

import gzip
import html
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402

BASE = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
BEST_RAW = BASE / "best" / "raw_matches"
RLP = "https://www.rugbyleagueproject.org"
SUB = "rlp_matches"


def games() -> pd.DataFrame:
    g = pd.read_csv(BASE / "tables" / "GAMES.csv")
    g["is_sl"] = (g.pool == "UK") & g.comp_name.str.contains("Super League|Super 8", case=False, na=False)
    return g


def select(pools: str, y0: int, y1: int) -> pd.DataFrame:
    g = games()
    want = set(pools.split(","))
    m = g.pool.isin(want - {"SL"}) | (("SL" in want) & g.is_sl)
    return g[m & g.season.between(y0, y1)].sort_values("date", ascending=False)


def page(mid: int, fetch_missing: bool = False) -> str | None:
    p = BEST_RAW / f"m{mid}.html.gz"
    if p.exists():
        return gzip.decompress(p.read_bytes()).decode("utf-8", "replace")
    b = net.get(f"{RLP}/matches/{mid}", SUB, f"m{mid}") if fetch_missing else (
        gzip.decompress(net.cache_path(SUB, f"m{mid}").read_bytes()) if net.cache_path(SUB, f"m{mid}").exists() else None)
    return b.decode("utf-8", "replace") if b else None


def fetch(pools: str, y0: int, y1: int):
    sel = select(pools, y0, y1)
    n = 0
    for mid in sel.match_id.astype(int):
        if page(mid, fetch_missing=True) is not None:
            n += 1
        if n % 100 == 0:
            print(pools, n, "of", len(sel), flush=True)
    print("done", pools, n, len(sel), flush=True)


# parse_page: same rules as best/lineups.py (copied so that nothing is imported or written in that folder)
PLAYER = re.compile(r'<a href="/players/(\d+)">(.*?)</a>', re.S)


def _txt(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def parse_page(t: str) -> dict:
    out = dict(left=[], right=[], referee="", kickoff="", left_name="", right_name="")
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
                    try:
                        jn = int(_txt(num))
                    except ValueError:
                        jn = None
                    out[side].append((int(pm.group(1)), _txt(pm.group(2)), jn, pos))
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
    return out


def parse(pools: str = "NRL,NRLW,W_ORIGIN,ORIGIN,SL", y0: int = 2014, y1: int = 2026):
    import difflib
    sel = select(pools, y0, y1).drop_duplicates("match_id")
    rows, meta = [], []
    for r in sel.itertuples():
        t = page(int(r.match_id))
        if t is None:
            continue
        d = parse_page(t)
        pool = "SL" if r.is_sl else r.pool
        if not d["left"] or not d["right"]:
            meta.append(dict(match_id=r.match_id, pool=pool, season=r.season, date=r.date, ok=0, referee=d["referee"],
                             kickoff_local=d["kickoff"]))
            continue
        sim = lambda a, b: difflib.SequenceMatcher(None, str(a).lower(), str(b).lower()).ratio()  # noqa: E731
        swap = sim(d["left_name"], r.away_name) + sim(d["right_name"], r.home_name) > \
            sim(d["left_name"], r.home_name) + sim(d["right_name"], r.away_name)
        for side, team in (("left", "away" if swap else "home"), ("right", "home" if swap else "away")):
            for pid, nm, jn, pos in d[side]:
                rows.append(dict(match_id=r.match_id, date=r.date, pool=pool, season=r.season, side=team,
                                 team_key=getattr(r, f"{team}_key"), player_id=pid, player=nm, jersey=jn, pos=pos))
        meta.append(dict(match_id=r.match_id, pool=pool, season=r.season, date=r.date, ok=1, referee=d["referee"],
                         kickoff_local=d["kickoff"], swap=int(swap)))
    L, M = pd.DataFrame(rows), pd.DataFrame(meta)
    L.to_csv(net.PRIV / "rlp_players_private.csv", index=False)
    M.to_csv(net.PRIV / "rlp_pages_private.csv", index=False)
    print("player rows", len(L), "pages", len(M), "ok", int(M.ok.sum()) if len(M) else 0)
    if len(M):
        print(M.groupby("pool").agg(pages=("ok", "size"), ok=("ok", "sum")).to_string())


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "fetch":
        fetch(a[0], int(a[1]), int(a[2]))
    elif cmd == "parse":
        parse(*a[:1])
