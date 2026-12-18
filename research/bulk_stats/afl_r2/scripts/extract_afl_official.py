#!/usr/bin/env python3
"""Flat raw-extract tables from the saved 10 Dec 2026 official AFL extras (no network; reads official_1210/raw + RECEIPTS.csv):
  - aflapi.afl.com.au /afl/v2 fixtures and results (AFL, AFLW, VFL, VFLW, SANFL, WAFL, Talent League, U18 ...; original)
  - www.wafl.com.au 2026 League per-game pages (Nuxt payload: match header, per-player Champion Data stats, team totals; original)
  - api.squiggle.com.au q=games / q=standings / q=teams 2021-2026 (Squiggle's own aggregation of AFL results)
Squiggle tips, predictions and power rankings were never downloaded and nothing of that kind is written. Field names matching
odds/price/ticket/fantasy/bookmaker/predict/tip/streaming/travel/k2k links are dropped by name. Values are as given.
Writes data/{aflapi_matches, wafl2026_matches, wafl2026_player_stats, wafl2026_team_totals, squiggle_games,
squiggle_standings, squiggle_teams}.csv[.gz]. Re-runnable.
Run: python3 -I scripts/extract_afl_official.py"""
import os, re, csv, gzip, glob, json
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "official_1210")
OUT = os.path.join(ROOT, "data")
BANNED = re.compile(r"odds|price|spread|ticket|fantasy|bookmaker|predict|\btips?\b|^tip|stream|travel|k2k|sold_out|free_entry",
                    re.I)


def write_table(name, cols, rows):
    for old in glob.glob(os.path.join(OUT, name + ".csv*")) + glob.glob(os.path.join(OUT, name + "_part*.csv*")):
        os.remove(old)
    plain = os.path.join(OUT, name + ".csv")
    with open(plain, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if r.get(c) is None else r.get(c) for c in cols])
    if os.path.getsize(plain) <= 3_000_000:
        return plain
    with open(plain, "rb") as fi, gzip.open(plain + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(plain)
    assert os.path.getsize(plain + ".gz") < 90_000_000
    return plain + ".gz"


REC = {}
with open(os.path.join(SRC, "RECEIPTS.csv"), newline="") as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200" and r["raw_path"]:
            REC[r["url"]] = (r["raw_path"], r["retrieved_at"])


def body(url):
    p = os.path.join(SRC, REC[url][0])
    return gzip.open(p).read() if os.path.exists(p) else None


def prov(url):
    return {"source_url": url, "source_file": "official_1210/" + REC[url][0], "retrieved_at": REC[url][1]}


def flat(o, prefix=""):
    """Flatten nested dicts to snake_case keys; lists are kept as JSON text."""
    out = {}
    for k, v in o.items():
        key = re.sub(r"(?<!^)(?=[A-Z])", "_", k).lower()
        key = f"{prefix}{key}"
        if BANNED.search(k):
            continue
        if isinstance(v, dict):
            out.update(flat(v, key + "_"))
        elif isinstance(v, list):
            out[key] = json.dumps(v, ensure_ascii=False) if v else ""
        else:
            out[key] = v
    return out


PROV = ["source_url", "source_file", "retrieved_at"]
checks = []

# ---------------- aflapi matches
comp_names = {}
for u in REC:
    if re.match(r"https://aflapi\.afl\.com\.au/afl/v2/competitions(\?|$)", u):
        for c in json.loads(body(u)).get("competitions", []):
            comp_names[c["id"]] = c.get("name")
season_meta = {}
murls = sorted(u for u in REC if "aflapi.afl.com.au/afl/v2/matches?" in u)
seen, dups_same, dups_diff, afl_rows = {}, 0, [], []
for u in murls:
    d = json.loads(body(u))
    cid = int(re.search(r"competitionId=(\d+)", u).group(1))
    sid = int(re.search(r"compSeasonId=(\d+)", u).group(1))
    season_meta[(cid, sid)] = d["meta"]["pagination"]["numEntries"]
    for m in d.get("matches", []):
        canon = json.dumps(m, sort_keys=True)
        if m["id"] in seen:
            if seen[m["id"]] == canon:
                dups_same += 1
            else:
                dups_diff.append(m["id"])
            continue
        seen[m["id"]] = canon
        r = {"match_id": m.get("id"), "provider_id": m.get("providerId"), "competition_id": cid,
             "competition_name": comp_names.get(cid, ""), "utc_start_time": m.get("utcStartTime"), "status": m.get("status")}
        for part in ("compSeason", "round", "venue"):
            r.update(flat({k: v for k, v in (m.get(part) or {}).items() if k != "byes"},
                          re.sub(r"(?<!^)(?=[A-Z])", "_", part).lower() + "_"))
        r["round_number"] = r.pop("round_round_number", None)
        byes = (m.get("round") or {}).get("byes") or []
        r["round_bye_team_names"] = "; ".join(b.get("name", "") for b in byes)
        for side in ("home", "away"):
            s = m.get(side) or {}
            r.update(flat(s.get("team") or {}, f"{side}_team_"))
            sc = s.get("score")
            r.update(flat(sc, f"{side}_") if sc else {})
        r.update(flat(m.get("metadata") or {}, "metadata_"))
        r.update(prov(u))
        afl_rows.append(r)
lead = ["match_id", "provider_id", "competition_id", "competition_name", "comp_season_id", "comp_season_provider_id",
        "comp_season_name", "comp_season_short_name", "round_id", "round_provider_id", "round_name", "round_abbreviation",
        "round_number", "utc_start_time", "status"]
acols = lead + sorted({k for r in afl_rows for k in r} - set(lead) - set(PROV)) + PROV
per_season = Counter((r["competition_id"], r["comp_season_id"]) for r in afl_rows)
bad = [(k, season_meta[k], per_season.get(k, 0)) for k in season_meta if season_meta[k] != per_season.get(k, 0)]
checks.append(f"aflapi: {len(afl_rows)} unique matches from {len(murls)} pages; duplicate rows identical: {dups_same}; "
              f"duplicates that differ: {dups_diff}; comp seasons whose numEntries != rows: {bad}")
checks.append("aflapi status: " + str(Counter(r["status"] for r in afl_rows)))

# ---------------- WAFL 2026 pages (Nuxt devalue payload)
def unflatten(arr):
    memo = {}
    wrap = {"Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef", "NuxtError", "Island"}

    def h(i):
        if isinstance(i, int) and i < 0:
            return None
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in wrap | {"Date", "Set", "Map", "null", "Object", "RegExp", "BigInt"}:
                tag = v[0]
                if tag in wrap:
                    r = h(v[1]) if len(v) > 1 else None
                elif tag in ("Date", "RegExp", "BigInt"):
                    r = v[1]
                elif tag == "Set":
                    r = [h(x) for x in v[1:]]
                elif tag == "Map":
                    r = {str(h(v[k])): h(v[k + 1]) for k in range(1, len(v), 2)}
                elif tag == "null":
                    r = {v[k]: h(v[k + 1]) for k in range(1, len(v), 2)}
                else:
                    r = v[1:]
                memo[i] = r
                return r
            out = []
            memo[i] = out
            out.extend(h(x) for x in v)
            return out
        if isinstance(v, dict):
            out = {}
            memo[i] = out
            for k, x in v.items():
                out[k] = h(x)
            return out
        memo[i] = v
        return v
    return h(0)


def find_match(o):
    if isinstance(o, dict):
        if "statistics" in o and "home" in o and "away" in o and "slug" in o:
            return o
        for v in o.values():
            r = find_match(v)
            if r:
                return r
    elif isinstance(o, list):
        for v in o:
            r = find_match(v)
            if r:
                return r
    return None


wurls = sorted(u for u in REC if u.startswith("https://www.wafl.com.au/match/"))
wm, wp, wt, wprob = [], [], [], []
for u in wurls:
    t = body(u).decode("utf8", "ignore")
    mm = re.search(r'<script type="application/json" id="__NUXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
    if not mm:
        wprob.append((u, "no __NUXT_DATA__"))
        continue
    m = find_match(unflatten(json.loads(mm.group(1))))
    if not m:
        wprob.append((u, "no match object"))
        continue
    r = {}
    for k, v in m.items():
        if k in ("statistics", "totals") or BANNED.search(k):
            continue
        if isinstance(v, dict):
            r.update(flat(v, k + "_"))
        elif isinstance(v, list):
            r[k] = json.dumps(v, ensure_ascii=False) if v else ""
        else:
            r[k] = v
    r = {("match_id" if k == "id" else k): v for k, v in r.items()}
    r.update(prov(u))
    wm.append(r)
    for side in ("home", "away"):
        team = (m.get(side) or {}).get("name")
        for i, p in enumerate(((m.get("statistics") or {}).get(side)) or [], 1):
            pr = {"match_id": m.get("id"), "slug": m.get("slug"), "round_name": (m.get("round") or {}).get("name"),
                  "side": side, "team_name": team, "row_order": i}
            for k, v in p.items():
                if BANNED.search(k):
                    continue
                if k == "id":
                    pr["stat_row_id"] = v
                elif k == "player":
                    pr.update(flat(v or {}, "player_"))
                elif isinstance(v, (dict, list)):
                    pr[k] = json.dumps(v, ensure_ascii=False)
                else:
                    pr[k] = v
            pr.update(prov(u))
            wp.append(pr)
        tt = ((m.get("totals") or {}).get(side)) or {}
        if tt:
            tr = {"match_id": m.get("id"), "slug": m.get("slug"), "round_name": (m.get("round") or {}).get("name"),
                  "side": side, "team_name": team}
            tr.update({k: v for k, v in tt.items() if not BANNED.search(k)})
            tr.update(prov(u))
            wt.append(tr)
wlead = ["match_id", "slug", "match", "start_datetime", "season_name", "competition_name", "round_name", "home_name",
         "away_name"]
always_empty = {k for k in {k for r in wm for k in r} if all(r.get(k) in (None, "") for r in wm)}
wmcols = wlead + sorted({k for r in wm for k in r} - set(wlead) - set(PROV) - always_empty) + PROV
checks.append(f"wafl 2026 match fields empty on every page (not written): {sorted(always_empty)}")
plead = ["match_id", "slug", "round_name", "side", "team_name", "row_order", "stat_row_id", "player_id", "first", "last",
         "number"]
wpcols = plead + [k for k in dict.fromkeys(k for r in wp for k in r) if k not in plead and k not in PROV] + PROV
tlead = ["match_id", "slug", "round_name", "side", "team_name"]
wtcols = tlead + [k for k in dict.fromkeys(k for r in wt for k in r) if k not in tlead and k not in PROV] + PROV
# fixture list (same parse as scripts/fetch_wafl.py) vs saved pages
fx = body("https://www.wafl.com.au/fixtures-and-results").decode("utf8", "ignore")
clean = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
cur, hdr, games = None, 0, []
for row in re.findall(r"<tr[^>]*>(.*?)</tr>", fx, re.S):
    ths = [clean(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", row, re.S)]
    tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
    if ths and ths[0] == "Home":
        hdr += 1
        if hdr > 1:
            break
        continue
    if ths and (ths[0].startswith("Round") or "Final" in ths[0]):
        cur = ths[0]
    if len(tds) >= 7 and cur:
        games.append(f"https://www.wafl.com.au/match/league-{slug(tds[0])}-v-{slug(tds[2])}-{slug(cur)}-2026")
checks.append(f"wafl 2026: fixture list {len(games)} games, saved pages {len(wurls)}, parsed {len(wm)}; listed but not saved: "
              f"{sorted(set(games) - set(wurls))}; problems: {wprob}; completed: {Counter(r.get('completed') for r in wm)}; "
              f"player rows per side min/max: "
              f"{min(Counter((r['match_id'], r['side']) for r in wp).values())}/"
              f"{max(Counter((r['match_id'], r['side']) for r in wp).values())}")

# ---------------- Squiggle
sq = {"games": [], "standings": [], "teams": []}
for u in sorted(REC):
    mq = re.match(r"https://api\.squiggle\.com\.au/\?q=(games|standings|teams);year=(\d{4})$", u)
    if not mq:
        continue
    q, y = mq.group(1), int(mq.group(2))
    for rec in json.loads(body(u)).get(q, []):
        r = {"query_year": y}
        r.update({k: v for k, v in rec.items() if not BANNED.search(k)})
        r.update(prov(u))
        sq[q].append(r)
sqcols = {}
for q, rows in sq.items():
    keys = list(dict.fromkeys(k for r in rows for k in r))
    lead = ["query_year", "id"]
    sqcols[q] = lead + [k for k in keys if k not in lead and k not in PROV] + PROV
gy = Counter(r["query_year"] for r in sq["games"])
checks.append(f"squiggle games per year: {sorted(gy.items())}; incomplete (complete!=100): "
              f"{sum(1 for r in sq['games'] if r.get('complete') != 100)}")
# cross-check Squiggle vs aflapi AFL Premiership (competition 1): same UTC kickoff and same home/away totals
import datetime as dt
afl1 = defaultdict(list)
for r in afl_rows:
    if r["competition_id"] == 1 and r["status"] == "CONCLUDED":
        ts = int(dt.datetime.strptime(r["utc_start_time"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp())
        afl1[ts].append((r.get("home_total_score"), r.get("away_total_score")))
agree = sum(1 for g in sq["games"] if (g.get("hscore"), g.get("ascore")) in afl1.get(g.get("unixtime"), []))
afl1_per_year = Counter(r["utc_start_time"][:4] for r in afl_rows if r["competition_id"] == 1)
checks.append(f"squiggle vs aflapi AFL Premiership: {agree} of {len(sq['games'])} Squiggle games have an aflapi match with the "
              f"same UTC start and same home/away totals; aflapi comp 1 rows by start year: {sorted(afl1_per_year.items())}")

for name, cols, rows in (("aflapi_matches", acols, afl_rows), ("wafl2026_matches", wmcols, wm),
                         ("wafl2026_player_stats", wpcols, wp), ("wafl2026_team_totals", wtcols, wt),
                         ("squiggle_games", sqcols["games"], sq["games"]),
                         ("squiggle_standings", sqcols["standings"], sq["standings"]),
                         ("squiggle_teams", sqcols["teams"], sq["teams"])):
    out = write_table(name, cols, rows)
    print(name, len(rows), "rows ->", os.path.relpath(out, ROOT))
print("\nCHECKS")
for c in checks:
    print("-", c)
for name, cols in (("aflapi_matches", acols), ("wafl2026_matches", wmcols), ("wafl2026_player_stats", wpcols),
                   ("wafl2026_team_totals", wtcols), ("squiggle_games", sqcols["games"]),
                   ("squiggle_standings", sqcols["standings"]), ("squiggle_teams", sqcols["teams"])):
    print(f"\n{name} columns ({len(cols)}): {', '.join(cols)}")
