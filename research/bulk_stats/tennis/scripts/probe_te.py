import sys, os, re, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
from te_common import sanitize
F = Fetcher(sys.argv[1])
url = sys.argv[2]
st, body = F.get(url, "probe/" + re.sub(r"[^A-Za-z0-9._-]+", "_", url.split("://")[1]), sanitize=sanitize)
t = body.decode()
print(st, len(t), "course" in t.lower(), "odds" in t.lower())
m = t.find('class="result"')
seg = t[m:m+int(sys.argv[3])]
seg = re.sub(r"\s+", " ", seg)
for tr in re.findall(r"<tr\b.*?</tr>", seg)[:int(sys.argv[4])]:
    cells = re.findall(r'<t[dh]\b([^>]*)>(.*?)</t[dh]>', tr)
    print([ (re.search(r'class="([^"]*)"', a).group(1) if 'class' in a else '', html.unescape(re.sub("<[^>]+>", "", c)).strip()) for a, c in cells])
