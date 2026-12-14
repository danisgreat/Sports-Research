import json
import re
import unicodedata
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..recovery.build import row
from . import YEARS, cached
from .japan import fixture


def txt(el):
    return " ".join(el.get_text(" ", strip=True).split()) if el else ""


def cells(tr):
    return [txt(t) for t in tr.find_all(["td", "th"], recursive=False)]


def dump(seq):
    return json.dumps(seq, ensure_ascii=False, separators=(",", ":")) if seq else ""


def norm(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", s.lower())
        if not unicodedata.combining(c)
    )


def parse_date(s, y=None):
    for months in [
        "january february march april may june july august september october november december",
        "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre",
        "januar februar marz april mai juni juli august september oktober november dezember",
        "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre",
    ]:
        m = re.search(
            r"\b(\d{1,2})\.?(?:\s*er)?\s+("
            + months.replace(" ", "|")
            + r")\b(?:,?\s+(20\d\d))?",
            norm(s),
        )
        if m and (m[3] or y):
            try:
                return date(int(m[3] or y), months.split().index(m[2]) + 1, int(m[1]))
            except ValueError:
                return


def japan_info(raw, dt, a, b, x, y, extended=False):
    s = BeautifulSoup(raw, "html.parser")
    status = txt(s.select_one(".game_info .status"))
    if status not in (
        {"試合終了", "後半終了"} if extended else {"試合終了"}
    ) or dt.strftime("%Y/%m/%d") not in txt(s.select_one(".game_info .info")):
        return
    halves = []
    for side, team, score in [("home", a, x), ("away", b, y)]:
        vs = [txt(v) for v in s.select(".game_info ." + side + ".score")]
        actual = txt(s.select_one(".game_info ." + side + ".team"))
        if not vs or vs[0] != str(score):
            return
        if actual != team and not (
            extended
            and unicodedata.normalize("NFKC", actual)
            == unicodedata.normalize("NFKC", team)
        ):
            return
        if (
            len(vs) == 3
            and all(p.isdecimal() for p in vs)
            and sum(map(int, vs[1:])) == score
        ):
            halves.append(list(map(int, vs[1:])))
    info = dict(t for tr in s.select("div.information tr") if len(t := cells(tr)) == 2)
    roster = []
    tables = s.select("table.starting")
    if len(tables) == 4:
        for i, t in enumerate(tables):
            for tr in t.select("tr"):
                c = cells(tr)
                if len(c) >= 2 and c[-2].isdigit() and c[-1]:
                    roster.append(
                        [i // 2, "reserve" if i % 2 else "starter", int(c[-2]), c[-1]]
                    )
    events = []
    last = (0, 0)
    ok = True
    for tr in s.select("table.timeline tr"):
        pair = [txt(v) for v in tr.select(".scores .score")]
        if len(pair) != 2 or not all(p.isdigit() for p in pair):
            continue
        pair = tuple(map(int, pair))
        diff = tuple(n - m for n, m in zip(pair, last))
        ok &= min(diff) == 0 and max(diff) in (0, 2, 3, 5, 7)
        events.append(
            [
                txt(tr.select_one(".time")),
                *pair,
                [
                    [v.get("class", []), txt(v)]
                    for v in tr.select("td")
                    if len(v.get("class", [])) > 1
                ],
            ]
        )
        last = pair
    return {
        "local_time": info.get("Kick off"),
        "weather": info.get("天候"),
        "surface": info.get("グランド状態"),
        "officials": dump(
            {k: info[k] for k in ("レフリー", "アシスタントレフリー") if info.get(k)}
        ),
        "lineup": dump(roster),
        "event": dump(events),
        "scoring_log_ok": bool(events and ok and last == (x, y)),
        "periods": dump(list(zip(*halves))) if len(halves) == 2 else "",
    }


def top_league():
    for dt, stage, a, b, x, y, venue, url, ref, tr in fixture(True):
        if dt.year not in YEARS:
            continue
        phase = next(
            (
                k
                for s, k in [
                    ("オールスター", "all_star"),
                    ("プレシーズン", "preseason"),
                    ("入替戦", "promotion"),
                    ("カップ", "cup"),
                    ("プレーオフ", "playoff"),
                    ("日本選手権", "championship"),
                    ("リーグ戦", "regular"),
                ]
                if s in stage
            ),
            "unclassified",
        )
        if "DREAM MATCH" in stage:
            phase = "exhibition"
        if "順位決定" in stage or "ワイルドカード" in stage:
            phase = "playoff"
        if stage in ("セカンドステージ", "トップリーグ2020"):
            phase = "regular"
        crowd = re.search(r"観客数[：: ]*([\d,]+)人", txt(tr))
        report = next(
            (
                urljoin(url, p["href"])
                for p in tr.select("a[href]")
                if txt(p) == "レポート"
            ),
            "",
        )
        blob = cached(ref)
        context = japan_info(blob, dt, a, b, x, y) if blob else None
        yield row(
            "Rugby union",
            9,
            "Top League",
            dt,
            a,
            b,
            x,
            y,
            feed="top_league",
            source=url,
            reference=ref,
            stage=stage,
            phase=phase,
            venue=venue,
            report_link=report,
            crowd=int(crowd[1].replace(",", "")) if crowd else None,
            detail_match=context is not None,
            **(context or {}),
        )


def treize(raw, name, y):
    k = 10 if name == "Elite 1" else 19
    for table in BeautifulSoup(raw, "html.parser").select("table"):
        day = None
        for tr in table.select("tr"):
            c = cells(tr)
            if len(c) == 1:
                day = parse_date(c[0])
                if day and day.year not in (y, y + 1):
                    day = None
            if not day or len(c) != 3:
                continue
            m = re.fullmatch(r"(\d+) *[–-] *(\d+)(?: Détails)?", c[1])
            if m:
                link = tr.select_one("a[href]")
                yield row(
                    "Rugby league",
                    k,
                    name,
                    day,
                    c[0],
                    c[2],
                    int(m[1]),
                    int(m[2]),
                    reference=link["href"] if link else "",
                )


def cleanup(s):
    return re.sub(r"\((?:\d+ *)?BP\)|\[\s*\d+\s*\]", "", s).strip()


def union_games(raw, k, y):
    s = BeautifulSoup(raw, "html.parser")
    league = {
        9: "Top League",
        12: "RFU Championship",
        16: "Premier 15s",
        14: "SLAR",
        17: "Rugby Europe Championship",
        19: "Italian Top10",
    }[k]
    for game in s.select("div.vevent"):
        day = parse_date(txt(game))
        if not day or day.year not in (y, y + 1):
            continue
        for tr in game.select("tr"):
            c = cells(tr)
            if len(c) != 3:
                continue
            m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", c[1])
            if not m:
                continue
            tail = txt(game.select("tr")[-1])
            ref = re.search(r"Referee: (.+)", tail)
            crowd = re.search(r"Attendance: ([\d,]+)", tail)
            yield row(
                "Rugby union",
                k,
                league,
                day,
                cleanup(c[0]),
                cleanup(c[2]),
                int(m[1]),
                int(m[2]),
                venue=txt(game.select_one(".location")),
                officials=ref[1] if ref else None,
                crowd=int(crowd[1].replace(",", "")) if crowd else None,
                report_link=dump([a["href"] for a in game.select("a.external[href]")]),
            )
            break
    if k not in (9, 14, 17, 19):
        return
    for tr in s.select("tr"):
        c = cells(tr)
        if len(c) < 6 or c[0]:
            continue
        day = parse_date(c[1])
        if k == 14 and re.fullmatch(r"\d{1,2} (?:Mar|Apr|May)", c[1]):
            day = date(
                y, {"Mar": 3, "Apr": 4, "May": 5}[c[1][-3:]], int(c[1].split()[0])
            )
        m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", c[3])
        if day and day.year in (y, y + 1) and m:
            yield row(
                "Rugby union",
                k,
                league,
                day,
                cleanup(c[2]),
                cleanup(c[4]),
                int(m[1]),
                int(m[2]),
                venue=c[5],
            )
