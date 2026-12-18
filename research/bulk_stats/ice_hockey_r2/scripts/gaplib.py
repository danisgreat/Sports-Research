"""Gap-filling fetcher (10 Dec 2026): one connection per host, >=2 s between requests, generic UA, robots audit on the
FULL URL (ml.source_audit, script AND claude_agent reader must be ALLOWED/NO_RULES_FILE) before every request, manual
redirects (each hop audited), host stopped for good on 403/429/challenge (written to STOPPED_HOSTS.txt)."""
import csv, gzip, hashlib, os, re, sys, time, urllib.parse, urllib.request, urllib.error, http.client
from datetime import datetime, timezone
sys.path.insert(0, "/home/user/Sports-Research")
from ml import source_audit  # read-only use

UA = "Mozilla/5.0 (research data download)"
OPEN = ("ALLOWED", "NO_RULES_FILE")

class HostStopped(Exception): pass
class Refused(Exception): pass

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

CHALLENGE = re.compile(rb"(Just a moment\.\.\.|cf-chl-|cf_chl_|Attention Required|g-recaptcha|h-captcha|hcaptcha\.com/1/api|captcha-delivery|px-captcha|_Incapsula_|Access Denied</title>|Request unsuccessful)", re.I)

class Fetcher:
    def __init__(self, root, delay=2.2, tag=""):
        self.root, self.delay, self.tag = root, delay, tag or os.path.basename(root)
        self.raw = os.path.join(root, "raw"); os.makedirs(self.raw, exist_ok=True)
        self.receipts = os.path.join(root, "RECEIPTS.csv")
        self.stopfile = os.path.join(root, "STOPPED_HOSTS.txt")
        self.auditlog = os.path.join(root, "audit_gap_1210.csv")
        self.last = 0.0
        self.robots = {}
        self.audited = {}
        self.done, self.status = {}, {}
        if os.path.exists(self.receipts):
            for r in csv.DictReader(open(self.receipts, newline="", encoding="utf-8")):
                self.status[r["url"]] = r["http_status"]
                if r["http_status"] == "200" and r["raw_path"] and os.path.exists(os.path.join(root, r["raw_path"])):
                    self.done[r["url"]] = r["raw_path"]
        else:
            csv.writer(open(self.receipts, "w", newline="")).writerow(["url", "retrieved_at", "http_status", "bytes", "sha256", "raw_path"])
        self.stopped = set()
        for p in (self.stopfile, os.path.join(os.path.dirname(root), "STOPPED_HOSTS.txt")):
            if os.path.exists(p):
                for line in open(p):
                    if line.strip(): self.stopped.add(line.split()[0])
        self.opener = urllib.request.build_opener(_NoRedirect)

    def audit(self, url):
        host = urllib.parse.urlparse(url).hostname.lower()
        if host in self.stopped: raise HostStopped(host)
        if host not in self.robots: self.robots[host] = source_audit.robots(host)
        http, text = self.robots[host]
        c = source_audit.classify(url, http, text)
        ok = c["script"] in OPEN and c["claude_agent"] in OPEN
        key = (host, url.split("?")[0].rsplit("/", 1)[0])
        if key not in self.audited:
            self.audited[key] = ok
            new = not os.path.exists(self.auditlog)
            with open(self.auditlog, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new: w.writerow(["checked_at", "host", "example_url", "robots_http", "status", "claude_agent", "script"])
                w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), host, url, http, c["status"], c["claude_agent"], c["script"]])
        if not ok: raise Refused(f"{c['status']} {url}")
        return c

    def stop(self, host, why):
        self.stopped.add(host)
        with open(self.stopfile, "a") as f:
            f.write(f"{host} {self.tag} {why}; no retry, no bypass\n")
        print("STOPPED HOST", host, why, flush=True)

    def _name(self, url):
        p = urllib.parse.urlparse(url)
        s = (p.netloc + p.path + ("_" + p.query if p.query else "")).strip("/")
        s = re.sub(r"[^A-Za-z0-9._-]+", "_", s)
        if len(s) > 180: s = s[:150] + "_" + hashlib.sha1(url.encode()).hexdigest()[:12]
        return s + ".gz"

    def _record(self, url, status, body, raw_path):
        with open(self.receipts, "a", newline="") as f:
            csv.writer(f).writerow([url, datetime.now(timezone.utc).isoformat(timespec="seconds"), status, len(body), hashlib.sha256(body).hexdigest(), raw_path])
        self.status[url] = str(status)

    def get_one(self, url, headers=None):
        if url in self.done:
            return 200, gzip.open(os.path.join(self.root, self.done[url])).read(), None
        self.audit(url)
        host = urllib.parse.urlparse(url).hostname.lower()
        dt = time.time() - self.last
        if dt < self.delay: time.sleep(self.delay - dt)
        self.last = time.time()
        h = {"User-Agent": UA, "Accept-Encoding": "identity"}
        if headers: h.update(headers)
        status, body, loc = None, b"", None
        for attempt in range(3):
            try:
                resp = self.opener.open(urllib.request.Request(url, headers=h), timeout=60)
                status, body = resp.status, resp.read(); break
            except urllib.error.HTTPError as e:
                status, body = e.code, (e.read() if e.fp else b""); loc = e.headers.get("Location"); break
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, OSError) as e:
                if attempt == 2:
                    self._record(url, "ERR:" + type(e).__name__, b"", ""); return None, b"", None
                time.sleep(8)
            self.last = time.time()
        self.last = time.time()
        if status in (403, 429):
            self._record(url, status, body, ""); self.stop(host, f"HTTP {status} at {url}"); raise HostStopped(host)
        if status == 200 and CHALLENGE.search(body[:60000]) and len(body) < 60000:
            self._record(url, "challenge", body, ""); self.stop(host, f"challenge/CAPTCHA page at {url}"); raise HostStopped(host)
        if status in (301, 302, 303, 307, 308):
            loc = urllib.parse.urljoin(url, loc or "")
            self._record(url, status, body, ""); return status, b"", loc
        raw_path = ""
        if status == 200:
            raw_path = os.path.join("raw", self._name(url))
            with gzip.open(os.path.join(self.root, raw_path), "wb") as f: f.write(body)
            self.done[url] = raw_path
        self._record(url, status, body, raw_path)
        return status, body, None

    def get(self, url, max_hops=4, headers=None):
        cur = url
        for _ in range(max_hops):
            st, body, loc = self.get_one(cur, headers)
            if st in (301, 302, 303, 307, 308) and loc: cur = loc; continue
            return st, body, cur
        return None, b"", cur
