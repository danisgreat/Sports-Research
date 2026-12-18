"""Wikipedia raw pages -> data/wiki_pages.csv (inventory) and data/wiki_tables.jsonl.gz (every wikitable: caption, columns, rows)."""
import csv, gzip, io, json, os, sys, re, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import pandas as pd
from bs4 import BeautifulSoup
import dl_wiki
warnings.filterwarnings("ignore")
OUT = os.path.join(common.ROOT, "data")
def flat(c):
    if isinstance(c, tuple):
        parts = []
        for x in c:
            x = str(x)
            if x not in parts and not x.startswith("Unnamed"): parts.append(x)
        return " / ".join(parts)
    return str(c)
def main():
    inv = open(os.path.join(OUT, "wiki_pages.csv.tmp"), "w", newline="", encoding="utf-8"); iw = csv.writer(inv)
    iw.writerow(["competition", "season", "title", "source_url", "http_status", "bytes", "tables"])
    tj = gzip.open(os.path.join(OUT, "wiki_tables.jsonl.gz.tmp"), "wt", encoding="utf-8")
    for comp, y, t in dl_wiki.titles():
        u = dl_wiki.url(t)
        if not common.have(u):
            iw.writerow([comp, y, t, u, "404_or_missing", 0, 0]); continue
        html = common.read_raw(u).decode("utf-8", "replace")
        soup = BeautifulSoup(html, "lxml"); n = 0
        for i, tb in enumerate(soup.select("table.wikitable")):
            cap = tb.find("caption"); cap = cap.get_text(" ", strip=True) if cap else ""
            try: df = pd.read_html(io.StringIO(str(tb)), flavor="lxml")[0]
            except Exception: continue
            cols = [flat(c) for c in df.columns]
            rows = [[("" if (isinstance(v, float) and v != v) else str(v)) for v in r] for r in df.values.tolist()]
            tj.write(json.dumps({"competition": comp, "season": y, "page": t, "source_url": u, "table_index": i, "caption": cap, "columns": cols, "rows": rows}, ensure_ascii=False) + "\n"); n += 1
        iw.writerow([comp, y, t, u, 200, len(html), n])
    inv.close(); tj.close()
    os.replace(os.path.join(OUT, 'wiki_pages.csv.tmp'), os.path.join(OUT, 'wiki_pages.csv')); os.replace(os.path.join(OUT, 'wiki_tables.jsonl.gz.tmp'), os.path.join(OUT, 'wiki_tables.jsonl.gz'))
if __name__ == "__main__": main()
