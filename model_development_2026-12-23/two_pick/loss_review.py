"""Loss review: the 420 archived cards (development only) and the 23 settled comparisons. Nothing here fits or chooses a rule.

Expected misses under a set of chances = sum of (1 - chance of at least one win). The range is the middle 95% of what that sum of
independent games would give if every chance were exactly right."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent; PKG = HERE.parent / "qual_work/sel/sport420"
RB = HERE.parents[1] / "repo/research/model_boost_2026_12_17"
sys.path.insert(0, str(PKG)); import model  # noqa: E402  frozen package, read only
from set_a import load  # noqa: E402


def span(miss):
    """Exact distribution of the number of misses for independent games."""
    d = np.ones(1)
    for m in miss: d = np.convolve(d, [1 - m, m])
    c = np.cumsum(d); return int(np.searchsorted(c, .025)), int(np.searchsorted(c, .975)), d


def show(name, miss, seen):
    lo, hi, d = span(miss); return dict(item=name, games=len(miss), expected_misses=round(float(np.sum(miss)), 1), low=lo, high=hi, happened=seen, chance_of_this_many_or_more=round(float(d[seen:].sum()), 3))


def set_a():
    main = pd.read_csv(PKG / "results/main.csv"); lines = pd.read_csv(RB / "continuation/training/review/lines.csv").set_index("row_id")
    book = pd.read_csv(RB / "book_lines/BOOK_LINES.csv", keep_default_na=False, usecols="card_id competition sport subject period family endpoint contract line side date".split())
    L = book.join(lines[["lane", "group", "axis", "p", "push"]]); st = pd.read_csv(RB / "continuation/training/review/predictions.csv").set_index("card")
    rows = []
    for r in main.itertuples():
        x, y = (L.loc[i].to_dict() for i in (r.first, r.second)); j = None
        try: j = model.probability(x, y, [0, 0, 0])
        except (ValueError, KeyError): pass
        s = st.loc[r.card]; same = {int(s["first"]), int(s["second"])} == {r.first, r.second}
        rows.append(dict(card=r.card, sport=r.sport, p1=x["p"], p2=y["p"], linked_any=j["prob_any"] if j else np.nan, linked_both=j["prob_both"] if j else np.nan, stated_any=s.p_either if same else np.nan, stated_both=s.p_both if same else np.nan,
                         calibrated_any=r.prob_any, calibrated_both=r.prob_both, c1=r.p1, c2=r.p2, any=getattr(r, "any"), both=r.both, competition=x["competition"], status1=lines.status[r.first], status2=lines.status[r.second], first=r.first, second=r.second, k1=r.first_contract, k2=r.second_contract))
    d = pd.DataFrame(rows); d["ind_any"] = 1 - (1 - d.p1) * (1 - d.p2); d["ind_both"] = d.p1 * d.p2; return d


def recalibrated(d):
    """The same pairs after one slope on the log odds, fitted on these very cards. In hindsight, so it is the kindest possible calibration."""
    from scipy.optimize import minimize_scalar
    from rules import both_from, odds_ratio
    m = load(); m = m.merge(d[["card", "first", "second"]], on=["card", "first", "second"]); p, y = np.r_[m.r1, m.r2], np.r_[m.g1.eq("WIN"), m.g2.eq("WIN")]
    z = np.log(np.clip(p, 1e-4, 1 - 1e-4) / np.clip(1 - p, 1e-4, 1)); f = lambda b, z=z: 1 / (1 + np.exp(-b * z))  # noqa: E731
    b = minimize_scalar(lambda b: -np.where(y, np.log(f(b)), np.log(1 - f(b))).sum(), bounds=(0, 2), method="bounded").x
    q1, q2 = (f(b, np.log(np.clip(v, 1e-4, 1 - 1e-4) / np.clip(1 - v, 1e-4, 1))) for v in (d.p1, d.p2))
    both = both_from(q1, q2, odds_ratio(d.p1.to_numpy(), d.p2.to_numpy(), d.linked_both.fillna(d.ind_both).to_numpy(), floor=1e-4)); return b, q1 + q2 - both, both


def main():
    d = set_a(); d.to_csv(HERE / "loss_set_a_cards.csv", index=False); miss = d["any"].eq(0); out = []
    linked = d.linked_any.fillna(d.ind_any); out.append(show("A main: single chances as stated, no link", 1 - d.ind_any, int(miss.sum())))
    k = d.stated_any.notna(); out.append(show("A main: chances as stated on the archived report", 1 - d.stated_any[k], int(miss[k].sum())))
    out.append(show("A main: stated single chances, estimated link", 1 - linked, int(miss.sum())))
    out.append(show("A main: monthly calibration from earlier cards, estimated link", 1 - d.calibrated_any.fillna(linked), int(miss.sum())))
    b, h, hb = recalibrated(d); out.append(show(f"A main: one calibration slope fitted in hindsight ({b:.2f})", 1 - h, int(miss.sum())))
    bad = pd.read_csv(HERE.parents[1] / "data/learnings/mislabelled_lines.csv").iloc[:, 0].tolist(); hit = d["first"].isin(bad) | d["second"].isin(bad)
    upstate = d.k1.str.startswith("Upstate"); print("main picks on a mislabelled part-game line:", int(hit.sum()), "misses", int((hit & miss).sum()), "| wrong-team price:", int(upstate.sum()), "misses", int((upstate & miss).sum()))
    prior = d.status1.isin(["SPORT_PRIOR", "FORMAT_PRIOR"]) | d.status2.isin(["SPORT_PRIOR", "FORMAT_PRIOR"]); hold = d.status1.str.endswith("HOLD") | d.status2.str.endswith("HOLD"); comp = ~prior & ~hold & (d.status1.eq("COMPETITION_PRIOR") | d.status2.eq("COMPETITION_PRIOR"))
    for n, i in (("no history for the teams or the league (sport-wide prior)", prior), ("league history only, no team history", comp), ("team history", ~prior & ~hold & ~comp), ("date, order or line type on hold", hold)):
        if i.any(): out.append(show(f"A main by support: {n}", 1 - linked[i], int(miss[i].sum())))
    t = pd.read_csv(HERE.parent / "qual_work/tracker_settled.csv"); t = t[t.status.eq("RESEARCH_REGISTERED_SETTLED") & t.coverage.eq("FULL_PAIR") & t.baseline_w.notna() & t.selector_w.notna()]; assert len(t) == 23
    for who in ("baseline", "selector"):
        out.append(show(f"B {who}: chances as stated", 1 - t[who + "_any"], int((t[who + "_w"] == 0).sum())))
        a, bo = t[who + "_any"], t[who + "_both"]; print(who, "any", int((t[who + "_w"] > 0).sum()), "stated", round(a.sum(), 1), "| both", int((t[who + "_w"] == 2).sum()), "stated", round(bo.sum(), 1), "| picks won", int(t[who + "_w"].sum()), "of 46, stated", round((a + bo).sum(), 1))
    r = pd.DataFrame(out); r.to_csv(HERE / "loss_review.csv", index=False); print(r.to_string(index=False))
    print("both wins A: happened", int(d.both.sum()), "stated no link", round(d.ind_both.sum(), 1), "estimated link", round(d.linked_both.fillna(d.ind_both).sum(), 1), "calibrated", round(d.calibrated_both.fillna(d.ind_both).sum(), 1), "hindsight", round(float(np.sum(hb)), 1))
    print("Brier any A: no link", round(((d.ind_any - d["any"]) ** 2).mean(), 4), "link", round(((linked - d["any"]) ** 2).mean(), 4), "calibrated", round(((d.calibrated_any.fillna(linked) - d["any"]) ** 2).mean(), 4))
    c = pd.read_csv(HERE / "set_a_by_card.csv"); m = c.main.eq(0); print("cards missed by main", int(m.sum()), {r: int((m & c[r].gt(0)).sum()) for r in c.columns if r[0] in "RS"}, "| new misses", {r: int((~m & c[r].eq(0)).sum()) for r in c.columns if r[0] in "RS"})
    al = load(); al["w"] = al.g1.eq("WIN") | al.g2.eq("WIN"); al = al[al.card.isin(d.card[miss])]; print("main's misses where some legal pair on the card had a winner:", int(al.groupby("card").w.any().sum()))


if __name__ == "__main__":
    main()
