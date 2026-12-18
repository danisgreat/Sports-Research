"""Parser for en.wikipedia.org season pages (football box templates only). Used by normalize.py.
Only boxes that show an ISO date, two team names and a numeric score are read. Result matrices (no dates) are ignored."""
import glob, html, os, re

SCOPES = [(r"_K_League_1$", "Soccer/K League 1"), (r"Liga_MX_Femenil_season$", "Soccer/Liga MX Femenil"),
          (r"MLS_Next_Pro_season$", "Soccer/MLS NEXT Pro"), (r"Uzbekistan_Pro_League$", "Soccer/Uzbekistan Pro Liga"),
          (r"Serie_A_de_M.xico_season$", "Soccer/Mexico Liga Premier Serie A")]
OTHER = re.compile(r"promotion|relegation play|camp.{1,2}n de campe|super ?cup|supercopa|friendl|pre-?season|serie b|"
                   r"final de ascenso|all-star|^play-off$", re.I)
PO = re.compile(r"play-?off|liguilla|final|semi|quarter|reclass|round of|knockout|cup", re.I)


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).replace("\xa0", " ").strip()


MONTHS = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}


def tdate(s):
    """explicit textual date -> ISO, e.g. '24 September 2023' or 'September 24, 2023'; '' if not a full date"""
    s = txt(s)
    m = re.search(r"\b(\d{1,2}) ([A-Z][a-z]+) (\d{4})\b", s)
    if m and m.group(2) in MONTHS:
        return "%04d-%02d-%02d" % (int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r"\b([A-Z][a-z]+) (\d{1,2}), (\d{4})\b", s)
    if m and m.group(1) in MONTHS:
        return "%04d-%02d-%02d" % (int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    return ""


def boxes(t):
    """yield (pos, date, home, score_text, away, chunk)"""
    for m in re.finditer(r'itemtype="http://schema.org/SportsEvent"', t):
        ch = t[m.end(): m.end() + 60000]
        nxt = re.search(r'itemtype="http://schema.org/SportsEvent"|<h[234][ >]', ch)
        ch = ch[: nxt.start()] if nxt else ch
        d = re.search(r'class="bday[^"]*">(\d{4}-\d{2}-\d{2})<', ch)
        h = re.search(r'<th class="fhome"[^>]*>(.*?)</th>', ch, re.S)
        s = re.search(r'<th class="fscore"[^>]*>(.*?)</th>', ch, re.S)
        a = re.search(r'<th class="faway"[^>]*>(.*?)</th>', ch, re.S)
        fd = re.search(r'<div class="fdate">(.*?)</div>', ch, re.S)
        if h and s and a:
            yield m.start(), d.group(1) if d else (tdate(fd.group(1)) if fd else ""), txt(h.group(1)), txt(s.group(1)), txt(a.group(1)), ch
    for m in re.finditer(r'<table[^>]*class="mw-collapsible[^"]*vevent[^"]*"', t):
        ch = t[m.end(): m.end() + 60000]
        nxt = re.search(r"</table>", ch)
        ch = ch[: nxt.start()] if nxt else ch
        row = re.split(r"</tr>", ch)[0]
        d = re.search(r'class="bday[^"]*">(\d{4}-\d{2}-\d{2})<', row)
        teams = re.findall(r'<span class="fn org">(.*?)</span>\s*</td>', row, re.S)
        s = re.search(r'text-align:center"[^>]*>(.*?)</td>', row, re.S)
        td = re.search(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(teams) == 2 and s:
            yield m.start(), d.group(1) if d else (tdate(td.group(1)) if td else ""), txt(teams[0]), txt(s.group(1)), txt(teams[1]), ch


def run(RAW, admit, excluded, undated):
    for fn in sorted(glob.glob(os.path.join(RAW, "wiki", "*.html"))):
        key = os.path.basename(fn)[:-5]
        scope = next((sc for pat, sc in SCOPES if re.search(pat, key)), None)
        if not scope:
            continue
        t = open(fn, encoding="utf-8").read()
        heads = [(m.start(), int(m.group(1)), txt(m.group(2))) for m in re.finditer(r"<h([234])[^>]*>(.*?)</h\1>", t, re.S)]
        season = re.match(r"^(\d{4}(?:–\d{2})?)", key).group(1).replace("–", "/")
        for pos, date, home, sc, away, ch in sorted(boxes(t)):
            path = {}
            for hp, lvl, ht in heads:
                if hp > pos:
                    break
                path[lvl] = ht
                for deeper in [l for l in path if l > lvl]:
                    del path[deeper]
            label = " > ".join(path[l] for l in sorted(path))
            ref = f"wiki:{key} | {label}"
            m = re.match(r"^(\d{1,2})\s*[–-]\s*(\d{1,2})\b(.*)$", sc)
            rec = [scope, "Soccer", season, date, home, away, m.group(1) if m else "", m.group(2) if m else "", "", "",
                   "", "wiki", ref]
            if not m:
                continue  # fixture not played / no numeric score
            if OTHER.search(re.sub(r"Liguilla de Ascenso \(Promotion Playoffs\)", "Liguilla de Ascenso", label)):
                excluded.append(rec + ["OTHER_COMPETITION_ON_SEASON_PAGE"]); continue
            if re.search(r"awarded|walkover|w/o|abandon|annul|forfeit", sc + " " + txt(ch)[:0], re.I):
                excluded.append(rec + ["AWARDED_OR_ABANDONED_OR_VOID"]); continue
            if not date and scope == "Soccer/MLS NEXT Pro" and re.match(r"^\d{4}_", key):
                # box shows day and month only; the page is one calendar-year season, the year is the page's season year
                fd = re.search(r'<div class="fdate">(.*?)</div>', ch, re.S)
                md = re.search(r"\b([A-Z][a-z]+) (\d{1,2})\b", txt(fd.group(1))) if fd else None
                if md and md.group(1) in MONTHS:
                    date = "%s-%02d-%02d" % (key[:4], MONTHS[md.group(1)], int(md.group(2)))
                    rec[3] = date
                    ref += " | year_from_season_page_title"
            if not date:
                undated.append(rec + ["NO_ISO_DATE_IN_BOX"]); continue
            body = txt(ch)
            aet = bool(re.search(r"a\.e\.t", sc + " " + body[:400], re.I))
            pens = re.search(r"Penalties.*?(\d+)\s*[–-]\s*(\d+)", body)
            ep = "AET" if aet else "FT_90"
            if pens:
                ep = ("AET" if aet else "UNKNOWN_ET") + ";PENS_SEPARATE"
                ref += f" | pens={pens.group(1)}-{pens.group(2)}"
            stage = "PLAYOFF" if PO.search(label) else "REG"
            if scope == "Soccer/K League 1":
                stage = "REG"  # "Final Round" is the league's split round; relegation play-offs are excluded above
            admit(scope, season, date, home, away, int(m.group(1)), int(m.group(2)), "", stage, ep, "wiki", ref)
