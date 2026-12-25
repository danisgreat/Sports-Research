"""Set A, the 420-card archive. DEVELOPMENT ONLY: these cards were inspected many times. Reads the frozen package, writes set_a_*.csv."""
from pathlib import Path
import numpy as np, pandas as pd
from rules import RULES, choose

HERE = Path(__file__).resolve().parent
PK = HERE.parent / "qual_work/sel/sport420/results"
RB = HERE.parents[1] / "repo/research/model_boost_2026_12_17"


def load():
    menus = pd.read_csv(PK / "menus.csv")
    lines = pd.read_csv(RB / "continuation/training/review/lines.csv", usecols=["row_id", "axis", "side", "p", "push"]).set_index("row_id")
    grade = pd.read_csv(RB / "book_lines/BOOK_LINES.csv", usecols=["result", "contract", "competition"], keep_default_na=False)
    for leg, i in (("first", 1), ("second", 2)):
        menus[f"r{i}"] = menus[leg].map(lines.p)
        menus[f"g{i}"] = menus[leg].map(grade.result)
        menus[f"k{i}"] = menus[leg].map(lines.axis) + "|" + menus[leg].map(lines.side)
        menus[f"c{i}"] = menus[leg].map(grade.contract)
    menus["competition"] = menus["first"].map(grade.competition)
    return menus


def main():
    archived, frames = [], {}
    for name in ("main", "previous", "primary", "uncalibrated", "lag42", "weighted"):
        d = frames[name] = pd.read_csv(PK / f"{name}.csv")
        w = d[["first_grade", "second_grade"]].eq("WIN").sum(axis=1)
        assert (d["any"] == (w > 0)).all() and (d.both == (w == 2)).all()
        archived.append(dict(rule="archived " + name, cards=len(d), any=int((w > 0).sum()), both=int((w == 2).sum()), one=int((w == 1).sum()), neither=int((w == 0).sum())))
    m = load()
    m = m[m.card.isin(frames["main"].card)].copy()
    old = frames["main"].set_index("card")
    # grades here must be the grades in the package
    chk = m[m.main].set_index("card")
    assert (chk.g1 == old.first_grade.reindex(chk.index)).all() and (chk.g2 == old.second_grade.reindex(chk.index)).all()
    m["swap"] = m.k1 > m.k2
    m["pos"] = m.sort_values(["k1", "k2", "first", "second"]).groupby("card").cumcount()
    cards = old.index.to_numpy()
    row = m.card.map({c: i for i, c in enumerate(cards)}).to_numpy()
    shape = (len(cards), m.pos.max() + 1)
    A = {}
    for k, col in dict(rp="r1", rq="r2", p="p1", q="p2", b="prob_both").items():
        A[k] = np.full(shape, np.nan); A[k][row, m.pos] = m[col]
    wins = np.zeros(shape); wins[row, m.pos] = m.g1.eq("WIN").astype(int) + m.g2.eq("WIN").astype(int)
    void = np.zeros(shape, bool); void[row, m.pos] = ~(m.g1.isin(["WIN", "LOSS", "PUSH"]) & m.g2.isin(["WIN", "LOSS", "PUSH"]))
    full = m.groupby("card").prob_both.apply(lambda s: s.notna().all()).reindex(cards).to_numpy() & m.groupby("card").r1.apply(lambda s: s.notna().all()).reindex(cards).to_numpy()
    ch = choose(*(A[k][full] for k in ("rp", "rq", "p", "q", "b")))
    r = np.arange(full.sum()); rows = []; per = {"card": cards[full]}
    for name in RULES:
        w = wins[full][r, ch[name]]; per[name] = w
        assert not void[full][r, ch[name]].any()
        pa = (A["p"] + A["q"] - A["b"])[full][r, ch[name]]; pb = A["b"][full][r, ch[name]]
        rows.append(dict(rule=name, cards=len(w), any=int((w > 0).sum()), both=int((w == 2).sum()), one=int((w == 1).sum()), neither=int((w == 0).sum()),
                         stated_any=pa.mean(), stated_both=pb.mean(), brier_any=((pa - (w > 0)) ** 2).mean(), brier_both=((pb - (w == 2)) ** 2).mean()))
    w = (old["any"] + old.both).reindex(cards[full]).to_numpy(); per["main"] = w
    rows.append(dict(rule="main on the same cards", cards=len(w), any=int((w > 0).sum()), both=int((w == 2).sum()), one=int((w == 1).sum()), neither=int((w == 0).sum())))
    out = pd.concat([pd.DataFrame(archived), pd.DataFrame(rows)]); out.insert(0, "label", "DEVELOPMENT ONLY")
    out.to_csv(HERE / "set_a_counts.csv", index=False)
    pd.DataFrame(per).to_csv(HERE / "set_a_by_card.csv", index=False)
    print(out.round(4).to_string(index=False)); print("cards without a full menu:", list(cards[~full]))


if __name__ == "__main__":
    main()
