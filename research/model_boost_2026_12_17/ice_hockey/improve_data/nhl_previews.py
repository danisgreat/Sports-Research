#!/usr/bin/env python3
"""Announced/projected NHL starting goalies, scratches and injuries WITH publication timestamps (improve round, 18 Dec 2026).

Source (original, free, public): NHL.com "projected lineups" game-preview articles, e.g.
  https://www.nhl.com/news/colorado-avalanche-montreal-canadiens-game-preview-january-15        (2023-24, 2024-25 slugs)
  https://www.nhl.com/news/anaheim-ducks-calgary-flames-game-preview-october-10-2026            (2025-26 onward slugs)
www.nhl.com/robots.txt: "User-agent: * Allow: /" with no content signal (checked 18 Dec 2026). Not used: dailyfaceoff.com
(Cloudflare 403 on robots.txt and on pages for a plain client: a block, not got round), forge-dapi.d3.nhle.com and
api-web.nhle.com (content signal ai-train=no). Plain curl user agent, at most one request per second, cached raw HTML (private).

Each article is published on game day, usually 15:00-19:00 UTC, i.e. hours before puck drop. It lists, per team, the
projected forward lines, defence pairs, the two goalies (projected starter FIRST), "Scratched:" and "Injured:", and a
"Status report" paragraph ("X will start", "X is expected to start"). datePublished and dateModified come from the
page's JSON-LD. TIMING RULE used downstream: a row is pre-game usable only if dateModified < puck drop (ts from the
results table); rows modified after puck drop are kept but flagged (pre_game_ok = 0).

Outputs (private): ~/sports_private_data/model_boost_2026_12_17/ice_hockey/improve_data/
  raw/nhl_previews/<slug>.html, tables/nhl_previews.csv (one row per game and team), tables/nhl_previews_receipts.csv
Usage: python3 nhl_previews.py fetch [start_date] [end_date] | fetch_playoffs | parse
"""
import datetime as dt, hashlib, html, json, os, re, subprocess, sys, time, zoneinfo
import pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
OUT = os.path.join(PRIV, "improve_data")
RAW = os.path.join(OUT, "raw", "nhl_previews")
TAB = os.path.join(OUT, "tables")
NY = zoneinfo.ZoneInfo("America/New_York")
BASE = "https://www.nhl.com/news/"
# table name -> NHL.com slug name(s) by season start year
SLUG_SPECIAL = {"Utah Mammoth": {2024: "utah-hockey-club"}, "St. Louis Blues": None, "Montreal Canadiens": None}


def slug_name(team, season):
    sp = SLUG_SPECIAL.get(team)
    if sp and season in sp:
        return sp[season]
    return re.sub(r"[^a-z0-9]+", "-", team.lower().replace(".", "")).strip("-")


def season_of(d):
    return d.year if d.month >= 8 else d.year - 1


def candidates(r):
    ld = dt.datetime.fromtimestamp(int(r.ts), NY)
    s = season_of(ld)
    a, h = slug_name(r.away, s), slug_name(r.home, s)
    md = f"{ld.strftime('%B').lower()}-{ld.day}"
    yr = f"{md}-{ld.year}"
    first = [f"{a}-{h}-game-preview-{yr}", f"{a}-{h}-game-preview-{md}"]
    if s <= 2024:
        first = first[::-1]
    return first, ld


def fetch_one(slug):
    p = os.path.join(RAW, slug + ".html")
    if os.path.exists(p):
        return "cached"
    r = subprocess.run(["curl", "-s", "-m", "40", "-o", p + ".tmp", "-w", "%{http_code}", BASE + slug],
                       capture_output=True, text=True)
    code = r.stdout.strip()
    time.sleep(0.8)  # with ~0.4-0.6 s per request: under 1 request per second
    if code == "200" and os.path.getsize(p + ".tmp") > 5000:
        os.replace(p + ".tmp", p)
        with open(os.path.join(TAB, "nhl_previews_receipts.csv"), "a") as f:
            f.write(f"{slug},{BASE + slug},{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')},"
                    f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}\n")
        return "200"
    if os.path.exists(p + ".tmp"):
        os.remove(p + ".tmp")
    return code


def pub_dates(s):
    dp = re.search(r'"datePublished"\s*:\s*"([^"]+)"', s)
    dm = re.search(r'"dateModified"\s*:\s*"([^"]+)"', s)
    return (dp.group(1) if dp else None), (dm.group(1) if dm else None)


def cmd_fetch(start="2023-10-01", end="2026-12-17"):
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(TAB, exist_ok=True)
    g = pd.read_csv(os.path.join(PRIV, "tables", "games.csv"), low_memory=False)
    g = g[(g.comp == "NHL") & (g.date >= start) & (g.date <= end)].sort_values("ts")
    lp = os.path.join(TAB, "nhl_previews_fetchlog.csv")
    log = open(lp, "a")
    done = set()
    if os.path.getsize(lp) > 0:
        done = set(pd.read_csv(lp, header=None)[0].astype(str))
    for r in g.itertuples():
        key = f"{r.date}|{r.home}|{r.away}"
        if key in done:
            continue
        cands, ld = candidates(r)
        hit = ""
        for c in cands:
            code = fetch_one(c)
            if code in ("200", "cached"):
                s = open(os.path.join(RAW, c + ".html"), encoding="utf-8", errors="replace").read()
                dp, _ = pub_dates(s)
                if dp:
                    pdt = dt.datetime.fromisoformat(dp.replace("Z", "+00:00"))
                    gdt = dt.datetime.fromtimestamp(int(r.ts), dt.timezone.utc)
                    if -4 <= (pdt - gdt).total_seconds() / 86400 <= 0.5:
                        hit = c
                        break
        log.write(f'"{key}",{hit}\n')
        log.flush()


def cmd_fetch_playoffs():
    """Second pass for playoff games missed by the regular slugs: NHL.com titles them
    '<away>-<home>-game-<n>-preview' (2024), '...-game-<n>-preview-<month>-<day>' (2025) or with '-<year>' (2026),
    n = game number in the series."""
    g = pd.read_csv(os.path.join(PRIV, "tables", "games.csv"), low_memory=False)
    g = g[(g.comp == "NHL") & (g.stage == "PLAYOFF") & (g.date >= "2023-10-01")].sort_values("ts").copy()
    g["season"] = g.date.map(lambda d: int(d[:4]) - (d[5:7] < "08"))
    g["pair"] = [" v ".join(sorted([h, a])) for h, a in zip(g.home, g.away)]
    g["gno"] = g.groupby(["season", "pair"]).cumcount() + 1
    lp = os.path.join(TAB, "nhl_previews_fetchlog.csv")
    fl = pd.read_csv(lp, header=None, names=["key", "slug"]).drop_duplicates("key", keep="last")
    miss = set(fl[fl.slug.isna()].key)
    log = open(lp, "a")
    for r in g.itertuples():
        key = f"{r.date}|{r.home}|{r.away}"
        if key not in miss:
            continue
        ld = dt.datetime.fromtimestamp(int(r.ts), NY)
        a, h = slug_name(r.away, r.season), slug_name(r.home, r.season)
        hit = ""
        md = f"{ld.strftime('%B').lower()}-{ld.day}"
        for c in (f"{a}-{h}-game-{r.gno}-preview", f"{a}-{h}-game-{r.gno}-preview-{md}",
                  f"{a}-{h}-game-{r.gno}-preview-{md}-{ld.year}"):
            code = fetch_one(c)
            if code in ("200", "cached"):
                s_ = open(os.path.join(RAW, c + ".html"), encoding="utf-8", errors="replace").read()
                dp, _ = pub_dates(s_)
                if dp:
                    pdt = dt.datetime.fromisoformat(dp.replace("Z", "+00:00"))
                    gdt = dt.datetime.fromtimestamp(int(r.ts), dt.timezone.utc)
                    if -4 <= (pdt - gdt).total_seconds() / 86400 <= 0.5:
                        hit = c
                        break
        log.write(f'"{key}",{hit}\n')
        log.flush()


def block_lines(txt):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", txt, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    return [l.strip() for l in t.split("\n") if l.strip()]


def parse_team_block(lines, i0):
    """lines after '<Team> projected lineup' until the next team block or 'Status report'. Skater lines contain '--';
    the goalies are the LAST two single-name lines before 'Scratched:' (NHL.com lists the projected starter first;
    an extra single line before them is a 7th defenceman / 13th forward)."""
    sk, singles, scr, inj, mode = [], [], "", "", "lines"
    for l in lines[i0 + 1:]:
        if re.search(r"projected lineup$|^Status report|^Latest News", l, re.I):
            break
        if l.lower().startswith("scratched:"):
            mode = "scr"; scr = l.split(":", 1)[1].strip(); continue
        if l.lower().startswith("injured:"):
            mode = "inj"; inj = l.split(":", 1)[1].strip(); continue
        if mode == "scr":
            scr = (scr + " " + l).strip(); continue
        if mode == "inj":
            inj = (inj + " " + l).strip(); continue
        if "--" in l or "—" in l:
            sk.append(l)
        elif len(l.split()) <= 4 and len(sk) >= 3:
            singles.append(l)
    return sk, singles[-2:], scr, inj


def cmd_parse():
    g = pd.read_csv(os.path.join(PRIV, "tables", "games.csv"), low_memory=False)
    g = g[g.comp == "NHL"]
    gi = g.set_index(g.date + "|" + g.home + "|" + g.away)
    fl = pd.read_csv(os.path.join(TAB, "nhl_previews_fetchlog.csv"), header=None, names=["key", "slug"]).drop_duplicates("key", keep="last")
    rows = []
    for k, slug in fl.itertuples(index=False):
        if not isinstance(slug, str) or not slug:
            continue
        r = gi.loc[k]
        if isinstance(r, pd.DataFrame):
            r = r.iloc[0]
        s = open(os.path.join(RAW, slug + ".html"), encoding="utf-8", errors="replace").read()
        dp, dm = pub_dates(s)
        L = block_lines(s)
        status = ""
        for i, l in enumerate(L):
            if l.lower().startswith("status report"):
                status = " ".join(L[i + 1:i + 6])
                status = status.split("Latest News")[0]
                break
        heads = [i for i, l in enumerate(L) if re.search(r"projected lineup$", l, re.I) and len(l.split()) <= 6]
        gdt = dt.datetime.fromtimestamp(int(r.ts), dt.timezone.utc)
        pdm = dt.datetime.fromisoformat(dm.replace("Z", "+00:00")) if dm else None
        pdp = dt.datetime.fromisoformat(dp.replace("Z", "+00:00")) if dp else None
        for j, i in enumerate(heads[:2]):
            sk, gk, scr, inj = parse_team_block(L, i)
            side = "away" if j == 0 else "home"
            rows.append(dict(date=r.date, ts=int(r.ts), home=r.home, away=r.away, side=side,
                             team=r.away if side == "away" else r.home, nick=L[i].rsplit(" projected", 1)[0],
                             proj_starter=gk[0] if gk else "", proj_backup=gk[1] if len(gk) > 1 else "",
                             n_skater_lines=len(sk), scratched=scr, injured=inj,
                             published_utc=dp, modified_utc=dm,
                             hours_before_pub=round((gdt - pdp).total_seconds() / 3600, 2) if pdp else None,
                             hours_before_mod=round((gdt - pdm).total_seconds() / 3600, 2) if pdm else None,
                             pre_game_ok=int(pdm is not None and pdm < gdt), status_report=status[:1500], slug=slug))
    d = pd.DataFrame(rows)
    d.to_csv(os.path.join(TAB, "nhl_previews.csv"), index=False)
    print("rows", len(d), "games", d.slug.nunique() if len(d) else 0, "fetched keys", len(fl), "hits", fl.slug.notna().sum())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "parse"
    if cmd == "fetch":
        cmd_fetch(*sys.argv[2:4])
    elif cmd == "fetch_playoffs":
        cmd_fetch_playoffs()
    else:
        cmd_parse()
