import re

from . import cached, download
from .supplement import alternate


def children(url):
    return re.findall(
        r"<loc>(https://[^<]+)</loc>", (cached(url) or b"").decode("utf8")
    )


def indexes():
    return [
        v
        for u in alternate()
        if "sitemap_index" in u
        for v in children(u)
        if re.search("/(post|news)-sitemap", v)
    ]


def candidates():
    for u in indexes():
        for v in children(u):
            if re.search("grand-final|premiers-(19|20)", v) and not re.search(
                "preview|tips|ticket|umpire|watch|fixture|team-s|live-|squad|202[2-9]",
                v,
            ):
                if "rookie" in v and not re.search(
                    "tac-cup|nab-league|sanfl|wafl|vflw|201[5-9]|202[01]", v
                ):
                    continue
                if "vafa" in v and not re.search("premier-|20(1[5-9]|2[01])", v):
                    continue
                yield v


if __name__ == "__main__":
    print(len(indexes()))
    download(indexes())
    print(len(list(candidates())))
    download(list(candidates()))
