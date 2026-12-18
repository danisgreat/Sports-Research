"""Rugby union head coaches per team-season from Wikipedia competition-season articles (teams table with a
coach / director of rugby / manager column); also the 2026 Rugby Championship page if it exists."""
import csv, gzip, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__))
import wikitables as W
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}
idx = list(csv.DictReader(open(os.path.join(ROOT, "data", "_wiki_index.csv"))))
out = []; seen = set(); pages = collections.Counter()
for row in idx:
    r = rec.get(row["url"])
    if not r: continue
    t = gzip.open(os.path.join(ROOT, r["raw_path"])).read().decode("utf-8", "replace")
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', t) or re.search(r'"wgPageName":"([^"]+)"', t)
    key = canon.group(1) if canon else row["url"]
    if key in seen: continue
    seen.add(key)
    m = re.match(r"(\d{4})(?:[–-](\d{2}))?", row["title"])
    season = m.group(1) + ("-" + m.group(2) if m.group(2) else "")
    for tb in W.tables(t):
        g = tb["grid"]
        if len(g) < 3: continue
        hdr = [c["text"] for c in g[0]]
        ci = next((i for i, h in enumerate(hdr) if re.search(r"coach|director of rugby|^manager", h, re.I) and "player" not in h.lower()), None)
        if ci is None or not any(re.match(r"(club|team|province|union|franchise|side)", h, re.I) for h in hdr[:2]) or any("Match" in h for h in hdr):
            continue
        cap = next((i for i, h in enumerate(hdr) if "captain" in h.lower()), None)
        st = next((i for i, h in enumerate(hdr) if re.search(r"stadium|venue|ground", h, re.I)), None)
        ti = next(i for i, h in enumerate(hdr[:2]) if re.match(r"(club|team|province|union|franchise|side)", h, re.I))
        for rr in g[1:]:
            c = [x["text"] for x in rr]
            if len(c) <= ci or not c[ti] or c[ti] == hdr[ti]: continue
            out.append(dict(competition=row["comp"], season=season, team=c[ti], coach_column=hdr[ci], coach=c[ci],
                            captain=c[cap] if cap is not None and cap < len(c) else "", stadium=c[st] if st is not None and st < len(c) else "",
                            source_url=row["url"]))
            pages[(row["comp"], season)] += 1
with open(os.path.join(ROOT, "data", "union_coaches.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
for k in sorted(pages): print(k, pages[k])
print("rows", len(out))
