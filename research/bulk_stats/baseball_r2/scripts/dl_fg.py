"""FanGraphs leaders JSON (season tables): MLB player and team, KBO / NPB / CPBL (international). 2 s gap, one connection."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
def ml(y, stats, typ, team="0"):
    return ("https://www.fangraphs.com/api/leaders/major-league/data?age=&pos=all&stats=%s&lg=all&qual=0&season=%d&season1=%d"
            "&startdate=&enddate=&month=0&hand=&team=%s&pageitems=2000000000&pagenum=1&ind=0&rost=0&players=0&type=%s&postseason=&sortdir=default&sortstat=WAR" % (stats, y, y, team, typ))
def intl(lg, y, stats, typ):
    lgp = "" if lg == "npb" else lg
    return f"https://www.fangraphs.com/api/leaders/international/{lg}/data?lg={lgp}&pos=all&qual=0&stats={stats}&type={typ}&season={y}&season1={y}&team=0"
def main():
    common.log("download_fg.log", "start")
    for y in range(2021, 2027):
        for stats, typ in (("bat", "8"), ("pit", "8"), ("fld", "1")):
            for team in ("0", "0,ts"):
                u = ml(y, stats, typ, team)
                try: s, b = common.fetch_url(u, delay=2.0)
                except fetch.Stop as e: common.log("download_fg.log", f"STOP {e}"); return
                if s != 200: common.log("download_fg.log", f"{u[-120:]} status {s}")
        for lg in ("kbo", "npb"):
            for stats in ("bat", "pit"):
                for typ in ("0", "1"):
                    u = intl(lg, y, stats, typ)
                    try: s, b = common.fetch_url(u, delay=2.0)
                    except fetch.Stop as e: common.log("download_fg.log", f"STOP {e}"); return
                    if s != 200: common.log("download_fg.log", f"{lg} {y} {stats} {typ} status {s}")
        common.log("download_fg.log", f"season {y} done")
if __name__ == "__main__": main()
