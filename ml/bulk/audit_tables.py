"""Build private v30.1 supplements from checked receipts. No prospective use."""

import hashlib
import json
import re
from datetime import date as calendar_date
from urllib.parse import parse_qs, urlparse

import pandas as pd
from lxml import html

from ml.bulk import derived as D
from ml.bulk.audit_capture import RAW, ROOT, J, K, calendar

OUT = ROOT / "tables"
REPORT = D.ROOT / "research/audit_2026_12_16"
START, END = "2011-12-16", "2026-12-15"


def body(meta):
    b = meta.get("_body") or (RAW / meta["sha256"]).read_bytes()
    if len(b) != meta["bytes"] or hashlib.sha256(b).hexdigest() != meta["sha256"]:
        raise ValueError(meta["url"])
    return b


def doc(meta):
    return html.fromstring(body(meta), parser=html.HTMLParser(encoding="utf-8"))


def words(e):
    return " ".join(e.text_content().split())


def kbl(cache):
    for url in calendar():
        r = cache[url]
        for x in json.loads(body(r)):
            if (
                x["seasonGrade"] != 1
                or x["gameCode"] not in ("01", "03", "04")
                or x["isEnded"] != 1
            ):
                continue
            date = calendar_date.fromisoformat(x["gameDate"]).isoformat()
            if not START <= date <= END:
                continue
            # The AEDT day closes at 22:00 KST. Missing or malformed
            # provider end times cannot establish last-day eligibility.
            end = str(x.get("gameEnd"))
            if date == END and (
                not re.fullmatch(r"[0-2][0-9][0-5][0-9]", end)
                or not "0000" < end < "2200"
            ):
                continue
            if x["scoreH"] == x["scoreA"]:
                continue
            yield {
                "competition": "Basketball/KBL",
                "season": x["seasonName1"],
                "game_id": x["gmkey"],
                "date": date,
                "phase": x["seasonCategoryName"],
                "home_team": x["tnameH"],
                "away_team": x["tnameA"],
                "home_team_id": x["tcodeH"],
                "away_team_id": x["tcodeA"],
                "home_pts": x["scoreH"],
                "away_pts": x["scoreA"],
                "time_local": x["gameStart"],
                "venue": x.get("stadiumname"),
                "source": "KBL",
                "source_url": url,
                "source_sha256": r["sha256"],
            }


def japan_b(cache):
    for url, r in cache.items():
        if "www.bleague.jp/schedule/" not in url:
            continue
        page = doc(r)
        q = parse_qs(urlparse(url).query)
        one = q["tab"] == ["2"]
        y, m = int(q["year"][0]), int(q["mon"][0])
        if not all(
            page.xpath(f'//select[@name="{k}"]/option[@selected and @value="{v}"]')
            for k, v in (("year", y), ("mon", f"{m:02d}"), ("event", 7 if one else 2))
        ):
            continue
        days = page.xpath('//div[contains(@class,"is-current")]//a/@data-day')
        if len(set(days)) != 1:
            continue
        date = f"{y + (m < 7)}-{m:02d}-{days[0]}"
        if not START <= date < END:
            continue
        for li in page.xpath(f'//ul[@id="schedule-b{2 if one else 1}"]/li[@id]'):
            if not any(
                ("FINAL" in words(z) or "\u8a66\u5408\u7d42\u4e86" in words(z))
                for z in li.find_class("info-scorestate")
            ):
                continue
            names = list(map(words, li.find_class("team-name")))
            h, a = [words(li.find_class(k + "-score")[0]) for k in ("home", "away")]
            if len(names) != 2 or not h.isdigit() or not a.isdigit() or h == a:
                continue
            yield {
                "competition": "Basketball/"
                + (
                    "B.LEAGUE ONE"
                    if one
                    else "B.LEAGUE PREMIER"
                    if y == 2026
                    else "B1 League"
                ),
                "season": f"{y}-{str(y + 1)[2:]}",
                "game_id": "BJ" + li.get("id"),
                "date": date,
                "home_team": names[0],
                "away_team": names[1],
                "home_pts": int(h),
                "away_pts": int(a),
                "source": "B.LEAGUE",
                "source_url": url,
                "source_sha256": r["sha256"],
            }


def j1(cache, xi):
    for y in range(2012, 2027):
        url = J.format(y)
        r = cache[url]
        for a in doc(r).xpath('//a[contains(@href,"SFMS02")]'):
            t = list(map(words, a.xpath("ancestor::tr[1]/td")))
            if not re.fullmatch(r"\d+-\d+", t[6]):
                continue
            date = calendar_date.fromisoformat(
                "20" + t[3][:8].replace("/", "-")
            ).isoformat()
            if not START <= date < END:
                continue
            h, v = map(int, t[6].split("-"))
            gid = "JL" + a.get("href").split("=")[-1]
            row = {
                "match_id": gid,
                "competition": "Soccer/J1 League",
                "season": t[0],
                "round": t[2],
                "date": date,
                "kickoff_local": t[4],
                "kickoff_tz": "Asia/Tokyo",
                "home": t[5],
                "away": t[7],
                "ft_home": h,
                "ft_away": v,
                "status": "PLAYED",
                "venue": t[8],
                "attendance": t[9].replace(",", ""),
                "source": "J.League",
                "source_url": url,
                "source_sha256": r["sha256"],
            }
            card = cache.get("https://data.j-league.or.jp" + a.get("href"))
            if card:
                page = doc(card)
                score = list(map(words, page.xpath("(//table)[1]//td")))
                if (
                    len(score) == 3
                    and score[0] == str(h)
                    and score[2] == str(v)
                    and date.replace("-", "/") in words(page)
                ):
                    halves = re.findall(r"\d+", score[1])
                    if len(halves) == 4:
                        p, q, b, c = map(int, halves)
                        if p + b == h and q + c == v:
                            row.update(ht_home=p, ht_away=q, goals_source=card["url"])
                            ck = page.xpath('//dl[dt[normalize-space(.)="CK"]]/dd')
                            if len(ck) == 2 and all(
                                words(side).isdigit() for side in ck
                            ):
                                row.update(
                                    corners_home=int(words(ck[0])),
                                    corners_away=int(words(ck[1])),
                                )
                    teams = page.xpath('//table[.//td[@class="position"]]')
                    for side, team in zip(("home", "away"), teams[:2]):
                        players = team.xpath('.//tr[td[@class="position"]]')
                        if len(players) == 11:
                            for tr in players:
                                pos, num, name, *_ = map(words, tr.xpath("td"))
                                xi.append(
                                    {
                                        "match_id": gid,
                                        "date": date,
                                        "competition": row["competition"],
                                        "season": t[0],
                                        "team": row[side],
                                        "position": pos,
                                        "number": num,
                                        "player": name,
                                        "source_url": card["url"],
                                    }
                                )
            yield row


def boxes(cache, games):
    teams, players = [], []
    fields = {
        "pts": "score",
        "fg2m": "fg",
        "fg2a": "fgA",
        "fg3m": "threep",
        "fg3a": "threepA",
        "fgm": "fgt",
        "fga": "fgtA",
        "ftm": "ft",
        "fta": "ftA",
        "oreb": "offr",
        "dreb": "defr",
        "tov": "to",
        "ast": "ast",
        "stl": "stl",
        "blk": "bs",
    }
    for g in games:
        sides = {
            g["home_team_id"]: ("home", "away"),
            g["away_team_id"]: ("away", "home"),
        }
        for kind, out in (("team-record", teams), ("player-stat", players)):
            url = K + g["game_id"] + "/" + kind
            if url not in cache:
                continue
            block = []
            for x in json.loads(body(cache[url])):
                who = x.get("player", x)
                if who["tcode"] not in sides:
                    break
                side, opp = sides[who["tcode"]]
                stats = x["records"]
                rec = {k: g[k] for k in ("game_id", "competition", "season", "date")}
                rec.update({k: stats.get(v) for k, v in fields.items()})
                rec.update(
                    team=g[side + "_team"],
                    opponent=g[opp + "_team"],
                    opp_pts=g[opp + "_pts"],
                    minutes=stats["playMin"] + stats["playSec"] / 60,
                    source_url=url,
                )
                if kind == "player-stat":
                    rec.update(
                        player=who["pname"],
                        player_id=who["pcode"],
                        starter=x.get("startFlag"),
                    )
                block.append(rec)
            else:
                if all(
                    sum(z["pts"] for z in block if z["team"] == g[s + "_team"])
                    == g[s + "_pts"]
                    for s in ("home", "away")
                ):
                    out.extend(block)
    return pd.DataFrame(teams), pd.DataFrame(players)


def save(df, name):
    path = OUT / (name + ".csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    df.to_csv(temp, index=False)
    temp.replace(path)
    print(name, len(df), flush=True)


def receipt(path):
    r = json.loads(path.read_bytes())
    if hashlib.sha256(r["url"].encode()).hexdigest() != path.stem:
        raise ValueError(f"Receipt URL mismatch: {path.name}")
    return r


def build():
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(8) as pool:
        cache = {r["url"]: r for r in pool.map(receipt, sorted(ROOT.glob("*.json")))}
    save(pd.DataFrame(cache.values()), "RECEIPTS")
    from functools import lru_cache

    @lru_cache(maxsize=128)
    def cached_raw(sha):
        return (RAW / sha).read_bytes()

    def prefetch(r):
        r["_body"] = cached_raw(r["sha256"])

    small = [
        r
        for r in cache.values()
        if r["bytes"] < 1000000
        and (
            "/schedule/" in r["url"] or "/SFMS02/" in r["url"] or "/match/" in r["url"]
        )
    ]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(prefetch, small))
    xi = []
    korea = list(kbl(cache))
    games = pd.DataFrame(korea + list(japan_b(cache)))
    assert (
        games.groupby("game_id")[
            ["date", "competition", "home_team", "away_team", "home_pts", "away_pts"]
        ]
        .nunique()
        .max()
        .max()
        == 1
    )
    games = games.drop_duplicates("game_id")
    soccer = pd.DataFrame(j1(cache, xi))
    summaries = []
    for sport, d, key in [
        ("basketball", games, "game_id"),
        ("soccer", soccer, "match_id"),
    ]:
        cfg = D.SPORTS[sport]
        assert d[key].is_unique and d.date.between(START, END).all()
        cols = list(
            pd.read_csv(D.BULK / sport / "v30.1" / cfg["file"], nrows=0).columns
        )
        if sport == "soccer":
            cols += ["corners_home", "corners_away"]
        d = d.sort_values(["competition", "date", key])
        save(
            d.reindex(columns=list(dict.fromkeys(cols + ["source_sha256"]))),
            sport + "/" + cfg["file"][:-4],
        )
        summaries.append(
            d.groupby(["competition", "season"])
            .date.agg(["min", "max", "size"])
            .reset_index()
        )
        f = pd.DataFrame(
            {
                "competition": d.competition,
                "season": d.season,
                "game_id": d[key],
                "date": pd.to_datetime(d.date).dt.date,
                "home": d[cfg["h"]],
                "away": d[cfg["a"]],
                "hs": d[cfg["hs"]],
                "as_": d[cfg["as_"]],
                "neutral": False,
            }
        )
        f["final_home"], f["final_away"] = f.hs, f.as_
        features = D.features(f, cfg)
        assert len(features) == 2 * len(d)
        save(features, "derived/" + sport.upper() + "_TEAM_GAME_FEATURES")
    save(pd.DataFrame(xi), "soccer/STARTING_XI")
    t, p = boxes(cache, korea)
    save(t, "basketball/TEAM_GAME_STATS")
    save(p, "basketball/PLAYER_GAME_STATS")
    t = D.team_box(t)
    save(t, "derived/BASKETBALL_TEAM_GAME")
    save(D.player_box(p[p.minutes > 0].copy(), t), "derived/BASKETBALL_PLAYER_GAME")
    pd.concat(summaries).to_csv(REPORT / "supplement.csv", index=False)
    (OUT / "SHA256.json").write_text(
        json.dumps(
            {
                p.relative_to(OUT).as_posix(): hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
                for p in sorted(OUT.rglob("*.csv"))
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    build()
