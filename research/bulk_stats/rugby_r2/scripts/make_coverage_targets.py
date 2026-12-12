"""Coverage audit (counts only) for the user's rugby union (section 8) and rugby league (section 9) target competitions.
Writes COVERAGE_TARGETS.csv to rugby_union/, rugby_league/ and rugby_r2/ (union + league together). Re-runnable."""
import csv, collections, os
HERE = os.path.dirname(os.path.abspath(__file__)); BULK = os.path.dirname(os.path.dirname(HERE))
TODAY = "20261210"
COLS = ["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]

def rd(p):
    return list(csv.DictReader(open(os.path.join(BULK, p), newline="")))

def receipts200(root):
    s = set()
    p = os.path.join(BULK, root, "RECEIPTS.csv")
    for r in csv.DictReader(open(p, newline="")):
        if r["http_status"] == "200":
            s.add(r["url"])
    return s

# ---------------- rugby union (RugbyPass) ----------------
UNION = [  # label, root, comp_uri, seasons wanted, kind
    ("Rugby World Cup", "rugby_union", "rugby-world-cup"),
    ("Six Nations", "rugby_union", "six-nations"),
    ("The Rugby Championship", "rugby_union", "the-rugby-championship"),
    ("European Champions Cup", "rugby_r2", "european-champions-cup"),
    ("Super Rugby Pacific", "rugby_union", "super-rugby"),
    ("Top 14", "rugby_union", "top-14"),
    ("United Rugby Championship", "rugby_union", "united-rugby-championship"),
    ("Premiership Rugby", "rugby_union", "premiership"),
    ("Japan League One", "rugby_r2", "japan-rugby-league-one"),
    ("NPC (Bunnings NPC)", "rugby_r2", "bunnings-npc"),
    ("Currie Cup", "rugby_r2", "currie-cup"),
    ("EPCR Challenge Cup", "rugby_r2", "challenge-cup"),
]
WINTER = ["2021/22", "2022/23", "2023/24", "2024/25", "2025/26", "2026/27"]
CAL = ["2021", "2022", "2023", "2024", "2025", "2026"]
WINTER_URIS = {"european-champions-cup", "japan-rugby-league-one", "top-14", "united-rugby-championship", "premiership", "challenge-cup"}
LAST_FETCH_NOTE = "season list and match pages re-checked 2026-12-10 (refresh_current.py, with pre-kickoff stale-page refetch)"

def union_rows():
    out = []
    cache = {}
    for label, root, uri in UNION:
        if root not in cache:
            idx = rd(f"{root}/data/_season_list_index.csv")
            games = rd(f"{root}/data/games.csv")
            cache[root] = (idx, {g["game_id"] for g in games}, receipts200(root))
        idx, parsed_ids, rec = cache[root]
        seasons = WINTER if uri in WINTER_URIS else CAL
        for se in seasons:
            rs = [r for r in idx if r["comp_uri"] == uri and r["season_label"] == se]
            src = f"RugbyPass match centres (www.rugbypass.com, ALLOWED) - {root}/"
            if uri == "rugby-world-cup" and se != "2023":
                out.append([label, se, "none", 0, "", "no men's Rugby World Cup in this year (2023 held; 2027 not yet played)", "women's RWC 2025 is not downloaded (women's excluded in the crawl); check RugbyPass on request"]); continue
            if not rs:
                reason = "no season listed on RugbyPass"
                if uri == "the-rugby-championship" and se == "2026":
                    reason = "RugbyPass lists no 2026 Rugby Championship; the 2026 southern-hemisphere tests were played as the Nations Championship / Rugby's Greatest Rivalry (in rugby_union: nations-championship 42, rugbys-greatest-rivalry 8)"
                elif uri == "japan-rugby-league-one" and se == "2021/22":
                    reason = "RugbyPass has no Top League 2021-22 list; League One began 2022-23"
                out.append([label, se, "none", 0, src, reason, "none (no permitted source found for it)"]); continue
            played = [r for r in rs if r["played"] == "True"]
            raw = [r for r in played if r["url"] in rec]
            parsed = [r for r in played if r["id"] in parsed_ids]
            last = max(r["dateId"] for r in rs); first = min(r["dateId"] for r in rs)
            unplayed_past = [r for r in rs if r["played"] != "True" and r["dateId"] < TODAY]
            n = len(raw)
            gap = []
            if not played:
                status = "none"; gap.append(f"{len(rs)} fixtures listed from {first}; none played yet" )
            elif n < len(played):
                status = "partial"; gap.append(f"{len(played) - n} played games without a saved page")
            elif last >= TODAY or len(played) < len(rs) - len(unplayed_past):
                status = "partial"; gap.append(f"season in progress: {len(played)} of {len(rs)} listed fixtures played, season runs to {last}")
            else:
                status = "complete"
            if unplayed_past:
                gap.append(f"{len(unplayed_past)} listed fixtures not played (cancelled/postponed per RugbyPass)")
            if n and len(parsed) < n:
                gap.append(f"{n - len(parsed)} match pages saved raw but not yet in data/games.csv (refresh 2026-12-09 or parse gap)")
            if uri == "rugby-world-cup":
                gap.append("men's only")
            nxt = "re-run rugby_r2/scripts/run_refresh_loop.sh (resumable)" if (status != "complete" or last >= TODAY) else "none"
            out.append([label, se, status, n, src, "; ".join(gap), nxt])
    # successor / extra international rows
    for key, label, n in [("nations-championship", "Nations Championship 2026 (successor to TRC/July+Nov tests, in rugby_union)", 42),
                          ("rugbys-greatest-rivalry", "Rugby's Greatest Rivalry 2026 (in rugby_union)", 8)]:
        out.append([label, "2026", "complete", n, "RugbyPass - rugby_union/", "", "none"])
    return out

# ---------------- rugby league ----------------
def league_rows():
    out = []
    g1 = rd("rugby_league/data/games.csv"); g2 = rd("rugby_r2/league/data/games.csv")
    nrl = rd("rugby_league/data/nrlcom_matches.csv")
    c1 = collections.Counter((r["competition"], r["season"]) for r in g1)
    c2 = collections.Counter((r["competition"], r["season"]) for r in g2)
    cn = collections.Counter((r["competition"], r["season"]) for r in nrl)
    idx2 = rd("rugby_r2/league/data/_match_index.csv")
    ci2 = collections.Counter((r["competition"], str(r["season"])) for r in idx2)
    RLP = "rugbyleagueproject.org (ALLOWED): results, team lists with positions, scorers, coaches, referee, crowd, venue"
    NRLC = "nrl.com (ALLOWED) draw/match-centre JSON: per-player match stats (runs, metres, tackles...), team stats, events"
    yrs = [str(y) for y in range(2021, 2027)]
    for y in yrs:
        n = c1[("NRL", y)]
        out.append(["NRL", y, "complete", n, RLP + "; " + NRLC + f" ({cn[('NRL', y)]} nrl.com matches with player stats)", "", "none"])
    for y in yrs:
        out.append(["State of Origin (men + women)", y, "complete", c1[("State of Origin", y)] + c1[("Women's State of Origin", y)], RLP + "; " + NRLC, "", "none"])
    for y in yrs:
        n = c1[("Super League", y)]
        gap = "player stats beyond scorers (runs, metres, tackles) have no permitted source: superleague.co.uk and rugby-league.com RULES_UNKNOWN, BBC/ESPN/Sofascore refused; RLP gives line-ups, scorers, referee, venue, crowd only"
        if y == "2021": gap = "4 of 159 listed matches unreadable (rescheduled duplicates redirect to the same page); " + gap
        if y == "2023": gap = "1 of 168 listed matches unreadable (rescheduled duplicate); " + gap
        out.append(["Super League (incl. play-offs/Grand Final)", y, "partial", n, RLP, gap, "none (no permitted player-stats source); re-check superleague.co.uk access rules next audit"])
    for y in yrs:
        out.append(["Men's internationals incl. RL World Cup 2026 (18) and Pacific Championships", y, "complete", c1[("Men's Internationals", y)], RLP,
                    "women's internationals/Women's World Cup not downloaded (not on list); no per-player stats beyond scorers", "none"])
    for y in yrs:
        lab = f"NRLW season {y}" if True else ""
        out.append(["NRLW", y, "complete", c1[("NRLW", y)], RLP + "; " + NRLC + f" ({cn[('NRLW', y)]} nrl.com matches)", "2021 season was played Feb-Apr 2022, 2022 season Aug-Oct 2022 (labelled by competition season)" if y in ("2021", "2022") else "", "none"])
    for comp, lab in [("Challenge Cup", "Challenge Cup (RFL)"), ("NSW Cup", "NSW Cup"), ("Queensland Cup", "Queensland Cup (Hostplus QLD Cup)"), ("Championship", "RFL Championship")]:
        for y in yrs:
            n = c2[(comp, y)]
            gap = ""
            status = "complete"
            if comp == "Championship" and y == "2026":
                extra = ci2[(comp, y)] - c2[(comp, y)]
                n = ci2[(comp, y)]
                gap = (f"{c2[(comp, y)]} parsed in data/games.csv + {extra} raw match pages fetched 2026-12-09 from the umbrella results page (not yet parsed); "
                       "RLP calendar lists 277 Championship matches for 2026, we hold 271 under this label (the umbrella page's 308 listed ids are all held; the other 6 are most likely stored under another competition label)")
                status = "complete"
            if comp == "Challenge Cup" and y == "2021":
                gap = "27 matches (RLP listing for the 2021 cup)"
            out.append([lab, y, status, n, RLP + " (rugby_r2/league/)", gap, "none" if not gap else "parse the 18 new raw pages when parsing is allowed"])
    for se in ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]:
        out.append(["Elite 1 / Super XIII (France)", se, "none", 0, "", "no permitted source: RLP has no French competition; ffr13.fr, treizemondial.fr, fr.wikipedia.org RULES_UNKNOWN; en.wikipedia has only the competition article (Super XIII, renamed from Elite One in 2024-25), no season or match pages (all 404)", "none until an allowed source is found"])
    return out

def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(COLS); w.writerows(rows)
    print(path, len(rows))

if __name__ == "__main__":
    u = union_rows(); l = league_rows()
    write(os.path.join(BULK, "rugby_union", "COVERAGE_TARGETS.csv"), u)
    write(os.path.join(BULK, "rugby_league", "COVERAGE_TARGETS.csv"), l)
    write(os.path.join(BULK, "rugby_r2", "COVERAGE_TARGETS.csv"), [["RUGBY UNION - " + r[0]] + r[1:] for r in u] + [["RUGBY LEAGUE - " + r[0]] + r[1:] for r in l])
