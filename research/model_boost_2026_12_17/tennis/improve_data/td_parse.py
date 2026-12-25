"""Parse a TennisDB season match-list page (plain HTML table) into rows. Pure function, no network."""
from __future__ import annotations
import html as H
import re
from datetime import datetime

ROW = re.compile(r'<tr class="match-list-row">(.*?)</tr>', re.S)


def _txt(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _player(cell):
    """(slug, display name) from a linked player or a historical player without a profile page (plain span)."""
    a = re.search(r'href="/(?:wta/)?players/[^/"]+/([^"]+)">([^<]+)</a>', cell)
    if a:
        return a.group(1), H.unescape(a.group(2)).strip()
    sp = re.search(r'<span class="match-player[^"]*"[^>]*>([^<]+)</span>', cell)
    if sp:
        return None, H.unescape(sp.group(1)).strip()
    return None, None


def parse_page(page: str) -> list[dict]:
    out = []
    for m in ROW.finditer(page):
        r = m.group(1)
        cells = re.findall(r'<td class="([^"]*)">(.*?)</td>', r, re.S)
        d = {}
        for cls, body in cells:
            key = re.search(r"match-cell--([a-z0-9-]+)", cls)
            if key:
                d[key.group(1)] = body
        pa, pb = _player(d.get("player-a", "")), _player(d.get("player-b", ""))
        mid = re.search(r'href="/(?:wta/)?matches/([^/"]+)/', d.get("details", "") + d.get("score", ""))
        tour_a = re.search(r'href="/(?:wta/)?tournaments/([^/"]+)/([^"?]+)\?season=(\d+)"', d.get("tournament", ""))
        date_txt = _txt(d.get("date", ""))
        try:
            day = datetime.strptime(date_txt, "%b %d, %Y").strftime("%Y-%m-%d")
        except ValueError:
            day = None
        out.append({"match_id": mid.group(1) if mid else None, "date": day, "round": _txt(d.get("round", "")),
                    "winner": pa[1], "winner_slug": pa[0], "loser": pb[1], "loser_slug": pb[0],
                    "id_src": mid.group(1).split(":")[0] if mid and ":" in mid.group(1) else "",
                    "score": _txt(d.get("score", "")), "tournament": _txt(d.get("tournament", "")),
                    "tournament_id": tour_a.group(1) if tour_a else None, "season": tour_a.group(3) if tour_a else None,
                    "category": _txt(d.get("category", "")), "surface": _txt(d.get("surface", ""))})
    return out
