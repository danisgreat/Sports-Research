"""www.fiba.basketball (robots ALLOWED): event /games pages (server-rendered JSON: teams, scores, venue, date, status) for senior national-team events from the events sitemap
(newest first), then history editions (World Cup, Olympics, EuroBasket, qualifiers...). Raw HTML only. Per-game pages and API (api.fiba.basketball, RULES_UNKNOWN) not used.
Resumable via RECEIPTS.csv; stops host on 403/429."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped, Refused
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=3.0)
B = "https://www.fiba.basketball/en/"
def get(url, name):
    st, b = F.get(url, "fiba/" + name)
    return st, (b.decode("utf8", "replace") if b else "")
SKIP = re.compile(r"u1[5-9]|u2\d|youth|3x3|wheelchair|mini|next-gen|polynesian|micronesian|melanesian|cocaba|cbc-|centrobasket|small-countries|wasl|west-asia|liga-sudamericana|south-american", re.I)
KEEP = re.compile(r"world-cup|olympic|eurobasket|americup|afrobasket|asiacup|asia-cup|qualif|world-finals|europe-cup|champions-league", re.I)
HIST = ["201-fiba-basketball-world-cup", "306-fiba-womens-basketball-world-cup", "320-mens-olympic-basketball-tournament", "352-womens-olympic-basketball-tournament",
        "208-fiba-eurobasket", "297-fiba-womens-eurobasket", "200-fiba-basketball-world-cup-qualifiers", "199-fiba-basketball-world-cup-pre-qualifiers",
        "179-fiba-afrobasket", "184-fiba-americup", "195-fiba-asia-cup", "205-fiba-eurobasket-qualifiers", "219-fiba-olympic-qualifying-tournament", "300-fiba-womens-olympic-qualifying-tournament",
        "357-fiba-womens-basketball-world-cup-qualifying-tournament", "311-fiba-womens-olympic-qualifying-tournament"]
def run():
    st, t = get(B + "events-sitemap_index.xml", "events-sitemap_index.xml")
    ev = [l.split("/events/")[1].split("/")[0] for l in re.findall(r"<loc>([^<]+)</loc>", t) if "/events/" in l and "fiba.basketball" in l]
    ev = [e for e in ev if KEEP.search(e) and not SKIP.search(e)]
    print("EVENTS", len(ev), flush=True)
    for e in ev:
        st, _ = get(B + f"events/{e}/games", f"events/{e}_games.html"); print(st, "event", e, flush=True)
    for h in HIST:
        st, t = get(B + f"history/{h}/sitemap_index.xml", f"history/{h}_index.xml")
        if st != 200: print(st, "hist", h, flush=True); continue
        eds = re.findall(r"/history/" + re.escape(h) + r"/(\d+)/sitemap\.xml", t)
        print("HIST", h, len(eds), flush=True)
        for ed in eds:
            st, g = get(B + f"history/{h}/{ed}/games", f"history/{h}_{ed}_games.html")
            ti = re.findall(r"<title>(.*?)</title>", g, re.S)
            print(st, "edition", h, ed, (ti[0][:90] if ti else ""), flush=True)
if __name__ == "__main__":
    try: run(); print("DONE", flush=True)
    except HostStopped as e: print("HOST STOPPED", e, flush=True); sys.exit(3)
    except Refused as e: print("REFUSED", e, flush=True); sys.exit(4)
