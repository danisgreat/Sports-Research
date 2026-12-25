"""Writes the small files predict_free.py needs, from the Drive tables and run_free.py's kept specification (research machine only)."""
from __future__ import annotations

import gzip
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_free as R  # noqa: E402

PAR = HERE / "params"
IMP = R.SPORT / "improve_model/params"
TAGS = ("2023-12-31", "2024-12-31", "2025-12-31", "2026-12-15")


def main():
    PAR.mkdir(exist_ok=True)
    shutil.copy(IMP / "imp_glm.json", PAR / "mlb_glm.json")
    for t in TAGS:
        shutil.copy(IMP / f"imp_state_{t}.json.gz", PAR / f"mlb_state_{t}.json.gz")
    spec = json.loads((R.OUT / "bb_spec.json").read_text())
    kept = spec["spec"]
    # usual first-pitch temperature by park and month (Retrosheet), on the GLM's scale: (F - 72) / 10, 0 under a roof
    g = pd.read_parquet(R.V.data.PRIVATE / "improve_model/table.parquet", columns=["season", "date", "site", "dome", "temp_f"])
    g = g.loc[g.season >= 2015]
    g["x"] = np.where(g.dome == 1, 0.0, (g.temp_f.fillna(72) - 72) / 10)
    g["m"] = pd.to_datetime(g.date).dt.month
    sm = g.groupby(["site", "m"]).x.agg(["mean", "size"])
    clim = {"site_month": {f"{s}|{m}": round(float(r["mean"]), 3) for (s, m), r in sm.iterrows() if r["size"] >= 15},
            "month": {str(m): round(float(v), 3) for m, v in g.groupby("m").x.mean().items()}}
    (PAR / "mlb_climate.json").write_text(json.dumps(clim))
    d = pd.read_parquet(R.OUT / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= R.LAST].reset_index(drop=True)
    G = np.array([R.group(c) for c in d.comp])
    f = d.mh.notna().to_numpy() & (G == "MLB")
    lh = np.where(f, d.lam_h * d.mh.fillna(1), d.lam_h)
    la = np.where(f, d.lam_a * d.ma.fillna(1), d.lam_a)
    out = {"cutoff": R.LAST, "kept": kept, "dist": {}, "size_slope": {}}
    if "B2" in str(kept):
        out["size_slope"] = {g: spec["size"].get(f"{g}|2026", 0.0) for g in kept if "B2" in kept[g]}
    for t in TAGS:
        Y = int(t[:4]) + 1
        dp, cs = R.fit_year(d, lh, la, Y, "MLB")
        dp = R.calibrate_dp(dp, cs, lh, la, out["size_slope"].get("MLB", 0.0))
        out["dist"].setdefault("MLB", {})[t] = {
            "size": float(dp.size), "s2": float(dp.s2), "tie_keep": 0.0, "x_home": round(float(dp.x_home), 5), "x_beta": 0.9,
            "extras": np.round(dp.extras, 6).tolist(), "w_margin": np.round(dp.w_margin, 5).tolist(), "w_total": np.round(dp.w_total, 5).tolist()}
    if "B4" in kept["winter"]:
        Z, r, st = R.resid_states(d, lh, la)
        _, _, fits = R.stage2(d, lh, la, Z, r, scope=("winter",))
        m = fits[("winter", 2027)]
        w = {"ridge": {k: np.round(np.asarray(v, float), 7).tolist() for k, v in m.items()}, "spec": {k: list(v) for k, v in R.STATES.items()},
             "states": {k: {} for k in R.STATES}}
        parks = d.loc[(d.season == d.season.max()) & (G == "winter")].groupby(["comp", "home"]).park.agg(lambda s: s.value_counts().index[0])
        for key, v in st.items():
            if R.group(key[1]) != "winter":
                continue
            v = [round(float(x), 5) for x in v]
            if key[0] == "pk":
                for (c, h), p in parks.items():
                    if c == key[1] and str(p) == key[2]:
                        w["states"]["pk"][f"{c}|{h}"] = v
            else:
                w["states"][key[0]]["|".join(key[1:])] = v
        with gzip.open(PAR / "winter_state.json.gz", "wt", encoding="utf8") as fp:
            json.dump(w, fp, separators=(",", ":"))
    (PAR / "free_params.json").write_text(json.dumps(out, separators=(",", ":")))
    for p in sorted(PAR.iterdir()):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main()
