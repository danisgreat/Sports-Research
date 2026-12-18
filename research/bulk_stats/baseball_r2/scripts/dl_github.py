"""raw.githubusercontent.com: Chadwick Bureau mirror of Retrosheet (2021-2025: game logs, event files, rosters, teams)
and the Chadwick Register (people ids). Resumable, one connection, 1.2 s gap."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
R = "https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons/"
POST = ["ALWC", "NLWC", "ALD1", "ALD2", "NLD1", "NLD2", "ALDS", "NLDS", "ALCS", "NLCS", "WS", "ASG", "ALS", "NLS", "ALL"]
def main():
    common.log("download_github.log", "start")
    for y in (2021, 2022, 2023, 2024, 2025, 2026):
        s, t = common.fetch_url(f"{R}{y}/TEAM{y}")
        if s != 200: common.log("download_github.log", f"{y} TEAM status {s}: season not published"); continue
        teams = [l.split(",") for l in t.decode("latin1").splitlines() if l.strip()]
        common.fetch_url(f"{R}{y}/GL{y}.TXT")
        for tm in teams:
            code, lg = tm[0], tm[1]
            if code == "ALS": continue
            ext = "EVA" if lg == "A" else "EVN"
            common.fetch_url(f"{R}{y}/{y}{code}.{ext}")
            common.fetch_url(f"{R}{y}/{code}{y}.ROS")
        for p in POST: common.fetch_url(f"{R}{y}/{y}{p}.EVE")
        common.log("download_github.log", f"retrosheet {y} done")
    for h in "0123456789abcdef":
        common.fetch_url(f"https://raw.githubusercontent.com/chadwickbureau/register/master/data/people-{h}.csv")
    common.fetch_url("https://raw.githubusercontent.com/chadwickbureau/register/master/README.md")
    common.fetch_url("https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/README.md")
    common.log("download_github.log", "done")
if __name__ == "__main__": main()
