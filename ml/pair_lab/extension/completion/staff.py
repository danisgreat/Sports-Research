"""Use only exact game IDs and dated gamebooks. Preserve conflicting identities."""

import re
from pathlib import Path

import pandas as pd
import pymupdf

from . import BASE, cached, download, save
from .assignments import CODES, FIELD, base_data


def book(raw, record, url, extended=True):
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        p = doc[0]
        text = p.get_text()
        if not re.search(
            r"\b"
            + pd.Timestamp(record.gameday)
            .strftime("%m/%d/%Y")
            .replace("/0", "/")
            .lstrip("0")
            + r"\b",
            text,
        ):
            return []
        if not all(
            n.lower() in text.lower() for n in [record.away_name, record.home_name]
        ):
            return []
        parts = [
            (s["bbox"][0], s["bbox"][1], s["bbox"][2], s["text"].strip())
            for b in p.get_text("dict")["blocks"]
            for line in b.get("lines", [])
            for s in line["spans"]
            if s["text"].strip()
        ]
        rows = []
        for _, y, x, tag in parts:
            code = CODES.get(tag.lower().rstrip(":").replace(" ", "_"))
            if not code or not tag.endswith(":"):
                continue
            nxt = [
                name for l, t, _, name in parts if 0 <= l - x < 18 and abs(t - y) < 2
            ]
            if len(nxt) != 1:
                continue
            m = re.fullmatch(r"([A-Za-z.' -]+), ([A-Za-z.' -]+) \((\d*)\)", nxt[0])
            if not m and not extended:
                continue
            if not m:
                m = re.fullmatch(r"([A-Za-z.' -]+), ([A-Za-z.' -]+)\((\d+)\)", nxt[0])
            if not m and nxt[0] == "Coleman, Walt VI":
                rows.append(
                    {
                        "game_id": record.game_id,
                        "off_pos": code,
                        "name": "Walt Coleman VI",
                        "number": "",
                        "source": url + "#page=1",
                        "note": "Suffix as printed. Do not merge with other IDs.",
                    }
                )
                continue
            if not m:
                if re.fullmatch(r"[A-Z][a-zA-Z.'-]+ [A-Z][a-zA-Z.'-]+", nxt[0]):
                    rows.append(
                        {
                            "game_id": record.game_id,
                            "off_pos": code,
                            "name": nxt[0],
                            "number": "",
                            "source": url + "#page=1",
                        }
                    )
                continue
            rows.append(
                {
                    "game_id": record.game_id,
                    "off_pos": code,
                    "name": m[2].strip() + " " + m[1].strip(),
                    "number": m[3],
                    "source": url + "#page=1",
                }
            )
        found = {r["off_pos"]: r["name"] for r in rows}
        if len(found) != len(rows) or found.get("R") != record.referee:
            return []
        return rows


def link_reports(g, h):
    g = g.copy()
    g["week"] = g.apply(
        lambda x: {"WC": "post1", "DIV": "post2", "CON": "post3", "SB": "post4"}.get(
            x.game_type, "reg" + str(x.week)
        ),
        axis=1,
    )
    a = pd.concat(
        [
            g[
                [
                    "game_id",
                    "season",
                    "week",
                    "gameday",
                    side + "_team",
                    opp + "_team",
                    side + "_coach",
                ]
            ].rename(
                columns={
                    side + "_team": "team",
                    opp + "_team": "opponent",
                    side + "_coach": "coach",
                }
            )
            for side, opp in [("home", "away"), ("away", "home")]
        ],
        ignore_index=True,
    )
    h = h.copy()
    for k in ("team", "opponent"):
        h[k] = h[k].replace({"JAC": "JAX", "LAR": "LA"})
    v = h.merge(
        a, how="left", on=["season", "week", "team", "opponent"], validate="m:1"
    )
    return a, v


def crews(g, off, official):
    if official.duplicated(["game_id", "off_pos"]).any():
        raise ValueError("ambiguous gamebook assignment")
    raw = off.merge(
        official[["game_id", "off_pos", "name"]].rename(
            columns={"name": "gamebook_name"}
        ),
        how="left",
        on=["game_id", "off_pos"],
        validate="m:1",
    )
    raw["multiple"] = raw.duplicated(["game_id", "off_pos"], keep=False)
    chosen = pd.concat(
        [
            raw[~raw.multiple & raw.gamebook_name.isna()][
                ["game_id", "off_pos", "name", "source", "official_id"]
            ],
            official,
        ],
        ignore_index=True,
    )
    chosen = chosen.merge(
        g[["game_id", "gameday", "home_team", "away_team", "year"]],
        on="game_id",
        validate="m:1",
    )
    if chosen.duplicated(["game_id", "off_pos"]).any():
        raise ValueError("duplicate assignment")
    keep = chosen[chosen.off_pos.isin(FIELD)]
    count = keep.groupby("game_id").off_pos.nunique()
    audit = g[
        ["game_id", "gameday", "home_team", "away_team", "year", "referee"]
    ].copy()
    audit["roles"] = audit.game_id.map(count).fillna(0).astype(int)
    audit["book"] = audit.game_id.isin(official.game_id)
    audit["open_roles"] = audit.game_id.map(
        keep.groupby("game_id").off_pos.agg(
            lambda vs: " ".join(sorted(FIELD - set(vs)))
        )
    )
    refs = chosen[chosen.off_pos == "R"].set_index("game_id").name
    if not (audit.game_id.map(refs) == audit.referee).all():
        raise ValueError("referee discrepancy")
    return raw, chosen, audit


def main():
    g, off = base_data()
    links = pd.read_csv(Path(__file__).with_name("gamebooks.csv"))
    download(links.url)
    rows = []
    for q in g.merge(links, on="game_id", validate="1:1").itertuples():
        raw = cached(q.url)
        if raw and raw.startswith(b"%PDF"):
            rows.extend(book(raw, q, q.url, extended=False))
    official = pd.DataFrame(rows)
    raw, chosen, audit = crews(g, off, official)
    print(
        "gamebooks",
        official.game_id.nunique(),
        "roles",
        len(chosen),
        audit.roles.value_counts().to_dict(),
    )
    a, v = link_reports(g, pd.read_csv(BASE.parent / "nfl_reports.csv.gz"))
    print(
        "weekly reports",
        v.game_id.count(),
        len(v),
        "timestamped",
        v.publication_time.count(),
    )
    a = a.sort_values(["team", "gameday"])
    a["previous"] = a.groupby("team").coach.shift()
    a["change"] = a.previous.notna() & a.previous.ne(a.coach)
    save("nfl_role_evidence", raw, True)
    save("nfl_assignments", chosen, True)
    save("weekly_availability", v, True)
    save("nfl_roles_open", audit[audit.roles != 7])
    save("nfl_coach_changes", a[a.change])
    save(
        "nfl_calendar",
        audit.groupby("year")
        .agg(
            games=("game_id", "size"),
            roles=("roles", "sum"),
            seven_positions=("roles", lambda s: (s == 7).sum()),
            gamebooks=("book", "sum"),
        )
        .reset_index(),
    )


if __name__ == "__main__":
    main()
