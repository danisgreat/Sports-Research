#!/usr/bin/env python3
"""Compare first-pass rows (soccer_leagues, read-only) with the second-pass original-source rows by date + teams + score.
Writes crosscheck.csv and conflicts.csv. Deterministic. Run after normalize.py: python3 -I crosscheck.py
Nothing in the first-pass folders is changed."""
import csv, os, re, collections, datetime, unicodedata, difflib

HERE = os.path.dirname(os.path.abspath(__file__))
P1 = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues/matches.csv")
P2 = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues_r2/matches.csv")
ORIG = ("espn", "rsssf", "wiki")
FP_TYPE = {}
with open(os.path.join(HERE, "..", "soccer_leagues", "sources.csv"), newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        FP_TYPE[r["source_id"]] = r["source_type"]


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = [t for t in s.split() if t not in ("fc", "cf", "sc", "ac", "fk", "if", "bk", "ff", "cd", "ca", "club", "de",
                                               "al", "the", "sk", "nk", "afc", "cs", "as", "us", "fotball", "football")]
    return " ".join(toks) or s.strip()


def d(s):
    return datetime.date.fromisoformat(s)


def load(path):
    out = collections.defaultdict(list)
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["_d"] = d(r["date"])
            r["_s"] = (int(r["home_score"]), int(r["away_score"]))
            out[(r["scope"], r["source_id"])].append(r)
    return out


def build_map(A, B):
    """votes for (name in A -> name in B) from rows with the same score within one day"""
    idx = collections.defaultdict(list)
    for b in B:
        for k in (-1, 0, 1):
            idx[(b["_d"] + datetime.timedelta(days=k), b["_s"])].append(b)
    votes = collections.defaultdict(collections.Counter)
    for a in A:
        for b in idx.get((a["_d"], a["_s"]), ()):
            votes[a["home"]][b["home"]] += 1
            votes[a["away"]][b["away"]] += 1
    bn = sorted(set(x for b in B for x in (b["home"], b["away"])))
    bnorm = collections.defaultdict(set)
    for x in bn:
        bnorm[norm(x)].add(x)
    m = {}
    for a in sorted(set(x for r in A for x in (r["home"], r["away"]))):
        got = set()
        tot = sum(votes[a].values())
        for b, n in votes[a].items():
            if (n >= 3 and n >= 0.1 * tot) or (len(A) < 100 and n == tot):
                got.add(b)
        got |= bnorm.get(norm(a), set())
        if not got:
            c = difflib.get_close_matches(norm(a), list(bnorm), n=1, cutoff=0.88)
            if c and votes[a] and any(b in votes[a] for b in bnorm[c[0]]):
                got |= bnorm[c[0]]
        m[a] = got
    return m


def compare(scope, sa, A, sb, B, third):
    years = set(r["date"][:4] for r in A) & set(r["date"][:4] for r in B)
    A = [r for r in A if r["date"][:4] in years]
    B = [r for r in B if r["date"][:4] in years]
    if not A or not B:
        return None, []
    m = build_map(A, B)
    by_pair = collections.defaultdict(list)
    for b in B:
        by_pair[(b["home"], b["away"])].append(b)
    agree = off1 = 0
    conf, unm, nf = [], 0, 0
    for a in A:
        hs, as_ = m.get(a["home"]), m.get(a["away"])
        if not hs or not as_:
            unm += 1
            continue
        same = [b for h in hs for w in as_ for b in by_pair.get((h, w), ())]
        near = [b for b in same if abs((b["_d"] - a["_d"]).days) <= 1]
        if near:
            ok = [b for b in near if b["_s"] == a["_s"]]
            if ok:
                agree += 1
                off1 += 1 if all(b["_d"] != a["_d"] for b in ok) else 0
            else:
                b = near[0]
                typ = "SCORE_ENDPOINT_DIFFERS" if a["endpoint"].split(";")[0] != b["endpoint"].split(";")[0] else "SCORE"
                conf.append((typ, a, b))
            continue
        swap = [b for h in hs for w in as_ for b in by_pair.get((w, h), ()) if abs((b["_d"] - a["_d"]).days) <= 1]
        if swap:
            b = swap[0]
            conf.append(("HOME_AWAY_SWAPPED" if b["_s"] == a["_s"][::-1] else "HOME_AWAY_SWAPPED_AND_SCORE", a, b))
            continue
        far = [b for b in same if b["_s"] == a["_s"] and abs((b["_d"] - a["_d"]).days) <= 10]
        if far:
            conf.append(("DATE", a, sorted(far, key=lambda b: abs((b["_d"] - a["_d"]).days))[0]))
            continue
        nf += 1
    out = []
    for typ, a, b in conf:
        res = "UNRESOLVED_BOTH_KEPT"
        notes = []
        for sc, (C, mc) in sorted(third.items()):
            if sc == sa:
                continue
            for c in C:
                if b["home"] in mc.get(c["home"], ()) and b["away"] in mc.get(c["away"], ()) and abs((c["_d"] - b["_d"]).days) <= 10:
                    if typ == "DATE":
                        side = "original" if abs((c["_d"] - b["_d"]).days) <= 1 else ("first_pass" if abs((c["_d"] - a["_d"]).days) <= 1 else None)
                    elif abs((c["_d"] - b["_d"]).days) <= 1:
                        side = "original" if c["_s"] == b["_s"] else ("first_pass" if c["_s"] == a["_s"] else None)
                    else:
                        side = None
                    if side:
                        notes.append(f"{sc} agrees with {side}")
                    break
        if notes:
            res = "THIRD_SOURCE: " + "; ".join(sorted(set(notes))) + " (no row changed)"
        out.append([scope, typ, sa, a["date"], a["home"], a["away"], f"{a['_s'][0]}-{a['_s'][1]}", a["endpoint"],
                    sb, b["date"], b["home"], b["away"], f"{b['_s'][0]}-{b['_s'][1]}", b["endpoint"], res])
    summ = [scope, sa, sb, agree + len(conf), agree, len(conf), FP_TYPE.get(sa, "second_pass"), len(A), len(B),
            ",".join(sorted(years)), off1, unm, nf,
            ";".join(f"{k}={v}" for k, v in sorted(collections.Counter(c[0] for c in conf).items()))]
    return summ, out


def main():
    fp, r2 = load(P1), load(P2)
    scopes = sorted(set(k[0] for k in r2))
    summary, conflicts = [], []
    for scope in scopes:
        for sb in ORIG:
            B = r2.get((scope, sb))
            if not B:
                continue
            firsts = {k[1]: v for k, v in fp.items() if k[0] == scope}
            others = {k[1]: v for k, v in r2.items() if k[0] == scope and k[1] != sb and k[1] > sb}
            allA = dict(firsts); allA.update({"r2:" + k: v for k, v in others.items()})
            third = {s: (rows, build_map(rows, B)) for s, rows in allA.items()}
            for sa in sorted(allA):
                summ, conf = compare(scope, sa, allA[sa], sb, B, third)
                if summ:
                    summary.append(summ); conflicts += conf
    with open(os.path.join(HERE, "crosscheck.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["scope", "first_pass_source", "original_source", "compared", "agree", "disagree", "first_pass_source_type",
                    "first_pass_rows_in_shared_years", "original_rows_in_shared_years", "shared_years",
                    "agree_with_date_off_by_1", "first_pass_rows_team_not_matched", "first_pass_rows_not_found_in_original",
                    "disagreement_types"])
        w.writerows(summary)
    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["scope", "conflict_type", "source_a", "date_a", "home_a", "away_a", "score_a", "endpoint_a",
                    "source_b", "date_b", "home_b", "away_b", "score_b", "endpoint_b", "resolution"])
        w.writerows(conflicts)
    tot = collections.Counter()
    for s in summary:
        t = s[6]
        tot[(t, "compared")] += s[3]; tot[(t, "agree")] += s[4]; tot[(t, "disagree")] += s[5]
    print(dict(tot)); print("conflict lines", len(conflicts))


if __name__ == "__main__":
    main()
