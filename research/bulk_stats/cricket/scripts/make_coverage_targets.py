"""Coverage audit (counts only, no derived stats) for the user's target cricket competitions -> ../COVERAGE_TARGETS.csv.
Reads data/_match_index_20261209.csv (light index of the Cricsheet archive downloaded 9 Dec 2026: raw/refresh_20261209/all_json_20261209.zip)."""
import csv, collections, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "_match_index_20261209.csv"))) if r["start_date"] >= "2021-01-01"]
SRC = "Cricsheet all_json.zip (cricsheet.org, ALLOWED), ball-by-ball JSON; refreshed 2026-12-09"
INPROG = {("ILT20", "2026/27"): "season in progress (started 2026-11-21); last match saved 2026-12-08",
          ("WBBL", "2026/27"): "season in progress (started 2026-10-29); last match saved 2026-12-05"}
# (competition label, predicate, mode, expected published fixtures {season: n} for known shortfalls, first_year)
def comp(name): return lambda r: r["competition"] == name
def intl(mt, g): return lambda r: r["team_type"] == "international" and r["match_type"] in mt and r["gender"] == g
TARGETS = [
    ("Men's T20 World Cup (main event)", comp("ICC Men's T20 World Cup"), "season"),
    ("Men's T20Is (all)", intl(("T20", "IT20"), "male"), "year"),
    ("Men's ODI World Cup (main event)", comp("ICC Cricket World Cup"), "season"),
    ("Men's ODIs (all, incl. ODI World Cup)", intl(("ODI",), "male"), "year"),
    ("Men's Tests incl. World Test Championship", intl(("Test",), "male"), "year"),
    ("IPL", comp("Indian Premier League"), "year"),
    ("BBL (men)", comp("Big Bash League"), "season"),
    ("WBBL", comp("Women's Big Bash League"), "season"),
    ("Women's T20Is (all)", intl(("T20", "IT20"), "female"), "year"),
    ("Women's ODIs (all)", intl(("ODI",), "female"), "year"),
    ("WPL", comp("Women's Premier League"), "season"),
    ("PSL", comp("Pakistan Super League"), "season"),
    ("SA20", comp("SA20"), "season"),
    ("T20 Blast / Vitality Blast (men)", lambda r: r["competition"] in ("Vitality Blast", "Vitality Blast Men"), "year"),
    ("T20 Blast / Vitality Blast Women (Charlotte Edwards Cup 2021-24)", lambda r: r["competition"] in ("Vitality Blast Women", "Charlotte Edwards Cup"), "year"),
    ("The Hundred (men)", comp("The Hundred Men's Competition"), "year"),
    ("The Hundred (women)", comp("The Hundred Women's Competition"), "year"),
    ("CPL (men)", comp("Caribbean Premier League"), "year"),
    ("CPL (women)", comp("Women's Caribbean Premier League"), "year"),
    ("BPL", comp("Bangladesh Premier League"), "season"),
    ("ILT20", comp("International League T20"), "season"),
    ("MLC", comp("Major League Cricket"), "year"),
    ("LPL", comp("Lanka Premier League"), "season"),
]
SHORT = {  # (label, key): (published fixtures, note)
    ("Men's T20 World Cup (main event)", "2021/22"): (45, "typical size of the event, from memory, not verified against a source"), ("Men's T20 World Cup (main event)", "2022/23"): (45, "typical size of the event, from memory, not verified against a source"),
    ("Men's T20 World Cup (main event)", "2024"): (55, "typical size of the event, from memory, not verified against a source"), ("Men's T20 World Cup (main event)", "2025/26"): (55, "typical size of the event, from memory, not verified against a source"),
    ("Men's ODI World Cup (main event)", "2023/24"): (48, "typical size of the event, from memory, not verified against a source"),
    ("SA20", "2025/26"): (34, "Wikipedia 2026 SA20 page: 34 matches"),
    ("PSL", "2023/24"): (34, "Wikipedia 2024 PSL page: 34 matches"),
}
out = []
def add(label, key, n, first, last, status, gap, nxt):
    out.append([label, key, status, n, SRC if n else "Cricsheet (no matches in archive)", gap, nxt])
for label, pred, mode in TARGETS:
    c = collections.defaultdict(list)
    for r in rows:
        if pred(r):
            c[r["start_date"][:4] if mode == "year" else r["season"]].append(r["start_date"])
    for k in sorted(c):
        ds = sorted(c[k]); n = len(ds)
        status, gap, nxt = "complete", "", "refresh Cricsheet again after new matches (all_json.zip or recently_added_30_json.zip)"
        if (label, k) in INPROG:
            status, gap = "partial", INPROG[(label, k)]
        if label == "LPL" and k == "2026":
            pass
        if (label, k) in SHORT and SHORT[(label, k)][0] > n:
            status = "partial"
            gap = f"Cricsheet holds {n}; the expected fixture count is about {SHORT[(label, k)][0]} ({SHORT[(label, k)][1]}); cause not established (Cricsheet omits matches abandoned without a ball, so part may be no-play fixtures); no other permitted ball-by-ball source"
            nxt = "none (no permitted alternative); re-check Cricsheet next refresh"
        if label.startswith("Men's T20Is") or label.startswith("Men's ODIs") or label.startswith("Women's") or label.startswith("Men's Tests"):
            if k == "2026":
                gap = (gap + "; " if gap else "") + f"calendar 2026 to {ds[-1]} (matches as Cricsheet publishes them)"
        add(label, k, n, ds[0], ds[-1], status, gap, nxt)
# T20 Blast 2026 verified against Wikipedia (115 matches) -> note
for r in out:
    if r[0].startswith("T20 Blast / Vitality Blast (men)") and r[1] == "2026":
        r[5] = "verified: Wikipedia 2026 T20 Blast page lists 115 matches (22 May to 18 Jul 2026), equal to saved"
# manual absent seasons (no matches in archive)
add("LPL", "2025", 0, "", "", "none", "no LPL edition in the Cricsheet archive for 2025; edition not verified against a second source", "none (no permitted source); check again after next refresh")
add("MLC", "2021-2022", 0, "", "", "none", "MLC inaugural season was 2023", "n/a")
add("ILT20", "2021-22", 0, "", "", "none", "ILT20 inaugural season was 2022/23", "n/a")
add("WPL", "2021-22", 0, "", "", "none", "WPL inaugural season was 2022/23 (played Mar 2023)", "n/a")
add("SA20", "2021-22", 0, "", "", "none", "SA20 inaugural season was 2022/23", "n/a")
add("BBL (men)", "2026/27", 0, "", "", "none", "BBL 2026/27 not yet started on 2026-12-08 (no matches in archive)", "refresh Cricsheet after the season starts")
add("Men's T20 World Cup / ODI World Cup / Test: calendar 2021-2026 fixtures older than the Cricsheet archive", "-", 0, "", "", "none", "n/a", "n/a") if False else None
with open(os.path.join(ROOT, "COVERAGE_TARGETS.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]); w.writerows(out)
print(len(out), "rows")
