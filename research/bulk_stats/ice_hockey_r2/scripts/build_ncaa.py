"""NCAA D1 team-season pages: {{CIH schedule entry}} rows -> one row per game, merged across both teams' pages."""
import re
from wikiparse import find_templates, split_params, clean
def program_of(title, season):
    return title.replace(season + " ", "").replace(" men's ice hockey season", "").strip()
def link_target(raw):
    m = re.search(r"\[\[([^\]|#]+)", raw or "")
    if not m: return None
    tgt = re.sub(r"^\d{4}–\d{2}\s+", "", m.group(1).strip())
    return re.sub(r"\s+men's ice hockey( season)?$", "", tgt).strip()
def games(pages, load, parse_date, parse_score):
    entries = []; alias = {}
    for P in pages:
        if not P["found"] or P["kind"] != "ncaa_team": continue
        season, title = P["season"], P["title"]
        t = load(P["url"]); prog = program_of(title, season); src = P["url"].replace("?action=raw", "")
        # section labels: "!colspan=.. | Regular season" lines
        labels = [(m.start(), clean(m.group(0).rsplit("|", 1)[-1])) for m in re.finditer(r"(?m)^!\s*colspan[^\n]*$", t)]
        for pos, name, body in find_templates(t, ["CIH schedule entry"]):
            p = split_params(body)
            lab = ""
            for lp, l in labels:
                if lp < pos: lab = l
            oraw = p.get("opponent", ""); oshort = clean(oraw); ofull = link_target(oraw)
            if ofull: alias.setdefault((season, oshort), ofull); alias.setdefault(("*", oshort), ofull)
            entries.append(dict(season=season, prog=prog, src=src, label=lab, date=parse_date(p.get("date", ""), season),
                                time=clean(p.get("time", "")), away=bool(clean(p.get("away", ""))), neutral=bool(clean(p.get("neutral", ""))),
                                oshort=oshort, ofull=ofull, site=", ".join(x for x in (clean(p.get("site_stadium", "")), clean(p.get("site_cityst", ""))) if x),
                                score=p.get("score", ""), wl=clean(p.get("w/l", "")).lower(), ot=clean(p.get("overtime", "")),
                                goalie=clean(p.get("decision", "")), attend=re.sub(r"[^\d]", "", clean(p.get("attend", ""))),
                                gamename=clean(p.get("gamename", "")), conference=clean(p.get("conference", ""))))
    merged = {}
    for e in entries:
        opp = e["ofull"] or alias.get((e["season"], e["oshort"])) or alias.get(("*", e["oshort"])) or e["oshort"]
        a, b, _ = parse_score(e["score"])
        if a is None or not e["date"]: continue
        if e["away"]: home, away, hs, as_ = opp, e["prog"], b, a
        else: home, away, hs, as_ = e["prog"], opp, a, b
        key = (e["date"], frozenset((home, away)))
        ot = e["ot"].upper()
        dec = "SO" if "SO" in ot else ("OT" if "OT" in ot else "")
        row = merged.get(key)
        side = "home" if home == e["prog"] else "away"
        if row is None:
            row = dict(competition="NCAA D1", season=e["season"], game_id=f"ncaa:{e['date']}:{home}|{away}", source_url=e["src"],
                       template="CIH schedule entry", stage=e["label"] + (f" / {e['gamename']}" if e["gamename"] else ""), date=e["date"],
                       time=e["time"], team1=home, team2=away, team1_score=hs, team2_score=as_, decision=dec, periods="", venue=e["site"],
                       attendance=e["attend"], team1_pim="", team2_pim="", team1_shots="", team2_shots="",
                       home_side="neutral site (team1 = page team)" if e["neutral"] else "team1", reference="",
                       team1_goalie_decision="", team2_goalie_decision="", pages_seen=0, pages_agree="")
            merged[key] = row
        else:
            row["source_url"] += " ; " + e["src"]
            mine = (hs, as_) if row["team1"] == home else (as_, hs)
            if (row["team1_score"], row["team2_score"]) != mine:
                row["pages_agree"] = "NO"
            elif row["pages_agree"] == "": row["pages_agree"] = "yes"
            if not row["attendance"]: row["attendance"] = e["attend"]
        row["pages_seen"] += 1
        row["team1_goalie_decision" if row["team1"] == e["prog"] else "team2_goalie_decision"] = e["goalie"]
    return list(merged.values())
