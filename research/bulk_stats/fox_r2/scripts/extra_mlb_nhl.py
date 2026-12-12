"""Fox Sports MLB / NHL extra fields (12 Dec 2026). build.py is shared and untouched; this script reads state/ext/{mlb,nhl}/*.json.gz (decoded Fox box pages) and writes NEW side tables
next to the existing ones (mlb -> data/baseball/, nhl -> data/nhl/). Rows are keyed by (competition, season, game_id[, seq]) exactly like games.csv / events.csv. Games dated after
2026-12-09 are not written (data/nhl/games.csv, built earlier by build.py, still holds 24 such rows without scores; see README).
  game_header_extra   game_notes (e.g. 'NLDS GAME 1 - LAD LEADS 1-0'), eventHeadline (Fox's recap headline text), is_loser flags, penalty score (shoot-out) per team, page meta title / date text / status code
  events_extra        per play of events.csv (same game_id + seq): Fox play id, play-group id and title (TOP_1 / '1ST PERIOD'), outs subtitle (e.g. '1 OUT'), gameInfo text (e.g. pitching changes),
                      running away / home score as printed on the play (when the page prints one), group-level score
  inning_summaries    (mlb) per half-inning group: INNING RECAP items as printed ('0 RUNS', '1 HIT', ...)
  box_details         (mlb) boxscore detail lines per team: BATTING / FIELDING / BASERUNNING ... label + text exactly as printed (2B, 3B, HR, RBI, SB, E, DP ...)
Away = left team, home = right team (as build.py for mlb / nhl). Run: python3 -I scripts/extra_mlb_nhl.py   (about a minute)."""
import csv, gzip, json, os, re, sys, collections

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = B + "/state"
CUTOFF = "2026-12-09"
COMP = {"mlb": "MLB", "nhl": "NHL"}
BANNED = re.compile(r"odds|spread|moneyline|betting|wager|fantasy|prediction|predicted|ticket|favou?rite|price|win_?prob|salary|market_value", re.I)


def season_of(sport, date):
    y, m = int(date[:4]), int(date[5:7])
    if sport == "nhl":
        s = y if m >= 8 else y - 1
        return f"{s}-{str(s + 1)[2:]}"
    return str(y)


def W(path, header):
    assert not [h for h in header if BANNED.search(h)]
    f = open(path, "w", newline="", encoding="utf-8")
    w = csv.writer(f)
    w.writerow(header)
    return f, w


def run(sport):
    out = f"{B}/data/{'baseball' if sport == 'mlb' else sport}"
    idx = [r for r in csv.DictReader(open(ST + "/index.csv")) if r["sport"] == sport and r["raw_path"]]
    base_h = ["competition", "season", "game_id"]
    f1, w1 = W(out + "/game_header_extra.csv", base_h + ["date", "game_notes", "event_headline", "away_is_loser", "home_is_loser", "away_penalty_score", "home_penalty_score",
                                                          "meta_event_title", "meta_event_date_text", "meta_event_status", "source_url"])
    f2, w2 = W(out + "/events_extra.csv", base_h + ["seq", "group_id", "group_title", "play_id", "subtitle", "game_info", "away_score_at_play", "home_score_at_play",
                                                     "group_away_score", "group_home_score", "source_url"])
    ff3 = fw3 = ff4 = fw4 = None
    if sport == "mlb":
        ff3, fw3 = W(out + "/inning_summaries.csv", base_h + ["group_id", "group_title", "summary_title", "summary_items", "source_url"])
        ff4, fw4 = W(out + "/box_details.csv", base_h + ["team", "side", "section", "label", "text", "source_url"])
    n = collections.Counter()
    seen = set()
    for r in idx:
        p = f"{ST}/ext/{sport}/{r['id']}.json.gz"
        if not os.path.exists(p) or r["id"] in seen:
            continue
        if r["slug_date"] > CUTOFF:
            n["after_cutoff"] += 1
            continue
        seen.add(r["id"])
        e = json.loads(gzip.decompress(open(p, "rb").read()))
        if "_error" in e:
            n["error"] += 1
            continue
        h = e.get("header") or {}
        L, R = h.get("leftTeam") or {}, h.get("rightTeam") or {}
        canon = r["canonical"]
        date = r["slug_date"]
        url = "https://www.foxsports.com" + canon
        season = season_of(sport, date)
        key = [COMP[sport], season, r["id"]]
        meta = e.get("_meta") or {}
        w1.writerow(key + [date, h.get("gameNotes", ""), e.get("eventHeadline", ""), L.get("isLoser", ""), R.get("isLoser", ""), L.get("penaltyScore", ""), R.get("penaltyScore", ""),
                           meta.get("eventTitle", ""), meta.get("eventDate", ""), meta.get("eventStatus", ""), url])
        n["games"] += 1
        seq = 0
        for sec in ((e.get("pbp") or {}).get("sections") or []):
            for grp in sec.get("groups") or []:
                if sport == "mlb":
                    items = grp.get("summaryItems") or []
                    if items or grp.get("summaryItemsTitle"):
                        fw3.writerow(key + [grp.get("id", ""), grp.get("title", ""), grp.get("summaryItemsTitle", ""), " | ".join(str(x) for x in items), url])
                        n["inning_summaries"] += 1
                for pl in grp.get("plays") or []:
                    seq += 1
                    w2.writerow(key + [seq, grp.get("id", ""), grp.get("title", ""), pl.get("id", ""), pl.get("subtitle", ""), pl.get("gameInfo", ""),
                                       pl.get("leftTeamScore", ""), pl.get("rightTeamScore", ""), grp.get("leftTeamScore", ""), grp.get("rightTeamScore", ""), url])
                    n["events"] += 1
        if sport == "mlb":
            for sec in ((e.get("boxscore") or {}).get("boxscoreSections") or []):
                tname = sec.get("title", "")
                turi = sec.get("contentUri", "")
                side = "away" if turi and turi == L.get("contentUri") else ("home" if turi and turi == R.get("contentUri") else "")
                for it in sec.get("boxscoreItems") or []:
                    for bd in it.get("boxscoreDetails") or []:
                        for d in bd.get("details") or []:
                            fw4.writerow(key + [tname, side, bd.get("title", ""), (d.get("title") or "").strip().rstrip(":").strip(), d.get("text", ""), url])
                            n["box_details"] += 1
    for f in (f1, f2, ff3, ff4):
        if f:
            f.close()
    print(sport, dict(n))
    return n


def finalize(path, part_bytes=36_000_000):
    """files over 3 MB are gzipped; if the gzip exceeds ~36 MB it is split into _partNN.csv.gz (header repeated)."""
    import glob, io, gzip as gz
    stem = path[:-4]
    for old in glob.glob(stem + "_part*.csv.gz") + glob.glob(stem + ".csv.gz"):
        os.remove(old)
    if os.path.getsize(path) <= 3_000_000:
        return [path]
    outs, part, fo, raw = [], 0, None, None

    def opn():
        nonlocal part, fo, raw
        part += 1
        raw = open(f"{stem}.tmp{part}.gz", "wb")
        fo = io.TextIOWrapper(gz.GzipFile(fileobj=raw, mode="wb", compresslevel=6), encoding="utf-8", newline="")
        fo.write(header)

    with open(path, encoding="utf-8", newline="") as fi:
        header = fi.readline()
        opn()
        for i, line in enumerate(fi, 1):
            fo.write(line)
            if i % 20000 == 0:
                fo.flush()
                if raw.tell() > part_bytes:
                    fo.flush(); fo.detach().close(); raw.close(); opn()
        fo.flush(); fo.detach().close(); raw.close()
    os.remove(path)
    if part == 1:
        os.replace(f"{stem}.tmp1.gz", stem + ".csv.gz")
        return [stem + ".csv.gz"]
    for i in range(1, part + 1):
        os.replace(f"{stem}.tmp{i}.gz", f"{stem}_part{i:02d}.csv.gz")
    return [f"{stem}_part{i:02d}.csv.gz" for i in range(1, part + 1)]


if __name__ == "__main__":
    for s in (sys.argv[1:] or ["mlb", "nhl"]):
        run(s)
        o = f"{B}/data/{'baseball' if s == 'mlb' else s}"
        for nme in ("game_header_extra", "events_extra", "inning_summaries", "box_details"):
            if os.path.exists(f"{o}/{nme}.csv"):
                print("  ", nme, [os.path.basename(x) for x in finalize(f"{o}/{nme}.csv")])
