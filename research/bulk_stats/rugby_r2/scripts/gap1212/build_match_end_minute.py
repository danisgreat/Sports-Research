"""Match-end minute per game from the RugbyPass live commentary already extracted (rugby_union/data and rugby_r2/data
commentary.csv.gz): the minute label of the comment that says full time (e.g. "That's full time", minute "80+3"). Offline.
end_minute_value = 80+3 -> 83 (base + added minutes as printed); labels that are not "N" or "N+M" are kept as text only."""
import gzip, csv, re, os, collections
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
out = []
def minute_val(t):
    mm = re.fullmatch(r"(\d+)(?:\+(\d+))?", (t or "").replace("'", "").strip())
    return int(mm.group(1)) + int(mm.group(2) or 0) if mm else None
lastev = collections.defaultdict(int)
for folder in ("rugby_union", "rugby_r2"):
    for r in csv.DictReader(gzip.open(f"{B}/{folder}/data/key_events.csv.gz", "rt")):
        v = minute_val(r["time_display"])
        if v is not None and v > lastev[r["game_id"]]: lastev[r["game_id"]] = v
for folder in ("rugby_union", "rugby_r2"):
    games = {r["game_id"]: r for r in csv.DictReader(open(f"{B}/{folder}/data/games.csv"))}
    best = {}
    for r in csv.DictReader(gzip.open(f"{B}/{folder}/data/commentary.csv.gz", "rt")):
        if re.search(r"full[- ]time", r["comment"], re.I):
            best.setdefault(r["game_id"], []).append(r)
    for gid, g in games.items():
        rows = best.get(gid)
        if not rows: continue
        def val(m):
            mm = re.fullmatch(r"(\d+)(?:\+(\d+))?", m["minute"].strip())
            return int(mm.group(1)) + int(mm.group(2) or 0) if mm else -1
        r = max(rows, key=val)
        v = val(r)
        out.append(dict(source_folder=folder, competition=g["competition"], season=g["season"], game_id=gid, kickoff_utc=g["kickoff_utc"],
                        end_minute_label=r["minute"], end_minute_value=v if v >= 0 else "", last_key_event_minute=lastev.get(gid, ""), n_fulltime_comments=len(rows),
                        comment=r["comment"][:80], source_url=r["source_url"], source_sha256=r["source_sha256"], source_type="original"))
p = f"{B}/rugby_r2/gap_1212/data/match_end_minute.csv"
with open(p, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print(len(out), "games")
c = collections.Counter(r["end_minute_label"] for r in out); print(c.most_common(12))
print("games.csv total", sum(1 for f in ("rugby_union", "rugby_r2") for _ in open(f"{B}/{f}/data/games.csv")) - 2)
