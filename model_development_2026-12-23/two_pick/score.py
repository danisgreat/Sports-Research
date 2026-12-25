"""Scores the holdout C2 once. Called by `python study.py holdout` after choice.json exists."""
import datetime, json
import numpy as np, pandas as pd
import study as S
from rules import RULES

H = S.HERE
BANDS_ANY, BANDS_BOTH = [0, .70, .75, .80, .85, .90, 1.001], [0, .20, .25, .30, .35, .40, .50, 1.001]
BANDS_ONE = [0, .50, .55, .60, .65, .70, .75, .80, 1.001]
LL = lambda p, y: -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))  # noqa: E731


class Weeks:
    """Monday-to-Sunday blocks: the same 10,000 draws for every figure."""
    def __init__(self, week):
        self.code, self.names = pd.factorize(np.asarray(week), sort=True); k = len(self.names)
        self.n = np.bincount(self.code, minlength=k).astype(float)
        self.draw = np.random.default_rng(S.SEED).multinomial(k, np.full(k, 1 / k), size=S.DRAWS).astype(float)
        self.size = self.draw @ self.n

    def ci(self, v):
        v = np.asarray(v, float); t = self.draw @ np.bincount(self.code, weights=v, minlength=len(self.n))
        lo, hi = np.quantile(t / np.maximum(self.size, 1), [.025, .975])
        return float(v.mean()), float(lo), float(hi)


def own(x, rule):
    """The rule's own stated chances: R0 states the reference chances without a link, every other rule the new model's table."""
    k = x[x.rule == rule].set_index("game").sort_index()
    if rule == "R0": return k, k.ref_any, k.ref_both, (k.rp + k.rq) / 2
    if rule == "S9": return k, 1 - (1 - k.p) * (1 - k.q), k.p * k.q, (k.p + k.q) / 2
    return k, k.any_p, k.both_p, (k.p + k.q) / 2


def table(g, x):
    """Every figure the plan asks for, one row per rule."""
    W = Weeks(g.week); base, ba, bb, _ = own(x, "R0"); rows = []
    for r in RULES:
        k, pa, pb, one = own(x, r); a, b = (k.w > 0).astype(float), (k.w == 2).astype(float); a0, b0 = (base.w > 0).astype(float), (base.w == 2).astype(float)
        d = dict(rule=r, games=len(k), any=int(a.sum()), both=int(b.sum()), exactly_one=int((k.w == 1).sum()), neither=int((k.w == 0).sum()),
                 any_rate=a.mean(), both_rate=b.mean(), single_accuracy=k.w.mean() / 2, switched=(k.pick != base.pick).mean(),
                 misses_rescued=int(((a > 0) & (a0 == 0)).sum()), hits_lost=int(((a == 0) & (a0 > 0)).sum()), doubles_gained=int(((b > 0) & (b0 == 0)).sum()), doubles_lost=int(((b == 0) & (b0 > 0)).sum()))
        for n, v in (("d_any", a - a0), ("d_both", b - b0), ("brier_any", (pa - a) ** 2), ("brier_both", (pb - b) ** 2), ("d_brier_any", (pa - a) ** 2 - (ba - a0) ** 2), ("d_brier_both", (pb - b) ** 2 - (bb - b0) ** 2)):
            m, lo, hi = W.ci(v); d[n] = m
            if n[0] == "d": d[n + "_lo"], d[n + "_hi"] = lo, hi
        d |= dict(logloss_any=LL(pa, a).mean(), logloss_both=LL(pb, b).mean(), gap_any=pa.mean() - a.mean(), gap_both=pb.mean() - b.mean(), gap_single=one.mean() - k.w.mean() / 2)
        rows.append(d)
    return pd.DataFrame(rows)


def bands(x, rule):
    k, pa, pb, _ = own(x, rule); out = []
    k2 = pd.concat([pd.Series(k.p if rule != "R0" else k.rp), pd.Series(k.q if rule != "R0" else k.rq)]); w2 = pd.concat([k.w1, k.w - k.w1])
    for what, p, y, cut in (("any", pa, k.w > 0, BANDS_ANY), ("both", pb, k.w == 2, BANDS_BOTH), ("single", k2, w2, BANDS_ONE)):
        b = pd.cut(p.reset_index(drop=True), cut, right=False); f = pd.DataFrame(dict(p=p.to_numpy(), y=np.asarray(y, float), b=b.astype(str).to_numpy()))
        for n, v in f.groupby("b"): out.append(dict(rule=rule, chance=what, band=n, n=len(v), stated=v.p.mean(), happened=v.y.mean(), gap=v.p.mean() - v.y.mean()))
    return out


def label(row, cal, robust):
    if row.d_any_hi < 0 or row.d_both_hi < 0: return "REJECTED"
    if row.games < 1000 or not (row.d_any > 0 and row.d_both > 0): return "INSUFFICIENT EVIDENCE"
    worst = max([abs(row.gap_any), abs(row.gap_both)] + [abs(c["gap"]) for c in cal if c["chance"] != "single" and c["n"] >= 200])
    ok = row.d_any_lo > 0 and row.d_both_lo > 0 and row.d_brier_both < 0 and worst <= 0.05 and robust
    return "READY FOR PROSPECTIVE VALIDATION" if ok else "RESEARCH ONLY"


def cuts(g, x):
    """The plan's sensitivity cuts: name -> games kept. The best four weeks are picked separately for each rule and each aim."""
    sport = g.sport.value_counts().index[0]; comp = (g.sport + "/" + g["comp"]).value_counts().index[0]
    mid = g.date.min() + (g.date.max() - g.date.min()) / 2
    return {f"without {sport}": g.sport != sport, f"without {comp}": (g.sport + "/" + g["comp"]) != comp, f"second half (after {mid.date()})": g.date > mid}


def holdout():
    c = json.loads((H / "choice.json").read_text("utf8")); once = H / "c2_receipt.json"
    if once.exists(): raise SystemExit("C2 has been scored already")
    for f, h in c["code_sha256"].items(): assert S.sha(H / f) == h, f"{f} changed after the choice"
    for f, h in c["tables_sha256"].items(): assert S.sha(H / "work" / f) == h, f"{f} changed after the choice"
    once.write_text(json.dumps(dict(scored_at=datetime.datetime.now().astimezone().isoformat(timespec="seconds"), choice_sha256=S.sha(H / "choice.json"), chosen=c["chosen"])), "utf8")
    links = []; g, x = S.load("C2", links); g.to_parquet(H / "work/c2_games.parquet"); x.to_parquet(H / "work/c2_picks.parquet")
    analyse(g, x, c["chosen"])


def analyse(g, x, chosen):
    t = table(g, x); cal = {r: bands(x, r) for r in RULES}; pd.DataFrame(sum(cal.values(), [])).to_csv(H / "c2_calibration.csv", index=False)
    w = S.wide(x, "w"); sens = []
    for name, keep in cuts(g, x).items():
        i = g.index[keep]; W = Weeks(g.week[keep])
        for r in RULES[1:]:
            a, b = W.ci((w.loc[i, r] > 0) * 1.0 - (w.loc[i, "R0"] > 0)), W.ci((w.loc[i, r] == 2) * 1.0 - (w.loc[i, "R0"] == 2))
            sens.append(dict(cut=name, rule=r, games=len(i), d_any=a[0], d_any_lo=a[1], d_any_hi=a[2], d_both=b[0], d_both_lo=b[1], d_both_hi=b[2]))
    for r in RULES[1:]:
        da, db = (w[r] > 0) * 1.0 - (w.R0 > 0), (w[r] == 2) * 1.0 - (w.R0 == 2); q = []
        for v in (da, db):
            best = v.groupby(g.week).sum().nlargest(4).index; keep = ~g.week.isin(best); q += [int(keep.sum()), *Weeks(g.week[keep]).ci(v[keep])]
        sens.append(dict(cut="without the best four weeks (picked for each aim)", rule=r, games=min(q[0], q[4]), d_any=q[1], d_any_lo=q[2], d_any_hi=q[3], d_both=q[5], d_both_lo=q[6], d_both_hi=q[7]))
    s = pd.DataFrame(sens); s.to_csv(H / "c2_sensitivity.csv", index=False)
    must = s[~s.cut.str.startswith("second half")]
    t["label"] = [("baseline" if r.rule == "R0" else label(r, cal[r.rule], bool((must[must.rule == r.rule][["d_any", "d_both"]] > 0).all().all()))) for r in t.itertuples()]
    t["status"] = np.where(t.rule == chosen, "chosen on C1, the one test", np.where(t.rule == "R0", "baseline", "descriptive only")); t.to_csv(H / "c2_table.csv", index=False)
    # by sport, competition, kind of line and quarter
    rows = []; g = g.assign(competition=g.sport + "/" + g["comp"], kinds=x[x.rule == chosen].set_index("game").pair.str.replace(r":[AB]", "", regex=True))
    for by, least in (("sport", 1), ("competition", 300), ("quarter", 1), ("kinds", 1)):
        for name, i in g.groupby(by if by != "kinds" else ["sport", "kinds"]).groups.items():
            if len(i) < least: continue
            W = Weeks(g.week[i])
            for r in RULES:
                a, b = (w.loc[i, r] > 0) * 1.0, (w.loc[i, r] == 2) * 1.0; da, db = W.ci(a - (w.loc[i, "R0"] > 0)), W.ci(b - (w.loc[i, "R0"] == 2))
                rows.append(dict(by=by, name=name if isinstance(name, str) else " | ".join(name), rule=r, games=len(i), any=int(a.sum()), both=int(b.sum()), any_rate=a.mean(), both_rate=b.mean(), single=w.loc[i, r].mean() / 2, d_any=da[0], d_any_lo=da[1], d_any_hi=da[2], d_both=db[0], d_both_lo=db[1], d_both_hi=db[2]))
    pd.DataFrame(rows).to_csv(H / "c2_groups.csv", index=False)
    dependence(g, x)
    print(t[["rule", "games", "any_rate", "both_rate", "d_any", "d_any_lo", "d_any_hi", "d_both", "d_both_lo", "d_both_hi", "d_brier_both", "gap_any", "gap_both", "label"]].round(4).to_string(index=False))


def dependence(g, x):
    """Exact joint table against independence, on the same pairs: the pair S9 picks (chosen without the link) and the pair S1 picks."""
    out = []
    for rule in ("S9", "S1", "R0"):
        k = x[x.rule == rule].set_index("game").sort_index(); ind_b = k.p * k.q; ind_a = k.p + k.q - ind_b; a, b = (k.w > 0) * 1.0, (k.w == 2) * 1.0
        v = pd.DataFrame(dict(any_b=(k.any_p - a) ** 2 - (ind_a - a) ** 2, both_b=(k.both_p - b) ** 2 - (ind_b - b) ** 2, any_l=LL(k.any_p, a) - LL(ind_a, a), both_l=LL(k.both_p, b) - LL(ind_b, b)))
        for sp in ["ALL", *sorted(g.sport.unique())]:
            i = g.index if sp == "ALL" else g.index[g.sport == sp]; W = Weeks(g.week[i]); f = {n: W.ci(v.loc[i, n]) for n in v}
            out.append(dict(pairs_of=rule, sport=sp, games=len(i), link_shift_points=100 * (k.both_p - ind_b)[i].mean(), brier_any_diff=f["any_b"][0], any_lo=f["any_b"][1], any_hi=f["any_b"][2], brier_both_diff=f["both_b"][0], both_lo=f["both_b"][1], both_hi=f["both_b"][2],
                            logloss_any_diff=f["any_l"][0], logloss_both_diff=f["both_l"][0], observed_both=b[i].mean(), table_both=k.both_p[i].mean(), independent_both=ind_b[i].mean()))
    pd.DataFrame(out).to_csv(H / "c2_dependence.csv", index=False)
