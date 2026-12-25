"""What the wrong competition reading cost (faults F1 and F3 of plan_20261223.md): the affected matches only, right level against wrong level.
Corrections of what is asked, so there are no choosing years. Run once plainly (overs 5 and 10) and once with LAB_FILL=1 (totals)."""
import sys

import numpy as np
import pandas as pd

import lab_run as X

WHO = {"wcup": (["ODM ECB Women's One-Day Cup"], "F1 women's One-Day Cup read as the men's"), "other": (["Men's ODM intl-other", "Women's ODM intl-other"], "F3 nations without ODI status read as ODI")}


def main(names):
    t, out = X.table("A"), []
    comp = t.comp.astype(str).to_numpy()
    for nm in names:
        A, W = np.load(X.OUT / f"arm{X.FILL}_A_inc.npz"), np.load(X.OUT / f"arm{X.FILL}_{nm}_inc.npz")
        for key in [k for k in ("ODI_total", "ODI_o10", "ODI_o5") if k in A.files and k in W.files]:
            fr = np.load(X.OUT / f"frame{X.FILL}_{key}.npz")
            r = np.isin(comp[fr["ow"]], WHO[nm][0]) & np.isfinite(A[key]).all((0, 2)) & np.isfinite(W[key]).all((0, 2))
            if not r.any():
                continue
            hit = (fr["y"][r][:, None] > fr["L"][r]).astype(float)
            for order in ("unknown", "known"):
                p, q = ((z[0] + z[1]) / 2 if order == "unknown" else np.where(fr["first"][:, None], z[0], z[1]) for z in (A[key], W[key]))
                p, q = np.clip(p[r], 1e-4, 1 - 1e-4), np.clip(q[r], 1e-4, 1 - 1e-4)
                d = X.paired(p, q, hit, fr["mid"][r])
                yr = fr["year"][r]
                out.append(dict(fault=WHO[nm][1], contract=key, order=order, years=f"{yr.min()}-{yr.max()}", matches=int(d["matches"]), right=d["new"], wrong=d["old"], change=d["diff"], lo95=d["lo95"],
                                hi95=d["hi95"], said_right=p.mean(), said_wrong=q.mean(), was=hit.mean()))
    d = pd.DataFrame(out).round(4)
    print(d.drop(columns="fault").to_string())
    d.to_csv(X.HERE / "results" / f"faults{X.FILL}_{'_'.join(names)}_20261223.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
