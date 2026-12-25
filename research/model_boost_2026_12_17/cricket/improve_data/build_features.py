"""Build the improvement-round feature table from Cricsheet (DATA agent, 18 Dec 2026; research only).

    python research/model_boost_2026_12_17/cricket/improve_data/build_features.py

Inputs (private, built by ../data.py and ../model.py from Cricsheet all_json.zip, Last-Modified 16 Dec 2026):
    innings.parquet (toss winner and decision, venue, XIs), players.parquet, features.parquet (lagged competition levels)
One strictly lagged pass over the match days: features for day D use matches dated before D only; the toss and the XI
columns (timing "at_toss") are the game's own and are known at the toss, before the first ball.

Groups (see features.COLUMNS):
    toss_pre / toss_known   choose-to-bat tendencies of each side, competition and venue; P(side bats first) pre-toss
    venue                   ground scoring history relative to the competition level, pitch wear, bat-first win share
    xi_roles                the announced XI's roles from lagged usage: bowling options, batting depth, new caps, changes
The toss hyper-parameters (half-lives, shrinkage) are chosen on 2012-2017 toss decisions only (toss_tune.csv).

Writes (private) improve_data/features_base.parquet, toss_tune.csv, and params/toss_tendencies.json (committed, small).
weather.py then adds venue coordinates and weather and writes features_improve.parquet.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
import model as M  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
OUT = PRIV / "improve_data"
PARAMS = HERE / "params"
DEV = (2012, 2017)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


class Decay:
    """Exponentially time-decayed sums keyed by anything: value(key, day) -> decayed vector."""

    def __init__(self, h, width):
        self.h, self.w, self.d = h, width, {}

    def get(self, key, day):
        s = self.d.get(key)
        if s is None:
            return np.zeros(self.w)
        return s[0] * 0.5 ** ((day - s[1]) / self.h)

    def add(self, key, day, vec):
        self.d[key] = (self.get(key, day) + np.asarray(vec, float), day)


# ---------------------------------------------------------------------------------------------------------------------
# Toss
# ---------------------------------------------------------------------------------------------------------------------
def toss_events(t1: pd.DataFrame) -> list[dict]:
    ev = []
    for r in t1.itertuples(index=False):
        fk = "T20" if r.fmt == "HUN" else r.fmt
        a, b = M.team_key(r.bat, r.fmt, r.gender), M.team_key(r.bowl, r.fmt, r.gender)
        if r.toss_winner not in (r.bat, r.bowl) or r.toss_decision not in ("bat", "field"):
            w, y = None, np.nan
        else:
            w = a if r.toss_winner == r.bat else b
            y = 1.0 if r.toss_decision == "bat" else 0.0
        ev.append(dict(day=r.date.toordinal(), year=r.date.year, comp=r.comp, fg=f"{fk}|{r.gender}",
                       vk=f"{M.venue_key(r.venue)}|{fk}", a=a, b=b, w=w, y=y, mid=r.match_id))
    return ev


def toss_pass(ev, h_c=365.0, m_c=20.0, h_t=730.0, m_t=8.0, m_v=15.0, h_fg=730.0, keep_state=False):
    fg, comp, ven, team = Decay(h_fg, 2), Decay(h_c, 2), Decay(h_c * 2, 2), Decay(h_t, 2)
    n = len(ev)
    out = np.full((n, 7), np.nan)   # ctx, pA, pB, nA, nB, q, p_winner
    i = 0
    while i < n:
        day = ev[i]["day"]
        j = i
        while j < n and ev[j]["day"] == day:
            j += 1
        cache = []
        for k in range(i, j):
            e = ev[k]
            f = fg.get(e["fg"], day)
            rf = (f[0] + 0.4 * 4) / (f[1] + 4)
            c = comp.get(e["comp"], day)
            rc = (c[0] + m_c * rf) / (c[1] + m_c)
            v = ven.get(e["vk"], day)
            ctx = float(np.clip(rc + v[0] / (v[1] + m_v), 0.02, 0.98))
            ta, tb = team.get(e["a"], day), team.get(e["b"], day)
            pa = float(np.clip(ctx + ta[0] / (ta[1] + m_t), 0.01, 0.99))
            pb = float(np.clip(ctx + tb[0] / (tb[1] + m_t), 0.01, 0.99))
            q = 0.5 * pa + 0.5 * (1 - pb)
            pw = pa if e["w"] == e["a"] else (pb if e["w"] == e["b"] else np.nan)
            out[k] = [ctx, pa, pb, ta[1], tb[1], q, pw]
            cache.append((rc, ctx))
        for k in range(i, j):
            e = ev[k]
            if e["w"] is None:
                continue
            rc, ctx = cache[k - i]
            y = e["y"]
            fg.add(e["fg"], day, [y, 1])
            comp.add(e["comp"], day, [y, 1])
            ven.add(e["vk"], day, [y - rc, 1])
            team.add(e["w"], day, [y - ctx, 1])
        i = j
    if keep_state:
        return out, dict(fg=fg, comp=comp, ven=ven, team=team, comp_fg={e["comp"]: e["fg"] for e in ev})
    return out


def tune_toss(ev):
    yrs = np.array([e["year"] for e in ev])
    y = np.array([e["y"] for e in ev])
    dev = (yrs >= DEV[0]) & (yrs <= DEV[1]) & np.isfinite(y)
    rows = []
    grid = dict(h_c=[180.0, 365.0, 730.0], m_c=[10.0, 30.0], h_t=[365.0, 730.0, 1460.0], m_t=[4.0, 8.0, 16.0, 32.0],
                m_v=[8.0, 25.0, 1e9])
    for vals in itertools.product(*grid.values()):
        kw = dict(zip(grid, vals))
        o = toss_pass(ev, **kw)
        rows.append(dict(**kw, dev_logloss=float(ll(o[dev, 6], y[dev]).mean()), dev_n=int(dev.sum())))
    df = pd.DataFrame(rows).sort_values("dev_logloss")
    return df


def toss_params_json(state, kw, last_day):
    """Current (as of the last Cricsheet day) toss tendencies for predict-time use (features.toss_prior_for)."""
    def dec(d, key):
        return d.get(key, last_day)
    fg = {k: {"rate": round(float((v[0] + 1.6) / (v[1] + 4)), 4), "n": round(float(v[1]), 2)}
          for k in state["fg"].d for v in [dec(state["fg"], k)]}
    comp = {}
    for k in state["comp"].d:
        v = dec(state["comp"], k)
        comp[k] = {"k": round(float(v[0]), 3), "n": round(float(v[1]), 3)}
    ven = {k: {"s": round(float(v[0]), 3), "n": round(float(v[1]), 3)}
           for k in state["ven"].d for v in [dec(state["ven"], k)] if v[1] >= 0.5}
    team = {k: {"k": round(float(v[0]), 3), "n": round(float(v[1]), 3)}
            for k in state["team"].d for v in [dec(state["team"], k)] if v[1] >= 0.3}
    comp_fg = state.get("comp_fg", {})
    for k in comp:
        rf = fg.get(comp_fg.get(k, ""), {"rate": 0.4})["rate"]
        comp[k]["rate"] = round((comp[k]["k"] + kw["m_c"] * rf) / (comp[k]["n"] + kw["m_c"]), 4)
    return {"as_of_day": pd.Timestamp.fromordinal(int(last_day)).date().isoformat(), "params": kw,
            "m_c": kw["m_c"], "m_t": kw["m_t"], "m_v": kw["m_v"], "comp_fg": comp_fg,
            "aliases": M.RENAMED, "fg": fg, "comp": comp, "venue": ven, "team": team,
            "note": "decayed sums at the last Cricsheet day; see features.toss_prior_for"}


# ---------------------------------------------------------------------------------------------------------------------
# Venue history and XI roles (one lagged pass)
# ---------------------------------------------------------------------------------------------------------------------
H_V, K_V, H_P = 1095.0, 6.0, 730.0


def build_pass(f: pd.DataFrame, inn: pd.DataFrame, pl: pd.DataFrame):
    f = f.merge(inn[["match_id", "inns", "xi_bat", "xi_bowl"]], on=["match_id", "inns"], how="left")
    f["day"] = f.date.map(lambda d: d.toordinal())
    f["fmtc"] = np.where(f.fmt.eq("ODI"), "ODI", "T20")
    f["y_pmain"] = np.select([f.fmt.eq("ODI"), f.fmt.eq("HUN")], [f.y_o10, f.y_o5], f.y_o6)
    f["valid_pmain"] = np.select([f.fmt.eq("ODI"), f.fmt.eq("HUN")], [f.valid_o10, f.valid_o5],
                                 f.valid_o6).astype(bool)
    f["vkey"] = f.venue.map(M.venue_key)
    # second-innings run rate relative to the first, by match
    rr = (f.total / f.legal_balls.clip(lower=1) * 6).where(f.legal_balls >= 30)
    rr1 = pd.Series(rr.where(f.inns == 1).to_numpy(), index=f.match_id).groupby(level=0).first()
    rr2 = pd.Series(rr.where(f.inns == 2).to_numpy(), index=f.match_id).groupby(level=0).first()
    chase_rel = (rr2 / rr1 - 1).replace([np.inf, -np.inf], np.nan)
    winner_first = {}
    for r in f[f.inns == 1].itertuples(index=False):
        if r.winner in (r.bat, r.bowl) and r.result == "":
            winner_first[r.match_id] = 1.0 if r.winner == r.bat else 0.0

    pl = pl.copy()
    pl["day"] = pl.date.map(lambda d: d.toordinal())
    meta = f.drop_duplicates("match_id").set_index("match_id")
    pl["fmtc"] = meta.fmtc.reindex(pl.match_id).to_numpy()
    pl["gender"] = meta.gender.reindex(pl.match_id).to_numpy()
    pl = pl[pl.fmtc.notna()]
    pl_by_day = {d: g for d, g in pl.groupby("day")}

    ven_list = defaultdict(list)     # vkey -> list of (day, rel_tot, rel_p, wk_rel, chase_rel, bat1win)
    ven_days = defaultdict(list)     # vkey -> match days (all limited-overs formats)
    comp_wk = Decay(365.0, 2)
    # player stats: m, bruns, bballs, outs, pos_sum, pos_n, wballs, wruns, ppw_balls, ppw_runs
    pst = Decay(H_P, 10)
    lvl = Decay(H_P, 6)              # per (fmtc, gender): bruns, bballs, wruns, wballs, ppruns, ppballs
    last_sheet = {}
    sd0 = {"T20": 0.17, "ODI": 0.2}

    recs = f.to_dict("records")
    n = len(recs)
    cols = ["vh_n", "vh_tot_rel", "vh_tot_rel_recent", "vh_p_rel", "vh_sd_rel", "vh_wk_rel", "vh_chase_rel",
            "vh_days_since", "vh_n_last10d", "tos_ven_bat1_win",
            "xr_bat_n_bowlers", "xr_bat_depth", "xr_bat_top_sr", "xr_bat_new", "xr_bat_exp", "xr_bat_changes",
            "xr_bowl_n_bowlers", "xr_bowl_top5_econ", "xr_bowl_pp_econ", "xr_bowl_new", "xr_bowl_changes",
            "xl_bat_n_bowlers", "xl_bat_depth", "xl_bat_top_sr", "xl_bowl_n_bowlers", "xl_bowl_top5_econ",
            "xl_bowl_pp_econ"]
    out = np.full((n, len(cols)), np.nan)
    bat1_fg = Decay(1095.0, 2)

    def pstats(pid, fmtc, day):
        return pst.get((pid, fmtc), day)

    def xi_feats(xi, fmtc, gender, day, team_key):
        L = lvl.get((fmtc, gender), day)
        if L[1] < 100 or xi is None or len(xi) == 0:
            return [np.nan] * 6
        rpb = L[0] / L[1]
        epb = L[2] / max(L[3], 1)
        pp_e = L[4] / max(L[5], 1)
        S = np.array([pstats(p, fmtc, day) for p in xi])
        m = S[:, 0]
        usage = np.where(m > 0, S[:, 6] / np.maximum(m, 1e-9), 0.0)
        thr = 30 if fmtc == "ODI" else 12
        n_bowl = float(((usage >= thr) & (m >= 1.5)).sum())
        pos = np.where(S[:, 5] > 0.5, S[:, 4] / np.maximum(S[:, 5], 1e-9), 8.5)
        order = np.argsort(pos, kind="stable")
        srate = (S[:, 1] + 30 * rpb) / (S[:, 2] + 30) / rpb
        depth = float(srate[order[6:]].mean()) if len(order) > 6 else np.nan
        top = (S[order[:3], 1].sum() + 60 * rpb) / (S[order[:3], 2].sum() + 60) / rpb
        bow = np.argsort(-usage, kind="stable")[:5]
        econ = (S[bow, 7].sum() + 60 * epb) / (S[bow, 6].sum() + 60) / epb
        ppu = np.where(m > 0, S[:, 8] / np.maximum(m, 1e-9), 0.0)
        pp2 = np.argsort(-ppu, kind="stable")[:2]
        ppe = (S[pp2, 9].sum() + 36 * pp_e) / (S[pp2, 8].sum() + 36) / pp_e
        new = float((m < 3).sum())
        exp = float(np.log1p(np.median(m)))
        last = last_sheet.get(team_key)
        ch = float(len(set(xi) - set(last))) if last else np.nan
        return [n_bowl, depth, top, econ, ppe, new, exp, ch]

    t0 = time.time()
    i = 0
    while i < n:
        day = recs[i]["day"]
        j = i
        while j < n and recs[j]["day"] == day:
            j += 1
        for k in range(i, j):
            g = recs[k]
            vk = g["vkey"]
            L = [x for x in ven_list[vk] if x[0] < day]
            if L:
                a = np.array([x[:6] for x in L], float)
                w = 0.5 ** ((day - a[:, 0]) / H_V)
                def sh(col, k_=K_V, prior=0.0):
                    ok = np.isfinite(a[:, col])
                    return float((np.sum(w[ok] * a[ok, col]) + k_ * prior) / (np.sum(w[ok]) + k_)), float(w[ok].sum())
                mt, nt = sh(1)
                rec = a[:, 0] >= day - 365
                okr = rec & np.isfinite(a[:, 1])
                mrec = float(a[okr, 1].sum() / (okr.sum() + K_V))
                mp, _ = sh(2)
                okt = np.isfinite(a[:, 1])
                var = (np.sum(w[okt] * (a[okt, 1] - mt) ** 2) + K_V * sd0[g["fmtc"]] ** 2) / (np.sum(w[okt]) + K_V)
                mw, _ = sh(3)
                mc, _ = sh(4)
                fgk = f"{g['fmtc']}|{g['gender']}"
                bf = bat1_fg.get(fgk, day)
                prior_b = (bf[0] + 5) / (bf[1] + 10)
                ok5 = np.isfinite(a[:, 5])
                b1 = float((np.sum(w[ok5] * a[ok5, 5]) + 10 * prior_b) / (np.sum(w[ok5]) + 10))
                vals = [nt, mt, mrec, mp, math.sqrt(var), mw, mc]
            else:
                fgk = f"{g['fmtc']}|{g['gender']}"
                bf = bat1_fg.get(fgk, day)
                b1 = (bf[0] + 5) / (bf[1] + 10)
                vals = [0.0, 0.0, 0.0, 0.0, sd0[g["fmtc"]], 0.0, 0.0]
            dd = [d for d in ven_days[vk] if d < day]
            since = float(min(day - dd[-1], 400)) if dd else 400.0
            n10 = float(sum(1 for d in dd if d >= day - 10))
            xb = list(g["xi_bat"]) if g.get("xi_bat") is not None else None
            xw = list(g["xi_bowl"]) if g.get("xi_bowl") is not None else None
            fb = xi_feats(xb, g["fmtc"], g["gender"], day, M.team_key(g["bat"], g["fmt"], g["gender"]))
            fw = xi_feats(xw, g["fmtc"], g["gender"], day, M.team_key(g["bowl"], g["fmt"], g["gender"]))
            bat_part = [fb[0], fb[1], fb[2], fb[5], fb[6], fb[7]] if len(fb) == 8 else [np.nan] * 6
            bowl_part = [fw[0], fw[3], fw[4], fw[5], fw[7]] if len(fw) == 8 else [np.nan] * 5
            tkb = M.team_key(g["bat"], g["fmt"], g["gender"])
            tkw = M.team_key(g["bowl"], g["fmt"], g["gender"])
            lb = xi_feats(last_sheet.get(tkb), g["fmtc"], g["gender"], day, tkb)
            lw = xi_feats(last_sheet.get(tkw), g["fmtc"], g["gender"], day, tkw)
            last_part = ([lb[0], lb[1], lb[2]] if len(lb) == 8 else [np.nan] * 3) + \
                        ([lw[0], lw[3], lw[4]] if len(lw) == 8 else [np.nan] * 3)
            out[k] = [*vals, since, n10, b1, *bat_part, *bowl_part, *last_part]
        # ---- update with the day's matches
        for k in range(i, j):
            g = recs[k]
            vk = g["vkey"]
            if g["inns"] == 1:
                ven_days[vk].append(day)
                ck = g["comp"]
                cw = comp_wk.get(ck, day)
                rel_t = g["y_total"] / g["lvl_tot"] - 1 if (g["valid_total"] and g["lvl_tot"] and
                                                             np.isfinite(g["lvl_tot"])) else np.nan
                wk_rel = (g["wkts"] - cw[0] / cw[1]) if (g["valid_total"] and cw[1] > 3) else np.nan
                if g["valid_total"]:
                    comp_wk.add(ck, day, [g["wkts"], 1])
                bw = winner_first.get(g["match_id"], np.nan)
                if np.isfinite(bw):
                    bat1_fg.add(f"{g['fmtc']}|{g['gender']}", day, [bw, 1])
                rel_p = np.nan
                ven_list[vk].append((day, rel_t, rel_p, wk_rel, chase_rel.get(g["match_id"], np.nan), bw))
            if g["valid_pmain"] and g["lvl_p"] and np.isfinite(g["lvl_p"]) and np.isfinite(g["y_pmain"]):
                ven_list[vk].append((day, np.nan, g["y_pmain"] / g["lvl_p"] - 1, np.nan, np.nan, np.nan))
            for side in ("xi_bat",):
                xi = g.get(side)
                if xi is not None and len(xi):
                    tk = M.team_key(g["bat"], g["fmt"], g["gender"])
                    last_sheet[tk] = list(xi)
                    for p in xi:
                        pst.add((p, g["fmtc"]), day, [1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
        P = pl_by_day.get(day)
        if P is not None:
            for r in P.itertuples(index=False):
                pos = r.bat_pos if r.bat_pos and r.bat_pos > 0 else 0
                pst.add((r.player, r.fmtc), day, [0, r.bat_runs, r.bat_balls, r.bat_outs, pos, 1 if pos else 0,
                                                  r.bowl_balls, r.bowl_runs, r.pp_bowl_balls, r.pp_bowl_runs])
            for (fc, gd), G in P.groupby(["fmtc", "gender"]):
                lvl.add((fc, gd), day, [G.bat_runs.sum(), G.bat_balls.sum(), G.bowl_runs.sum(), G.bowl_balls.sum(),
                                        G.pp_bowl_runs.sum(), G.pp_bowl_balls.sum()])
        if (i // 5000) != (j // 5000):
            print("rows", j, round(time.time() - t0), flush=True)
        i = j
    return pd.DataFrame(out, columns=cols)


def main():
    t0 = time.time()
    f = pd.read_parquet(PRIV / "features.parquet")
    inn = pd.read_parquet(PRIV / "innings.parquet", columns=["match_id", "inns", "xi_bat", "xi_bowl"])
    pl = pd.read_parquet(PRIV / "players.parquet")
    f = f.sort_values(["date", "match_id", "inns"]).reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)

    # ---- toss
    t1 = f[f.inns == 1].reset_index(drop=True)
    ev = toss_events(t1)
    tune = tune_toss(ev)
    tune.to_csv(OUT / "toss_tune.csv", index=False)
    best = tune.iloc[0]
    kw = {k: float(best[k]) for k in ("h_c", "m_c", "h_t", "m_t", "m_v")}
    print("toss best", kw, round(best.dev_logloss, 5), round(time.time() - t0), flush=True)
    o, state = toss_pass(ev, **kw, keep_state=True)
    tos = pd.DataFrame(o, columns=["ctx", "pA", "pB", "nA", "nB", "q", "pw"])
    tos["match_id"] = t1.match_id.to_numpy()
    last_day = max(e["day"] for e in ev)
    PARAMS.mkdir(exist_ok=True)
    (PARAMS / "toss_tendencies.json").write_text(json.dumps(toss_params_json(state, kw, last_day),
                                                            separators=(",", ":")))

    # ---- venue + XI roles
    vx = build_pass(f, inn, pl)
    print("pass done", round(time.time() - t0), flush=True)

    base = f[["match_id", "inns", "date", "comp", "fmt", "gender", "venue", "city", "bat", "bowl", "toss_winner",
              "toss_decision"]].copy()
    m = base.merge(tos, on="match_id", how="left")
    first = m.inns.eq(1)
    base["tos_p_bat_first"] = np.where(first, m.q, 1 - m.q)
    base["tos_bat_choose_bat"] = np.where(first, m.pA, m.pB)
    base["tos_bowl_choose_bat"] = np.where(first, m.pB, m.pA)
    base["tos_ctx_choose_bat"] = m.ctx.to_numpy()
    base["tos_bat_n"] = np.where(first, m.nA, m.nB)
    base["tos_bowl_n"] = np.where(first, m.nB, m.nA)
    base["toss_won_bat"] = (base.toss_winner == base.bat).astype(float)
    base["toss_chose_bat"] = (base.toss_decision == "bat").astype(float)
    base["bats_first"] = first.astype(float)
    base = pd.concat([base, vx], axis=1)
    base.to_parquet(OUT / "features_base.parquet")
    print("wrote", len(base), round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
