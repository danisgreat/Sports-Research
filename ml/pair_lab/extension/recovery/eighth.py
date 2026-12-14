from .again import baseball
from .build import build
from .seventh import finals


def korean(blob, y, r):
    yield from finals(blob, y, r, True)


if __name__ == "__main__":
    build("eighth", [(korean, [v for v in baseball() if v[1] == 3])])
