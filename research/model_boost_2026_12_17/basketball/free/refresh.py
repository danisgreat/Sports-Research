"""New results for the ratings of refit.py.   python refresh.py DATA_FOLDER [--use]      (DATA_FOLDER = data/basketball/added: all_games.csv, spellings.csv, pooled.json, settings.json, served.json)
Only three leagues have a source whose terms allow it: Liga ACB (acb.com, private use), Serie A (legabasket.it, personal non-commercial use) and the Israeli Super League (basket.co.il, no terms found).
Their season pages are read once, two seconds apart, and new finished games go to after_cutoff.csv: the shipped ratings stop at the training cutoff, 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z).
With --use the owner moves these three leagues past the cutoff: the games join all_games.csv and their ratings are saved again (extra_build.py). The tests of the shipped files then fail on purpose. Any answer other than 200 stops the run.
KBL and the 12 leagues added on 25 December 2026 (plan_20261225_leagues.md) are rated from saved results and have no automatic update here: add new rows to all_games.csv by hand and run extra_build.py. Every other league has no permitted source of new results (Flashscore and ESPN forbid automated copying; the B.League, G League and FIBA live-stats hosts refuse this program): this command says so and stops there.
Those ratings stay at the last result on file (params "complete_to", 15 to 21 December 2026) until the owner supplies results and runs refit.py again. This command never refits."""
import datetime as dt, html, json, re, subprocess, sys, time, urllib.request, urllib.robotparser
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

HERE, D = Path(__file__).resolve().parent, Path(sys.argv[1])
SEASON = 2026                                                                   # the season that started in autumn 2026
ACB = f"https://www.acb.com/es/liga/calendario?temporada={SEASON - 1935}"
LBA = "https://www.legabasket.it/api/championships/get-championships-calendar-by-id?id=602"
IL = f"https://basket.co.il/results.asp?cYear={SEASON + 1}&lang=en"
_robots = {}


def get(url):
    host = "/".join(url.split("/")[:3])
    if host not in _robots:
        _robots[host] = urllib.robotparser.RobotFileParser(host + "/robots.txt"); _robots[host].read(); time.sleep(2)
    if not _robots[host].can_fetch("Python-urllib", url): sys.exit(f"stopped: robots.txt of {host} does not allow {url}")
    with urllib.request.urlopen(url, timeout=60) as r:
        if r.status != 200: sys.exit(f"stopped: {url} answered {r.status}")
        time.sleep(2); return r.read().decode("utf8", "replace")


def acb(text):
    t = "".join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', text)); dec = json.JSONDecoder(); rp = t.find('"rounds":[{')
    teams = min(((abs(m.start() - rp), dec.raw_decode(t[m.end() - 2:])[0]) for m in re.finditer(r'"teams":\[\{', t)), key=lambda z: z[0])[1]
    side = lambda v: v if isinstance(v, dict) else teams[int(re.fullmatch(r"\$\w+:props:data:teams:(\d+)", str(v))[1])]
    for r in dec.raw_decode(t[rp + 9:])[0]:
        for g in r.get("matches", []):
            if g.get("matchStatus") != "FINALIZED" or not g.get("homeTeamScore"): continue
            h, a = side(g["homeTeam"]), side(g["awayTeam"]); k = pd.Timestamp(g["startDateTime"]).tz_convert(ZoneInfo("Europe/Madrid"))
            yield "Basketball/Liga ACB", k.date(), g["startDateTime"], h.get("fullName") or h["name"], a.get("fullName") or a["name"], int(g["homeTeamScore"]), int(g["awayTeamScore"]), "acb.com season page", ACB


def lba():
    first = json.loads(get(LBA + "&d=1")); days = [d["event_serial"] for d in first["filters"]["days"]]
    for d in days:
        n = 0
        for m in (json.loads(get(f"{LBA}&d={d}")) or {}).get("matches") or []:
            if str(m.get("game_status")) == "2" and m.get("match_datetime") and m["home_final_score"] is not None:
                n += 1; yield "Basketball/LBA Serie A", dt.datetime.fromisoformat(m["match_datetime"]).date(), "", m["h_team_name"], m["v_team_name"], int(m["home_final_score"]), int(m["visitor_final_score"]), "legabasket.it calendar", LBA
        if not n: break                                                         # rounds still to come


def israel(text):
    for x in re.split(r'<tr class="row (?:odd|even)">', text)[1:]:
        x = x.split("</tr>")[0]; d = re.search(r"(\d\d)/(\d\d)/(\d{4})", x); n = [html.unescape(v) for v in re.findall(r'<img src="[^"]*" alt="([^"]*)"', x)]; g = re.search(r'GameId=(\d+)&lang=en">\s*(\d+)\s*-\s*(\d+)', x)
        if d and g and len(n) > 1: yield "Basketball/Israel Super League", dt.date(int(d[3]), int(d[2]), int(d[1])), "", n[0], n[1], int(g[2]), int(g[3]), "basket.co.il results page", IL


def main():
    print("No permitted source of new results: NBA, WNBA, colleges, NBL, EuroLeague, EuroCup, B.League, G League and most other leagues; no automatic update: KBL and the 12 leagues added on 25 December. Their ratings stay at the last result on file.")
    s = pd.read_csv(D / "spellings.csv"); club = {(r.league, r.spelling): r.club for r in s.itertuples()}; club |= {(r.league, r.club): r.club for r in s.itertuples()}
    old = pd.read_csv(D / "all_games.csv", low_memory=False); have = {(r.competition, r.home, r.away, int(r.hs), int(r.as_)): r.day for r in old.itertuples()}; new, unknown = [], set()
    for comp, day, start, h, a, hs, as_, src, url in [*acb(get(ACB)), *lba(), *israel(get(IL))]:
        if (comp, h) not in club or (comp, a) not in club: unknown |= {(comp, n) for n in (h, a) if (comp, n) not in club}; continue
        h, a, o = club[(comp, h)], club[(comp, a)], day.toordinal()
        if hs == as_ or abs(have.get((comp, h, a, hs, as_), -9) - o) <= 1: continue
        new.append(dict(competition=comp, date=day.isoformat(), start_utc=start, day=o, home=h, away=a, hs=hs, as_=as_, neutral=0, source=src, source_url=url)); have[(comp, h, a, hs, as_)] = o
    if unknown: print("left out, a club name not on file (add it to spellings.csv after checking which club it is):", sorted(unknown))
    print(len(new), "new games"); new = pd.DataFrame(new)
    if "--use" not in sys.argv:
        new.to_csv(D / "after_cutoff.csv", index=False); print("saved in after_cutoff.csv; the ratings are unchanged (training cutoff 2026-12-21T13:00Z). To use them: refresh.py DATA_FOLDER --use"); return
    x = pd.concat([old, new], ignore_index=True).sort_values(["competition", "day"], kind="stable"); x.to_csv(D / "all_games.csv", index=False); f = D / "settings.json"; o = json.loads(f.read_text(encoding="utf8"))
    o["cutoff"] = f"results through {x.date.max()}: moved past the training cutoff of 2026-12-21T13:00Z (22 December 2026, 12:00 AM AEDT) by refresh.py --use"; f.write_text(json.dumps(o, indent=1), encoding="utf8")
    subprocess.run([sys.executable, str(HERE / "extra_build.py"), str(D)], check=True)


if __name__ == "__main__":
    main()
