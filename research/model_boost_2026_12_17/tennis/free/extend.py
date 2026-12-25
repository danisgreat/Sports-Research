"""More rows for the training table, from sources whose terms allow it.

    ties(folder)           saved Wikipedia pages of the Billie Jean King Cup (CC BY-SA) -> its singles rubbers
    newer_list(csv, t)     a later copy of a list the table already has (Sackmann's ITF list, CC BY-NC-SA; TennisMyLife, personal research
                           use) -> its rows after the last event held from it
    listed(results.csv)    the rows of ../../../fresh/results.csv, which was in the repository before 23 December 2026 (full names)
    add(t, s, fk)          table + the rows that are in no list yet
No Flashscore page is read here: its terms of use forbid automated collection.
The definitions (status, legal score, level, rounds, event id) are build_table.to_schema's own."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

NEW_ID1 = 20_000_000
LIST_ID = 15_000_000


def _frame(rows):
    import build_table as T
    d = pd.DataFrame(rows)
    d = d[d.status_code.isin(T.FS_STATUS) & d.winner_side.isin(["1", "2"])].drop_duplicates("event_id").copy()
    d["day"] = pd.to_datetime(d.start_utc.str[:10])
    d["tour"] = np.where(d.cat.str.contains("women|wta"), "W", "M")
    d = d.reset_index(drop=True)
    s = T.to_schema(d)
    h = d.winner_side.eq("1")
    s["w_id"], s["l_id"] = d.home_id.where(h, d.away_id), d.away_id.where(h, d.home_id)
    s.loc[s.slug.str.contains("billie-jean-king-cup|davis-cup"), "level"] = "D"  # team ties: singles rubbers only
    s["dup_of"], s["after_cut"], s["row_id"] = -1, True, -1
    return s


def newer_list(path, t):
    """Rows of a later copy of the list that the table does not have from it at the same level: tournaments that start after the last one
    held, and the matches missing in those of the four weeks before.  data.py's own definitions.  Women's ITF list (Sackmann) or TennisMyLife's Challenger year file.  Tournament-dated like the rest of that list (known 21 days after the start); identity.one_key joins them to the
    copies in the other lists, which give them the real match day.  -> table with the rows, counts"""
    import hashlib
    import data as D
    tour, src, levels = ("W", "sackmann", ("ITF",)) if "qual_itf" in Path(path).name else ("M", "tml", ("CH", "CHQ"))
    d = D.read_sackmann_like(path, tour, src, "qual_itf" if tour == "W" else "qual_chall")
    d["tdate"] = pd.to_datetime(d.tourney_date.astype(str).str[:8], format="%Y%m%d", errors="coerce")
    held = t.tour.eq(tour) & t.source.eq(src) & t.level.isin(levels)
    last = pd.to_datetime(t.tdate[held]).max()
    rep = {"rows_in_file": len(d), "last_event_held": str(last.date())}
    d = d[d.tdate > last - pd.Timedelta(days=28)].copy()
    d["round"] = d["round"].map(D.canonical_round)
    d["w"], d["l"] = d.winner_name.map(D.norm_name), d.loser_name.map(D.norm_name)
    d = d[(d.w != "") & (d.l != "") & (d.w != d.l)]
    x = t[t.tour.eq(tour) & (pd.to_datetime(t.tdate) > last - pd.Timedelta(days=35))]  # at any level, from any list
    have = set(zip(np.minimum(x.pa, x.pb), np.maximum(x.pa, x.pb), x.sets_str))
    text = [" ".join(f"{a}-{b}" for a, b in D.parse_score(z)[0]) for z in d.score]
    d = d[(d.tdate > last) | np.array([(min(a, b), max(a, b), z) not in have for a, b, z in zip(d.w, d.l, text)], bool)]
    parsed = [D.parse_score(x) for x in d.score]
    sets, d["status"] = [x[0] for x in parsed], [x[1] for x in parsed]
    d["sets_str"] = [" ".join(f"{a}-{b}" for a, b in x) for x in sets]
    d["sets"] = sets
    d = d.drop_duplicates(["w", "l", "tdate", "round", "sets_str"]).reset_index(drop=True)
    d["level"] = [D.level_label(tour, a, b, k) for a, b, k in zip(d.tourney_level, d["round"], d.file_kind)]
    d["complete"] = [st == "OK" and sum(a > b for a, b in x) == 2 and sum(b > a for a, b in x) == len(x) - 2
                     and all(D.legal_set(a, b, i == 2, 6) for i, (a, b) in enumerate(x)) for st, x in zip(d.status, d.sets)]
    flip = np.array([int(hashlib.md5(f"{a}|{b}|{x}".encode()).hexdigest()[:8], 16) % 2 == 1 for a, b, x in zip(d.w, d.l, d.tdate.astype(str))], bool)
    gw, gl = [sum(a for a, _ in x) for x in d.sets], [sum(b for _, b in x) for x in d.sets]
    side = lambda a, b: np.where(flip, d[b], d[a])  # noqa: E731
    num = lambda a, b: np.where(flip, pd.to_numeric(d[b], errors="coerce"), pd.to_numeric(d[a], errors="coerce"))  # noqa: E731
    new = pd.DataFrame({
        "tour": tour, "level": d.level, "source": src, "src_list": src, "n_sources": 1, "winner_conflict": False, "file": d.file,
        "tourney_id": d.tourney_id, "mtid": tour + "|" + d.tourney_id.astype(str), "tourney_name": d.tourney_name, "surface": d.surface.map(D.surface_of),
        "tdate": d.tdate, "day": d.tdate + pd.to_timedelta([D.ROUND_OFFSET.get(x, 2) for x in d["round"]], unit="D"), "known": d.tdate + pd.Timedelta(days=21),
        "date_kind": "TOURNEY", "year": d.tdate.dt.year, "round": d["round"], "best_of": 3, "tb_at": 6, "status": d.status, "complete": d.complete,
        "pa": side("w", "l"), "pb": side("l", "w"), "name_a": side("winner_name", "loser_name"), "name_b": side("loser_name", "winner_name"),
        "ga": np.where(flip, gl, gw), "gb": np.where(flip, gw, gl), "a_won": (~flip).astype(int), "nsets": [len(x) for x in d.sets],
        "n_tb": [sum(max(z) == 7 and min(z) == 6 for z in x) for x in d.sets], "sets_str": d.sets_str,
        "a_rank": num("winner_rank", "loser_rank"), "b_rank": num("loser_rank", "winner_rank"),
        "row_id": max(LIST_ID, int(t.row_id.max()) + 1) + np.arange(len(d)), "new_row": True, "src_new": src, "surface_basis": "source"})
    for c in ("svpt", "1stWon", "2ndWon", "SvGms"):
        new["a_" + c], new["b_" + c] = num("w_" + c, "l_" + c), num("l_" + c, "w_" + c)
    for c in t.columns:
        if c not in new:
            new[c] = np.nan if t[c].dtype.kind == "f" else (None if c == "exact_day" else "")
    rep.update(rows_added=len(new), complete=int(new.complete.sum()), first=str(d.tdate.min().date()), last=str(d.tdate.max().date()))
    new = new[t.columns].astype({c: t[c].dtype for c in ("best_of", "tb_at", "nsets", "n_tb", "ga", "gb", "a_won", "year", "row_id")})
    return pd.concat([t, new], ignore_index=True), rep


CATS = {"ITF MEN": "itf-men-singles", "ITF WOMEN": "itf-women-singles", "CHALLENGER MEN": "challenger-men-singles",
        "CHALLENGER WOMEN": "challenger-women-singles"}


def listed(path):
    """Its tennis rows, with 'name:<name>' in place of a player id."""
    import data as D
    r = pd.read_csv(path, low_memory=False)
    r = r[r.sport.eq("Tennis")]
    rows, left = [], 0
    for x in r.itertuples():
        e = json.loads(x.extra_json)
        cat = CATS.get(x.competition.split(" - ")[0])
        st = {"COMPLETED": "3", "FINISHED": "3", "RETIRED": "8"}.get(str(e["status"]).upper())
        if cat is None or st is None or not e.get("winner"):
            left += 1
            continue
        m, nm = re.match(r"^[^:]*:\s*(.*?)\s*\(([^)]*)\),\s*(.*)$", x.competition), [e["player_home_full"], e["player_away_full"]]
        pid = ["name:" + D.norm_name(q) for q in nm]
        rows.append(dict(event_id=re.match(r"flashscore:(\S+)", x.source_ref)[1], start_utc=x.start_utc, status_code=st, round_label=e["round"],
                         winner_side="1" if e["winner"] == x.home else "2", home=x.home, away=x.away, home_slug=nm[0], away_slug=nm[1],
                         home_id=pid[0], away_id=pid[1], score=" ".join(e["sets"]), tournament=m[1], country=m[2], surface_text=m[3], cat=cat,
                         slug=x.source_ref.split("/")[-3], file="fresh/results.csv"))
    return _frame(rows), left


SIDE = re.compile(r"\|\s*T([12])P1\s*=\s*(\[\[[^\]]*\]\]|[^|{}]*)")


LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ı": "i", "ß": "ss", "æ": "ae", "Æ": "Ae"})


def ties(folder, known=()):
    """Singles rubbers of the team-cup pages saved from Wikipedia (<year>_Billie_Jean_King_Cup_<part>.txt, wikitext): full names,
    date, surface and set scores.  Doubles, unplayed and unfinished rubbers are left out and counted.
    known: the women's names of the table; a hyphenated name takes the joined spelling ("Kim Da-bin" -> "Dabin") if only that is known."""
    import data as D

    def key(x):
        x = x.translate(LETTERS)
        a, b = D.norm_name(x), D.norm_name(x.replace("-", ""))
        return "name:" + (b if a not in known and b in known else a)

    rows, left = [], {}

    def out(why):
        left[why] = left.get(why, 0) + 1

    for f in sorted(Path(folder).glob("*_Billie_Jean_King_Cup_*.txt")):
        text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", f.read_text(encoding="utf8"), flags=re.S)
        for box in re.split(r"(?i)\{\{\s*FedCupbox3?", text)[1:]:
            get = lambda k: (re.search(rf"\|\s*{k}\s*=\s*([^\n|]*)", box) or ["", ""])[1].strip()  # noqa: E731
            day = pd.to_datetime(re.sub(r"^(\d+)\s*[–-]\s*\d+", r"\1", get("date")), format="%d %B %Y", errors="coerce")
            for n, m in re.findall(r"\|\s*R(\d)\s*=\s*\{\{\s*TennisMatch3?(.*?)\}\}", box, flags=re.S):
                if re.search(r"T1P2\s*=\s*[^\s|]", m):
                    out("doubles")
                    continue
                q = {a: b for a, b in SIDE.findall(m)}
                nm = [re.sub(r"\s*\([^)]*\)", "", re.sub(r"^.*\|", "", q.get(k, "").strip().strip("[]"))).strip() for k in "12"]
                a, _, b = SIDE.sub(lambda z: f"|#{z[1]}#", m).partition("#2#")
                side = [[re.match(r"^(\d+)(?:\.\d+)?$", re.sub(r"<sup>\d+</sup>|'|\s", "", z)) for z in x.split("|")[1:] if z.strip()] for x in (a.split("#1#")[-1], b)]
                if pd.isna(day) or not all(nm) or "TBD" in nm or not side[0]:
                    out("not played or no date")
                    continue
                if any(z is None for x in side for z in x) or len(side[0]) != len(side[1]):
                    out("unfinished or unreadable score")
                    continue
                sets = [(int(x[1]), int(y[1])) for x, y in zip(*side)]
                won = [sum(x > y for x, y in sets), sum(y > x for x, y in sets)]
                if max(won) != 2 or len(sets) != sum(won) or not all(D.legal_set(x, y, i == 2, 6) for i, (x, y) in enumerate(sets)):
                    out("not a legal finished score")
                    continue
                w = 0 if won[0] == 2 else 1
                sets = sets if w == 0 else [(y, x) for x, y in sets]
                part = f.stem.replace("_", " ")
                rows.append(dict(event_id=f"wiki:{f.stem}:{get('team1')}-{get('team2')}:{day.date()}:{n}", tour="W", level="D", slug=f.stem, cat="wiki-ties",
                                 tourney_name=part, surface=D.surface_of(get("surface").strip("[]").split("(")[0].strip()), indoor_fs=float("indoor" in get("surface").lower() + get("venue").lower()),
                                 day=day, tdate=day - pd.Timedelta(days=day.weekday()), tourney_id=f"wiki-{f.stem}-{day.date() - pd.Timedelta(days=day.weekday())}",
                                 round="RR", best_of=3, tb_at=6, status="OK", complete=True, w_id=key(nm[w]), l_id=key(nm[1 - w]),
                                 w_disp=nm[w], l_disp=nm[1 - w], gw=sum(x for x, _ in sets), gl=sum(y for _, y in sets), nsets=len(sets),
                                 n_tb=sum(max(z) == 7 and min(z) == 6 for z in sets), sets_str=" ".join(f"{x}-{y}" for x, y in sets),
                                 file=f"swarm_20261223/{f.name}", src="wiki", dup_of=-1, after_cut=True, row_id=-1))
    d = pd.DataFrame(rows)
    return (d.drop_duplicates("event_id").reset_index(drop=True) if len(d) else d), left


def unspelt(t, s, fk):
    """Rows of s that a row of t already holds under another spelling of one name (the same winner or loser, the same set scores, at most
    16 days apart, the other name different): left out.  -> (the other rows, how many were left out)"""
    import identity as I
    w, l = I._wl(t)  # noqa: E741
    ix = {}
    for tr, a, b, ss, r in zip(t.tour, w, l, t.sets_str, I.ref_day(t)):
        ix.setdefault((tr, ss, "w", a), []).append((r, b)), ix.setdefault((tr, ss, "l", b), []).append((r, a))
    two = np.array([bool(x.sets_str) and any(-3 <= (x.day - r).days <= I.GAP and o != fk[x.tour, y][0]
                                             for side, z, y in (("w", x.w_id, x.l_id), ("l", x.l_id, x.w_id)) for r, o in ix.get((x.tour, x.sets_str, side, fk[x.tour, z][0]), []))
                    for x in s.itertuples()], bool)
    return s[~two].reset_index(drop=True), int(two.sum())


def add(t, s, fk):
    """Append the rows of s (keys from fk) that are not in the table: not the same match under the same two names (drop_repeats
    removes those), and not one that shares a player and the exact set scores with a held match inside 16 days, which would more
    likely be a second spelling than a new match."""
    import identity as I
    import data as D
    s = s.copy()
    s["w"], s["l"] = [fk[a, b][0] for a, b in zip(s.tour, s.w_id)], [fk[a, b][0] for a, b in zip(s.tour, s.l_id)]
    w, l = I._wl(t)  # noqa: E741
    near = pd.to_datetime(t.tdate) >= s.day.min() - pd.Timedelta(days=40)
    ix, pair = {}, {}
    for tr, a, b, ss, r, i in zip(t.tour[near], w[near], l[near], t.sets_str[near], I.ref_day(t)[near], np.flatnonzero(near)):
        ix.setdefault((tr, ss, "w", a), []).append((r, i, b)), ix.setdefault((tr, ss, "l", b), []).append((r, i, a))
        pair.setdefault((tr, a, b), []).append((r, i, ss))
    keep, why, over = np.zeros(len(s), bool), {}, []
    for j, x in enumerate(s.itertuples()):
        near_ = lambda r: -3 <= (x.day - r).days <= I.GAP  # noqa: E731
        same = [q for q in pair.get((x.tour, x.w, x.l), []) if near_(q[0])]
        opp = [q for q in pair.get((x.tour, x.l, x.w), []) if near_(q[0])]
        if same:
            k = "same scores" if any(q[2] == x.sets_str for q in same) else "other scores"
            over.append((x.level, x.status, t.status.iat[same[0][1]], k, t.source.iat[same[0][1]], x.event_id, t.row_id.iat[same[0][1]]))
            why["held"] = why.get("held", 0) + 1
            if k == "same scores" or any(abs((x.day - q[0]).days) <= 6 for q in same):
                continue
        elif opp and any(q[2] == " ".join("-".join(z.split("-")[::-1]) for z in x.sets_str.split()) and x.sets_str for q in opp):
            over.append((x.level, x.status, t.status.iat[opp[0][1]], "other winner", t.source.iat[opp[0][1]], x.event_id, t.row_id.iat[opp[0][1]]))
            why["other winner"] = why.get("other winner", 0) + 1
            continue
        if x.nsets >= 2 and x.status == "OK" and any(near_(q[0]) and q[2] != (x.l if side == "w" else x.w) for side, me in (("w", x.w), ("l", x.l))
                                                    for q in ix.get((x.tour, x.sets_str, side, me), [])):
            why["possible second spelling"] = why.get("possible second spelling", 0) + 1
            continue
        keep[j] = True
    n = s[keep]
    src = n["src"] if "src" in n else "flashscore"
    flip = np.array([int(__import__("hashlib").md5(f"{a}|{b}|{d}".encode()).hexdigest()[:8], 16) % 2 == 1 for a, b, d in zip(n.w, n.l, n.day.astype(str))], bool)
    new = pd.DataFrame({
        "tour": n.tour, "level": n.level, "source": src, "src_list": src, "n_sources": 1, "winner_conflict": False,
        "file": n.file, "tourney_id": n.tourney_id, "mtid": n.tour + "|" + n.tourney_id, "tourney_name": n.tourney_name, "surface": n.surface,
        "tdate": n.tdate, "day": n.day, "known": n.day + pd.Timedelta(days=1), "date_kind": "MATCH", "year": n.tdate.dt.year, "round": n["round"],
        "best_of": n.best_of, "tb_at": n.tb_at, "status": n.status, "complete": n.complete, "pa": np.where(flip, n.l, n.w),
        "pb": np.where(flip, n.w, n.l), "name_a": np.where(flip, n.l_disp, n.w_disp), "name_b": np.where(flip, n.w_disp, n.l_disp),
        "ga": np.where(flip, n.gl, n.gw), "gb": np.where(flip, n.gw, n.gl), "a_won": (~flip).astype(int), "nsets": n.nsets, "n_tb": n.n_tb,
        "sets_str": n.sets_str, "indoor": n.indoor_fs.fillna(0.0), "exact_day": n.day.dt.strftime("%Y-%m-%d"), "exact_src": src,
        "new_row": True, "src_new": src})
    new["row_id"] = NEW_ID1 + np.arange(len(new)) + (int(t.row_id.max()) - NEW_ID1 + 1 if t.row_id.max() >= NEW_ID1 else 0)
    for c in t.columns:
        if c not in new:
            new[c] = np.nan if t[c].dtype.kind == "f" else ""
    out = pd.concat([t, new[t.columns].astype({c: t[c].dtype for c in ("best_of", "tb_at", "nsets", "n_tb", "ga", "gb", "a_won")})], ignore_index=True)
    return out, dict(why, added=len(new)), pd.DataFrame(over, columns=["level", "status_new", "status_held", "scores", "held_source", "event_id", "row_id"])
