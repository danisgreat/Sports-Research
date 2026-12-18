"""Audit of the statsapi games listed more than once (same competition, season, game_pk): is the feed (and so the box score / plays tables) complete?
Writes data/statsapi_duplicate_game_audit_1212.csv (new table; existing tables untouched). Offline, from data/*.csv.gz."""
import gzip, csv, io, collections, glob, os
csv.field_size_limit(10**9)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
def rd(n):
    return csv.DictReader(io.TextIOWrapper(gzip.open(D + n), encoding="utf-8", newline=""))
g = collections.defaultdict(list)
for r in rd("games.csv.gz"): g[(r["competition"], r["season"], r["game_pk"])].append(r)
dup = {k: v for k, v in g.items() if len(v) > 1}
ex = {(r["competition"], r["season"], r["game_pk"]): r for r in rd("game_extra.csv.gz")}
det = {(r["competition"], r["season"], r["game_pk"]): r for r in rd("game_details.csv.gz")}
last = {}; nplay = collections.Counter()
for p in sorted(glob.glob(D + "plays_part*.csv.gz")):
    for r in csv.DictReader(io.TextIOWrapper(gzip.open(p), encoding="utf-8", newline="")):
        k = (r["competition"], r["season"], r["game_pk"])
        if k in dup:
            nplay[k] += 1
            if k not in last or int(r["at_bat_index"]) >= int(last[k]["at_bat_index"]): last[k] = r
bat = collections.Counter(); 
for r in rd("player_game_batting.csv.gz"):
    k = (r["competition"], r["season"], r["game_pk"])
    if k in dup: bat[k] += 1
out = []
for k, v in sorted(dup.items()):
    fin = [x for x in v if x["detailed_state"] not in ("Postponed", "Cancelled")]
    e = ex.get(k, {}); l = last.get(k)
    sel = fin[-1] if fin else None
    match = ""
    if sel and l and sel["away_score"] != "":
        match = "yes" if (l["away_score"], l["home_score"]) == (sel["away_score"], sel["home_score"]) else "no"
    out.append(dict(competition=k[0], season=k[1], game_pk=k[2], listings=len(v), states="|".join(x["detailed_state"] for x in v), dates="|".join(x["game_date_local"] for x in v),
        listings_with_result=len(fin), feed_in_game_details=int(k in det), plays_rows=nplay[k], batting_rows=bat[k], resume_date=e.get("resume_date", ""), resumed_from_date=e.get("resumed_from_date", ""),
        status_reason=e.get("status_reason", ""), final_listing_score=(f"{sel['away_score']}-{sel['home_score']}" if sel else ""), last_play_score=(f"{l['away_score']}-{l['home_score']}" if l else ""),
        last_play_equals_final_score=match, source="statsapi.mlb.com schedule + feed tables in baseball_r2/data", source_type="original"))
with open(D + "statsapi_duplicate_game_audit_1212.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
c = collections.Counter()
for o in out:
    c[("has_result" if o["listings_with_result"] else "no_result", "feed" if o["feed_in_game_details"] else "nofeed", o["last_play_equals_final_score"] or "n/a")] += 1
print(len(out)); print(c.most_common())
print("resumed/suspended flags:", sum(1 for o in out if o["resume_date"] or o["resumed_from_date"]))
