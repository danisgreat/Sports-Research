"""Measure the held site.api.espn.com rows against admitted rows from other sources.

Run from the repository root after merge:  python -m research.audit_2026_12_17.gap_fill.held_check
A held row is compared when an admitted row of the same scope, dated within one day, names both of the same
sides (accent-free, lower-case, best pairing by similarity of at least 0.6 on each side). Writes held_check.csv.
"""

import unicodedata
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
PRIVATE = Path.home() / "sports_private_data/audit_20261217/gap_fill"
DROP = (" fc", " cf", " sc", " afc", " fk", " if", " bk", " ac", " cd", " club", " de ", " the ")


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = " " + "".join(c if c.isalnum() else " " for c in s) + " "
    for d in DROP:
        s = s.replace(d, " ")
    return " ".join(s.split())


def sim(a, b):
    if a == b or (len(a) > 3 and (a in b or b in a)):
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def main():
    base = pd.read_csv(PRIVATE / "combined.csv", dtype=str, keep_default_na=False)
    index = {}
    for r in base.itertuples():
        index.setdefault((r.scope, r.date), []).append((norm(r.home), norm(r.away), r.home_score, r.away_score, r.source_id))
    rows = []
    for p in sorted(PRIVATE.glob("*/held_rules_unknown.csv")):
        h = pd.read_csv(p, dtype=str, keep_default_na=False)
        for r in h.itertuples():
            a, b = norm(r.home), norm(r.away)
            d0 = date.fromisoformat(r.date)
            best = None
            for k in (0, -1, 1):
                for c in index.get((r.scope, (d0 + timedelta(k)).isoformat()), ()):
                    for flip in (False, True):
                        x, y = (c[1], c[0]) if flip else (c[0], c[1])
                        s = min(sim(a, x), sim(b, y))
                        if s >= 0.6 and (best is None or s > best[0]):
                            sc = (c[3], c[2]) if flip else (c[2], c[3])
                            best = (s, sc, flip, c[4])
            if best is None:
                verdict = "NO_COUNTERPART"
            elif (float(best[1][0]), float(best[1][1])) == (float(r.home_score), float(r.away_score)):
                verdict = "AGREE_SIDES_REVERSED" if best[2] else "AGREE"
            else:
                verdict = "SCORE_DIFFERS"
            rows.append({"key": p.parent.name, "scope": r.scope, "year": r.date[:4], "source_id": r.source_id, "verdict": verdict})
    out = pd.DataFrame(rows)
    t = out.groupby(["key", "scope", "verdict"]).size().unstack(fill_value=0)
    for c in ("AGREE", "AGREE_SIDES_REVERSED", "SCORE_DIFFERS", "NO_COUNTERPART"):
        if c not in t:
            t[c] = 0
    t["compared"] = t.AGREE + t.AGREE_SIDES_REVERSED + t.SCORE_DIFFERS
    t["agree_rate"] = ((t.AGREE + t.AGREE_SIDES_REVERSED) / t.compared.where(t.compared > 0)).round(4)
    t.reset_index().to_csv(HERE / "held_check.csv", index=False)
    out.to_parquet(PRIVATE / "held_check_rows.parquet", index=False)
    s = t[["AGREE", "AGREE_SIDES_REVERSED", "SCORE_DIFFERS", "NO_COUNTERPART", "compared"]].groupby("key").sum()
    print(s, s.sum().to_dict(), sep="\n")


if __name__ == "__main__":
    main()
