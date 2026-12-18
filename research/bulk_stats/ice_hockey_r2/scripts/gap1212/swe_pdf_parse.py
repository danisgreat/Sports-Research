"""Parser for the text of stats.swehockey.se 'Player Summary' reports (pdftotext -layout). Returns header dict, skater rows, goalie rows. As printed; no derived fields."""
import re
SK = re.compile(r"^(?P<name>\S.*?)\s{2,}(?P<no>\d{1,3})\s+(?P<pos>[A-Z]{1,3})\s+(?P<g>\d+)\s+(?P<a>\d+)\s+(?P<tp>\d+)\s+(?P<pm>-?\d+)\s+(?P<pim>\d+)\s+(?P<sog>\d+)\s+(?P<fo>\d+/\d+)\s+(?P<fop>\S+)\s*$")
GK = re.compile(r"^(?P<name>\S.*?)\s{2,}(?P<no>\d{1,3})\s+(?P<pos>GK)\s+(?P<sog>\d+)\s+(?P<ga>\d+)\s+(?P<svs>\d+)\s+(?P<svp>\S+)\s+(?P<mip>\d+:\d\d)\s+(?P<gaa>\S+)\s*$")
HDR_TEAMS = re.compile(r"^\s{0,40}(?P<home>\S.*?) - (?P<away>\S.*?)(?:\s{3,}|$)")
def parse(text):
    lines = text.splitlines()
    h = {"home_team": "", "away_team": "", "date_time": "", "venue": "", "competition": "", "group_no": "", "game_no": "", "report_created": ""}
    head = lines[:14]
    for i, l in enumerate(head):
        first = re.split(r"\s{3,}", l.strip())[0] if l.strip() else ""
        m = re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d) at (.+?)(?:\s{3,}|$)", l)
        if m: h["date_time"], h["venue"] = m.group(1), m.group(2).strip(); continue
        m = re.search(r"Group No\.\s*(\S+)", l)
        if m:
            h["group_no"] = m.group(1)
            if i > 0:
                prev = re.split(r"\s{3,}", head[i - 1].strip())[0]
                if prev and not h["competition"]: h["competition"] = prev
        m = re.search(r"Game No\.\s*(\S+)", l)
        if m: h["game_no"] = m.group(1)
        m = re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\s*$", l)
        if m: h["report_created"] = m.group(1)
        if not h["home_team"] and " - " in first and "Player Summary" not in l and " at " not in first and i >= 1:
            a_, b_ = first.split(" - ", 1); h["home_team"], h["away_team"] = a_.strip(), b_.strip()
    teams = [h["home_team"], h["away_team"]]
    sk, gk = [], []
    team = ""
    pend = ""
    for l in lines:
        s = l.strip()
        if not s: continue
        if s in teams: team = s; continue
        m = SK.match(l)
        if m: d = m.groupdict(); d["team"] = team; sk.append(d); continue
        m = GK.match(l)
        if m: d = m.groupdict(); d["team"] = team; gk.append(d); continue
    return h, sk, gk
