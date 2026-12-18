"""ESAKE: which of fouls_f / fouls_m is 'fouls committed'? Sum each side per game and compare with the opponent's other column."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbcommon as C
import pandas as pd
d = C.read_csv(os.path.join(C.R2D, "esake_player_box.csv.gz"))
for c in ["fouls_f", "fouls_m"]:
    d[c] = C.num(d[c])
t = d.groupby(["game_id", "team_id"])[["fouls_f", "fouls_m"]].sum().reset_index()
g = C.read_csv(os.path.join(C.R2D, "esake_games.csv"))[["game_id", "home_team_id", "away_team_id"]]
t = t.merge(g, on="game_id")
t["opp"] = (t.team_id == t.home_team_id).map({True: t.away_team_id, False: t.home_team_id}) if False else t.apply(lambda r: r.away_team_id if r.team_id == r.home_team_id else r.home_team_id, axis=1)
m = t.merge(t[["game_id", "team_id", "fouls_f", "fouls_m"]].rename(columns={"team_id": "opp", "fouls_f": "o_f", "fouls_m": "o_m"}), on=["game_id", "opp"])
n = len(m)
res = {"team-games": n, "fouls_f(team) == fouls_m(opponent)": int((m.fouls_f == m.o_m).sum()), "fouls_m(team) == fouls_f(opponent)": int((m.fouls_m == m.o_f).sum()),
       "fouls_f(team) == fouls_f(opponent)": int((m.fouls_f == m.o_f).sum())}
out = "\n".join("%s: %s" % kv for kv in res.items())
print(out)
open(os.path.join(C.VER, "esake_fouls_pairing.log"), "w").write(out + "\n")
