"""Parse https://cricsheet.org/missing/ (saved raw page) -> data/cricsheet_missing_matches.csv.
Cricsheet's own list of matches it knows exist but has no data file for (its stated coverage periods). Reference list, no stats."""
import gzip, re, csv, sys, os, hashlib
root = sys.argv[1]
raw = os.path.join(root, "raw/gap_1212/cricsheet.org_missing.gz")
body = gzip.open(raw).read()
sha = hashlib.sha256(body).hexdigest()
t = body.decode()
i = t.find("By match type")
t = t[i:]
rows = []
grp = typ = gender = ""
date = ""
for m in re.finditer(r"<h4[^>]*>(.*?)</h4>|<h5[^>]*>(.*?)</h5>|<h6[^>]*>(.*?)</h6>|<dt>(.*?)</dt>|<dd>(.*?)</dd>", t, re.S):
    if m.group(1) is not None: grp = re.sub(r"<[^>]+>", "", m.group(1)).strip(); continue
    if m.group(2) is not None: typ = re.sub(r"<[^>]+>", "", m.group(2)).strip(); continue
    if m.group(3) is not None: gender = re.sub(r"<[^>]+>", "", m.group(3)).strip(); continue
    if m.group(4) is not None: date = m.group(4).strip(); continue
    if m.group(5) is not None:
        txt = re.sub(r"<[^>]+>", "", m.group(5)).replace("&rsquo;", "'").replace("&amp;", "&").strip()
        rows.append([grp, typ, gender, date, txt])
out = os.path.join(root, "data_gap_1212/cricsheet_missing_matches.csv")
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["group", "match_type_or_competition", "gender", "start_date", "match", "source_url", "retrieved_at", "source_type", "raw_sha256"])
    for r in rows:
        w.writerow(r + ["https://cricsheet.org/missing/", "2026-12-12", "original", sha])
print(len(rows))
from collections import Counter
c = Counter((r[0], r[1], r[2]) for r in rows if r[3] >= "2021-01-01" and r[3] <= "2026-12-09")
for k, v in sorted(c.items()): print(k, v)
print("total 2021+", sum(c.values()))
