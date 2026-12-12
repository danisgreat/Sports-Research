"""Target-competition crawler (9 Dec 2026): en.wikipedia.org /wiki/ article pages only (audit: ALLOWED for every reader).
Raw gz pages + RECEIPTS.csv; no parsing into derived tables. Resumable: URLs already in RECEIPTS with status 200 are skipped.
Stages: seeds (season pages of every target league) -> expand (conference pages -> team-season pages for FBS/FCS) -> fetch all.
Priority order: 2026, 2025 first, then 2024..2021. One connection, 2.5 s between requests. Stops the host on 403/429."""
import os, re, sys, gzip, csv, time, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, "/home/user/Sports-Research")
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = "https://en.wikipedia.org/wiki/"
YEARS = [2026, 2025, 2024, 2023, 2022, 2021]

def audit_ok():
    import ml.source_audit as s
    r = s.audit([W + "2025_NCAA_Division_I_FBS_football_season"])[0]
    ok = r["script"] in ("ALLOWED", "NO_RULES_FILE") and r["claude_agent"] in ("ALLOWED", "NO_RULES_FILE")
    if not ok:
        print("AUDIT REFUSED", r["script"], r["claude_agent"]); sys.exit(2)

def seeds():
    u = []
    for y in YEARS:
        u += [W + f"{y}_NCAA_Division_I_FBS_football_season", W + f"{y}_NCAA_Division_I_FCS_football_season",
              W + f"{y}_NCAA_Division_I_football_rankings"]
    for y in (2025, 2024, 2023, 2022, 2021):
        u += [W + f"{y}%E2%80%93{str(y+1)[2:]}_NCAA_football_bowl_games", W + f"{y}%E2%80%93{str(y+1)[2:]}_College_Football_Playoff"]
    u.append(W + "2026%E2%80%9327_NCAA_football_bowl_games")
    u.append(W + "2026%E2%80%9327_College_Football_Playoff")
    for y in YEARS:
        u += [W + f"{y}_UFL_season", W + f"{y}_European_League_of_Football_season", W + f"{y}_German_Football_League_season",
              W + f"{y}_X-League_season", W + f"{y}_LFA_season", W + f"{y}_Liga_de_F%C3%BAtbol_Americano_Profesional_season",
              W + f"{y}_USFL_season", W + f"{y}_XFL_season", W + f"{y}_GFL2_season", W + f"{y}_German_Football_League_2_season",
              W + f"{y}_Japan_X_Bowl", W + f"{y}_Japan_X-League_season"]
    for t in ["IFAF_World_Championship", "IFAF_Under-19_World_Championship", "IFAF_Women%27s_World_Championship",
              "UFL", "European_League_of_Football", "German_Football_League", "X-League_(Japan)", "Liga_de_F%C3%BAtbol_Americano_Profesional",
              "American_Football_World_Championship", "IFAF_Europe", "IFAF_World_Championship_2024", "2024_IFAF_World_Championship",
              "2025_IFAF_World_Championship", "2024_IFAF_Flag_Football_World_Championship", "2023_IFAF_Under-20_World_Championship",
              "German_Bowl", "Japan_X_Bowl", "Samurai_Bowl", "K%C5%8Dshien_Bowl", "Mexico_Bowl", "Euro_Bowl", "ELF_Championship_Game",
              "ELF_Championship_Game_2024", "2024_ELF_Championship_Game", "2023_ELF_Championship_Game", "2022_ELF_Championship_Game",
              "2021_ELF_Championship_Game", "2025_ELF_Championship_Game", "UFL_Championship_Game", "2025_UFL_Championship_Game",
              "2026_UFL_Championship_Game", "2024_UFL_Championship_Game", "2026_Super_Bowl_LX", "Super_Bowl_LX"]:
        u.append(W + t)
    return u

def read(f, url):
    p = f.done.get(url)
    return gzip.open(os.path.join(ROOT, p)).read().decode("utf-8", "replace") if p else ""

def links(html, pat):
    out = []
    for m in re.finditer(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"', html):
        t = urllib.parse.quote(urllib.parse.unquote(__import__("html").unescape(m.group(1))), safe="/%()',-._~:")
        if re.fullmatch(pat, t) and t not in out:
            out.append(t)
    return out

def main():
    audit_ok()
    f = Fetcher(ROOT, delay=2.5)
    def fetch(u):
        u = u.encode("ascii", "ignore").decode() if False else u
        if u in f.done or f.status.get(u) in ("404", "410"):
            return
        st, body, fu = f.get(u, max_hops=3)
        if st != 200:
            print("FAIL", st, u, flush=True)
    try:
        for u in seeds():
            fetch(u)
        print("seeds done", flush=True)
        # expand FBS/FCS: season page -> conference season pages -> team season pages
        team_urls = []
        for y in YEARS:
            for lvl in ("FBS", "FCS"):
                su = W + f"{y}_NCAA_Division_I_{lvl}_football_season"
                html = read(f, su)
                confs = links(html, rf"{y}_[^/]+_football_season")
                confs = [c for c in confs if "NCAA" not in c and "bowl" not in c.lower()]
                for c in confs:
                    cu = W + c
                    fetch(cu)
                    ch = read(f, cu)
                    for t in links(ch, rf"{y}_[^/]+_football_team"):
                        tu = W + t
                        if tu not in team_urls:
                            team_urls.append((y, lvl, tu)) if False else team_urls.append(tu)
                # independents / pages linked straight from the season page
                for t in links(html, rf"{y}_[^/]+_football_team"):
                    if W + t not in team_urls:
                        team_urls.append(W + t)
        print("team urls", len(team_urls), flush=True)
        with open(os.path.join(ROOT, "data_manifest_team_urls.txt"), "w") as m:
            m.write("\n".join(team_urls))
        n = 0
        for u in team_urls:
            fetch(u)
            n += 1
            if n % 25 == 0:
                print("progress", n, len(team_urls), flush=True)
        print("DONE", flush=True)
    except HostStopped as e:
        print("HOST STOPPED", e, flush=True)
        open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write("en.wikipedia.org\n")

if __name__ == "__main__":
    main()
