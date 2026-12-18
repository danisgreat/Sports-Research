"""Follow-up crawl (9 Dec 2026): real en.wikipedia.org titles found in saved overview pages (GFL, GFL2, German Bowl, X-League/Japan X Bowl/Rice Bowl,
UFL playoffs, ELF successors, LFA, IFAF). en.wikipedia.org /wiki/ HTML only; one connection, 2.5 s; stops on 403/429. Resumable via RECEIPTS.csv."""
import os, re, sys, time, subprocess
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, "/home/user/Sports-Research")
from politefetch import Fetcher, HostStopped
from targets_crawl import audit_ok, links, read, W, ROOT

STATIC = ["2020_German_Football_League", "2021_German_Football_League", "2022_German_Football_League", "2023_German_Football_League",
  "2024_German_Football_League", "2025_German_Football_League", "2026_German_Football_League", "German_Football_League_2", "German_Bowl",
  "German_Bowl_XL", "German_Bowl_XLI", "German_Bowl_XLII", "German_Bowl_XLIII", "German_Bowl_XLIV", "German_Bowl_XLV", "German_Bowl_XLVI", "German_Bowl_XLVII",
  "German_Junior_Bowl", "GFL2", "2025_German_Football_League_2", "2024_German_Football_League_2", "2023_German_Football_League_2",
  "Japan_X_Bowl", "Rice_Bowl", "Koshien_Bowl", "Tokyo_Bowl", "Pearl_Bowl", "Green_Bowl", "Asahi_Soft_Drink_Challengers", "All_X-League_Team",
  "List_of_defunct_X-League_franchises", "X-League_Challenge", "Xleague_Challenge", "Japan_American_Football_Association",
  "71st_Rice_Bowl", "72nd_Rice_Bowl", "73rd_Rice_Bowl", "74th_Rice_Bowl", "75th_Rice_Bowl", "76th_Rice_Bowl", "77th_Rice_Bowl", "78th_Rice_Bowl", "79th_Rice_Bowl",
  "2026_United_Bowl", "United_Bowl_(UFL)", "2025_UFL_championship_game", "2024_UFL_championship_game", "United_Football_League_(2024%E2%80%93present)",
  "2027_UFL_season", "2026_UFL_draft", "2026_UFL_playoffs", "2025_UFL_playoffs",
  "2021_ELF_season", "ELF_season", "2026_European_Football_Alliance_season", "2026_American_Football_League_Europe_season", "European_Football_Alliance",
  "American_Football_League_Europe", "ELF_Championship_Game_2025", "2025_ELF_playoffs", "2025_ELF_Championship_Game", "2025_ELF_Final", "2025_European_League_of_Football_playoffs",
  "Continental_Football_League_(2026)", "Taz%C3%B3n_M%C3%A9xico", "2026_Taz%C3%B3n_M%C3%A9xico", "2025_Taz%C3%B3n_M%C3%A9xico", "2024_Taz%C3%B3n_M%C3%A9xico",
  "Taz%C3%B3n_M%C3%A9xico_XI", "Taz%C3%B3n_M%C3%A9xico_X", "2025_IFAF_World_Championship", "2021_IFAF_World_Championship", "2023_IFAF_World_Championship",
  "IFAF_Americas", "IFAF_Asia", "IFAF_Oceania", "IFAF_U-20_World_Championship", "IFAF_Junior_World_Championship", "2025_IFAF_World_Championship_squads",
  "2025_IFAF_Women%27s_World_Championship", "2024_IFAF_Women%27s_World_Championship", "IFAF_Flag_Football_World_Championship", "2026_IFAF_Flag_Football_World_Championship"]

def main():
    audit_ok()
    while subprocess.run(["pgrep", "-f", "run_targets_loop.sh"], capture_output=True).stdout.strip():
        time.sleep(30)
    f = Fetcher(ROOT, delay=2.5)
    def fetch(u):
        if u in f.done or f.status.get(u) in ("404", "410"):
            return
        st, body, fu = f.get(u, max_hops=3)
        if st != 200:
            print("FAIL", st, u, flush=True)
    try:
        for t in STATIC:
            fetch(W + t)
        print("static done", flush=True)
        pats = [r"20(2[0-6])_(German_Football_League|GFL)[^/]*", r"German_Bowl_[IVXLC]+", r"\d+(st|nd|rd|th)_Rice_Bowl", r"20(2[1-6])_[A-Za-z_%0-9()–-]*(Bowl|Final|championship_game|Championship_Game)",
                r"20(2[1-6])_(ELF|European)[^/]*", r"20(2[1-6])_(X-League|Japan)[^/]*"]
        seeds = [W + t for t in STATIC]
        extra = []
        for su in seeds:
            if su not in f.done: continue
            if not re.search(r"German_Football_League|X-League|Japan_X_Bowl|Rice_Bowl|UFL|United_Bowl|Taz|European_Football_Alliance|American_Football_League_Europe", su): continue
            h = read(f, su)
            for t in links(h, r"|".join(f"(?:{p})" for p in pats)):
                if W + t not in seeds and W + t not in extra:
                    m = re.match(r"(\d+)(st|nd|rd|th)_Rice_Bowl", t)
                    if m and int(m.group(1)) < 71: continue
                    extra.append(W + t)
        print("expansion", len(extra), flush=True)
        for u in extra:
            fetch(u)
        print("DONE2", flush=True)
    except HostStopped as e:
        print("HOST STOPPED", e, flush=True)
        open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write("en.wikipedia.org\n")

if __name__ == "__main__":
    main()
