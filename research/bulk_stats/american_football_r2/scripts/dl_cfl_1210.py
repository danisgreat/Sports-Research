"""CFL 2026 game-tracker pages from cfl.ca (robots ALLOWED for the full path, audited per request by gaplib). Game ids come from the
stats.cfl.ca home page (SSR schedule, stats.cfl.ca robots ALLOWED). The tracker page is a shell: final score appears only in the
recap headline and venue; live/box stats load client-side from a key-gated API (not used). Resumable."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gaplib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = gaplib.Fetcher(ROOT, delay=2.2, tag="american_football_r2")
def log(*a): print(*a, flush=True)
try:
    st, b, _ = F.get("https://stats.cfl.ca/")
    d = json.loads(re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', b.decode(), re.S).group(1))
    def res(i):
        x = d[i]
        if isinstance(x, list): return [res(j) for j in x]
        if isinstance(x, dict): return {k: res(v) for k, v in x.items()}
        return x
    s = res(d[3]['home-schedule'])
    ids = [g["ID"] for k in ("preseason", "season", "semiFinals", "finals") for g in s.get(k, [])]
    log("2026 game ids", len(ids), min(ids), max(ids))
    for i in ids:
        F.get(f"https://cfl.ca/games/{i}")
    F.get("https://stats.cfl.ca/standings"); F.get("https://stats.cfl.ca/stats/teams")
except (gaplib.HostStopped, gaplib.Refused) as e:
    log("STOP", e)
except Exception as e:
    log("ERR", repr(e))
log("finished")
