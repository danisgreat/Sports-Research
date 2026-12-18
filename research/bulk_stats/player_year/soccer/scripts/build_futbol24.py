"""futbol24_player_year: futbol24.com player x league x season label x calendar year x team.
futbol24 has NO player ids: players are identified by the name as written in the match page. Events (goals, cards, assists) are written
with the player's long name, line-ups sometimes abbreviate ("M. Covea"); events are attached to a line-up person of the same match and
side by a strict ladder (exact normalised name, same words, unique surname, unique subset); unmatched event names stay as their own rows.
Inputs (browser_r2/data): f24_matches.csv.gz, f24_lineups.csv.gz, f24_events.csv.gz. Run: python3 -I build_futbol24.py"""
import sys, os, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

SRC = "futbol24"
D = "browser_r2/data/"
m = rd(D + "f24_matches.csv.gz")
sc = m["score1"].str.extract(r"^\s*(\d+)\s*-\s*(\d+)")
mt = pd.DataFrame(dict(match_key=m.match_id, competition=m.league, season_label=m.season, date=norm_date(m.date),
                       home_team=m.team1, away_team=m.team2, home_score=sc[0], away_score=sc[1], status=m.status, subleague=m.subleague,
                       retrieved_at=m.retrieved_at))
mt_kept, ex = window(mt, SRC)
postp = mt_kept.status == "Postp."
ex["excluded_postponed"] = int(postp.sum())
mt_kept = mt_kept[~postp].copy()
ex["matches_kept"] = len(mt_kept)
ex["note"] = "date = date part of the page's kickoff timestamp (UTC offset +00:00); Postp. matches dropped; Walkover/Abandoned kept as recorded"
gm = mt_kept.set_index("match_key")
ids = set(mt_kept.match_key)

l = rd(D + "f24_lineups.csv.gz")
l = l[l.match_id.isin(ids)].copy()
e = rd(D + "f24_events.csv.gz")
e = e[e.match_id.isin(ids) & (e.kind == "action")].copy()


def toks(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


# line-up persons per (match, side)
persons = {}
for r in l.itertuples(index=False):
    persons.setdefault((r.match_id, r.side), []).append(r.person)
tk = {k: [(p, toks(p)) for p in v] for k, v in persons.items()}


def attach(mid, lside, name):
    """-> (person as in the line-up or None, how)"""
    c = tk.get((mid, lside), [])
    t = toks(name)
    if not t:
        return None, "noname"
    ex_ = [p for p, x in c if x == t]
    if len(ex_) == 1:
        return ex_[0], "exact"
    if len(ex_) > 1:
        return None, "ambiguous"
    w = [p for p, x in c if sorted(x) == sorted(t)]
    if len(w) == 1:
        return w[0], "same_words"
    sn = [p for p, x in c if x and x[-1] == t[-1]]
    if len(sn) == 1:
        return sn[0], "unique_surname"
    sub = [p for p, x in c if x and (set(x) >= set(t) or set(t) >= set(x))]
    if len(sub) == 1:
        return sub[0], "unique_subset"
    return None, "unmatched"


SIDE = {"host": "home", "guest": "away"}
OPP = {"home": "away", "away": "home"}
rows = []   # event credits: (match, lineup side, person-or-name, how, stat, value)
for r in e.itertuples(index=False):
    es = SIDE.get(r.side)
    if es is None or not isinstance(r.player, str):
        continue
    t = r.type
    if t in ("Goal", "Penal"):
        rows.append((r.match_id, es, r.player, "goals", 1))
        if t == "Penal":
            rows.append((r.match_id, es, r.player, "penalty_goals", 1))
        if isinstance(r.related_player, str):
            rows.append((r.match_id, es, r.related_player, "assists", 1))
    elif t == "Own Goal":
        rows.append((r.match_id, OPP[es], r.player, "own_goals", 1))        # event side = the side credited with the goal
    elif t == "Missed Penal":
        rows.append((r.match_id, es, r.player, "penalties_missed", 1))
    elif t == "Yellow Card":
        rows.append((r.match_id, es, r.player, "yellow_cards", 1))
    elif t == "Yellow/Red card":
        rows.append((r.match_id, es, r.player, "second_yellow_red_cards", 1))
    elif t == "Red Card":
        rows.append((r.match_id, es, r.player, "red_cards", 1))
ev = pd.DataFrame(rows, columns=["match_key", "side", "name", "stat", "n"])
res = [attach(a, b, c) for a, b, c in zip(ev.match_key, ev.side, ev.name)]
ev["person"] = [x[0] for x in res]
ev["how"] = [x[1] for x in res]
how_counts = ev["how"].value_counts().to_dict()
ev["player_name"] = ev["person"].where(ev["person"].notna(), ev["name"])
ev["in_lineup"] = ev["person"].notna()

# line-up rows -> player-match
l["appearance"] = ((l.role == "starter") | l.sub_minute.notna()).astype(int)
l["start"] = (l.role == "starter").astype(int)
l["sub_in"] = ((l.role == "bench") & l.sub_minute.notna()).astype(int)
l["sub_out"] = ((l.role == "starter") & l.sub_minute.notna()).astype(int)
lp = l.groupby(["match_id", "side", "person"], as_index=False).agg(appearances=("appearance", "max"), starts=("start", "max"),
                                                                  sub_appearances=("sub_in", "max"), subbed_off=("sub_out", "max"), rows=("person", "size"))
lp = lp.rename(columns={"match_id": "match_key", "person": "player_name"})
dup_lineup_names = int((lp["rows"] > 1).sum())
evp = ev.pivot_table(index=["match_key", "side", "player_name", "in_lineup"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
STATS = ["goals", "penalty_goals", "assists", "own_goals", "penalties_missed", "yellow_cards", "second_yellow_red_cards", "red_cards"]
for c in STATS:
    if c not in evp.columns:
        evp[c] = 0
pm = lp.merge(evp.drop(columns=["in_lineup"]), on=["match_key", "side", "player_name"], how="outer")
# event names that could not be attached keep their own row (appearance unknown -> 0 rows listed)
for c in ["appearances", "starts", "sub_appearances", "subbed_off"] + STATS:
    pm[c] = pm[c].fillna(0)
pm["row_from_events_only"] = (pm["rows"].isna()).astype(int)
pm["team"] = [gm.at[k, "home_team"] if s == "home" else gm.at[k, "away_team"] for k, s in zip(pm.match_key, pm.side)]
for c in ("date", "competition", "season_label", "retrieved_at"):
    pm[c] = pm["match_key"].map(gm[c])
pm["source_player_id"] = np.nan
# bench players who never came on carry no information: dropped
unused = int(((pm.appearances == 0) & (pm.row_from_events_only == 0) & (pm[STATS].sum(axis=1) == 0)).sum())
pm = pm[~((pm.appearances == 0) & (pm.row_from_events_only == 0) & (pm[STATS].sum(axis=1) == 0))].copy()
SUMS = ["appearances", "starts", "sub_appearances", "subbed_off"] + STATS + ["row_from_events_only"]
pm = pm.rename(columns={"row_from_events_only": "match_rows_from_events_only"})
SUMS[-1] = "match_rows_from_events_only"
m_with_lineup = set(l.match_id)
mt_kept["events_available"] = mt_kept["match_key"].isin(set(e.match_id) | m_with_lineup)
pm["events_available"] = True
build_source(SRC, pm, mt_kept, ex, SUMS, "futbol24_player_year", "browser_r2/data/f24_matches.csv.gz; f24_lineups.csv.gz; f24_events.csv.gz",
             extra_summary=dict(player_match_rows=len(pm), event_credits=len(ev), event_attach_exact=how_counts.get("exact", 0),
                                event_attach_same_words=how_counts.get("same_words", 0), event_attach_unique_surname=how_counts.get("unique_surname", 0),
                                event_attach_unique_subset=how_counts.get("unique_subset", 0),
                                event_unattached=how_counts.get("unmatched", 0) + how_counts.get("ambiguous", 0),
                                bench_rows_never_on_dropped=unused, duplicate_lineup_names_in_match=dup_lineup_names))
