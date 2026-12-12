"""Rendered Parsoid HTML (the ALLOWED /wiki/<Title> page) -> pseudo-wikitext: headings plus each top-level template with its
original parameters (carried in the page's data-mw attribute). Lets the template parsers run on HTML we may read."""
import json, re
from bs4 import BeautifulSoup, Tag
def tpl_text(dm):
    out = []
    for part in dm.get("parts", []):
        if isinstance(part, str): continue
        t = part.get("template")
        if not t: continue
        name = t["target"].get("wt", "").strip()
        ps = "".join(f"|{k}={v.get('wt','')}" for k, v in t.get("params", {}).items())
        out.append("{{" + name + ps + "}}")
    return "\n".join(out)
def convert(html):
    soup = BeautifulSoup(html, "lxml"); out = []
    def walk(el):
        for ch in el.children:
            if not isinstance(ch, Tag): continue
            dm = ch.get("data-mw")
            if dm and "mw:Transclusion" in (ch.get("typeof") or ""):
                try: out.append(tpl_text(json.loads(dm)))
                except Exception: pass
                continue
            if re.fullmatch(r"h[2-6]", ch.name):
                out.append("\n" + "=" * int(ch.name[1]) + " " + ch.get_text(" ", strip=True).replace("[ edit ]", "").strip() + " " + "=" * int(ch.name[1]) + "\n"); continue
            if ch.name in ("script", "style", "sup"): continue
            walk(ch)
    walk(soup.body or soup)
    return "\n".join(out)
