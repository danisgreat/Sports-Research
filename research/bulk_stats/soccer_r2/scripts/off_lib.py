"""Helper for official-site probes (soccer_r2). One connection per host, 2.5 s spacing (10 s zenodo)."""
import sys, os, re, gzip, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped, Refused
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(ROOT, delay=2.6)
CHALLENGE = re.compile(rb"just a moment|captcha|cf-chl|challenge-platform|attention required|access denied|akamai|incapsula|perimeterx|are you a human", re.I)

def stop(host, why):
    with open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a") as f:
        f.write(f"{host} | 2026-12-10 | {why}; no retry, no bypass\n")
    F.stopped.add(host)

def get(url, name, refetch=False):
    """Returns (status, body|None). Detects challenge pages (HTTP 200 body or 4xx/5xx) and stops the host."""
    import urllib.parse
    host = urllib.parse.urlparse(url).hostname
    if host in F.stopped:
        raise HostStopped(host)
    try:
        st, body = F.get(url, name, refetch=refetch)
    except HostStopped as e:
        raise
    if body and st == 200 and len(body) < 20000 and CHALLENGE.search(body[:20000]):
        stop(host, f"challenge-like page (HTTP 200) at {url}")
        raise HostStopped(host)
    return st, body
