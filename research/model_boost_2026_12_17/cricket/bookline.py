"""Book-line test for cricket (the final exam; nothing here is used to fit or choose anything).

Reads BOOK_LINES.csv (built by the book-lines agent from the owner's logged cards: date, competition, home, away,
family, subject, side, line, period, endpoint, result ...). Each cricket contract is matched to its Cricsheet
innings, and the model gives p(side wins | decided) from the walk-forward model of that game's year and features
built from innings dated before the game only.

Three probabilities per contract:
  pre_toss      batting order unknown: average of the named side batting first and chasing (primary)
  actual_order  uses who actually batted first (known at the toss, before the first ball)
  first         the request's convention, the named side batting first (for "batting first" subjects this is
                the pre-toss probability over both sides)

    python research/model_boost_2026_12_17/cricket/bookline.py [BOOK_LINES.csv]
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import simulate as S  # noqa: E402
from validate import PRIV, RES, TARGETS, load_table, prepare  # noqa: E402

DEFAULT = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")
BREAK_EVEN = 1 / 1.91


def words(s):
    s = re.sub(r"\b(women|womens|men|mens|w)\b|\(.*?\)", " ", str(s).lower().replace("'s", ""))
    return re.findall(r"[a-z0-9]+", s)


def same_team(req, data_name):
    a, b = words(req), words(M.canon(data_name))
    b2 = words(data_name)
    return bool(a) and (all(w in b for w in a) or all(w in b2 for w in a) or all(w in a for w in b))


def wilson(k, n, z=1.96):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


class Scorer:
    def __init__(self, t, chosen):
        self.t = t
        self.chosen = chosen
        self.dists = json.loads((PRIV / "wf_dists.json").read_text())
        self.cache = {}
        self.chase = json.loads((HERE / "params" / "model_params.json").read_text())["chase"]
        self.rng = np.random.default_rng(S.SEED + 7)

    def model(self, key, year):
        if (key, year) not in self.cache:
            f = PRIV / "wf_models" / f"{key}_{year}.json"
            self.cache[(key, year)] = json.loads(f.read_text())[self.chosen[key]]
        return self.cache[(key, year)]

    def mu(self, key, year, idx, inns2):
        m = self.model(key, year)
        x = self.t.loc[idx, M.FEATURES].to_numpy(float).tolist() + [float(inns2)]
        return float(M.predict_mean(m, np.array([x[:len(m["cols"])]]))[0])

    def p_over(self, key, year, mu, line):
        d = self.dists[key][str(year)]
        po, pu = M.prob_over(d, [mu], line)
        return float(po[0]), float(pu[0])

    def probs(self, key, year, n_idx, o_idx, line, scale=1.0):
        """(P over, P push) with the named side batting first, and chasing."""
        if key.endswith("total"):
            mu1 = self.mu(key, year, n_idx, 0)
            first = self.p_over(key, year, mu1, line)
            mu_t = self.mu(key, year, o_idx, 0)
            ch = self.chase["ODI" if key.startswith("ODI") else "T20"]
            sims = S.chase_draws(np.array([mu_t]), np.array([mu1]), self.dists[key][str(year)], ch["shift"],
                                 ch["rho"], np.asarray(ch["overshoot"]), 20000, self.rng)[0]
            self.draws += 20000
            chase = (float((sims > line).mean()), float((sims == line).mean()))
            return first, chase
        mu1 = self.mu(key, year, n_idx, 0) * scale
        mu2 = self.mu(key, year, n_idx, 1) * scale
        return self.p_over(key, year, mu1, line), self.p_over(key, year, mu2, line)

    draws = 0


def decided(p_over, p_push, side):
    po = p_over
    pu = 1 - p_over - p_push
    return po / (po + pu) if side == "OVER" else pu / (po + pu)


def run(path=DEFAULT):
    b = pd.read_csv(path)
    c = b[b.sport.eq("Cricket")].copy()
    t = prepare(load_table())
    t["day"] = t.date.map(lambda d: d.toordinal())
    params = json.loads((HERE / "params" / "model_params.json").read_text())
    sc = Scorer(t, params["chosen"])
    rows = []
    by_match = {}
    for mid, g in t.groupby("match_id"):
        by_match[mid] = g.index.tolist()
    t_by_day = t.groupby("day").groups
    observed = {}
    for _, r in c.iterrows():
        vals = set()
        if pd.notna(r.observed_value):
            vals.add(float(r.observed_value))
        vals |= {float(v) for v in re.findall(r"observed:\s*(\d+)", str(r.notes))}
        observed.setdefault((r.game_key, r.subject), set()).update(vals)
    for i, r in c.iterrows():
        out = dict(card_id=r.card_id, competition=r.competition, date=r.date, home=r.home, away=r.away,
                   family=r.family, subject=r.subject, side=r.side, line=r.line, period=r.period,
                   result=r.result, game_key=r.game_key, cohort=r.cohort, synthetic_side=r.synthetic_side)
        if r.family not in ("TEAM_TOTAL", "PERIOD"):
            rows.append(dict(out, status="family not modelled"))
            continue
        if "Test" in str(r.competition):
            rows.append(dict(out, status="Test match out of scope"))
            continue
        d0 = pd.Timestamp(r.date).toordinal()
        female = bool(re.search(r"women|wbbl|wcpl|wpl", f"{r.competition} {r.home} {r.away}".lower()))
        cand = {}
        for dd in range(d0 - 1, d0 + 2):
            for idx in t_by_day.get(dd, []):
                row = t.loc[idx]
                if row.inns != 1 or (row.gender == "female") != female:
                    continue
                if (same_team(r.home, row.bat) and same_team(r.away, row.bowl)) or \
                        (same_team(r.home, row.bowl) and same_team(r.away, row.bat)):
                    cand[row.match_id] = abs(dd - d0)
        # values observed on the card (any row of the same game, e.g. "observed: 195/6 after 20") must be met by
        # the matched innings; they also pick between nearby meetings of the same sides
        obs = observed.get((r.game_key, r.subject), set())
        if obs:
            keep = {}
            for mid, dist in cand.items():
                for idx in by_match[mid]:
                    row = t.loc[idx]
                    vals = [row.y_total, row.y_o5, row.y_o6, row.y_o10]
                    if not str(r.subject).upper() == "BATTING_FIRST" and not same_team(r.subject, row.bat):
                        continue
                    if any(v in obs for v in vals if v is not None and np.isfinite(v)):
                        keep[mid] = dist
            if keep or len(cand) > 1:
                cand = keep
            else:
                out["note_match"] = "card's observed values not found in the matched innings"
        if len(cand) > 1:
            best = min(cand.values())
            near = [m for m, v in cand.items() if v == best]
            cand = {near[0]: best} if len(near) == 1 else cand
        cand = list(cand)
        if len(cand) != 1:
            rows.append(dict(out, status=f"match not found in Cricsheet ({len(cand)} candidates)"))
            continue
        idxs = by_match[cand[0]]
        inn = t.loc[idxs]
        i1 = inn[inn.inns == 1]
        i2 = inn[inn.inns == 2]
        if not len(i1) or not len(i2):
            rows.append(dict(out, status="match has fewer than two innings"))
            continue
        i1, i2 = i1.iloc[0], i2.iloc[0]
        fmt = i1.fmt
        year = int(i1.year)
        # named side
        subj = str(r.subject)
        batting_first = subj.upper() == "BATTING_FIRST"
        if batting_first:
            n_row, o_row = i1, i2
        elif same_team(subj, i1.bat) and not same_team(subj, i2.bat):
            n_row, o_row = i1, i2
        elif same_team(subj, i2.bat) and not same_team(subj, i1.bat):
            n_row, o_row = i2, i1
        else:
            rows.append(dict(out, status="named side not identified"))
            continue
        # contract
        scale = 1.0
        note = ""
        if r.family == "TEAM_TOTAL":
            key = "ODI_total" if fmt == "ODI" else "T20_total"
            if re.search(r"SCHEDULED_(\d+)_OVERS", str(r.endpoint)) and \
                    int(re.search(r"SCHEDULED_(\d+)_OVERS", str(r.endpoint)).group(1)) != (50 if fmt == "ODI" else 20):
                rows.append(dict(out, status="total endpoint does not match the format"))
                continue
            y_obs = n_row.y_total
            valid = (n_row.inns == 1 and n_row.valid_total) or (n_row.inns == 2 and n_row.target_overs == (50 if fmt == "ODI" else 20))
        else:
            mb = re.search(r"BALL_(\d+)", str(r.period) + str(r.endpoint))
            mo = re.search(r"OVER_(\d+)", str(r.period) + str(r.endpoint))
            if fmt == "HUN":
                k = int(mb.group(1)) // 5 if mb else 5
                if mo and not mb:
                    note = "Hundred powerplay read as 25 balls"
                key = "T20_p"
                if k != 5:
                    scale = k / 5
                y_obs = n_row.get(f"y_o{k}")
                valid = n_row.get(f"valid_o{k}")
            else:
                k = int(mo.group(1)) if mo else (int(mb.group(1)) // 6 if mb else 6)
                key = ("T20_p" if k == 6 else f"T20_o{k}") if fmt == "T20" else f"ODI_o{k}"
                if key not in TARGETS:
                    rows.append(dict(out, status=f"over {k} not modelled"))
                    continue
                y_obs = n_row.get(f"y_o{k}")
                valid = n_row.get(f"valid_o{k}")
        if str(year) not in sc.dists[key]:
            rows.append(dict(out, status="no walk-forward model for that year"))
            continue
        line = float(r.line)
        (f_o, f_u), (c_o, c_u) = sc.probs(key, year, n_row.name, o_row.name, line, scale)
        if batting_first:
            # the side batting first, whoever it is: pre-toss = average over the two teams batting first
            (g_o, g_u), _ = sc.probs(key, year, o_row.name, n_row.name, line, scale)
            p_first = decided(f_o, f_u, r.side)
            p_pre = 0.5 * (decided(f_o, f_u, r.side) + decided(g_o, g_u, r.side))
            p_act = p_first
        else:
            p_first = decided(f_o, f_u, r.side)
            p_chase = decided(c_o, c_u, r.side)
            p_pre = 0.5 * (p_first + p_chase)
            p_act = p_first if n_row.inns == 1 else p_chase
        res = str(r.result).upper()
        win = 1.0 if res == "WIN" else 0.0 if res == "LOSS" else math.nan
        check = ""
        if y_obs is not None and np.isfinite(y_obs) and math.isfinite(win):
            mine = (y_obs > line) if r.side == "OVER" else (y_obs < line)
            check = "agree" if bool(mine) == bool(win) else "DISAGREE"
        rows.append(dict(out, status="covered", match_id=cand[0], fmt=fmt, named_bats=int(n_row.inns), key=key,
                         p_pre_toss=round(p_pre, 4), p_actual_order=round(p_act, 4), p_first=round(p_first, 4),
                         win=win, observed=y_obs, settled_valid=bool(valid), result_check=check, note=note))
    df = pd.DataFrame(rows)
    df.to_csv(RES / "book_lines_cricket.csv", index=False)
    return df, sc.draws


def summarise(df, n_boot=20000, seed=S.SEED + 11):
    cov = df[(df.status == "covered") & df.win.notna()].copy()
    # A recorded result that our matched innings contradicts means the card and Cricsheet describe different
    # games (or the card mis-graded); those rows are left out and counted.
    mismatch = int((cov.result_check == "DISAGREE").sum())
    cov = cov[cov.result_check != "DISAGREE"]
    # the same contract logged on two cards counts once
    cov = cov.drop_duplicates(["game_key", "family", "subject", "line", "period", "side"])
    rng = np.random.default_rng(seed)
    out = {"rows_cricket": int(len(df)), "rows_covered_after_dedup": int(len(cov)),
           "contracts": int(len(cov.drop_duplicates(["game_key", "family", "subject", "line", "period"]))),
           "games": int(cov.game_key.nunique()), "excluded_result_mismatch": mismatch,
           "not_covered": df[df.status != "covered"].status.value_counts().to_dict(),
           "by_family": cov.drop_duplicates(["game_key", "family", "subject", "line", "period"]).family
           .value_counts().to_dict()}
    draws = 0
    for col in ("p_pre_toss", "p_actual_order", "p_first"):
        res = {}
        p, w = cov[col].to_numpy(float), cov.win.to_numpy(float)
        res["brier"] = round(float(np.mean((p - w) ** 2)), 5)
        res["brier_coinflip"] = 0.25
        # one side per contract: the side the model favours
        fav = cov[cov[col] > 0.5]
        fav = fav.drop_duplicates(["game_key", "family", "subject", "line", "period"])
        if col == "p_pre_toss":
            for fam in ("TEAM_TOTAL", "PERIOD"):
                s = fav[fav.family == fam]
                k, n = int(s.win.sum()), int(len(s))
                res[f"fav_{fam}"] = dict(n=n, wins=k, hit=round(k / n, 4) if n else None,
                                         wilson95=[round(x, 4) for x in wilson(k, n)])
        for thr in (0.0, 0.03, 0.05, 0.08):
            s = fav[(fav[col] - 0.5) >= thr]
            k, n = int(s.win.sum()), int(len(s))
            lo, hi = wilson(k, n)
            item = dict(n=n, wins=k, hit=round(k / n, 4) if n else None, wilson95=[round(lo, 4), round(hi, 4)],
                        beats_52_38=bool(n and lo > BREAK_EVEN))
            if n:
                # bootstrap over cards (clusters) and a sign-permutation test of the hit rate
                cards = s.card_id.to_numpy()
                uc = np.unique(cards)
                idx = [np.where(cards == u)[0] for u in uc]
                ww = s.win.to_numpy()
                boots = np.empty(n_boot)
                for bi in range(n_boot):
                    pick = rng.integers(0, len(uc), len(uc))
                    sel = np.concatenate([idx[j] for j in pick])
                    boots[bi] = ww[sel].mean()
                draws += n_boot * n
                item["bootstrap95"] = [round(float(np.quantile(boots, 0.025)), 4),
                                       round(float(np.quantile(boots, 0.975)), 4)]
                item["p_boot_le_52_38"] = round(float((boots <= BREAK_EVEN).mean()), 4)
            res[f"fav_ge_{thr:.2f}"] = item
        out[col] = res
    out["result_check"] = cov.result_check.value_counts().to_dict()
    return out, draws


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    df, d1 = run(path)
    summ, d2 = summarise(df)
    summ["draws"] = int(d1 + d2)
    (RES / "book_lines_summary.json").write_text(json.dumps(summ, indent=1))
    sim = json.loads((RES / "simulation.json").read_text()) if (RES / "simulation.json").exists() else {}
    sim["draws_book_lines"] = int(d1 + d2)
    sim["draws"] = int(sim.get("draws_validate", 0) + d1 + d2)
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    print(json.dumps(summ, indent=1))
