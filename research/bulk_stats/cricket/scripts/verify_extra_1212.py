"""Verification of the 'Extra fields (12 Dec 2026)' cricket tables against the raw Cricsheet archive.
Independent re-read of the archive (not the build.py code path); reads JSON only, nothing is executed.
Rerun: cd cricket && python3 -I scripts/verify_extra_1212.py raw/refresh_20261209/all_json_20261209.zip
Writes data_verify_extra_1212.log next to this folder's README (also prints it)."""
import csv, gzip, hashlib, json, random, sys, zipfile, collections, os

ZP = sys.argv[1] if len(sys.argv) > 1 else "raw/refresh_20261209/all_json_20261209.zip"
random.seed(1212)
OUT = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s); OUT.append(s)


def rd(path):
    f = gzip.open(path, "rt", newline="", encoding="utf-8") if path.endswith(".gz") else open(path, newline="", encoding="utf-8")
    return csv.DictReader(f)


def sv(x):
    return "" if x is None else str(x)


z = zipfile.ZipFile(ZP)
raw = {}
for n in z.namelist():
    if n.endswith(".json"):
        pass
# ---- expected tables built straight from the JSON with a generic walk ------------------------------------------
exp = collections.defaultdict(list)
matches = {}
tot = collections.Counter()
h_lab = hashlib.sha256()
for n in sorted(x for x in z.namelist() if x.endswith(".json")):
    d = json.loads(z.read(n)); info = d["info"]
    if not info.get("dates") or info["dates"][0] < "2021-01-01":
        continue
    mid = n.rsplit("/", 1)[-1][:-5]
    matches[mid] = d
    reg = info.get("registry", {}).get("people", {})
    for k, inn in enumerate(d["innings"], 1):
        for pp in inn.get("powerplays", []):
            exp["innings_powerplays"].append((mid, k, pp.get("type", ""), sv(pp.get("from")), sv(pp.get("to"))))
        for p in inn.get("absent_hurt", []):
            exp["innings_absent_hurt"].append((mid, k, p))
        for okey, mo in inn.get("miscounted_overs", {}).items():
            exp["innings_miscounted_overs"].append((mid, k, okey, sv(mo.get("balls")), sv(mo.get("umpire"))))
        for ov in inn.get("overs", []):
            legal = 0
            for j, dl in enumerate(ov["deliveries"], 1):
                ex = dl.get("extras", {})
                if "wides" not in ex and "noballs" not in ex:
                    legal += 1
                    lab = f"{ov['over']}.{legal}"
                else:
                    lab = f"{ov['over']}.{legal + 1}"
                tot["deliveries"] += 1
                h_lab.update(f"{mid}|{k}|{ov['over']}|{j}|{dl.get('actual_delivery', '')}\n".encode())
                if dl.get("actual_delivery") != lab:
                    tot["label_rule_mismatch"] += 1
                if "review" in dl:
                    rv = dl["review"]
                    exp["delivery_reviews"].append((mid, k, ov["over"], j, rv.get("by", ""), rv.get("umpire", ""), rv.get("batter", ""),
                                                    rv.get("type", ""), rv.get("decision", ""), sv(rv.get("umpires_call"))))
                    if rv.get("batter") not in (dl["batter"], dl.get("non_striker")):
                        tot["review_batter_not_on_strike_or_nonstriker"] += 1
                for scope, lst in dl.get("replacements", {}).items():
                    for rp in lst:
                        exp["delivery_replacements"].append((mid, k, ov["over"], j, scope, rp.get("team", ""), rp.get("role", ""), rp.get("reason", ""),
                                                             rp.get("in", ""), rp.get("out", "")))
                nb = dl["runs"].get("non_boundary")
                sub = ";".join(f["name"] for w in dl.get("wickets", []) for f in w.get("fielders", []) if f.get("substitute") and f.get("name"))
                if nb or sub:
                    exp["delivery_flags"].append((mid, k, ov["over"], j, sv(nb), sub))
log("archive", ZP, "matches from 2021:", len(matches), "deliveries:", tot["deliveries"])
log("independent rule check: stated actual_delivery differs from over.(legal-ball number, +1 for wide/no-ball) in", tot["label_rule_mismatch"], "deliveries")
log("review.batter is neither the striker nor the non-striker on that ball in", tot["review_batter_not_on_strike_or_nonstriker"], "reviews (as recorded)")

# ---- compare each new table with the expectation -----------------------------------------------------------------
def cmp(name, path, cols):
    got = [tuple(sv(r[c]) for c in cols) for r in rd(path)]
    e = [tuple(sv(x) for x in t) for t in exp[name]]
    ok = sorted(got) == sorted(e)
    log(f"{name}: csv rows {len(got)} expected {len(e)} -> {'IDENTICAL' if ok else 'DIFFERENT'}")
    rows = list(rd(path))
    # provenance present on every row
    miss = sum(1 for r in rows if not r["source_member"] or not r["archive_sha256"])
    log(f"  provenance (source_member, archive_sha256) blank on {miss} rows")
    return rows


cmp("innings_powerplays", "data/innings_powerplays.csv.gz", ["match_id", "innings", "powerplay_type", "from_over_ball", "to_over_ball"])
cmp("innings_absent_hurt", "data/innings_absent_hurt.csv", ["match_id", "innings", "player"])
cmp("innings_miscounted_overs", "data/innings_miscounted_overs.csv", ["match_id", "innings", "over_key", "balls", "umpire"])
rv = cmp("delivery_reviews", "data/delivery_reviews.csv", ["match_id", "innings", "over", "ball", "review_by", "review_umpire", "review_batter", "review_type", "review_decision", "review_umpires_call"])
cmp("delivery_replacements", "data/delivery_replacements.csv", ["match_id", "innings", "over", "ball", "scope", "team", "role", "reason", "player_in", "player_out"])
cmp("delivery_flags", "data/delivery_flags.csv", ["match_id", "innings", "over", "ball", "non_boundary", "substitute_fielders"])
log("  review decisions:", dict(collections.Counter(r["review_decision"] for r in rv)), "types:", dict(collections.Counter(r["review_type"] for r in rv)))
pp = list(rd("data/innings_powerplays.csv.gz"))
log("  powerplay types:", dict(collections.Counter(r["powerplay_type"] for r in pp)), "; rows with to < from:", sum(1 for r in pp if float(r["to_over_ball"]) < float(r["from_over_ball"])))

# ball-label table: same keys, same order as deliveries.csv.gz, and same value as the archive
a = rd("data/deliveries.csv.gz"); b = rd("data/deliveries_ball_label.csv.gz")
n = keybad = 0; h_tab = hashlib.sha256()
for ra, rb in zip(a, b):
    n += 1
    if (ra["match_id"], ra["innings"], ra["over"], ra["ball"]) != (rb["match_id"], rb["innings"], rb["over"], rb["ball"]):
        keybad += 1
    h_tab.update(f"{rb['match_id']}|{rb['innings']}|{rb['over']}|{rb['ball']}|{rb['actual_delivery']}\n".encode())
log("deliveries_ball_label rows compared with deliveries.csv.gz:", n, "key mismatches:", keybad,
    "; row count equals archive delivery count:", n == tot["deliveries"],
    "; every (key, actual_delivery) equals the archive (sha256 of sequence):", h_tab.hexdigest() == h_lab.hexdigest())

# matches / innings extra columns, all rows
M = list(rd("data/matches.csv")); bad = collections.Counter()
for r in M:
    d = matches[r["match_id"]]; i = d["info"]
    chk = {"match_type_number": sv(i.get("match_type_number")), "event_group": sv(i.get("event", {}).get("group")),
           "toss_uncontested": sv(i.get("toss", {}).get("uncontested")), "all_dates": ";".join(i["dates"]),
           "supersubs_json": json.dumps(i["supersubs"], sort_keys=True) if "supersubs" in i else "",
           "missing_data_json": json.dumps(i["missing"], sort_keys=True) if "missing" in i else "",
           "data_version": sv(d.get("meta", {}).get("data_version")), "data_created": sv(d.get("meta", {}).get("created")),
           "data_revision": sv(d.get("meta", {}).get("revision"))}
    for k, v in chk.items():
        if r[k] != v: bad[k] += 1
    if i["dates"][0] != r["start_date"] or i["dates"][-1] != r["end_date"]: bad["dates_vs_start_end"] += 1
    if "supersubs" in i and not set(i["supersubs"]) <= set(i["teams"]): bad["supersub_team_not_in_teams"] += 1
log("matches.csv new columns, rows", len(M), "mismatches vs archive:", dict(bad) or "none")
I = list(rd("data/innings.csv")); bad = collections.Counter(); pen_cmp = collections.Counter()
for r in I:
    inn = matches[r["match_id"]]["innings"][int(r["innings"]) - 1]
    pr = inn.get("penalty_runs", {})
    if r["penalty_runs_pre"] != sv(pr.get("pre")): bad["pre"] += 1
    if r["penalty_runs_post"] != sv(pr.get("post")): bad["post"] += 1
    if pr:
        stated = sum(int(pr.get(k, 0)) for k in ("pre", "post"))
        pen_cmp["innings_with_penalty_runs"] += 1
        pen_cmp["penalty_runs_equals_delivery_penalty_extras" if stated == int(r["penalty"]) else "penalty_runs_differs_from_delivery_penalty_extras"] += 1
log("innings.csv new columns, rows", len(I), "mismatches vs archive:", dict(bad) or "none", "; penalty_runs vs innings.penalty:", dict(pen_cmp))

# ---- 20 random-record spot checks per table (raw record looked up by position, printed) -----------------------------
def delivery(mid, k, over, ball):
    for ov in matches[mid]["innings"][int(k) - 1]["overs"]:
        if str(ov["over"]) == str(over):
            return ov["deliveries"][int(ball) - 1]


def spot(name, path, check):
    rows = list(rd(path)); smp = random.sample(rows, min(20, len(rows))); okc = 0
    for r in smp:
        ok, shown = check(r)
        okc += ok
        if not ok: log("   SPOT FAIL", name, shown)
    log(f"spot check {name}: {okc}/{len(smp)} of 20 random rows agree with the raw record; example: {check(smp[0])[1]}")


spot("delivery_reviews", "data/delivery_reviews.csv", lambda r: ((lambda dl: (dl["review"].get("by", "") == r["review_by"] and dl["review"].get("decision", "") == r["review_decision"] and dl["review"].get("umpire", "") == r["review_umpire"] and dl["review"].get("batter", "") == r["review_batter"], json.dumps(dl["review"])))(delivery(r["match_id"], r["innings"], r["over"], r["ball"]))))
spot("delivery_replacements", "data/delivery_replacements.csv", lambda r: ((lambda dl: (any(rp.get("in") == r["player_in"] and rp.get("out") == r["player_out"] and rp.get("reason", "") == r["reason"] for rp in dl["replacements"].get(r["scope"], [])), json.dumps(dl["replacements"])))(delivery(r["match_id"], r["innings"], r["over"], r["ball"]))))
spot("delivery_flags", "data/delivery_flags.csv", lambda r: ((lambda dl: ((sv(dl["runs"].get("non_boundary")) == r["non_boundary"]) and (";".join(f["name"] for w in dl.get("wickets", []) for f in w.get("fielders", []) if f.get("substitute")) == r["substitute_fielders"]), json.dumps({"runs": dl["runs"], "wickets": dl.get("wickets")})))(delivery(r["match_id"], r["innings"], r["over"], r["ball"]))))
spot("innings_powerplays", "data/innings_powerplays.csv.gz", lambda r: ((lambda inn: (any(sv(p.get("from")) == r["from_over_ball"] and sv(p.get("to")) == r["to_over_ball"] and p.get("type") == r["powerplay_type"] for p in inn["powerplays"]), json.dumps(inn["powerplays"])))(matches[r["match_id"]]["innings"][int(r["innings"]) - 1])))
spot("innings_absent_hurt", "data/innings_absent_hurt.csv", lambda r: (r["player"] in matches[r["match_id"]]["innings"][int(r["innings"]) - 1]["absent_hurt"], r["player"]))
spot("innings_miscounted_overs", "data/innings_miscounted_overs.csv", lambda r: ((lambda mo: (sv(mo.get("balls")) == r["balls"] and mo.get("umpire", "") == r["umpire"], json.dumps(mo)))(matches[r["match_id"]]["innings"][int(r["innings"]) - 1]["miscounted_overs"][r["over_key"]])))
spot("deliveries_ball_label", "data/deliveries_ball_label.csv.gz", lambda r: ((lambda dl: (dl.get("actual_delivery") == r["actual_delivery"], dl.get("actual_delivery")))(delivery(r["match_id"], r["innings"], r["over"], r["ball"]))))
spot("matches(new cols)", "data/matches.csv", lambda r: ((lambda i: (str(i.get("match_type_number", "")) == r["match_type_number"] and ";".join(i["dates"]) == r["all_dates"], (i.get("match_type_number"), i["dates"][:2])))(matches[r["match_id"]]["info"])))
spot("innings(new cols)", "data/innings.csv", lambda r: ((lambda inn: (sv(inn.get("penalty_runs", {}).get("pre")) == r["penalty_runs_pre"] and sv(inn.get("penalty_runs", {}).get("post")) == r["penalty_runs_post"], inn.get("penalty_runs")))(matches[r["match_id"]]["innings"][int(r["innings"]) - 1])))
open("data_verify_extra_1212.log", "w").write("\n".join(OUT) + "\n")
