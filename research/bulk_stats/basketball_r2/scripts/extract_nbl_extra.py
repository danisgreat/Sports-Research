"""NBL (Australia) extra game facts from the saved fancrew.com.au game pages (raw/nbl_fancrew/games/<season>/<slug>.html.gz), 12 Dec 2026.
Adds ONE new table, data/nbl_game_info.csv: per game the venue (arena) name and the round / stage label that the page states, which parse_fancrew.py
(nbl_games / nbl_team_box / nbl_player_box) did not carry. Sources inside each page: the schema.org SportsEvent JSON-LD block (location.name, startDate, eventStatus,
name) and the page <title> ("<home> vs <away> – <season> <round label>: Box Score & Stats | FanCrew"). Values as printed; nothing computed.
The recap sentences, "player of the game" and leader widgets on the pages are editorial / selections from the box score and are not tabled; on-court and
fantasy fields do not exist in the sanitised pages. Games dated after 2026-12-09 are dropped. Reads only ../raw and ../RECEIPTS.csv; no network.
Raw pages are untrusted: parsed with re / json only, never executed.

The 2026-27 pages (83 games) also embed the play-by-play ("plays") and shot-chart ("shots") arrays that the page's tabs draw; they are tabled as
data/nbl_plays.csv[.gz] and data/nbl_shots.csv[.gz]. Fields kept are the ones the arrays state about the event (play id, period, clock, side, text, player,
player id, assisting player, running home / away score, points, kind; shot side, player, period, clock, three-point flag, made flag, shot kind, x, y).
Fields the page computes itself are NOT tabled: elapsed seconds "t", tie / lead "flag" on plays, shot distance "d" and shot "zone" (derived from x, y), the
"lead" game-flow series (running score + margin, repeats the plays) and the page's recap / run text. Seasons before 2026-27 carry no such arrays.
Run: cd basketball_r2 && python3 -I scripts/extract_nbl_extra.py"""
import collections, csv, glob, gzip, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
REC = load_receipts(ROOT)


def flight(h):
    return "".join(json.loads('"' + c + '"') for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)\s*</script>', h, re.S))


def main():
    games = {}
    with open(os.path.join(DATA, "nbl_games.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            games[r["game_id"]] = r
    rows, checks = [], collections.Counter()
    PL, SH = [], []
    teamsum = {}
    with open(os.path.join(DATA, "nbl_team_box.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            teamsum[(r["game_id"], r["side"])] = r
    for p in sorted(glob.glob(os.path.join(ROOT, "raw", "nbl_fancrew", "games", "*", "*.html.gz"))):
        slug = os.path.basename(p)[:-len(".html.gz")]
        season = os.path.basename(os.path.dirname(p))
        rel = os.path.relpath(p, ROOT)
        url, ts = REC.get(rel, ("", ""))
        h = gzip.open(p).read().decode("utf-8", "replace")
        ld = None
        for blk in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', h, re.S):
            try:
                j = json.loads(blk)
            except ValueError:
                continue
            if isinstance(j, dict) and j.get("@type") == "SportsEvent":
                ld = j
                break
        t = re.search(r"<title>(.*?)</title>", h, re.S)
        title = html.unescape(t.group(1)).strip() if t else ""
        m = re.search(r"– (\d{4}–\d{2}) (.*?): Box Score", title)
        round_label = m.group(2) if m else ""
        if not ld and not m:
            checks["pages without JSON-LD and without a round title"] += 1
            continue
        start = (ld or {}).get("startDate", "")
        if start[:10] > CUTOFF:
            checks["after cutoff"] += 1
            continue
        g = games.get(slug)
        checks["games in nbl_games"] += 1 if g else 0
        checks["pages not in nbl_games"] += 0 if g else 1
        if g and start and g.get("start_utc") and g["start_utc"][:16] != start[:16].replace("T", "T"):
            # nbl_games.start_utc is printed with +00:00; compare date and minute only
            if g["start_utc"][:16] != start[:16]:
                checks["start time differs from nbl_games.start_utc"] += 1
        if '"plays":[' in flight(h):
            fl = flight(h)
            dec = json.JSONDecoder()
            plays = dec.raw_decode(fl, fl.find('"plays":[') + len('"plays":'))[0]
            shots = dec.raw_decode(fl, fl.find('"shots":[') + len('"shots":'))[0] if '"shots":[' in fl else []
            pv = [os.path.basename(p), url, ts]
            for q in plays:
                PL.append(["Australia NBL", season, slug, q.get("id"), q.get("period"), q.get("clock"), q.get("side"), q.get("text"), q.get("player"), q.get("pid"),
                           q.get("assist"), q.get("hs"), q.get("as"), q.get("pts"), q.get("kind")] + pv)
                PL[-1] = ["" if v is None else v for v in PL[-1]]
            for k, q in enumerate(shots, 1):
                SH.append(["Australia NBL", season, slug, k, q.get("side"), q.get("name"), q.get("pid"), q.get("period"), q.get("clock"), q.get("three"), q.get("made"),
                           q.get("kind"), q.get("x"), q.get("y")] + pv)
                SH[-1] = ["" if v is None else ("TRUE" if v is True else ("FALSE" if v is False else v)) for v in SH[-1]]
            checks["games with plays/shots arrays"] += 1
            if g:
                last = plays[-1] if plays else {}
                checks["games: last play score == nbl_games final score"] += 1 if (last.get("hs"), last.get("as")) == (int(g["home_pts"]), int(g["away_pts"])) else 0
                for side in ("home", "away"):
                    tb = teamsum.get((slug, side))
                    sp = sum(q.get("pts") or 0 for q in plays if q.get("side") == side)
                    checks["team-games: sum of play pts == team pts"] += 1 if tb and sp == int(tb["pts"]) else 0
                    ss = [q for q in shots if q.get("side") == side]
                    checks["team-games: shots made == team fgm"] += 1 if tb and sum(1 for q in ss if q.get("made")) == int(tb["fgm"]) else 0
                    checks["team-games: shots listed == team fga"] += 1 if tb and len(ss) == int(tb["fga"]) else 0
                    checks["team-games: three-point shots made == team tpm"] += 1 if tb and sum(1 for q in ss if q.get("made") and q.get("three")) == int(tb["tpm"]) else 0
                    checks["team-games (total)"] += 1
        rows.append(["Australia NBL", season, slug, round_label, ((ld or {}).get("location") or {}).get("name", ""), start, (ld or {}).get("eventStatus", ""),
                     (ld or {}).get("name", ""), os.path.basename(p), url, ts])
        checks["rows"] += 1
        checks["with venue"] += 1 if rows[-1][4] else 0
        checks["with round label"] += 1 if round_label else 0
    head = ["competition", "season", "game_id", "round_label", "venue", "start_date_utc", "event_status", "event_name", "source_file", "source_url", "retrieved_at"]
    w = TableWriter(DATA, "nbl_game_info", head)
    for r in rows:
        w.write(r)
    w.close()
    PV = ["source_file", "source_url", "retrieved_at"]
    w = TableWriter(DATA, "nbl_plays", ["competition", "season", "game_id", "play_id", "period", "clock", "side", "text", "player", "player_id", "assist_player", "home_score",
                                      "away_score", "points", "kind"] + PV)
    for r in PL:
        w.write(r)
    w.close()
    w = TableWriter(DATA, "nbl_shots", ["competition", "season", "game_id", "shot_no", "side", "player", "player_id", "period", "clock", "three", "made", "shot_kind", "x", "y"] + PV)
    for r in SH:
        w.write(r)
    w.close()
    print("plays", len(PL), "shots", len(SH))
    print("rows", len(rows), dict(checks))
    print("round labels:", collections.Counter(re.sub(r"\d+", "N", r[3]) for r in rows).most_common(12))
    print("venues:", len({r[4] for r in rows}))


if __name__ == "__main__":
    main()
