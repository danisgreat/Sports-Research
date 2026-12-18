"""Parse a Flashscore tournament results page (plain HTML, embedded 'summary-results' block) into match rows.

Pure function, no network. Field codes (Flashscore's own feed notation, read from the page text):
  ZA  header "ITF MEN - SINGLES: M15 Antalya 12 (Turkey), clay"   ZL tournament path
  AA  event id   AD  start time (unix UTC)   AC  status code (3 finished, 8 retired, 9 walkover, 1 scheduled, ...)
  ER  round label   AE/AF  home/away short names   WU/WV  home/away name slugs   PX/PY home/away player ids
  AG/AH  sets won   BA..BJ / BB..  games per set (home/away, sets 1-5)   DA.. tiebreak points where present
  AS  winner (1 home, 2 away)
"""
from __future__ import annotations
import re
from datetime import datetime, timezone

SET_KEYS = [("BA", "BB"), ("BC", "BD"), ("BE", "BF"), ("BG", "BH"), ("BI", "BJ")]
TB_KEYS = [("DA", "DB"), ("DC", "DD"), ("DE", "DF"), ("DG", "DH"), ("DI", "DJ")]


def _fields(chunk: str) -> dict:
    out = {}
    for part in chunk.split("¬"):
        if "÷" in part:
            k, v = part.split("÷", 1)
            k = k.lstrip("~")
            if k not in out:
                out[k] = v
    return out


def parse_results_page(html: str, feed: str = "summary-results") -> list[dict]:
    i = html.find(f'initialFeeds["{feed}"]')
    if i < 0:
        return []
    j = html.find("data: `", i)
    k = html.find("`", j + 7)
    data = html[j + 7:k]
    rows, header = [], {}
    for blk in data.split("¬~"):
        if blk.startswith("ZA÷"):
            header = _fields(blk)
            continue
        if not blk.startswith("AA÷"):
            continue
        f = _fields(blk)
        sets, tbs = [], []
        for (h, a), (th, ta) in zip(SET_KEYS, TB_KEYS):
            if h in f and a in f and f[h] != "" and f[a] != "":
                try:
                    sets.append((int(f[h]), int(f[a])))
                except ValueError:
                    break
                tbs.append((f.get(th), f.get(ta)))
        ts = int(f["AD"]) if f.get("AD", "").isdigit() else None
        hdr = header.get("ZA", "")
        m = re.match(r"^(.*?):\s*(.*?)\s*\(([^)]*)\),\s*(.*)$", hdr)
        rows.append({
            "event_id": f.get("AA"), "start_utc": datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None,
            "status_code": f.get("AC"), "round_label": f.get("ER"), "winner_side": f.get("AS"),
            "home": f.get("AE"), "away": f.get("AF"), "home_slug": f.get("WU"), "away_slug": f.get("WV"),
            "home_id": f.get("PX"), "away_id": f.get("PY"), "home_country": f.get("FU"), "away_country": f.get("FV"),
            "sets_home": f.get("AG"), "sets_away": f.get("AH"),
            "score": " ".join(f"{h}-{a}" for h, a in sets),
            "tb": " ".join(f"{x or ''}/{y or ''}" for x, y in tbs),
            "category": m.group(1) if m else "", "tournament": m.group(2) if m else hdr, "country": m.group(3) if m else "",
            "surface_text": m.group(4) if m else "", "path": header.get("ZL"), "header": hdr,
        })
    return rows
