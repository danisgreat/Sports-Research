"""Polite resumable fetcher: one connection, fixed delay, manual redirects, raw gz + RECEIPTS.csv."""
import csv, gzip, hashlib, os, re, time, urllib.parse, urllib.request, urllib.error, http.client
from datetime import datetime, timezone

UA = "Mozilla/5.0 (research data download)"

class HostStopped(Exception):
    pass

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

class Fetcher:
    def __init__(self, root, delay=1.5):
        self.root = root
        self.raw = os.path.join(root, "raw")
        os.makedirs(self.raw, exist_ok=True)
        self.receipts = os.path.join(root, "RECEIPTS.csv")
        self.redir_file = os.path.join(self.raw, "_redirects.csv")
        self.delay = delay
        self.last = 0.0
        self.stopped = set()
        _sf = os.path.join(root, 'STOPPED_HOSTS.txt')
        if os.path.exists(_sf): self.stopped = set(open(_sf).read().split())  # host-level stops (incl. en.wikipedia.org, 10 Dec 2026)
        self.done = {}      # url -> raw_path (status 200)
        self.redirs = {}    # url -> location
        self.status = {}    # url -> last status
        if os.path.exists(self.receipts):
            for r in csv.DictReader(open(self.receipts, newline="")):
                self.status[r["url"]] = r["http_status"]
                if r["http_status"] == "200" and r["raw_path"] and os.path.exists(os.path.join(root, r["raw_path"])):
                    self.done[r["url"]] = r["raw_path"]
        else:
            with open(self.receipts, "w", newline="") as f:
                csv.writer(f).writerow(["url", "retrieved_at", "http_status", "bytes", "sha256", "raw_path"])
        if os.path.exists(self.redir_file):
            for r in csv.reader(open(self.redir_file, newline="")):
                if len(r) == 2:
                    self.redirs[r[0]] = r[1]
        self.opener = urllib.request.build_opener(_NoRedirect)

    def _name(self, url):
        p = urllib.parse.urlparse(url)
        s = (p.netloc + p.path + ("_" + p.query if p.query else "")).strip("/")
        s = re.sub(r"[^A-Za-z0-9._-]+", "_", s)
        if len(s) > 180:
            s = s[:150] + "_" + hashlib.sha1(url.encode()).hexdigest()[:12]
        return s + ".gz"

    def _record(self, url, status, body, raw_path):
        with open(self.receipts, "a", newline="") as f:
            csv.writer(f).writerow([url, datetime.now(timezone.utc).isoformat(timespec="seconds"), status,
                                    len(body), hashlib.sha256(body).hexdigest(), raw_path])
        self.status[url] = str(status)

    def _wait(self):
        dt = time.time() - self.last
        if dt < self.delay:
            time.sleep(self.delay - dt)
        self.last = time.time()

    def post_multipart(self, url, fields):
        """POST multipart form (as the site's own page script does). Cached under key url#POST:k=v&..."""
        key = url + "#POST:" + "&".join(f"{k}={v}" for k, v in fields.items())
        if key in self.done:
            return 200, gzip.open(os.path.join(self.root, self.done[key])).read()
        host = urllib.parse.urlparse(url).netloc
        if host in self.stopped:
            raise HostStopped(host)
        boundary = "----researchboundary7MA4YWxkTrZu0gW"
        body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                        for k, v in fields.items()) + f"--{boundary}--\r\n".encode()
        self._wait()
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "User-Agent": UA, "Accept-Encoding": "identity", "X-Requested-With": "XMLHttpRequest",
            "Content-Type": f"multipart/form-data; boundary={boundary}"})
        try:
            resp = self.opener.open(req, timeout=60)
            status, data = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, data = e.code, (e.read() if e.fp else b"")
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as e:
            self._record(key, "ERR:" + type(e).__name__, b"", "")
            return None, b""
        if status in (429, 403):
            self._record(key, status, data, "")
            self.stopped.add(host)
            raise HostStopped(f"{host} HTTP {status} at {key}")
        raw_path = ""
        if status == 200:
            raw_path = os.path.join("raw", self._name(key.replace("#POST:", "_POST_")))
            with gzip.open(os.path.join(self.root, raw_path), "wb") as f:
                f.write(data)
            self.done[key] = raw_path
        self._record(key, status, data, raw_path)
        return status, data

    def get_one(self, url, headers=None):
        """One HTTP request (no redirect follow). Returns (status, body, location). Cached if done."""
        if url in self.done:
            return 200, gzip.open(os.path.join(self.root, self.done[url])).read(), None
        if url in self.redirs:
            return 301, b"", self.redirs[url]
        host = urllib.parse.urlparse(url).netloc
        if host in self.stopped:
            raise HostStopped(host)
        self._wait()
        h = {"User-Agent": UA, "Accept-Encoding": "identity"}
        if headers:
            h.update(headers)
        req = urllib.request.Request(url, headers=h)
        loc = None
        for attempt in range(3):
            try:
                resp = self.opener.open(req, timeout=60)
                status, body = resp.status, resp.read()
                break
            except urllib.error.HTTPError as e:
                status, body = e.code, e.read() if e.fp else b""
                loc = e.headers.get("Location")
                break
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as e:
                if attempt == 2:
                    self._record(url, "ERR:" + type(e).__name__, b"", "")
                    return None, b"", None
                time.sleep(10)
                self._wait()
        if status in (429, 403):
            self._record(url, status, body, "")
            self.stopped.add(host)
            raise HostStopped(f"{host} HTTP {status} at {url}")
        if status in (301, 302, 303, 307, 308):
            loc = urllib.parse.urljoin(url, loc or "")
            self._record(url, status, body, "")
            with open(self.redir_file, "a", newline="") as f:
                csv.writer(f).writerow([url, loc])
            self.redirs[url] = loc
            return status, b"", loc
        raw_path = ""
        if status == 200:
            raw_path = os.path.join("raw", self._name(url))
            with gzip.open(os.path.join(self.root, raw_path), "wb") as f:
                f.write(body)
            self.done[url] = raw_path
        self._record(url, status, body, raw_path)
        return status, body, None

    def get(self, url, max_hops=4, headers=None):
        """Follow redirects manually (each hop is a delayed request). Returns (status, body, final_url)."""
        cur = url
        for _ in range(max_hops):
            st, body, loc = self.get_one(cur, headers)
            if st in (301, 302, 303, 307, 308) and loc:
                cur = loc
                continue
            return st, body, cur
        return None, b"", cur
