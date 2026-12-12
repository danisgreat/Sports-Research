"""Wikipedia season / series pages via /wiki/ (the api.php path is refused by robots for scripts, not used)."""
import sys, os, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
def titles():
    T = []
    for y in range(2021, 2027):
        n = y + 1
        T += [("MLB", y, f"{y} Major League Baseball season"), ("MLB", y, f"{y} Major League Baseball postseason"), ("MLB", y, f"{y} World Series"),
              ("MLB", y, f"{y} American League Championship Series"), ("MLB", y, f"{y} National League Championship Series"),
              ("MLB", y, f"{y} American League Division Series"), ("MLB", y, f"{y} National League Division Series"),
              ("MLB", y, f"{y} American League Wild Card Series"), ("MLB", y, f"{y} National League Wild Card Series"),
              ("NPB", y, f"{y} Nippon Professional Baseball season"), ("NPB", y, f"{y} Japan Series"),
              ("NPB", y, f"{y} Central League Climax Series"), ("NPB", y, f"{y} Pacific League Climax Series"),
              ("KBO", y, f"{y} KBO League season"), ("KBO", y, f"{y} Korean Series"), ("KBO", y, f"{y} KBO League postseason"),
              ("CPBL", y, f"{y} CPBL season"), ("CPBL", y, f"{y} Chinese Professional Baseball League season"), ("CPBL", y, f"{y} Taiwan Series"),
              ("ABL", y, f"{y}–{str(n)[2:]} Australian Baseball League season"),
              ("ABL", y, f"{y}–{str(n)[2:]} Australian Baseball League postseason"),
              ("LMB", y, f"{y} Mexican League season"), ("LMB", y, f"{y} Serie del Rey"),
              ("NCAA", y, f"{y} NCAA Division I baseball season"), ("NCAA", y, f"{y} College World Series"), ("NCAA", y, f"{y} NCAA Division I baseball tournament"),
              ("AAA", y, f"{y} International League season"), ("AAA", y, f"{y} Pacific Coast League season"), ("AAA", y, f"{y} Triple-A Final Stretch"),
              ("WINTER", y, f"{y} Caribbean Series"),
              ("WINTER", y, f"{y}–{str(n)[2:]} Dominican Professional Baseball League season"),
              ("WINTER", y, f"{y}–{str(n)[2:]} Venezuelan Professional Baseball League season"),
              ("WINTER", y, f"{y}–{str(n)[2:]} Mexican Pacific League season"),
              ("WINTER", y, f"{y}–{str(n)[2:]} Puerto Rican Professional Baseball League season")]
    T += [("WBC", 2023, "2023 World Baseball Classic")] + [("WBC", 2023, f"2023 World Baseball Classic – Pool {p}") for p in "ABCD"]
    T += [("WBC", 2023, "2023 World Baseball Classic – Final"), ("WBC", 2023, "2023 World Baseball Classic knockout stage"), ("WBC", 2023, "2023 World Baseball Classic Qualifiers"),
          ("MLB", 0, "Major League Baseball"), ("NPB", 0, "Nippon Professional Baseball"), ("KBO", 0, "KBO League"), ("CPBL", 0, "Chinese Professional Baseball League"),
          ("ABL", 0, "Australian Baseball League"), ("LMB", 0, "Mexican League"), ("AAA", 0, "International League"), ("AAA", 0, "Pacific Coast League"),
          ("WBC", 2026, "2026 World Baseball Classic")]
    # added 2026-12-09: WBC 2026 sub-pages, qualifiers, WBSC Premier12 2024
    T += [("WBC", 2026, f"2026 World Baseball Classic – Pool {p}") for p in "ABCD"]
    T += [("WBC", 2026, "2026 World Baseball Classic knockout stage"), ("WBC", 2026, "2026 World Baseball Classic Qualifiers"), ("WBC", 2026, "2026 World Baseball Classic qualifiers"),
          ("WBC", 2026, "2026 World Baseball Classic – Final"), ("WBC", 2026, "2026 World Baseball Classic rosters"), ("WBC", 2023, "2023 World Baseball Classic rosters")]
    T += [("PREMIER12", 2024, "2024 WBSC Premier12"), ("PREMIER12", 2024, "2024 WBSC Premier12 – Group A"), ("PREMIER12", 2024, "2024 WBSC Premier12 – Group B"),
          ("PREMIER12", 2024, "2024 WBSC Premier12 – Super Round"), ("PREMIER12", 2024, "2024 WBSC Premier12 Super Round"), ("PREMIER12", 2024, "2024 WBSC Premier12 knockout stage"),
          ("PREMIER12", 2024, "2024 WBSC Premier12 rosters"), ("PREMIER12", 2024, "WBSC Premier12"), ("PREMIER12", 2019, "2019 WBSC Premier12")]
    return T
def url(t): return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_"), safe="_(),'-")
def main():
    common.log("download_wiki.log", "start")
    for comp, y, t in titles():
        u = url(t)
        try: s, b = common.fetch_url(u, delay=2.0)
        except fetch.Stop as e: common.log("download_wiki.log", f"STOP {e}"); return
        common.log("download_wiki.log", f"{s} {comp} {y} {t} {len(b)}")
if __name__ == "__main__": main()
