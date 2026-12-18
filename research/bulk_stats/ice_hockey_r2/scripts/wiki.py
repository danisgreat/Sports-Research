import sys, re, urllib.parse
sys.path.insert(0, __import__("os").path.dirname(__file__))
from fetch import get, cached
def url(title): return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'") + "?action=raw"
def wikitext(title, follow=True):
    u = url(title); b = cached(u)
    if b is None:
        s, b = get(u)
        if s != 200: return None, u
    t = b.decode("utf-8", "replace")
    m = re.match(r"(?i)\s*#REDIRECT\s*\[\[([^\]|#]+)", t)
    if m and follow: return wikitext(m.group(1).strip(), False)
    return t, u
