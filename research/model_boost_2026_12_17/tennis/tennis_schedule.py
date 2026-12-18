"""Schedule features shared between training and inference. Dates are integer ordinals."""
import math
from datetime import date

CUTOFF = date(2026, 12, 15).toordinal()
FIELDS = ("g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60")


def features(history, opponent, day):
    """Rows are (played, known, games, tiebreaks, decider, walkover, gave_up, opponent)."""
    rows = [
        h for h in history
        if 0 < day - h[0] <= 60 and h[1] <= min(day, CUTOFF)
        and not (h[7] == opponent and day - h[0] <= 3)
    ]
    rest = min((day - h[0] for h in rows), default=60)
    played = [h for h in rows if not h[5]]
    latest = [h for h in played if day - h[0] == rest]
    # No assumed within-day order in a doubleheader.
    previous = latest[0][2:5] if rest <= 3 and len(latest) == 1 else (0, 0, 0)
    week = [h for h in played if day - h[0] <= 7]
    return dict(zip(FIELDS, (
        *previous, sum(h[2] for h in week), len(week),
        sum(day - h[0] <= 14 for h in played), math.log1p(rest),
        float(rest > 45), float(any(h[6] for h in rows)),
    ), strict=True))
