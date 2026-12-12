"""ESAKE playoff gap-fill (11 Dec 2026). Seasons 2023-24, 2024-25, 2025-26 take series codes 201/202/203 (QF1-3), 301/302 (SF),
401-405 (Final) for phase 00000002; dl_esake_1210.py sent 01-40, which the site ignores for these seasons. Same Fetcher, same
raw folder (raw/esake_1210) and receipts, so already-saved URLs are served from the cache and not refetched. Probe codes (one page
each, no box fetch unless the page lists played games) check that no other series code exists; 2021-22, 2022-23 and 2026-27 get a
single 201 probe. Played games only, games dated after the 9 Dec 2026 cutoff are not fetched. Original source, >= 2.2 s between requests."""
import sys, re, html, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "esake_1210", delay=2.2)
H = "https://www.esake.gr"
PLAN = [("44B80BEB", "2025-26"), ("4820C134", "2024-25"), ("C1AF5EF5", "2023-24")]
CODES = [201, 202, 203, 301, 302, 401, 402, 403, 404, 405]
PROBES = [204, 303, 304, 406, 501]
OTHER = [("184645B9", "2026-27"), ("DC917125", "2022-23"), ("8C367D67", "2021-22")]
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def played_games(page):
    s = page.decode("utf8", "replace")
    out = []
    for chunk in s.split('class="esake-program-game"')[1:]:
        ids = re.findall(r"EsakegameView\?idgame=([0-9A-F]{8})&(?:amp;)?mode=3", chunk)
        txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", chunk)))
        if ids and re.search(r"\d+ Q1 \d+", txt):
            out.append(ids[0])
    return list(dict.fromkeys(out))

def url(cid, n): return f"{H}/el/action/EsakeResults?idchampionship={cid}&idteam=&idseason=00000002&series={n}"

try:
    for cid, label in PLAN:
        seen = set()
        for n in CODES + PROBES:
            st, page, _ = F.get(url(cid, n))
            g = played_games(page) if st == 200 else []
            new = [x for x in g if x not in seen]
            log(label, "series", n, st, "played", len(g), "new", len(new))
            for gid in new:
                F.get(f"{H}/el/action/EsakegameView?idgame={gid}&mode=3")
                F.get(f"{H}/el/action/EsakegameView?idgame={gid}&mode=2")
            seen.update(g)
        log("season done", label, "unique played games", len(seen))
    for cid, label in OTHER:
        st, page, _ = F.get(url(cid, 201))
        g = played_games(page) if st == 200 else []
        log(label, "probe series 201", st, "played", len(g), "(no box fetch for probes)")
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
