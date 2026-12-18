"""QA of the output tables: date window, key uniqueness, calendar year, banned column names, file sizes, split-spelling estimate for name-only sources.
Writes data/qa_checks.csv. Run: python3 -I qa.py"""
import sys, os, re, glob, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

BANNED = re.compile(r"odds|spread|moneyline|betting|wager|fantasy|prediction|predicted|ticket|favou?rite|price|market_?value|win_?prob|bookmaker|(^|_)prob($|_)", re.I)
tables = ["fotmob_player_year", "fox_soccer_player_year", "futbol24_player_year", "pl_sdp_player_year", "statsbomb_player_year", "statsbomb_r1_player_year",
          "m11_player_year", "skillcorner_player_year", "brasileirao_player_year", "openfootball_player_year", "martj42_player_year", "wikipedia_player_year"]
rows_ = []


def load(t):
    fs = sorted(glob.glob(f"{DATA}/{t}.csv")) + sorted(glob.glob(f"{DATA}/{t}.csv.gz")) + sorted(glob.glob(f"{DATA}/{t}_part*.csv.gz"))
    return pd.concat([pd.read_csv(f, dtype={"source_player_id": str}) for f in fs], ignore_index=True), fs


def toks(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


for t in tables:
    d, fs = load(t)
    mx = max(os.path.getsize(f) for f in fs)
    key = ["competition", "season_label", "calendar_year", "team", "source_player_id" if d["source_player_id"].notna().any() else "player_name"]
    if "team_id" in d.columns:
        key = [c for c in key if c != "team"] + ["team_id"]
    if "match_league_name" in d.columns:
        pass
    dup = int(d.duplicated(key).sum())
    r = dict(table=t, rows=len(d), files=len(fs), max_file_bytes=mx, under_36MB=mx < 36_000_000,
             min_first_match_date=d.first_match_date.min(), max_last_match_date=d.last_match_date.max(),
             dates_within_2021_to_cutoff=bool(d.first_match_date.min() >= FIRST_DAY and d.last_match_date.max() <= CUTOFF),
             calendar_year_equals_date_year=bool(((d.first_match_date.str[:4].astype(int) == d.calendar_year) & (d.last_match_date.str[:4].astype(int) == d.calendar_year)).all()),
             duplicate_keys=dup, banned_column_names=";".join(c for c in d.columns if BANNED.search(c)),
             rows_with_all_stats_blank=int(d[[c for c in d.columns if c not in ("source", "competition", "season_label", "calendar_year", "team", "team_id", "player_name", "source_player_id",
                                                                                "first_match_date", "last_match_date", "matches_in_group", "source_tables", "retrieved_at_min", "retrieved_at_max",
                                                                                "match_league_name") and not c.startswith("n_variants")]].isna().all(axis=1).sum()))
    if d["source_player_id"].isna().all():
        # name-only source: estimate rows that may be one person written two ways inside the same team-competition-year (same surname token and same first initial)
        g = d.groupby(["competition", "season_label", "calendar_year", "team"])
        n = 0
        for _, x in g:
            seen = {}
            for nm in x.player_name.dropna().unique():
                t_ = toks(nm)
                if len(t_) >= 1:
                    k = (t_[-1], t_[0][0])
                    seen.setdefault(k, set()).add(nm)
            n += sum(len(v) for v in seen.values() if len(v) > 1)
        r["possible_split_spelling_rows"] = n
    rows_.append(r)
q = pd.DataFrame(rows_)
q.to_csv(f"{DATA}/qa_checks.csv", index=False)
print(q.to_string())
