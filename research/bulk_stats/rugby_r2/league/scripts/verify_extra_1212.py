"""Verification of the 12 Dec 2026 changes to league/data/games.csv (video_referee filled, referees_all added) against the
raw rugbyleagueproject.org match pages (HTML read as text; nothing executed).
Rerun: cd rugby_r2/league && python3 -I scripts/verify_extra_1212.py"""
import csv, gzip, html, os, random, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
random.seed(1212)
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200" and r["raw_path"]}
G = list(csv.DictReader(open(os.path.join(ROOT, "data", "games.csv"))))
prev = {r["match_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "data_prev_extra_1212", "games.csv")))}
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s); out.append(s)
def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
def info(url):
    t = gzip.open(os.path.join(ROOT, rec[url]["raw_path"])).read().decode("utf-8", "replace")
    m = re.search(r'<tbody id="match_info">(.*?)</tbody>', t, re.S)
    d = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S):
        c = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        if len(c) >= 2: d[clean(c[0])] = clean(c[1])
    return d
log("games.csv rows", len(G), "; rows not in the 10 Dec table (pages already in raw, parsed now):", sum(1 for r in G if r["match_id"] not in prev))
chg = collections = 0
cols_changed = {}
for r in G:
    p = prev.get(r["match_id"])
    if not p: continue
    for c in p:
        if p[c] != r[c]: cols_changed[c] = cols_changed.get(c, 0) + 1
log("cells changed in pre-existing rows, by column:", cols_changed)
vr = [r for r in G if r["video_referee"]]; ra = [r for r in G if r["referees_all"]]
log("rows with video_referee:", len(vr), "; rows with referees_all:", len(ra), "; cutoff check, max date:", max(r["date"] for r in G))
# every page: expected values straight from the page
bad = 0
for r in G:
    d = info(r["source_url"])
    ev = d.get("Video Ref") or d.get("Video Refs") or d.get("Sr. Review") or d.get("Video Referee") or ""
    er = d.get("Referees", "")
    if r["video_referee"] != ev or r["referees_all"] != er: bad += 1
log("all rows: video_referee / referees_all differing from the page:", bad)
smp = random.sample(vr + ra, min(20, len(vr + ra))); ok = 0
for r in smp:
    d = info(r["source_url"])
    good = (r["video_referee"] in (d.get("Video Ref"), d.get("Video Refs"))) or (r["referees_all"] == d.get("Referees") != "")
    ok += good
    if not good: log("SPOT FAIL", r["match_id"], r["video_referee"], d)
log(f"spot check: {ok}/{len(smp)} random rows with a video referee / multiple referees agree with the raw page; e.g. {smp[0]['match_id']} -> {smp[0]['video_referee'] or smp[0]['referees_all']!r}")
open(os.path.join(ROOT, "data", "verify_extra_1212.log"), "w").write("\n".join(out) + "\n")
