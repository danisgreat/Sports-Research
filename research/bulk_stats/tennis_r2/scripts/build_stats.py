"""Join serve/return statistics to round one's TennisExplorer matches.
Sources: TML-Database (ATP, official-style match stats incl. minutes) and the Match Charting Project (ATP+WTA, crowd-charted).
Usage: python3 -I build_stats.py"""
import csv, gzip, io, os, re, unicodedata, collections
from datetime import date, timedelta
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R1 = os.path.join(os.path.dirname(ROOT), "tennis", "data")
RAW = os.path.join(ROOT, "raw")
TML = "https://raw.githubusercontent.com/Tennismylife/TML-Database/master/"
MCP = "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/"


def rawcsv(url):
    rp = None
    for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
        if r["url"] == url and r["http_status"] == "200":
            rp = r["raw_path"]
    return list(csv.DictReader(io.StringIO(gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace"))))


def toks(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return frozenset(t for t in re.split(r"[^a-z]+", s) if t)


def d8(s):
    s = str(s)
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def setscore(s):
    """'6-4 7-6(5)' -> ('6-4','7-6'); keeps only games per set."""
    return tuple(re.sub(r"\(\d+\)", "", x) for x in (s or "").split() if re.match(r"\d+-\d+", x))


players = {r["player_id"]: r for r in csv.DictReader(open(os.path.join(R1, "players.csv")))}
te = list(csv.DictReader(open(os.path.join(R1, "matches.csv"))))


def te_names(m, side):
    full = players.get(m[side + "_id"], {}).get("name", "")
    return toks(full), toks(m[side + "_name"])


def same(full_te, short_te, other):
    if full_te and full_te == other:
        return True
    return bool(short_te) and short_te <= other and (not full_te or len(full_te & other) >= len(short_te))


# ---------- TML (ATP) ----------
tml = []
for fn in ["2021.csv", "2022.csv", "2023.csv", "2024.csv", "2025.csv", "2026.csv", "ongoing_tourneys.csv"]:
    for r in rawcsv(TML + fn):
        r["_src"] = TML + fn
        tml.append(r)
seen = set(); tml2 = []
for r in tml:
    k = (r["tourney_id"], r["match_num"], r["winner_id"], r["loser_id"])
    if k in seen: continue
    seen.add(k); tml2.append(r)
tml = tml2
by_w = collections.defaultdict(list)
for r in tml:
    r["_d"] = d8(r["tourney_date"]); r["_wt"] = toks(r["winner_name"]); r["_lt"] = toks(r["loser_name"])
    for t in r["_wt"]:
        by_w[t].append(r)

# ---------- MCP ----------
mcp_matches = {}
for g in "mw":
    for r in rawcsv(MCP + f"charting-{g}-matches.csv"):
        if not r["match_id"][:4].isdigit() or int(r["match_id"][:4]) < 2021: continue
        try: r["_d"] = d8(r["Date"])
        except Exception: continue
        r["_p1"] = toks(r["Player 1"]); r["_p2"] = toks(r["Player 2"]); r["_g"] = g
        mcp_matches[r["match_id"]] = r
ov = collections.defaultdict(dict)   # match_id -> player -> Total row
for g in "mw":
    for r in rawcsv(MCP + f"charting-{g}-stats-Overview.csv"):
        if r["match_id"] in mcp_matches and r["set"] == "Total":
            ov[r["match_id"]][r["player"]] = r
mcp_by = collections.defaultdict(list)
for r in mcp_matches.values():
    for t in r["_p1"] | r["_p2"]:
        mcp_by[t].append(r)

OUT = ["tour", "season", "tournament", "round", "date", "te_match_id", "winner_name", "loser_name", "source", "source_match_id",
       "minutes", "w_ace", "w_df", "w_svpt", "w_1stIn", "w_1stWon", "w_2ndWon", "w_SvGms", "w_bpSaved", "w_bpFaced",
       "l_ace", "l_df", "l_svpt", "l_1stIn", "l_1stWon", "l_2ndWon", "l_SvGms", "l_bpSaved", "l_bpFaced",
       "w_return_pts", "w_return_pts_won", "l_return_pts", "l_return_pts_won", "w_winners", "w_unforced", "l_winners", "l_unforced",
       "score_te", "score_source", "score_agree", "source_url"]
STATS = ["w_ace", "w_df", "w_svpt", "w_1stIn", "w_1stWon", "w_2ndWon", "w_SvGms", "w_bpSaved", "w_bpFaced",
         "l_ace", "l_df", "l_svpt", "l_1stIn", "l_1stWon", "l_2ndWon", "l_SvGms", "l_bpSaved", "l_bpFaced"]
rows = []; unmatched = collections.Counter(); amb = 0
for m in te:
    if m["status"] == "walkover_or_unplayed":
        continue
    d = date.fromisoformat(m["date"]) if m["date"] else None
    if not d: continue
    wf, ws = te_names(m, "winner"); lf, ls = te_names(m, "loser")
    base = {k: m[k] for k in ("tour", "season", "tournament", "round", "date")}
    base.update(te_match_id=m["match_id"], winner_name=m["winner_name"], loser_name=m["loser_name"], score_te=m["score"])
    got = False
    if m["tour"] == "ATP":
        cand = set()
        for t in (ws or wf):
            for r in by_w.get(t, []):
                if r["_d"] - timedelta(days=3) <= d <= r["_d"] + timedelta(days=17) and same(wf, ws, r["_wt"]) and same(lf, ls, r["_lt"]):
                    cand.add(id(r))
        cands = [r for r in tml if id(r) in cand] if cand else []
        if len(cands) > 1:
            c2 = [r for r in cands if setscore(r["score"]) == setscore(m["score"])]
            cands = c2 if len(c2) == 1 else cands
        if len(cands) == 1:
            r = cands[0]
            o = dict(base, source="TML-Database", source_match_id=f'{r["tourney_id"]}-{r["match_num"]}', minutes=r["minutes"],
                     score_source=r["score"], score_agree=setscore(r["score"]) == setscore(m["score"]), source_url=r["_src"])
            for k in STATS: o[k] = r[k]
            if any(r[k] for k in STATS) or r["minutes"]:
                rows.append(o); got = True
        elif len(cands) > 1:
            amb += 1
    # MCP
    cand = []
    for t in (ws or wf):
        for r in mcp_by.get(t, []):
            if abs((r["_d"] - d).days) <= 14 and r["_g"] == ("m" if m["tour"] == "ATP" else "w"):
                if same(wf, ws, r["_p1"]) and same(lf, ls, r["_p2"]): cand.append((r, "Player 1", "Player 2"))
                elif same(wf, ws, r["_p2"]) and same(lf, ls, r["_p1"]): cand.append((r, "Player 2", "Player 1"))
    uniq = {c[0]["match_id"]: c for c in cand}
    if len(uniq) > 1:
        uniq = {k: v for k, v in uniq.items() if abs((v[0]["_d"] - d).days) <= 1} or uniq
    if len(uniq) == 1:
        r, wk, lk = list(uniq.values())[0]
        st = ov.get(r["match_id"], {})
        W, L = st.get(r[wk]), st.get(r[lk])
        if W and L:
            def g(x, k): return x.get(k, "")
            o = dict(base, source="MatchChartingProject", source_match_id=r["match_id"], minutes="",
                     score_source="", score_agree="", source_url=MCP + f'charting-{r["_g"]}-stats-Overview.csv')
            for p, X in (("w", W), ("l", L)):
                o[p + "_ace"] = g(X, "aces"); o[p + "_df"] = g(X, "dfs"); o[p + "_svpt"] = g(X, "serve_pts")
                o[p + "_1stIn"] = g(X, "first_in"); o[p + "_1stWon"] = g(X, "first_won"); o[p + "_2ndWon"] = g(X, "second_won")
                o[p + "_SvGms"] = ""; o[p + "_bpFaced"] = g(X, "bk_pts"); o[p + "_bpSaved"] = g(X, "bp_saved")
                o[p + "_return_pts"] = g(X, "return_pts"); o[p + "_return_pts_won"] = g(X, "return_pts_won")
                o[p + "_winners"] = g(X, "winners"); o[p + "_unforced"] = g(X, "unforced")
            rows.append(o); got = True
    if not got:
        unmatched[(m["tour"], m["season"])] += 1
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
with open(os.path.join(ROOT, "data", "match_stats.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=OUT, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
# coverage
cov = collections.Counter(); tot = collections.Counter()
for m in te:
    if m["status"] != "walkover_or_unplayed": tot[(m["tour"], m["season"])] += 1
done = collections.defaultdict(set)
for r in rows: done[(r["tour"], r["season"], r["source"])].add(r["te_match_id"])
anyd = collections.defaultdict(set)
for r in rows: anyd[(r["tour"], r["season"])].add(r["te_match_id"])
with open(os.path.join(ROOT, "data", "_coverage.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["tour", "season", "played_matches_r1", "with_TML", "with_MCP", "with_any", "pct_any"])
    for k in sorted(tot):
        a = len(anyd[k]); w.writerow([k[0], k[1], tot[k], len(done[k + ("TML-Database",)]), len(done[k + ("MatchChartingProject",)]), a, round(100 * a / tot[k], 1)])
agree = collections.Counter(r["score_agree"] for r in rows if r["source"] == "TML-Database")
print("rows", len(rows), "ambiguous TML", amb, "TML score agree", agree)
print(open(os.path.join(ROOT, "data", "_coverage.csv")).read())
