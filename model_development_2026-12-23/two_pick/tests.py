"""python tests.py - cutoff, menu order, bounds, mirrored lines, and that the holdout never reaches a link or a choice."""
import json
from pathlib import Path
import numpy as np, pandas as pd
import ref, rules, study

H = Path(__file__).resolve().parent; rng = np.random.default_rng(1)


def games(n=3000):
    day = np.sort(rng.integers(0, 400, n)); a = rng.integers(0, 20, n); b = (a + rng.integers(1, 20, n)) % 20
    return day, np.array(["L"] * n), a.astype(str), b.astype(str), rng.normal(3, 12, n), rng.normal(160, 18, n)


def test_reference_uses_earlier_days_only():
    day, c, a, b, m, t = games(); k = 200; late = day >= k; m2, t2 = m.copy(), t.copy(); m2[late] += 500; t2[late] -= 500; h = np.ones(len(day))
    assert np.array_equal(ref.rate_margins(day, c, a, b, m, h)[day <= k], ref.rate_margins(day, c, a, b, m2, h)[day <= k])
    assert np.array_equal(ref.rate_totals(day, c, a, b, t, 160.)[0][day <= k], ref.rate_totals(day, c, a, b, t2, 160.)[0][day <= k])
    assert np.array_equal(ref.past_mean(day, c, t)[day <= k], ref.past_mean(day, c, t2)[day <= k], equal_nan=True)
    known = day + 30  # results that become known late must not be used before that day
    x, y = ref.rate_totals(day, c, a, b, t, 160., known)[0], ref.rate_totals(day, c, a, b, t2, 160., known)[0]
    assert np.array_equal(x[day < k + 30], y[day < k + 30]) and not np.array_equal(x, y)


def test_error_bank_ends_before_the_games():
    import prep
    d = pd.Series(pd.date_range("2016-01-01", "2026-12-15"))
    for name, now, lo, hi in prep.slots(d):
        if now.any(): assert hi <= d[now].min() and lo < hi
        if name == "C2": assert hi == pd.Timestamp("2025-07-01")


def fake(n=4000, kinds=3):
    d = pd.DataFrame(dict(date=pd.to_datetime("2018-01-01") + pd.to_timedelta(np.sort(rng.integers(0, 3200, n)), unit="D")))
    for i in range(1, kinds + 1):
        d[f"kind{i}"] = "ABC"[i - 1]; d[f"r{i}"] = rng.uniform(.3, .7, n); d[f"n{i}"] = rng.uniform(.25, .75, n); d[f"y{i}"] = (rng.random(n) < d[f"n{i}"]) * 1.0
    for i, j in study.PAIRS[kinds]: d[f"link{i}{j}"] = rng.normal(.3, .3, n)
    d["set"] = np.where(d.date >= "2025-07-01", "C2", "C1"); return d


def test_bounds():
    for kinds in (2, 3):
        d = fake(kinds=kinds); study.add_joint(d, "x"); _, A = study.menu(d); p, q, b = A["p"], A["q"], A["b"]; any_ = p + q - b
        assert (b <= np.minimum(p, q) + 1e-9).all() and (b >= np.maximum(0, p + q - 1) - 1e-9).all() and (any_ <= 1 + 1e-9).all() and (any_ >= np.maximum(p, q) - 1e-9).all()
        x = study.play(d, "x"); assert np.allclose(x.any_p + x.both_p, x.p + x.q); assert np.allclose(rules.both_from(p, q, 1.0), p * q)
        assert np.allclose(rules.odds_ratio(p, q, rules.both_from(p, q, 2.5)), 2.5, rtol=1e-3)


def test_menu_order_does_not_matter():
    d = fake(kinds=3); study.add_joint(d, "x"); _, A = study.menu(d); base = rules.choose(**A); o = rng.permutation(A["p"].shape[1]); mixed = rules.choose(**{k: v[:, o] for k, v in A.items()})
    for r in rules.RULES: assert np.array_equal(o[mixed[r]], base[r]), r


def test_mirrored_lines_give_mirrored_picks():
    d = fake(kinds=2); m = d.copy()
    for i in (1, 2):
        for k in ("r", "n", "y"): m[f"{k}{i}"] = 1 - d[f"{k}{i}"]
    study.add_joint(d, "x"); study.add_joint(m, "x"); a, b = study.play(d, "x"), study.play(m, "x")
    assert np.array_equal(3 - a.pick, b.pick) and np.array_equal(a.w, b.w) and np.allclose(a.both_p, b.both_p, atol=2e-3)


def test_holdout_results_change_no_link_and_no_pick():
    d = fake(kinds=2); e = d.copy(); c2 = e.set.eq("C2"); e.loc[c2, ["y1", "y2"]] = 1 - e.loc[c2, ["y1", "y2"]]
    assert study.add_joint(d, "x") == study.add_joint(e, "x"); assert np.array_equal(study.play(d, "x").pick, study.play(e, "x").pick)


def test_rules_on_a_small_menu():
    one = lambda *v: np.array([v], float)  # noqa: E731
    c = rules.choose(one(.6, .5), one(.6, .5), one(.60, .62), one(.60, .62), one(.40, .40)); assert c["R0"][0] == 0 and c["S1"][0] == 1 and c["S5"][0] == 0  # both not raised: keep R0
    c = rules.choose(one(.6, .5), one(.6, .5), one(.60, .62), one(.60, .62), one(.40, .41)); assert c["S5"][0] == 1 and c["S6"][0] == 0


def test_real_tables_and_order_of_work():
    for f in (H / "work").glob("[a-z]*.parquet"):
        if f.stem.startswith("c2_"): continue
        d = pd.read_parquet(f); assert d.date.max() <= pd.Timestamp("2026-12-15") and d.date.is_monotonic_increasing, f
        for i in (1, 2, 3):
            if f"n{i}" in d: assert d[f"n{i}"].between(0, 1).all() and d[f"r{i}"].between(0, 1).all() and d[f"y{i}"].isin([0, 1]).all() and (np.abs(d[f"line{i}"] % 1 - .5) < 1e-9).all()
    if (H / "c2_receipt.json").exists():
        a, b = json.loads((H / "choice.json").read_text("utf8")), json.loads((H / "c2_receipt.json").read_text("utf8")); assert a["written_at"] < b["scored_at"] and b["choice_sha256"] == study.sha(H / "choice.json")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n[5:].replace("_", " "))
