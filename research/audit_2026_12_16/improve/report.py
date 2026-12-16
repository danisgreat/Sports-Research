"""Attach canonical forecast references to recovered register rows and verify hashes."""

import json
from hashlib import sha256

import pandas as pd

from ..actual.projection import HERE as OLD
from .train import HERE, STORE


def run():
    links = pd.read_csv(OLD / "overlap.csv").set_index("register").card.to_dict()
    q = pd.read_csv(HERE / "selections.csv")
    picked = q[q.rule.eq("CALIBRATED")].set_index("card")
    d = pd.read_csv(HERE / "recovery.csv", keep_default_na=False)
    d["canonical_card"] = d.card.replace(links)
    d["via_onechat"] = d.card.isin(links)
    d = d.join(
        picked[
            ["method", "pick1", "pick2", "prob", "grade1", "grade2", "both", "decisive"]
        ],
        on="canonical_card",
        validate="one_to_one",
    )
    assert d.loc[d.status.eq("PAIR"), "prob"].notna().all()
    d.to_csv(HERE / "resolved.csv", index=False)
    picked.to_csv(HERE / "top_two.csv")
    target = HERE / "coefficients"
    target.mkdir(exist_ok=True)
    fits = pd.read_csv(HERE / "fits.csv")
    for r in fits.itertuples():
        name = f"{r.lane}_{r.cut}.json"
        raw = (STORE / name).read_bytes()
        assert sha256(raw).hexdigest() == r.sha256
        (target / name).write_bytes(raw)
    (target / "joint.json").write_bytes((STORE / "joint.json").read_bytes())
    files = [
        p
        for p in HERE.rglob("*")
        if p.suffix in {".py", ".csv", ".txt", ".json"} and p.name != "manifest.json"
    ]
    hashes = {
        p.relative_to(HERE).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in sorted(files)
    }
    for p in [STORE / "joint.json", *sorted(STORE.glob("*.npy"))]:
        hashes["private/" + p.name] = sha256(p.read_bytes()).hexdigest()
    (HERE / "manifest.json").write_text(json.dumps(hashes, indent=2))
    print(len(hashes), len(picked), d.prob.notna().sum(), d.both.sum())


if __name__ == "__main__":
    run()
