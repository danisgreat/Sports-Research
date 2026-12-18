"""Price-free replay of logged decisions. Diagnostic only, as the parameters postdate the events."""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import predict  # noqa: E402


def diagnostic():
    by_card = defaultdict(list)
    with (HERE / "results/booklines_rows.csv").open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            if (r["variant"] == "full_ixcal" and r["synthetic_side"] == "0"
                    and r["family"] in {"HANDICAP", "TOTAL"} and r["result"] in {"WIN", "LOSS"}):
                by_card[r["card_id"]].append(r)
    sums = {name: defaultdict(float) for name in ("base", "schedule")}
    games, changed = set(), set()
    affected = 0
    for _, rows in sorted(by_card.items()):
        first = rows[0]
        assert len({r["game_key"] for r in rows}) == 1
        game = {k: first[k] for k in ("home", "away", "competition")}
        games.add(first["game_key"])
        contracts = [{k: r[k] for k in ("side", "family", "line")} for r in rows]
        day = min(first["date"], first["eval_day"])
        baseline = []
        for variant, metrics in sums.items():
            out = predict.predict(game, contracts, as_of=day, variant=variant)
            for i, (forecast, row) in enumerate(zip(out, rows, strict=True)):
                p = forecast["p"] / (1 - forecast["p_push"])
                if variant == "base":
                    baseline.append(p)
                elif baseline[i] != p:
                    changed.add(first["game_key"])
                    affected += 1
                y = int(row["result"] == "WIN")
                metrics["log_loss"] -= math.log(p if y else 1-p)
                metrics["brier"] += (p-y)**2
    total = sum(map(len, by_card.values()))
    return {
        "status": "EXPOSED_REPLAY_NO_PROMOTION",
        "matches": len(games), "rows": total, "changed_rows": affected, "changed_matches": len(changed),
        **{name: {metric: value / total for metric, value in m.items()} for name, m in sums.items()},
    }


if __name__ == "__main__":
    text = json.dumps(diagnostic(), indent=2)
    print(text)
    (HERE / "results/schedule_diagnostic.json").write_text(text + "\n", encoding="utf8", newline="\n")
