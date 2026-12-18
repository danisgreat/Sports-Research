"""StatsBomb open data (raw.githubusercontent.com/statsbomb/open-data, NO_RULES_FILE; audited per request by gapx), competitions/seasons NOT yet held
(held: WC 2022, Euro 2020/2024, Copa America 2024, MLS 2023, Bundesliga 2023-24, Ligue 1 2021-22/2022-23). New: women's leagues and tournaments,
AFCON 2023, La Liga 2020/21 (Jan-May 2021 part is in scope), Indian Super League 2021/22. Per match: lineups + events (360 frames not fetched).
licence: StatsBomb Public Data User Agreement (attribution required). source_type=original."""
import sys, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("soccer_r2", "statsbomb_extra_1212", delay=2.2)
G = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
HELD = {("FIFA World Cup", "2022"), ("UEFA Euro", "2020"), ("UEFA Euro", "2024"), ("Copa America", "2024"), ("Major League Soccer", "2023"),
        ("1. Bundesliga", "2023/2024"), ("Ligue 1", "2021/2022"), ("Ligue 1", "2022/2023")}
try:
    st, body, _ = F.get(G + "competitions.json")
    comps = json.loads(body)
    todo = [c for c in comps if (c["competition_name"], c["season_name"]) not in HELD
            and c["season_name"][:4] >= "2020" and c["season_name"][:4] <= "2026"]
    log("new comp-seasons", [(c["competition_name"], c["season_name"]) for c in todo])
    for c in todo:
        st, body, _ = F.get(f"{G}matches/{c['competition_id']}/{c['season_id']}.json")
        if st != 200: log("matches", c["competition_name"], c["season_name"], st); continue
        ms = json.loads(body)
        for m in ms:
            if m.get("match_date", "9") < "2021-01-01" or m.get("match_date", "") > "2026-12-09": continue
            F.get(f"{G}lineups/{m['match_id']}.json"); F.get(f"{G}events/{m['match_id']}.json")
        log("done", c["competition_name"], c["season_name"], len(ms))
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
