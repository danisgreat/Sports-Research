import sys, urllib.request, re, time
from html.parser import HTMLParser
url = sys.argv[1]
body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research data download)"}), timeout=60).read().decode("utf-8", "replace")
class P(HTMLParser):
    def __init__(s): super().__init__(); s.depth=0; s.out=[]; s.intable=0
    def handle_starttag(s, tag, a):
        a=dict(a)
        if tag=="table": s.intable+=1
        if s.intable and tag in ("table","tr","td","th","a","span","div"):
            s.out.append("  "*min(s.intable,3)+f"<{tag} class={a.get('class','')} id={a.get('id','')} href={(a.get('href') or '')[:60]}>")
    def handle_endtag(s, tag):
        if tag=="table": s.intable-=1
p=P(); p.feed(body)
print(len(body)); print("\n".join(p.out[:int(sys.argv[2])]))
