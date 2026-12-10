"""Polite, resumable fetcher with receipts (RULES.md). Usage: F = Fetcher(sport_dir); body = F.get(url, raw_name)."""
import csv, gzip, hashlib, os, sys, time, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone
sys.path.insert(0, "/home/user/Sports-Research")
from ml import source_audit  # repository's own audit (read-only use)

UA = "Mozilla/5.0 (research data download)"
RFIELDS = ["url", "retrieved_at", "http_status", "bytes", "sha256", "raw_path"]


BLOCKED_HOSTS = {"en.wikipedia.org"}  # coordinator stop 2026-12-10 (HTTP 429 on 9 Dec)


class HostStopped(Exception):
    pass


class Refused(Exception):
    pass


class Fetcher:
    def __init__(self, sport_dir, delay=1.2):
        self.dir = sport_dir
        self.receipts = os.path.join(sport_dir, "RECEIPTS.csv")
        self.stopfile = os.path.join(sport_dir, "STOPPED_HOSTS.txt")
        self.auditlog = os.path.join(sport_dir, "AUDIT_LOG.csv")
        self.delay = delay
        self.last = {}
        self.robots = {}
        self.done = {}
        if os.path.exists(self.receipts):
            with open(self.receipts, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    self.done[r["url"]] = r
        self.stopped = set()
        if os.path.exists(self.stopfile):
            self.stopped = set(open(self.stopfile).read().split())
        self.audited_paths = set()

    def _check(self, url):
        host = urllib.parse.urlparse(url).hostname.lower()
        if host in self.stopped or host in BLOCKED_HOSTS:
            raise HostStopped(host)
        if host not in self.robots:
            self.robots[host] = source_audit.robots(host)
        http, text = self.robots[host]
        c = source_audit.classify(url, http, text)
        # path type key: host + first two path segments
        key = (host, "/".join(urllib.parse.urlparse(url).path.split("/")[:3]))
        if key not in self.audited_paths:
            self.audited_paths.add(key)
            new = not os.path.exists(self.auditlog)
            with open(self.auditlog, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["checked_at", "host", "path_type", "example_url", "robots_http", "claude_agent", "script", "status"])
                w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), host, key[1], url, http,
                            c["claude_agent"], c["script"], c["status"]])
        if c["script"] not in source_audit.OPEN or c["claude_agent"] not in source_audit.OPEN:
            raise Refused(f"{c['status']} {url}")

    def raw_body(self, url):
        r = self.done.get(url)
        if not r or r["http_status"] != "200":
            return None
        with gzip.open(os.path.join(self.dir, r["raw_path"]), "rb") as f:
            return f.read()

    def get(self, url, raw_name, refetch=False, sanitize=None):
        """Returns (status, body or None). Cached if already in RECEIPTS (unless refetch)."""
        if url in self.done and not refetch:
            r = self.done[url]
            return int(r["http_status"]), self.raw_body(url)
        self._check(url)
        host = urllib.parse.urlparse(url).hostname.lower()
        wait = self.delay - (time.time() - self.last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        p = urllib.parse.urlsplit(url)
        req_url = urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path, safe="/%:@-._~!$&'()*+,;="), p.query, ""))  # UTF-8 percent-encode
        req = urllib.request.Request(req_url, headers={"User-Agent": UA})
        status, body = None, b""
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status, body = resp.status, resp.read()
                final = resp.geturl()
                if urllib.parse.urlparse(final).hostname != urllib.parse.urlparse(url).hostname:
                    self._check(final)
        except urllib.error.HTTPError as e:
            status, body = e.code, e.read() or b""
        except Exception as e:
            self.last[host] = time.time()
            raise
        self.last[host] = time.time()
        raw_path = ""
        orig = body
        if body and sanitize is not None and status == 200:
            body = sanitize(body)
            new_s = not os.path.exists(os.path.join(self.dir, "SANITIZED.csv"))
            with open(os.path.join(self.dir, "SANITIZED.csv"), "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new_s:
                    w.writerow(["url", "raw_path", "original_sha256", "stored_sha256", "note"])
                w.writerow([url, os.path.join("raw", raw_name + ("" if raw_name.endswith(".gz") else ".gz")),
                            hashlib.sha256(orig).hexdigest(), hashlib.sha256(body).hexdigest(),
                            "betting/odds fields removed by name before storage (RULES.md rule 3)"])
        if body:
            raw_path = os.path.join("raw", raw_name + ("" if raw_name.endswith(".gz") else ".gz"))
            full = os.path.join(self.dir, raw_path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with gzip.open(full, "wb") as f:
                f.write(body)
        row = dict(url=url, retrieved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), http_status=str(status),
                   bytes=str(len(orig)), sha256=hashlib.sha256(orig).hexdigest(), raw_path=raw_path)
        new = not os.path.exists(self.receipts)
        with open(self.receipts, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=RFIELDS)
            if new:
                w.writeheader()
            w.writerow(row)
        self.done[url] = row
        if status in (403, 429):
            self.stopped.add(host)
            with open(self.stopfile, "a") as f:
                f.write(host + "\n")
            raise HostStopped(f"{host} HTTP {status}")
        return status, (body if status == 200 else None)
