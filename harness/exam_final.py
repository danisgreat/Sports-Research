"""The fresh games once more with the finished code, asked the way `python -m ml.boost` asks (kind of game read first). Same rules as exam.py. Not a clean test: it follows fixes made after the first look."""
import sys
sys.path[:0] = [".", "harness"]
import exam
from ml.boost import kinds
plain = exam.ask


def ask(mod, game, C):
    game = dict(game)
    game["competition"], kind = kinds.mark(game["sport"], game["competition"], game["home"], game["away"])
    route = "free" if exam.Path(mod.__file__).parent.name == "free" else "base"
    kinds.check(game["sport"], game["competition"], kind, route, [])
    out = plain(mod, game, C)
    if kind:
        with exam.b._folder(exam.Path(mod.__file__).parent):
            kinds.check(game["sport"], game["competition"], kind, route, mod.predict(dict(game), [dict(C[0])]))
    return out


exam.ask = ask
fresh = exam.fresh


def full_names(sport):
    """Tennis players under their full names, as a request gives them (the results file lists "Uchijima M.")."""
    f = fresh(sport)
    if sport == "Tennis":
        x = [exam.json.loads(e) for e in f.extra_json]
        f["home"] = [a.get("player_home_full") or h for a, h in zip(x, f.home)]
        f["away"] = [a.get("player_away_full") or h for a, h in zip(x, f.away)]
    return f


exam.fresh = full_names
if __name__ == "__main__":
    exam.price(sys.argv[2].replace("_", " "), *sys.argv[3:]) if sys.argv[1] == "price" else exam.report()
