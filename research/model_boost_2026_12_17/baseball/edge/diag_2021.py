"""Development-years diagnostic: 2021 games priced by BOTH the SBR archive and the mirror (sportsbook app openers).
Checks that the opening-price results do not depend on the SBR opener source. Aggregates only."""
import sys, numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import edge as E
import closing as C
# mirror 2021 opening/closing, same parsing as edge.parse_mirror_oc but for 2021

import json
j = json.loads((E.CRAW / "mirror_arnavsaraogi/mlb_odds_dataset.json").read_text())
rows = []
for dkey, games in j.items():
    if not dkey.startswith("2021"):
        continue
    for g in games:
        gv, od = g["gameView"], g.get("odds", {})
        if not str(gv.get("gameStatusText", "")).startswith("Final"):
            continue
        ml = C._pick_book(od.get("moneyline", []) or [])
        book = ml["sportsbook"] if ml else None
        tt = od.get("totals", []) or []
        tb = next((b for b in tt if b["sportsbook"] == book and b.get("currentLine")), None) or C._pick_book(tt)
        cl, ol = (tb or {}).get("currentLine") or {}, (tb or {}).get("openingLine") or {}
        mc, mo = (ml or {}).get("currentLine") or {}, (ml or {}).get("openingLine") or {}
        rows.append({"source": "mirror2021", "season": 2021, "date": dkey, "home_raw": gv["homeTeam"]["fullName"],
                     "away_raw": gv["awayTeam"]["fullName"], "src_hs": E._num(gv.get("homeTeamScore")),
                     "src_as": E._num(gv.get("awayTeamScore")), "book": book,
                     "ml_home": E._num(mc.get("homeOdds")), "ml_away": E._num(mc.get("awayOdds")),
                     "ml_home_o": E._num(mo.get("homeOdds")), "ml_away_o": E._num(mo.get("awayOdds")),
                     "total": E._num(cl.get("total")), "over_px": E._num(cl.get("overOdds")), "under_px": E._num(cl.get("underOdds")),
                     "total_o": E._num(ol.get("total")), "over_px_o": E._num(ol.get("overOdds")), "under_px_o": E._num(ol.get("underOdds"))})
L = pd.DataFrame(rows)
L["home"], L["away"] = L.home_raw.map(C.canon), L.away_raw.map(C.canon)
for a, b in (("ml_home", "ml_away"), ("ml_home_o", "ml_away_o"), ("over_px", "under_px"), ("over_px_o", "under_px_o")):
    E._clean_pair(L, a, b)
J, _ = C.join_games(L.assign(rl_home=np.nan))
J = J.loc[J.score_ok]
M = pd.read_parquet(E.PRIV / "lines_oc.parquet")
S = M.loc[M.source.eq("sbr") & M.season.eq(2021)]
both = set(J.gid) & set(S.gid)
print("games 2021 mirror", len(J), "sbr", len(S), "both", len(both))
X0 = E.market_frame()
X0 = X0.loc[X0.gid.isin(both)]
g = E.base_table()[["gid", "season", "date", "hs", "as_", "stage"]]
P = pd.read_parquet(E.PRIV / "probs.parquet")
keep = [c for c in M.columns if c in J.columns]
JM = J[keep].copy(); JM["suspected_live"] = False
X1 = JM.drop(columns=["season", "date"]).merge(g, on="gid").merge(P, on="gid")
X1 = X1.loc[X1.gid.isin(both)]
X1.loc[(X1.total - X1.total_o).abs() > 2, ["total_o", "over_px_o", "under_px_o"]] = np.nan
cmp = S.set_index("gid").loc[sorted(both)]; mm = J.set_index("gid").loc[sorted(both)]
print("open total equal", float((cmp.total_o == mm.total_o).mean()), "close total equal", float((cmp.total == mm.total).mean()))
print("sbr open->close total changed", float((cmp.total != cmp.total_o).mean()), "mirror", float((mm.total != mm.total_o).mean()))
po_s = E.novig(cmp.ml_home_o, cmp.ml_away_o); po_m = E.novig(mm.ml_home_o, mm.ml_away_o)
pc_s = E.novig(cmp.ml_home, cmp.ml_away); pc_m = E.novig(mm.ml_home, mm.ml_away)
print("ML open novig |sbr-mirror| median", np.nanmedian(np.abs(po_s - po_m)), "close", np.nanmedian(np.abs(pc_s - pc_m)))
out = []
for name, X in (("sbr open", X0), ("mirror open", X1)):
    for m in ("v1", "v2:glm:pregame_no_lineup", "v2:glm:open_safe"):
        for fam in ("TOTAL", "WINNER"):
            for when in ("o", "c"):
                R = E.bets(X, m, fam, when)
                for t in (0.0, 0.04, 0.06):
                    s = E.summarize(R.loc[R.ev >= t], "")
                    out.append({"lines": name, "model": m, "fam": fam, "price": when, "min_ev": t, "bets": s["bets"],
                                "hit": round(s["hit_rate"], 4), "roi": round(s["roi"], 4), "roi_lo": round(s["roi_lo"], 4),
                                "roi_hi": round(s["roi_hi"], 4), "clv": round(s["clv_toward_share_of_moved"], 3)})
O = pd.DataFrame(out)
O.to_csv(E.RES / "edge_dev_2021_open_source_check.csv", index=False)
print(O.to_string())

