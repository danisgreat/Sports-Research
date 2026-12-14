"""Independent lead-window comparison. Never replace the latest bulletin with an older one."""

import pandas as pd

from . import save
from .weather import main as build
from .weather import select


def earlier(t, start):
    return select(t[t.valid <= start - pd.Timedelta(hours=6)], start)


def write(name, df, private=False):
    save(name + "_six_hours", df, private)


if __name__ == "__main__":
    build(selector=earlier, writer=write)
