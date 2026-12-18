"""Minimal wikitext helpers: template extraction, parameter split, markup cleaning."""
import re
def find_templates(t, names):
    """Yield (start, name, body) for each {{Name ...}} whose name matches (case-insensitive, spaces/underscores equal)."""
    pat = re.compile(r"\{\{\s*(" + "|".join(re.escape(n).replace(r"\ ", r"[ _]") for n in names) + r")\s*(?=[|}\n])", re.I)
    for m in pat.finditer(t):
        i = m.start(); depth = 0; j = i
        while j < len(t):
            if t.startswith("{{", j): depth += 1; j += 2; continue
            if t.startswith("}}", j):
                depth -= 1; j += 2
                if depth == 0: break
                continue
            j += 1
        yield i, m.group(1), t[m.end():j - 2]
def split_params(body):
    parts, cur, d1, d2, i = [], [], 0, 0, 0
    while i < len(body):
        if body.startswith("{{", i): d1 += 1; cur.append("{{"); i += 2; continue
        if body.startswith("}}", i): d1 -= 1; cur.append("}}"); i += 2; continue
        if body.startswith("[[", i): d2 += 1; cur.append("[["); i += 2; continue
        if body.startswith("]]", i): d2 -= 1; cur.append("]]"); i += 2; continue
        c = body[i]
        if c == "|" and d1 == 0 and d2 == 0: parts.append("".join(cur)); cur = []
        else: cur.append(c)
        i += 1
    parts.append("".join(cur))
    out = {}; pos = 0
    for p in parts[1:] if parts and not parts[0].strip() else parts:
        if "=" in p and re.match(r"^\s*[^=\[\]{}]+?\s*=", p):
            k, v = p.split("=", 1); out[k.strip()] = v.strip()
        else:
            pos += 1; out[str(pos)] = p.strip()
    return out
def clean(s):
    if s is None: return ""
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"\{\{\s*(?:flagicon|flag icon|flagdeco)[^{}]*\}\}", "", s, flags=re.I)
    s = re.sub(r"\{\{\s*sortname\s*\|([^|{}]*)\|([^|{}]*)[^{}]*\}\}", r"\1 \2", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:abbr|tooltip|nowrap|small)\s*\|([^|{}]*)[^{}]*\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:start date|dts)\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})[^{}]*\}\}", r"\1-\2-\3", s, flags=re.I)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'''", "").replace("''", "").replace("&nbsp;", " ").replace("&ndash;", "–")
    return s.strip()
LISTS = ["ubl", "unbulleted list", "plainlist", "plain list", "hlist", "flatlist", "bulleted list", "ublist"]
def expand_lists(s):
    """{{ubl|a|b}} -> 'a<br>b' (repeated until none left)."""
    for _ in range(5):
        found = list(find_templates(s, LISTS))
        if not found: break
        out, last = [], 0
        for start, name, body in found:
            if start < last: continue
            end = start + 2 + len(s[start + 2:].split("}}", 0)[0])  # placeholder, recomputed below
            # recompute end by brace matching
            depth, j = 0, start
            while j < len(s):
                if s.startswith("{{", j): depth += 1; j += 2; continue
                if s.startswith("}}", j):
                    depth -= 1; j += 2
                    if depth == 0: break
                    continue
                j += 1
            p = split_params(body)
            items = [v for k, v in p.items() if k.isdigit()]
            if not items and body.strip(): items = [x.lstrip("*").strip() for x in body.strip().splitlines() if x.strip()]
            out.append(s[last:start]); out.append("<br>".join(items)); last = j
        out.append(s[last:]); s = "".join(out)
    return s
