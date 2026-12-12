"""Global Sports Archive (Data Sports Group) CPBL 2021-26 + Premier12 2024 per-match pages. WORKAROUND source (aggregator)."""
import sys, re, json, os, time, shutil, urllib.request
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
LOG = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2/gsa_dl_1212.log"
def log(*a):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + " ".join(map(str, a)) + "\n")
class PostOpener:
    def __init__(self, op): self.op = op
    def open(self, req, timeout=60):
        u = req.full_url
        if "comp_ajax_page.php?" in u:
            base, q = u.split("?", 1)
            r2 = urllib.request.Request(base, data=q.encode(), headers=dict(req.header_items()), method="POST")
            r2.add_header("Content-Type", "application/x-www-form-urlencoded")
            return self.op.open(r2, timeout=timeout)
        return self.op.open(req, timeout=timeout)
f = gapx.Fetcher("baseball_r2", "gsa_1212", delay=2.2, source_type="workaround")
f.opener = PostOpener(f.opener)
H = "https://globalsportsarchive.com"
SEEDS = [f"{H}/competition/baseball/cpbl-{y}/1st-phase/{i}/" for y, i in
         [(2021, 52234), (2022, 64713), (2023, 77884), (2024, 96255), (2025, 119066), (2026, 141835)]]
SEEDS.append(f"{H}/competition/baseball/wbsc-premier12-2024/group-stage/107596/")
def free():
    s = os.statvfs("/tmp"); return s.f_bavail * s.f_frsize / 1e9
def main():
    comps, seen = [], set()
    queue = list(SEEDS)
    while queue:
        u = queue.pop(0)
        if u in seen: continue
        seen.add(u)
        st, b, _ = f.get(u)
        if st != 200: log("comp fail", st, u); continue
        t = b.decode("utf8", "replace")
        m = re.search(r"/competition/baseball/([a-z0-9-]+)/", u); slug = m.group(1)
        for l in set(re.findall(r'href="(https://globalsportsarchive.com/competition/baseball/' + re.escape(slug) + r'/[^"]+)"', t)):
            if l not in seen: queue.append(l)
        rid = re.search(r"/(\d+)/$", u).group(1)
        mp = [int(x) for x in re.findall(r"changePage\(\d+,(\d+)\)", t)]
        maxp = max(mp) if mp else 1
        matches = set(re.findall(r'href="(https://globalsportsarchive.com/match/baseball/[^"]+)"', t))
        for p in range(0, maxp):
            st, b2, _ = f.get(f"{H}/comp_ajax_page.php?page={p}&r={rid}&lang=en")
            if st == 200:
                try: res = json.loads(b2)["result"]
                except Exception: res = b2.decode("utf8", "replace")
                matches |= set(re.findall(r'href="(https://globalsportsarchive.com/match/baseball/[^"\\]+)"', res.replace("\\/", "/")))
        # restrict to this competition's matches: the page lists other comps only in nav, so keep matches whose date year fits slug
        comps.append((u, rid, maxp, sorted(matches)))
        log("comp", u, "pages", maxp, "matches", len(matches))
    allm = sorted({m for c in comps for m in c[3]})
    log("total matches", len(allm))
    json.dump([[c[0], c[1], c[2], c[3]] for c in comps], open("/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2/raw/gsa_1212/competitions.json", "w"))
    n = 0
    for m in allm:
        if free() < 3.5: log("disk low"); sys.exit(2)
        mm = re.search(r"/match/baseball/(\d{4}-\d\d-\d\d)/", m)
        if not mm or mm.group(1) > "2026-12-09": continue
        st, b, _ = f.get(m); n += 1
        if st != 200: log("match fail", st, m)
        if n % 200 == 0: log("matches fetched", n, "free GB", round(free(), 1))
    log("DONE matches", n)
if __name__ == "__main__":
    try: main()
    except gapx.HostStopped as e: log("HOST STOPPED", e); sys.exit(0)
