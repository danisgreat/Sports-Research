"""Follow-up figures on the stored C2 picks (no new rule, no new choice): same-pair Brier, rule effect with the model held fixed, link check, coverage."""
import numpy as np, pandas as pd
import study as S
from score import Weeks
g = pd.read_parquet("work/c2_games.parquet"); x = pd.read_parquet("work/c2_picks.parquet"); W = Weeks(g.week); w = S.wide(x, "w"); out = []
def add(what, v, i=None):
    m, lo, hi = (W if i is None else Weeks(g.week[i])).ci(v if i is None else v[i]); out.append(dict(figure=what, games=len(v) if i is None else int(len(i)), value=m, lo=lo, hi=hi))
for r in ("R0", "S3"):  # the same pairs, priced by the reference and by the new model's table
    k = x[x.rule == r].set_index("game").sort_index()
    for n, y, new, old in (("any", k.w > 0, k.any_p, k.ref_any), ("both", k.w == 2, k.both_p, k.ref_both)): add(f"Brier {n}, new table minus reference, on the pairs of {r}", (new - y) ** 2 - (old - y) ** 2)
for r in S.RULES[1:]:  # S9 is R0's own rule on the new model's chances: this isolates the effect of the pair rule
    if r != "S9":
        add(f"{r} minus S9, any", (w[r] > 0) * 1.0 - (w.S9 > 0)); add(f"{r} minus S9, both", (w[r] == 2) * 1.0 - (w.S9 == 2))
t = pd.DataFrame(out); t.to_csv("c2_extra.csv", index=False); print(t.round(4).to_string(index=False))
print("S3 and S9 pick the same pair in", (x[x.rule == "S3"].pick.to_numpy() == x[x.rule == "S9"].pick.to_numpy()).mean().round(5))
f = g.src.astype(str).str.contains("flashscore", case=False); print("C2 games whose score row is an older Flashscore row:", int(f.sum()), g[f].sport.value_counts().to_dict())
k = w.loc[~f.to_numpy()]; v = Weeks(g.week[~f]); print("S3 without them", [np.round(v.ci(a), 4).tolist() for a in ((k.S3 > 0) * 1.0 - (k.R0 > 0), (k.S3 == 2) * 1.0 - (k.R0 == 2))], len(k))
# final label: only the rule chosen on C1 had a test, so no other rule can be called ready
c = pd.read_csv("c2_table.csv"); c["final_label"] = np.where((c.label == "READY FOR PROSPECTIVE VALIDATION") & ~c.status.str.startswith("chosen"), "RESEARCH ONLY (passed the numbers, but was not the rule under test)", c.label); c.to_csv("c2_table.csv", index=False)
pd.DataFrame([("soccer", 37155, 19907, "needs half-time goals, full-time goals and corners"), ("ice_hockey", 12023, 12023, ""), ("baseball", 13076, 12176, "total line not among the three stored lines, or no stored forecast"), ("american_football", 8352, 8352, ""), ("basketball", 16213, 16213, ""), ("rugby_league", 2064, 2064, ""), ("rugby_union", 1358, 1358, "sevens left out"), ("australian_rules", 534, 534, ""), ("tennis", 63031, 59511, "3,211 not completed, 309 without a stored forecast"), ("cricket", 2766, 2627, "Twenty20 first innings with both counts valid")], columns=["sport", "c2_games_in_release_table", "scored", "why_not_all"]).to_csv("coverage.csv", index=False)
