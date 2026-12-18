#!/usr/bin/env python3
"""Named team selections ("TEAMS:" articles) with publication timestamps, AFL and AFLW (research only, 18 Dec 2026).

    python3 fetch_selections.py fetch [first_year]   # afl.com.au content API: articles that reference each match
    python3 fetch_selections.py parse                # -> tables/selection_articles.csv, tables/selection_changes.csv

Source: aflapi.afl.com.au/content/afl/text/EN/?references=AFL_MATCH:<id> (public, no key; afl.com.au robots allows all;
aflapi has no robots file). The AFL's own lineup feed (api.afl.com.au/cfs/.../matchRoster) needs a token: NOT used.
Each "TEAMS:" / "AFLW TEAMS:" article is the club selections published on the evening teams are named (Wednesday/Thursday
about 6:20 pm AEST for AFL), with per game "In:" and "Out:" lists (with reasons: omitted, injury, managed, suspension ...).
"Final teams"/"late changes" live articles (published about 60-90 minutes before the bounce) are kept separately.
Raw responses are stored gzip-compressed (they carry the full page template) with a receipt line each.
"""
from __future__ import annotations

import glob
import gzip
import html
import json
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PRIV0, RAW, TAB, Refused, get  # noqa: E402

RAWC = os.path.join(RAW, "aflcontent")
API = "https://aflapi.afl.com.au/content/afl/text/EN/"


def matches(first_year: int = 2020) -> pd.DataFrame:
    rows = []
    for f in glob.glob(os.path.join(PRIV0, "raw", "aflapi", "matches_*.json")):
        comp = "AFL" if os.path.basename(f).startswith("matches_1_") else "AFLW"
        for m in json.load(open(f))["matches"]:
            t = m.get("utcStartTime") or ""
            if t[:4].isdigit() and int(t[:4]) >= first_year and m.get("status") == "CONCLUDED":
                rows.append(dict(comp=comp, match_id=m["id"], provider=m["providerId"], start_utc=t,
                                 home=m["home"]["team"]["name"], away=m["away"]["team"]["name"],
                                 venue=m["venue"]["name"], round=m["round"]["roundNumber"]))
    return pd.DataFrame(rows).sort_values("start_utc").reset_index(drop=True)


def _slim(c: dict) -> dict:
    keep = ("id", "title", "date", "publishFrom", "lastModified", "references", "metadata", "canonicalUrl", "tags")
    out = {k: c.get(k) for k in keep}
    out["text"] = body_text(c.get("body") or "")
    return out


def body_text(b: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", b, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</h\d>|</li>|</div>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


def fetch(first_year: int = 2020):
    ms = matches(first_year)
    print("matches", len(ms), ms.groupby("comp").size().to_dict(), flush=True)
    os.makedirs(RAWC, exist_ok=True)
    ms = ms.iloc[::-1].reset_index(drop=True)   # newest first: the test years matter most
    # a club-selections article covers every game of its day(s) and references them all: skip matches already covered
    covered: set = set()

    def cover(slim_j):
        for c in slim_j["content"]:
            if article_kind(c.get("title") or "") == "teams":
                covered.update(r["id"] for r in (c.get("references") or []) if r.get("type") == "AFL_MATCH")

    for f in glob.glob(os.path.join(RAWC, "match_*.json.gz")):
        cover(json.load(gzip.open(f, "rt")))
    skipped = 0
    for i, r in ms.iterrows():
        path = os.path.join(RAWC, f"match_{r.match_id}.json.gz")
        if os.path.exists(path):
            continue
        if int(r.match_id) in covered:
            skipped += 1
            continue
        url = f"{API}?pageSize=60&references=AFL_MATCH:{r.match_id}"
        try:
            body = get(url, path + ".tmp", gap=1.2, refresh=True)
        except Refused as exc:
            print("STOP:", exc, flush=True)
            return
        except Exception as exc:  # noqa: BLE001
            print("failed", r.match_id, exc, flush=True)
            continue
        j = json.loads(body)
        slim = dict(match_id=int(r.match_id), url=url, n=len(j.get("content", [])),
                    content=[_slim(c) for c in j.get("content", [])])
        with gzip.open(path, "wt") as fh:
            json.dump(slim, fh)
        os.remove(path + ".tmp")
        cover(slim)
        if i % 50 == 0:
            print(i, r.start_utc[:10], r.comp, "skipped(covered)", skipped, flush=True)
    print("fetch complete; skipped as covered:", skipped)


# ----------------------------------------------------------------------------------------------- parse
TEAMS_RX = re.compile(r"^(AFLW\s+)?((GRAND|PRELIMINARY|QUALIFYING|ELIMINATION|SEMI)[ -]?FINAL\s+|FINALS\s+)?TEAMS\b", re.I)
# 18 Dec (resumed run): titles also start 'FRIDAY TEAMS:', 'SATURDAY AFLW TEAMS:', 'SEASON OPENER TEAMS:', 'GATHER ROUND TEAMS:'
TEAMS_RX2 = re.compile(r"^(?:[A-Z0-9'’.&-]+\s+){0,4}TEAMS\b")
LATE_RX = re.compile(r"final teams|late change|late out|late in|late mail|follow (it|them|all the action) live", re.I)


def article_kind(title: str) -> str | None:
    """'teams' = the club selections article (named-team night); 'late' = final teams / late changes before the bounce."""
    if TEAMS_RX.match(title) or TEAMS_RX2.match(title):
        return "teams"
    if LATE_RX.search(title):
        return "late"
    return None
GAME_RX = re.compile(r"^(?P<h>[A-Z][\w .'’-]+?) v (?P<a>[A-Z][\w .'’-]+?)(?: at |, )(?P<v>[^,\n]+), (?P<t>\d{1,2}(?:[.:]\d{2})?\s*[ap]m)\s*(?P<tz>[A-Z]{3,5})?",
                     re.M)


def parse_blocks(text: str) -> list[dict]:
    """Per game: heading 'Home v Away at Venue, 7.30pm AEST' followed by TEAM / In: / Out: lines for each side."""
    out = []
    heads = list(GAME_RX.finditer(text))
    for k, m in enumerate(heads):
        seg = text[m.end(): heads[k + 1].start() if k + 1 < len(heads) else len(text)]
        lines = [x.strip() for x in seg.split("\n") if x.strip()]
        sides, cur = [], None
        for ln in lines:
            if re.fullmatch(r"[A-Z][A-Z .'’-]{2,40}", ln) and not ln.startswith(("IN", "OUT")):
                cur = dict(team_label=ln, ins="", outs="", extra="")
                sides.append(cur)
                if len(sides) > 2:
                    break
                continue
            if cur is None:
                continue
            pm = POS_RX.match(ln)
            if pm:
                names = NAME_RX.findall(pm.group(2))
                if pm.group(1).lower().startswith("emerg"):
                    cur["emerg"] = cur.get("emerg", []) + names
                else:
                    cur["named"] = cur.get("named", []) + names
                continue
            mm = re.match(r"^(In|Out|New|Medical sub|Sub|Emergencies|Last week's sub|Unused sub)\s*:\s*(.*)$", ln, re.I)
            if mm:
                key = mm.group(1).lower()
                val = mm.group(2).strip()
                if key == "in":
                    cur["ins"] = val
                elif key == "out":
                    cur["outs"] = val
                else:
                    cur["extra"] += f"{key}={val};"
            elif cur and cur.get("_last") in ("in", "out"):
                pass
        if len(sides) >= 2:
            out.append(dict(h=m.group("h").strip(), a=m.group("a").strip(), venue=m.group("v").strip(),
                            time=m.group("t"), tz=m.group("tz") or "", sides=sides[:2]))
    return out


POS_RX = re.compile(r"^(B|HB|C|HF|F|Foll|Fol|R|I/C|Int|Interchange|Emerg|Emergencies)\s*:\s*(.*)$")
NAME_RX = re.compile(r"([A-Z][A-Za-z]{0,2}\.\s?[A-Z][\w'’]*(?:[ -][A-Z][\w'’]+)?)")


LATE_WORDS = re.compile(r"\b(replaced by|replaces|late out|late in|withdrawn|comes in for|come in for|has been omitted|"
                        r"has been added|ruled out)\b", re.I)


def late_counts(text: str):
    """Late-change live articles without In/Out blocks: per game heading, 0 if 'NO LATE CHANGES', else a count of
    change phrases (at least 1 when a 'LATE CHANGE(S)' header is present). Approximate (free text)."""
    heads = list(GAME_RX.finditer(text))
    for k, m in enumerate(heads):
        seg = text[m.end(): heads[k + 1].start() if k + 1 < len(heads) else len(text)]
        up = seg.upper()
        if "NO LATE CHANGES" in up:
            yield m, 0
            continue
        n = len(LATE_WORDS.findall(seg))
        if "LATE CHANGE" in up or "LATE OUT" in up:
            n = max(n, 1)
        if n or "UNCHANGED" in up:
            yield m, n


def split_players(s: str) -> list[tuple[str, str]]:
    """'H.Morrison (omitted), C.Dear (omitted)' -> [('H.Morrison','omitted'), ...]; 'Nil'/'None' -> []."""
    s = s.strip().rstrip(".")
    if not s or s.lower() in ("nil", "none", "-", "n/a"):
        return []
    parts, depth, buf = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    parts.append(buf)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        m = re.match(r"^(.*?)\s*\((.*)\)\s*$", p)
        out.append((m.group(1).strip(), m.group(2).strip().lower()) if m else (p, ""))
    return out


def reason_class(r: str) -> str:
    r = r.lower()
    if not r:
        return "none"
    if "omit" in r or "dropped" in r:
        return "omitted"
    if "manage" in r or "rested" in r:
        return "managed"
    if "suspen" in r or "ban" in r:
        return "suspension"
    if "sub" in r:
        return "sub"
    if any(w in r for w in ("personal", "bereave", "birth", "illness", "ill", "covid", "protocol")):
        return "other"
    return "injury"


def parse():
    rows_art, rows_chg = [], []
    seen = set()
    ms = matches(2015)
    comp_of = dict(zip(ms.match_id.astype(int), ms.comp))
    for f in sorted(glob.glob(os.path.join(RAWC, "match_*.json.gz"))):
        j = json.load(gzip.open(f, "rt"))
        for c in j["content"]:
            title = c.get("title") or ""
            kind = article_kind(title)
            if kind is None or c["id"] in seen:
                continue
            seen.add(c["id"])
            refs = [r["id"] for r in (c.get("references") or []) if r.get("type") == "AFL_MATCH"]
            blocks = parse_blocks(c.get("text") or "")
            rows_art.append(dict(article_id=c["id"], kind=kind, title=title, published_utc=c.get("date"),
                                 last_modified_ms=c.get("lastModified"), n_match_refs=len(refs), n_blocks=len(blocks),
                                 url=c.get("canonicalUrl") or f"https://www.afl.com.au/news/{c['id']}",
                                 aflw=int("AFLW" in title.upper() or any(comp_of.get(int(x)) == "AFLW" for x in refs)),
                                 match_refs="|".join(map(str, refs))))
            for b in blocks:
                for side_i, s in enumerate(b["sides"]):
                    ins, outs = split_players(s["ins"]), split_players(s["outs"])
                    rows_chg.append(dict(article_id=c["id"], kind=kind, published_utc=c.get("date"), head_home=b["h"],
                                         head_away=b["a"], head_venue=b["venue"], head_time=b["time"], head_tz=b["tz"],
                                         side=("home" if side_i == 0 else "away"), team_label=s["team_label"],
                                         ins="; ".join(p for p, _ in ins), outs="; ".join(f"{p} ({r})" if r else p for p, r in outs),
                                         n_in=len(ins), n_out=len(outs),
                                         n_out_injury=sum(reason_class(r) == "injury" for _, r in outs),
                                         n_out_omitted=sum(reason_class(r) == "omitted" for _, r in outs),
                                         n_out_managed=sum(reason_class(r) == "managed" for _, r in outs),
                                         n_out_suspension=sum(reason_class(r) == "suspension" for _, r in outs),
                                         extra=s["extra"], match_refs="|".join(map(str, refs)),
                                         named="; ".join(s.get("named", [])), n_named=len(s.get("named", [])),
                                         emerg="; ".join(s.get("emerg", []))))
            if kind == "late" and not blocks:
                for g, cnt in late_counts(c.get("text") or ""):
                    rows_chg.append(dict(article_id=c["id"], kind=kind, published_utc=c.get("date"), head_home=g.group("h"),
                                         head_away=g.group("a"), head_venue=g.group("v"), head_time=g.group("t"),
                                         head_tz=g.group("tz") or "", side="both", team_label="", ins="", outs="",
                                         n_in=cnt, n_out=cnt, n_out_injury=0, n_out_omitted=0, n_out_managed=0,
                                         n_out_suspension=0, extra="late_text_count", match_refs="|".join(map(str, refs))))
    a = pd.DataFrame(rows_art)
    ch = pd.DataFrame(rows_chg)
    os.makedirs(TAB, exist_ok=True)
    a.to_csv(os.path.join(TAB, "selection_articles.csv"), index=False)
    ch.to_csv(os.path.join(TAB, "selection_changes_raw.csv"), index=False)
    print("articles", len(a), a.kind.value_counts().to_dict() if len(a) else {}, "game-side rows", len(ch))
    return a, ch


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 2020)
    else:
        parse()
