import csv
import gzip
import re

from . import BASE, cached, download
from .footy import HOST, classify


def targets():
    xml = cached(HOST + "/sitemaps/matches.xml").decode()
    for u in re.findall(r"<loc>(.*?)</loc>", xml):
        k = classify(u.removeprefix(HOST))
        if k:
            yield k, u


def pending():
    with gzip.open(BASE / "footy.csv.gz", "rt", encoding="utf8") as f:
        seen = {d["reference"] for d in csv.DictReader(f)}
    for k, u in targets():
        if u not in seen:
            yield k, u


def priority(t):
    k, u = t
    p = u.removeprefix(HOST).split("/")
    return (
        "final/" not in u,
        "grand-final/" not in u,
        int(re.search(r"round-(\d+)", u)[1])
        if "round-" in u and re.search(r"round-(\d+)", u)
        else 0,
        k,
        p[3],
        u,
    )


if __name__ == "__main__":
    download([u for k, u in sorted(pending(), key=priority)], interval=1)
