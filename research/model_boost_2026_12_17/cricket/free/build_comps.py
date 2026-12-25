"""Which sides have played in which competition: params/comp_teams.json (names, dates and counts only, no scores). Research machine only.

    CRICKET_TRAINING=<final_training> python build_comps.py            reads the innings the served ratings were made from (retrain.full_innings)

REFUSED: competitions that failed their serving test (plan_20261223.md, final refit). Their sides are kept out of "comps", so a match between
them under a general name is not priced through them either; the CSA T20 Challenge keeps its record and carries the reason."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import free_lab as L  # noqa: E402
import retrain as RT  # noqa: E402

NEVER = {"VHT"}                                                    # results on file, never priced: recognised by name in predict_free.py
REFUSED = {"CSA T20 Challenge": "failed its serving test (the forecast was no better than the average scoring level of men's T20 cricket)"}
COLS = ["date", "fmt", "gender", "team_type", "comp", "event", "inns", "bat", "bowl", "valid_total"]


def build():
    t = RT.full_innings()[0][COLS]
    t = t[(t.date <= pd.Timestamp(RT.LAST)) & ~t.comp.isin(NEVER)].reset_index(drop=True)
    t.loc[t.event.str.contains("Women's Caribbean Premier League", regex=False), "comp"] = "WCPL"
    t["day"], t["f"] = t.date.map(lambda d: d.toordinal()), t.fmt.replace("HUN", "T20")
    both = pd.concat([t.assign(team=t.bat), t.assign(team=t.bowl)])
    both["team"] = both.team.map(L.M.canon)
    club, nat = both[both.team_type != "international"], both[both.team_type == "international"]
    comps = {}
    for (c, g, f), h in club.groupby(["comp", "gender", "f"]):
        assert c not in comps, c
        comps[c] = {"gender": g, "fmt": f, "innings": int((t.comp.eq(c) & t.inns.eq(1) & t.valid_total).sum()),
                    "teams": {k: int(v) for k, v in h.groupby("team").day.max().items()}}
    last = nat[nat.f == "ODI"].sort_values("day", kind="stable").groupby(["gender", "team"]).comp.last()
    other = {c: int((t.comp.eq(c) & t.inns.eq(1) & t.valid_total).sum()) for c in nat[nat.f == "ODI"].comp.unique()}
    return {"through": RT.LAST, "refused": REFUSED, "comps": comps, "innings_other": other, "nations": {g: sorted(h.team.unique()) for g, h in nat.groupby("gender")},
            "one_day_group": {g: {k: v for (s, k), v in last.items() if s == g} for g in ("male", "female")}}


if __name__ == "__main__":
    d = build()
    p = HERE / "params" / "comp_teams.json"
    p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, sort_keys=True), encoding="utf8")
    print(len(d["comps"]), {k: v["innings"] for k, v in d["comps"].items()}, {k: len(v) for k, v in d["nations"].items()}, p.stat().st_size // 1000, "kB")
