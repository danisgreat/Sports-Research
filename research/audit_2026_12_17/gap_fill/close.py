"""Give every competition-year still without dated rows its reason, from the latest pass that looked at it.

Run from the repository root after merge:  python -m research.audit_2026_12_17.gap_fill.close
"""

import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
PRIVATE = Path.home() / "sports_private_data/audit_20261217/gap_fill"
NOT_PLAYED = re.compile(r"NOT_HELD|NO_MATCH|NOT_PLAYED|NO_EVENT|CANCELL|DID_NOT_EXIST|BEFORE_FIRST|NO_GAMES?_IN|OUT_OF_WINDOW|NO_CONTEST|NOT_A_WTA_EVENT", re.I)


def years(text):
    out = set()
    for a, b in re.findall(r"(20\d\d)\s*[-–]\s*(20\d\d)", text):
        out |= {str(y) for y in range(int(a), int(b) + 1)}
    return out | set(re.findall(r"20\d\d", text))


def main():
    reasons = {}
    def rank(p):  # later passes (_r2, _r3, ...) override earlier ones, whatever the folder's sport-group name
        m = re.search(r"_r(\d+)", p.parent.name)
        if p.parent.name == "coordinator_extra":  # the coordinator's own overrides are read last
            return (99, "")
        return (int(m.group(1)) if m else 1, p.parent.name)

    for p in sorted(HERE.glob("*/still_open.csv"), key=rank):
        s = pd.read_csv(p, dtype=str, keep_default_na=False)
        for r in s.itertuples():
            for y in years(r.years):
                reasons[(r.scope, y)] = (r.reason, p.parent.name)
    held = set()
    for p in PRIVATE.glob("*/held_rules_unknown.csv"):
        h = pd.read_csv(p, dtype=str, keep_default_na=False, usecols=["scope", "date"])
        held |= set(zip(h.scope, h.date.str[:4]))
    after = pd.read_csv(HERE / "coverage_after.csv", dtype=str, keep_default_na=False)
    rows = []
    for r in after.itertuples():
        for y in r.years_still_missing.split():
            reason, origin = reasons.get((r.competition, y), ("NOT_EXAMINED_OR_NO_REASON_RECORDED", ""))
            if (r.competition, y) in held:
                status, reason = "HELD", "Rows exist only from site.api.espn.com, whose rules the repository records as unreadable; held apart. " + reason
            elif NOT_PLAYED.search(reason):
                status = "NOT_PLAYED"
            else:
                status = "OPEN"
            rows.append({"competition": r.competition, "year": y, "status": status, "reason": reason, "from": origin})
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "gaps_after.csv", index=False)
    out["sport"] = out.competition.str.split("/").str[0]
    table = out.groupby(["sport", "status"]).size().unstack(fill_value=0)
    table.to_csv(HERE / "gaps_after_by_sport.csv")
    print(table, out.status.value_counts().to_dict(), sep="\n")


if __name__ == "__main__":
    main()
