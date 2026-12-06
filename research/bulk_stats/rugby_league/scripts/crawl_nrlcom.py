"""nrl.com match-centre JSON (draw/data + <matchCentreUrl>data) for NRL, NRLW, State of Origin (men, women) 2021-2026.
Own receipts file while running in parallel with the RLP crawl (merged afterwards). Resumable."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://www.nrl.com"
COMPS = {111: "NRL", 116: "State of Origin", 161: "NRLW", 156: "Women's State of Origin"}
SEASONS = range(2021, 2027)


def main():
    f = Fetcher(ROOT, delay=1.5, receipts_name="RECEIPTS.csv")
    urls = []
    try:
        for c in COMPS:
            for s in SEASONS:
                st, body, _ = f.get(f"{BASE}/draw/data?competition={c}&season={s}")
                if st != 200:
                    print("draw fail", c, s, st, flush=True); continue
                d = json.loads(body)
                rounds = [r["value"] for r in d.get("filterRounds", [])]
                n0 = len(urls)
                if not rounds:
                    for fx in d.get("fixtures", []):
                        if fx.get("type") == "Match" and fx.get("matchState") == "FullTime" and fx.get("matchCentreUrl"):
                            urls.append(BASE + fx["matchCentreUrl"] + "data")
                for r in sorted(rounds):
                    st, body, _ = f.get(f"{BASE}/draw/data?competition={c}&season={s}&round={r}")
                    if st != 200:
                        print("round fail", c, s, r, st, flush=True); continue
                    for fx in json.loads(body).get("fixtures", []):
                        if fx.get("type") == "Match" and fx.get("matchState") == "FullTime" and fx.get("matchCentreUrl"):
                            urls.append(BASE + fx["matchCentreUrl"] + "data")
                print(COMPS[c], s, "rounds", len(rounds), "matches", len(urls) - n0, flush=True)
        urls = list(dict.fromkeys(urls))
        print("match JSON to fetch:", len(urls), flush=True)
        for i, u in enumerate(urls, 1):
            st, body, _ = f.get(u)
            if st != 200:
                print("FAIL", u, st, flush=True)
            if i % 100 == 0:
                print("progress", i, "/", len(urls), flush=True)
        print("DONE", flush=True)
    except HostStopped as e:
        print("HOST STOPPED:", e, flush=True)


if __name__ == "__main__":
    main()
