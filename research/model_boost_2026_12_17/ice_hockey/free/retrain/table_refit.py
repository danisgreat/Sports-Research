"""The completed training table: the table before the gap fill, the rows of the gap fill, the corrections, and the marks that say which rows the ratings read. No price is read.

python table_refit.py BEFORE_DIR GAP_FILL_DIR OUTDIR     writes training_table.csv.gz, dropped_rows.csv, after_cutoff.csv.gz

Column use:  "rated" = read by the refit; anything else = the reason why the row only sits in the data file.
Bounded rows (date_from and date_to filled): the day was not printed. They sit on date_to, move ratings only after that day, and are never scored or calibrated on (engine.py).
Cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z, the rule of table.py."""
import datetime as dt, html, re, sys, unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
import table as L

COLS = L.COLS + "date_from date_to proof use terms_note read_at_utc".split()
NAMES = {"PWHL": "PWHL Women", "EIHL": "UK Elite League", "Auroraliiga": "Auroraliiga Women"}               # the product's league names
PLAYOFF_ONLY = ("OHL", "WHL", "QMJHL", "USHL", "ECHL", "MHL", "SPHL", "UK Elite League", "Mestis", "Auroraliiga Women", "Italy IHL", "Slovakia 1. Liga")
ONE_PAGE = "on one page only; the page's own winner field agrees with the score and the home side"
SAME_CLUB = {("Champions Hockey League", "Mountfield"): "Králové"}                                           # Mountfield HK is the club of Hradec Králové
ONE = "one page (its winner field agrees with score and home side)"


def day(s):
    return pd.to_datetime(s).map(lambda t: t.toordinal()) - 719163


def correct(d, fixes, new):
    """held_rows_to_correct.csv, one action per row; every row must find exactly one game. new: the gap fill's rows, so that a corrected game is not held twice."""
    d, gone = d.copy(), []
    for r in fixes.itertuples():
        i = d.index[(d.comp == r.comp) & (d.date == r.held_date) & (d.home == r.home) & (d.away == r.away) & (d.final_h == r.held_h) & (d.final_a == r.held_a)]
        if len(i) != 1:
            raise ValueError((len(i), r.comp, r.held_date, r.home, r.away))
        i = i[0]
        if r.action == "CHANGE_DATE":
            d.loc[i, ["date", "source_url", "proof"]] = r.right_date, r.source_url, f"date corrected from {r.held_date} ({r.source})"
        elif r.action == "CHANGE_SCORE":
            h, a = int(r.right_h), int(r.right_a)
            d.loc[i, ["final_h", "final_a", "decided"]] = h, a, r.right_decided
            d.loc[i, ["reg_h", "reg_a"]] = (h, a) if r.right_decided == "REG" else (min(h, a),) * 2
            d.loc[i, ["source_url", "proof"]] = r.source_url, f"score corrected from {r.held_h}:{r.held_a} ({r.source})"
        elif r.action == "CHANGE_CLUB":
            h, a = re.search(r"really (.+?) - (.+) \d+:\d+", r.why).groups()
            if ((new.comp == r.comp) & (new.date == r.held_date) & (new.home == h) & (new.away == a) & (new.final_h == r.held_h) & (new.final_a == r.held_a)).sum() == 1:
                gone.append((i, f"wrong club: really {h} - {a}, which the gap fill holds from {r.source}"))
            else:
                d.loc[i, ["home", "away", "proof"]] = h, a, f"club corrected from {r.home} - {r.away} ({r.source})"
        elif r.action == "DROP":
            gone.append((i, r.why))
        elif r.action != "KEEP":
            raise ValueError(r.action)
    out = d.loc[[i for i, _ in gone]].assign(why=[w for _, w in gone])
    return d.drop(index=out.index), out


def nhl(d, raw):
    """NHL games of 2026-27 whose score eishockey.info confirms: score, ending, start and source from that page; expected goals and shot attempts (MoneyPuck) stay."""
    R = []
    for p in sorted(Path(raw).glob("ei155_*")):
        a, b = p.stem[6:].split("_")
        url = f"https://www.eishockey.info/eishockey/WebApp?cmd=displaygamesofperiod&ligaId=155&from={a}&to={b}"
        read = dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", p.read_bytes().decode("cp1252", "replace"), re.S):
            c = [re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", x))).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            t = re.search(r"(\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)", c[0]) if len(c) >= 4 else None
            m = re.match(r"(\d+):(\d+)\s*(n\.V\.|n\.P\.)?\s*(?:\(([^)]*)\))?", c[2]) if t else None
            if m:
                per = [tuple(map(int, x)) for x in re.findall(r"(\d+):(\d+)", m[4] or "")][:3]
                ts = dt.datetime(int(t[3]), int(t[2]), int(t[1]), int(t[4]), int(t[5]), tzinfo=ZoneInfo("Europe/Berlin")).timestamp()
                R.append((ts, c[1], c[3], int(m[1]), int(m[2]), {None: "REG", "n.V.": "OT", "n.P.": "SO"}[m[3]], sum(x[0] for x in per) if len(per) == 3 else None, sum(x[1] for x in per) if len(per) == 3 else None, url, read))
    e = pd.DataFrame(R, columns="ts home away fh fa dec rh ra url read".split()).drop_duplicates(["ts", "home", "away"])
    held = d[(d.comp == "NHL") & (d.date >= "2026-09-20") & (d.source != "eishockey.info")]
    fold = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(".", "")
    near = lambda page, club: page == "Las Vegas" and club.startswith("Vegas ") or fold(club).startswith(fold(page)) or fold(page) in fold(club)
    left, n, odd, moved = set(held.index), 0, [], 0
    for r in e.itertuples():
        q = [i for i in left if abs(held.ts[i] - r.ts) <= 4 * 3600 and near(r.home, held.home[i]) and near(r.away, held.away[i])]
        if len(q) > 1:
            q = [i for i in q if (held.final_h[i], held.final_a[i], held.decided[i]) == (r.fh, r.fa, r.dec)][:1]
        if not q:
            continue
        i = q[0]
        if (held.final_h[i], held.final_a[i], held.decided[i]) != (r.fh, r.fa, r.dec) or (r.rh is not None and r.rh == r.rh and (r.rh, r.ra) != (held.reg_h[i], held.reg_a[i])):
            odd.append((held.date[i], held.home[i], held.away[i], held.final_h[i], held.final_a[i], held.decided[i], r.fh, r.fa, r.dec, r.rh, r.ra)); continue
        left.discard(i); n += 1
        same = int(r.ts // 86400) == held.day[i]
        moved += r.ts != held.ts[i]
        d.loc[i, ["source", "source_url", "read_at_utc", "terms_note"]] = "eishockey.info" + (" (score); MoneyPuck (expected goals, shot attempts)" if held.xg_h[i] == held.xg_h[i] else ""), r.url, r.read, "robots.txt open; terms reserve its articles, set no limit on results; facts only"
        if same:
            d.loc[i, "ts"] = r.ts
    print(f"NHL 2026-27: {n} of {len(held)} held games now rest on eishockey.info ({moved} with another start minute); not confirmed {len(left)}: {[tuple(held.loc[i, ['date', 'home', 'away', 'final_h', 'final_a', 'source']]) for i in left]}; different {odd}")
    return d


def replace(d, r):
    """Rows held from closed sites that a permitted source gives with the same clubs, side, score and ending: that source takes over (gap_fill/work/repl/replace.py)."""
    at = {k: i for i, k in d.loc[d.source.str.contains("(?i)flashscore"), ["comp", "date", "home", "away", "final_h", "final_a", "decided"]].apply(tuple, axis=1).items()}
    n = 0
    for x in r.itertuples():
        i = at.pop((x.comp, x.date, x.home, x.away, x.final_h, x.final_a, x.decided))
        d.loc[i, ["source", "source_url", "read_at_utc", "terms_note"]] = x.source, x.source_url, x.read_at_utc, x.terms_note
        if x.source_ts == x.source_ts and int(x.source_ts // 86400) == d.day[i]:
            d.loc[i, "ts"] = x.source_ts
        n += 1
    print("held rows of a closed site now resting on a permitted source:", n, r.groupby(["comp", "source"]).size().to_dict())
    return d


def main(before, gap, out):
    before, gap, out = Path(before), Path(gap), Path(out)
    rd = lambda p: pd.read_csv(p, low_memory=False)
    old = rd(before / "training_table.csv.gz"); old["proof"] = np.nan
    for c in COLS:
        if c not in old:
            old[c] = pd.Series(np.nan, old.index, dtype=object)
    old = old.astype({c: object for c in ("source_url", "proof")})
    new = rd(gap / "new_rows.csv.gz")
    old, gone = correct(old, rd(gap / "held_rows_to_correct.csv"), new)
    old = replace(nhl(old, gap / "raw"), rd(gap / "replaced_held_rows.csv.gz"))
    bound, un = rd(gap / "bounded_rows.csv.gz"), rd(gap / "unproven.csv.gz")
    un = un[un.reason.str.startswith(ONE_PAGE)].assign(proof=ONE)
    bound = bound.assign(date=bound.date_to, proof="day not printed: between date_from and date_to")
    new = new.assign(date_from=np.nan, date_to=np.nan)
    by = new.source == "pressball.by"
    new.loc[by, "terms_note"] = "robots.txt allows these pages; the site's agreement page gives 404, so no terms could be read; facts only"
    print("rows taken: new", len(new), "| one page", len(un), "| bounded", len(bound), "| pressball.by", int(by.sum()))
    add = pd.concat([new, un, bound], ignore_index=True)
    add["comp"] = add.comp.replace(NAMES)
    for (c, a), b in SAME_CLUB.items():
        for z in ("home", "away"):
            add.loc[(add.comp == c) & (add[z] == a), z] = b
    # club keys: does a new row's club carry on an existing history?
    have = {c: set(x.home) | set(x.away) for c, x in old.groupby("comp")}
    print("\nclubs of the new rows that already had a history, by league")
    for c, x in add.groupby("comp"):
        t = set(x.home) | set(x.away)
        if c in have:
            print(f"  {c:26s} {len(t & have[c]):3d} of {len(t):3d}; without: {', '.join(sorted(t - have[c]))}")
        else:
            print(f"  {c:26s} new league, {len(t)} clubs")
    d = pd.concat([old, add], ignore_index=True)
    d["day"] = np.where(d.comp.isin(L.N.old.params()["mix"]), d.day, day(d.date))
    d["day"] = np.where(d.date_to.notna() | d.day.isna(), day(d.date), d.day).astype(int)
    odd = (d.reg_h > d.final_h) | (d.reg_a > d.final_a)
    gone = pd.concat([gone, d[odd].assign(why="the period scores on the page do not add up to the final score; no second source")])
    d = d[~odd]
    d["use"] = np.where(d.comp.isin(PLAYOFF_ONLY), "not rated: play-off games only, no regular seasons", np.where(d.reg_h.isna() | d.reg_a.isna(), "not rated: score after 60 minutes unknown", "rated"))
    ok = L.finished(d.ts, d.date)
    if not ok.all():
        raise ValueError(("rows after the cutoff", int((~ok).sum())))
    dated = d[d.date_to.isna()]
    first = dated.comp.isin(L.N.old.params()["mix"])
    twice = dated[dated.duplicated(["comp", "date", "home", "away"], keep=False) & ~first]
    print("\nsame league, date, home and away twice (added leagues):", len(twice)); print(twice[["comp", "date", "home", "away", "final_h", "final_a", "source"]].to_string() if len(twice) else "")
    twin = dated[dated.duplicated(["comp", "date", "home", "away", "final_h", "final_a"], keep=False) & first]
    print("the same in the first 17 leagues, same score:", len(twin))
    d = d[COLS].sort_values(["day", "comp", "home", "away"], kind="stable")
    out.mkdir(parents=True, exist_ok=True)
    d.to_csv(out / "training_table.csv.gz", index=False, compression=dict(method="gzip", mtime=0))
    gone[[*L.COLS, "why"]].to_csv(out / "dropped_rows.csv", index=False)
    (out / "after_cutoff.csv.gz").write_bytes((before / "after_cutoff.csv.gz").read_bytes())
    print("\ntable", len(d), "rows,", d.comp.nunique(), "leagues,", d.date.min(), "to", d.date.max(), "| dropped", len(gone), "|", d.use.value_counts().to_dict(), "| bounded and rated", int((d.date_to.notna() & (d.use == "rated")).sum()))
    print(d.groupby("source").size().sort_values(ascending=False).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
