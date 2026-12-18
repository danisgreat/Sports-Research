"""Cuban Serie Nacional season player statistics from www.beisbolencuba.com (robots ALLOWED for scripts and claude agent, audited per request by gapx):
per series, per team: batting (/estadisticas/hits/<team>.html lists every batter with VB C H 2B 3B HR CI AVE OBP SLU BR CR DB BB SO) and pitching
(/estadisticas/juegos-lanzados/<team>.html). Season totals, no per-game data. Series 2020-21, 2022, 2023, 2024, 2025-26, 2026-27 (series slugs as the site names them).
source_type=original (fan-run statistics site; the site's own tables). Pronostico/forecast pages are not requested. Gap fill 12 Dec 2026."""
import sys, os, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BR = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
def log(m):
    with open(os.path.join(BR, "cuba_dl_1212.log"), "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
TEAMS = "artemisa camaguey ciego-de-avila cienfuegos granma guantanamo holguin industriales isla-de-la-juventud las-tunas matanzas mayabeque pinar-del-rio santi-spiritus santiago-de-cuba villa-clara".split()
SERIES = ["serie-nacional-beisbol-2025-2026", "serie-nacional-beisbol-2024", "serie-nacional-beisbol-2023", "serie-nacional-beisbol-2022", "serie-nacional-beisbol-2020-2021", "serie-nacional-beisbol-2026-2027"]
def main():
    f = gapx.Fetcher("baseball_r2", "cuba_1212", delay=2.2)
    try:
        for s in SERIES:
            base = f"https://www.beisbolencuba.com/series/{s}"
            for u in (base, base + "/todos-contra/posiciones"):
                st, b, _ = f.get(u)
                if st != 200: log(f"{u} status {st}")
            bad = 0
            for t in TEAMS:
                for cat in ("hits", "juegos-lanzados"):
                    st, b, _ = f.get(f"{base}/estadisticas/{cat}/{t}.html")
                    if st != 200: log(f"{s} {cat} {t} status {st}"); bad += 1
            log(f"{s} done, non-200 pages {bad}")
    except (gapx.HostStopped, gapx.Refused) as e:
        log(f"STOP {e}"); return 2
    log("finished"); return 0
if __name__ == "__main__": sys.exit(main())
