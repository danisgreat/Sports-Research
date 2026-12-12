"""KBO per-player pages from eng.koreabaseball.com (robots ALLOWED for scripts, audited per request by gapx), 2026 season:
team batting / pitching lists -> player ids (pcode) -> /Teams/PlayerInfo{Hitter,Pitcher}/GameLogs.aspx?pcode= (per-game log of the current
season) and Summary.aspx?pcode= (year-by-year career table). Gap fill 12 Dec 2026. Resumable (raw/kbo_players_1212/RECEIPTS.csv).
Saved compact: ASP.NET hidden state fields are blanked and the Salary line is removed BY NAME (banned field) before saving."""
import sys, os, re, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
BR = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
LOG = os.path.join(BR, "kbo_players_dl_1212.log")
TEAMS = ["HT", "SS", "LG", "OB", "KT", "SK", "LT", "HH", "NC", "WO"]
def log(m):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
def clean(body):
    t = body.decode("utf8", "replace")
    t = re.sub(r'(<input type="hidden" name="__(?:VIEWSTATE|EVENTVALIDATION)"[^>]*value=")[^"]*(")', r"\1\2", t)
    t = re.sub(r"<li><span><b>Salary</b>.*?</span></li>", "", t, flags=re.S)
    return t.encode("utf8")
def main():
    f = gapx.Fetcher("baseball_r2", "kbo_players_1212", delay=2.2, transform=clean)
    bat, pit = [], []
    try:
        for t in TEAMS:
            for p in ("Stats/BattingByTeams.aspx", "Stats/BattingByTeams02.aspx", "Stats/PitchingByTeams.aspx", "Stats/PitchingByTeams02.aspx"):
                st, b, _ = f.get(f"https://eng.koreabaseball.com/{p}?codeTeam={t}")
                if st != 200: log(f"{p} {t} status {st}"); continue
                ids = re.findall(r"pcode=(\d+)", gapx.gzip.open(os.path.join(f.folder, f.done[f"https://eng.koreabaseball.com/{p}?codeTeam={t}"])).read().decode("utf8", "replace"))
                (bat if "Batting" in p else pit).extend(ids)
        bat = list(dict.fromkeys(bat)); pit = list(dict.fromkeys(pit))
        log(f"batters {len(bat)} pitchers {len(pit)}")
        for kind, ids in (("Hitter", bat), ("Pitcher", pit)):
            for pc in ids:
                for pg in ("GameLogs", "Summary"):
                    st, b, _ = f.get(f"https://eng.koreabaseball.com/Teams/PlayerInfo{kind}/{pg}.aspx?pcode={pc}")
                    if st != 200: log(f"{kind} {pg} {pc} status {st}")
    except (gapx.HostStopped, gapx.Refused) as e:
        log(f"STOP {e}"); return 2
    log("finished"); return 0
if __name__ == "__main__": sys.exit(main())
