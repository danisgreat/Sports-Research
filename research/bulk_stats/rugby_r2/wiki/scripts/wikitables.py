"""Minimal Wikipedia (Parsoid HTML) table + section helpers. Stdlib only."""
import html as H, re
from html.parser import HTMLParser


def clean(s):
    s = re.sub(r"<sup[^>]*>.*?</sup>", "", s, flags=re.S)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = H.unescape(s).replace("\xa0", " ")
    s = re.sub(r"\[\d+\]|\[[a-z]\]|\[note \d+\]", "", s)
    return re.sub(r"\s+", " ", s).strip()


class _TP(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.tables = []; self.stack = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.stack.append({"rows": [], "cls": a.get("class", ""), "pos": self.getpos(), "cur": None, "cell": None, "depth": 0})
        elif not self.stack:
            return
        t = self.stack[-1]
        if tag == "tr":
            t["cur"] = []
        elif tag in ("td", "th") and t["cur"] is not None:
            t["cell"] = {"tag": tag, "html": "", "rs": int(re.sub(r"\D", "", a.get("rowspan", "1") or "1") or 1),
                         "cs": int(re.sub(r"\D", "", a.get("colspan", "1") or "1") or 1)}
        elif t["cell"] is not None:
            t["cell"]["html"] += f"<{tag}>"
    def handle_endtag(self, tag):
        if not self.stack: return
        t = self.stack[-1]
        if tag == "table":
            self.tables.append(self.stack.pop()); 
            if self.stack and self.stack[-1]["cell"] is not None:
                self.stack[-1]["cell"]["html"] += "[nested table]"
            return
        if tag in ("td", "th") and t["cell"] is not None:
            t["cur"].append(t["cell"]); t["cell"] = None
        elif tag == "tr" and t["cur"] is not None:
            if t["cell"] is not None: t["cur"].append(t["cell"]); t["cell"] = None
            t["rows"].append(t["cur"]); t["cur"] = None
        elif t["cell"] is not None:
            t["cell"]["html"] += f"</{tag}>"
    def handle_data(self, d):
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"]["html"] += d
    def handle_entityref(self, n):
        self.handle_data(f"&{n};")
    def handle_charref(self, n):
        self.handle_data(f"&#{n};")


def tables(page):
    """Return list of tables: {'cls', 'offset', 'grid': [[cell dict with text/html/tag]]} with rowspan/colspan expanded."""
    p = _TP(); p.feed(page)
    lines = page.split("\n"); starts = [0]
    for ln in lines: starts.append(starts[-1] + len(ln) + 1)
    out = []
    for t in p.tables:
        grid = []; carry = {}
        for r in t["rows"]:
            row = []; ci = 0; cells = list(r)
            while cells or ci in carry:
                if ci in carry:
                    c, left = carry[ci]; row.append(c)
                    if left > 1: carry[ci] = (c, left - 1)
                    else: del carry[ci]
                    ci += 1; continue
                c = cells.pop(0); c = dict(c, text=clean(c["html"]))
                for k in range(c["cs"]):
                    row.append(c)
                    if c["rs"] > 1: carry[ci] = (c, c["rs"] - 1)
                    ci += 1
            grid.append(row)
        off = starts[t["pos"][0] - 1] + t["pos"][1]
        out.append({"cls": t["cls"], "offset": off, "grid": grid})
    out.sort(key=lambda x: x["offset"])
    return out


def headings(page):
    """[(offset, level, id, text)] for h2/h3/h4."""
    return [(m.start(), int(m.group(1)), m.group(2), clean(m.group(3))) for m in
            re.finditer(r'<h([234])[^>]*id="([^"]*)"[^>]*>(.*?)</h\1>', page, re.S)]


def section_of(heads, off):
    """Nearest preceding headings by level -> dict level->text."""
    cur = {}
    for o, lv, i, tx in heads:
        if o > off: break
        cur[lv] = tx
        for k in list(cur):
            if k > lv: del cur[k]
    return cur
