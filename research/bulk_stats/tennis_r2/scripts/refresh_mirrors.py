"""Re-fetch the already-used original files on raw.githubusercontent.com (TML-Database, Match Charting Project) and keep the new
copy next to the old one: raw/refresh_<date>/<name>.gz, RECEIPTS.csv row, data/REFRESH_LOG.csv (changed yes/no vs the earlier copy).
Old files are never overwritten. Usage: refresh_mirrors.py [YYYYMMDD]"""
import csv, gzip, hashlib, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, "/home/user/Sports-Research")
from ml import source_audit
TAG = sys.argv[1] if len(sys.argv) > 1 else "20261210"
TML = "https://raw.githubusercontent.com/Tennismylife/TML-Database/master/"
MCP = "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/"
urls = [TML + f for f in ("2026.csv", "ongoing_tourneys.csv", "ATP_Database.csv", "2025.csv", "README.md")]
for tr in "mw":
    urls.append(MCP + f"charting-{tr}-matches.csv")
    for s in ("Overview", "ServeBasics", "KeyPointsServe", "KeyPointsReturn", "ReturnOutcomes", "ServeInfluence", "Rally", "ReturnDepth",
              "ServeDirection", "ShotDirection", "ShotDirOutcomes", "SnV", "NetPoints"):
        urls.append(MCP + f"charting-{tr}-stats-{s}.csv")
    urls.append(MCP + f"charting-{tr}-points-2020s.csv")
urls.append(MCP + "README.md")
http, robots = source_audit.robots("raw.githubusercontent.com")
c = source_audit.classify(urls[0], http, robots)
if c["script"] not in source_audit.OPEN:
    print("REFUSED", c["status"]); sys.exit(3)
old = {}
for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"), newline="", encoding="utf-8")):
    if r["http_status"] == "200" and "refresh_" not in r["raw_path"]:
        old[r["url"]] = r["sha256"]
outdir = os.path.join(ROOT, "raw", "refresh_" + TAG); os.makedirs(outdir, exist_ok=True)
logp = os.path.join(ROOT, "data", "REFRESH_LOG.csv")
new = not os.path.exists(logp)
done = set()
if not new:
    done = {r["url"] for r in csv.DictReader(open(logp, newline=""))  if r["refresh_tag"] == TAG}
lf = open(logp, "a", newline=""); lw = csv.writer(lf)
if new: lw.writerow(["url", "refresh_tag", "retrieved_at", "http_status", "bytes", "sha256", "old_sha256", "changed", "raw_path"])
for u in urls:
    if u in done: continue
    time.sleep(1.5)
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (research data download)"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp: st, body = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        st, body = e.code, e.read() or b""
    sha = hashlib.sha256(body).hexdigest(); rp = ""
    if st == 200:
        rp = os.path.join("raw", "refresh_" + TAG, u.split("raw.githubusercontent.com/")[1].replace("/", "_") + ".gz")
        with gzip.open(os.path.join(ROOT, rp), "wb") as f: f.write(body)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(os.path.join(ROOT, "RECEIPTS.csv"), "a", newline="") as f:
        csv.writer(f).writerow([u, now, st, len(body), sha, rp])
    o = old.get(u, "")
    lw.writerow([u, TAG, now, st, len(body), sha, o, ("" if not o else ("no" if o == sha else "yes")), rp]); lf.flush()
    print(st, len(body), "changed=" + ("" if not o else ("no" if o == sha else "yes")), u.rsplit("/", 1)[1], flush=True)
    if st in (403, 429):
        print("STOP host", st); sys.exit(3)
print("DONE")
