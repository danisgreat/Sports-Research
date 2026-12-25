"""Shared polite downloader: every refresh tool uses it, so they obey one rate limit per site between them.
CLI:  python polite_fetch.py URL OUTFILE [--min-gap SECONDS]
API:  from polite_fetch import get; status, body, path = get(url, outfile)
Rules: one request at a time per host across all processes; >=5 s gap on flashscore.com (its robots.txt asks ClaudeBot for 5 s),
>=1 s elsewhere; robots.txt obeyed; cached files are never refetched; 401/403/429 or a bot check blocks that site for good:
the marker <host>.BLOCKED in the locks folder stays, and no other address or name is tried. Locks and the log are kept outside the project,
in ~/sports_private_data/polite_fetch (or $POLITE_FETCH_HOME)."""
import sys, os, time, json, hashlib, urllib.request, urllib.error, urllib.robotparser
from urllib.parse import urlsplit
from pathlib import Path
R = Path(os.environ.get("POLITE_FETCH_HOME") or Path.home() / "sports_private_data" / "polite_fetch")
LK, LOG = R / "locks", R / "fetch_log.jsonl"
LK.mkdir(parents=True, exist_ok=True)
UA = "ClaudeBot/1.0 (research; polite single-thread fetch)"
GAPS = {"www.flashscore.com": 5.2, "flashscore.com": 5.2}
class Blocked(Exception): pass
class Lock:
    def __init__(s, name): s.p = LK / (name + ".lock")
    def __enter__(s):
        while True:
            try:
                s.f = os.open(s.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(s.f, str(os.getpid()).encode()); return s
            except (FileExistsError, PermissionError):
                try:
                    if time.time() - s.p.stat().st_mtime > 180: s.p.unlink()
                except OSError: pass
                time.sleep(0.2)
    def __exit__(s, *a):
        os.close(s.f)
        for _ in range(50):
            try: s.p.unlink(); return
            except FileNotFoundError: return
            except OSError: time.sleep(0.1)
_rp = {}
def _raw(url, timeout=60, headers=None):
    q = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(q, timeout=timeout) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
def _robots(sp):
    if sp.netloc in _rp: return _rp[sp.netloc]
    rp = urllib.robotparser.RobotFileParser(); f = LK / (sp.netloc.replace(":", "_") + ".robots")
    if f.exists() and time.time() - f.stat().st_mtime < 86400: txt = f.read_text(encoding="utf8")
    else:
        try: st, b = _raw(f"{sp.scheme}://{sp.netloc}/robots.txt", 30); txt = b.decode("utf8", "replace") if st == 200 else ""
        except Exception: txt = ""
        f.write_text(txt, encoding="utf8")
    rp.parse(txt.splitlines()); _rp[sp.netloc] = rp; return rp
def get(url, out, min_gap=None, headers=None, force=False):
    out = Path(out)
    if out.exists() and not force: return 200, out.read_bytes(), out
    sp = urlsplit(url); host = sp.netloc; key = host.replace(":", "_"); bl = LK / (key + ".BLOCKED")
    if bl.exists(): raise Blocked(f"{host} blocked us earlier: {bl.read_text()}. Use another source.")
    rp = _robots(sp)
    if not rp.can_fetch("ClaudeBot", url): raise Blocked(f"robots.txt of {host} disallows {url}")
    gap = max(min_gap or 0, GAPS.get(host, 1.0), float(rp.crawl_delay("ClaudeBot") or 0))
    with Lock(key):
        last = LK / (key + ".last")
        if last.exists():
            w = gap - (time.time() - last.stat().st_mtime)
            if w > 0: time.sleep(w)
        try: st, body = _raw(url, headers=headers)
        except Exception as e: st, body = 0, repr(e).encode()
        last.write_text(str(time.time()))
        with LOG.open("a", encoding="utf8") as h:
            h.write(json.dumps(dict(t=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), url=url, status=st, n=len(body), sha256=hashlib.sha256(body).hexdigest(), out=str(out))) + "\n")
    if st in (401, 403, 429) or b"Just a moment" in body[:3000] or b"_Incapsula_" in body[:3000]:
        bl.write_text(f"status {st} at {time.ctime()} {url}"); raise Blocked(f"{host} refused ({st}); stop using it")
    if st == 200:
        out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(body)
    return st, body, out
if __name__ == "__main__":
    g = float(sys.argv[sys.argv.index("--min-gap") + 1]) if "--min-gap" in sys.argv else None
    st, b, p = get(sys.argv[1], sys.argv[2], g); print(st, len(b), p)
