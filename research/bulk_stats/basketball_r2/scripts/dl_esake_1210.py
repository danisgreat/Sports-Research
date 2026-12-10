"""Greek Basket League (GBL) from the league's own site www.esake.gr (robots.txt 404 -> NO_RULES_FILE; full URL audited per
request by gapx). Round lists /el/action/EsakeResults?idchampionship=<c>&idteam=&idseason=<phase>&series=<NN>; per played
game the server-rendered box score (mode=3: player P, 2PM-A, 3PM-A, FTM-A, REB D/O, AST, BLK, fouls, STL, TO, minutes,
PIR; quarter scores) and play-by-play (mode=2). Newest season first; played games only. Resumable via RECEIPTS."""
import sys, re, html, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "esake_1210", delay=2.2)
H = "https://www.esake.gr"
CHAMPS = [("184645B9", "2026-27"), ("44B80BEB", "2025-26"), ("4820C134", "2024-25"), ("C1AF5EF5", "2023-24"),
          ("DC917125", "2022-23"), ("8C367D67", "2021-22")]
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

try:
    for cid, label in CHAMPS:
        total = 0
        for phase in ("00000001", "00000002"):
            empty_run = 0
            for n in range(1, 41):
                st, page, _ = F.get(f"{H}/el/action/EsakeResults?idchampionship={cid}&idteam=&idseason={phase}&series={n:02d}")
                g = played_games(page) if st == 200 else []
                log(label, phase, f"round {n:02d}", st, "played", len(g))
                if not g:
                    empty_run += 1
                    if empty_run >= 2: break
                    continue
                empty_run = 0
                for gid in g:
                    F.get(f"{H}/el/action/EsakegameView?idgame={gid}&mode=3")
                    F.get(f"{H}/el/action/EsakegameView?idgame={gid}&mode=2")
                total += len(g)
        log("season done", label, "games", total)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
