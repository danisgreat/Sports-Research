"""Team-name mapping from another source to openfootball names: proposed by name similarity, kept only when verified on
shared played games (same home/away pairing and same score)."""
import csv, difflib, os, re, unicodedata
STOP = {"fc", "afc", "cf", "sc", "ac", "as", "club", "de", "the", "cd", "ud", "sd", "rc", "ssc", "us", "ss", "calcio", "fk", "sv",
        "vfl", "vfb", "tsg", "bv", "1", "1.", "e.v.", "ev", "sco", "ogc", "aj", "ca", "ec", "se", "cr", "fbpa", "sad", "futebol",
        "football", "and", "athletic", "hotspur", "albion", "town", "city", "united", "f.c.", "a.f.c.", "c.f.", "s.c."}
ALIAS = {"man": "manchester", "utd": "united", "wolves": "wolverhampton", "spurs": "tottenham", "nottm": "nottingham",
         "psg": "paris", "inter": "internazionale", "gladbach": "monchengladbach", "bayern": "bayern", "atletico": "atletico"}


def norm(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return [ALIAS.get(w, w) for w in t.split()]


def sim(a, b):
    ta, tb = set(norm(a)) - STOP, set(norm(b)) - STOP
    j = len(ta & tb) / max(1, len(ta | tb))
    pre = any(x.startswith(y) or y.startswith(x) for x in ta for y in tb if min(len(x), len(y)) >= 4)
    r = difflib.SequenceMatcher(None, " ".join(norm(a)), " ".join(norm(b))).ratio()
    return j + 0.3 * pre + 0.5 * r


def votes(src_games, of_games):
    """date-aware evidence: games on the same date (+-1 day) with the same score vote for (src home -> of home, src away -> of away)."""
    from datetime import date, timedelta
    byd = {}
    for g in of_games:
        if len(g) > 4 and g[4] and g[2] != "":
            byd.setdefault((g[4], str(g[2]), str(g[3])), []).append(g)
    v = {}
    for g in src_games:
        if len(g) < 5 or not g[4] or g[2] == "": continue
        d0 = date.fromisoformat(g[4])
        for dd in (-1, 0, 1):
            for o in byd.get(((d0 + timedelta(days=dd)).isoformat(), str(g[2]), str(g[3])), []):
                v[(g[0], o[0])] = v.get((g[0], o[0]), 0) + 1; v[(g[1], o[1])] = v.get((g[1], o[1]), 0) + 1
    return v


def propose(src_teams, of_teams, v=None):
    v = v or {}
    pairs = sorted(((v.get((s, o), 0), sim(s, o), s, o) for s in src_teams for o in of_teams), reverse=True)
    pairs = [(a * 10 + b, s, o) for a, b, s, o in pairs]
    m, used = {}, set()
    for sc, s, o in pairs:
        if s in m or o in used:
            continue
        m[s] = o; used.add(o)
    return m


def verify(mapping, src_games, of_games):
    """src_games/of_games: (home, away, hs, as[, date]). Counts games whose mapped pairing exists in openfootball with a result
    (within +-2 days when both sides carry dates); agree when the scores are equal."""
    from datetime import date
    ofi = {}
    for h, a, x, y, *d in of_games:
        if x != "" and y != "":
            ofi.setdefault((h, a), []).append((str(x), str(y), d[0] if d else ""))
    stat = {}
    for h, a, x, y, *d in src_games:
        if x == "" or y == "": continue
        oh, oa = mapping.get(h), mapping.get(a)
        if not oh or not oa or (oh, oa) not in ofi: continue
        cand = ofi[(oh, oa)]
        if d and d[0] and all(c[2] for c in cand):
            cand = [c for c in cand if abs((date.fromisoformat(c[2]) - date.fromisoformat(d[0])).days) <= 2]
            if not cand: continue
        ok = (str(x), str(y)) in [(c[0], c[1]) for c in cand]
        for t in (h, a):
            ag, sh = stat.get(t, (0, 0)); stat[t] = (ag + ok, sh + 1)
    return stat


def build(src_games, of_games, min_share=0.8, min_games=2):
    src_teams = sorted({g[0] for g in src_games} | {g[1] for g in src_games})
    of_teams = sorted({g[0] for g in of_games} | {g[1] for g in of_games})
    m = propose(src_teams, of_teams, votes(src_games, of_games))
    st = verify(m, src_games, of_games)
    out = {}
    for s in src_teams:
        ag, sh = st.get(s, (0, 0))
        ok = sh >= min_games and ag / sh >= min_share
        out[s] = dict(openfootball_team=m.get(s, "") if ok else "", proposed=m.get(s, ""), agree=ag, shared=sh, verified=int(ok))
    return out
