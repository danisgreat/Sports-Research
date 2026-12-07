"""Remove betting/odds elements by NAME (class, id or link target) before raw is stored. Values are never inspected."""
import re
import lxml.html
BAD = re.compile(r"odds|betting|kurz|\bbet\b|sazk|tipovac|prediction|fantasy", re.I)
BADLINK = re.compile(r"tipsport\.cz/vytvorit|/tiket|bets=", re.I)
def scrub_html(body: bytes) -> bytes:
    try:
        doc = lxml.html.fromstring(body)
    except Exception:
        return body
    drop = []
    for el in doc.iter():
        if not isinstance(el.tag, str): continue
        names = " ".join([el.get("class", ""), el.get("id", "")] + [k for k in el.attrib if k.startswith("data-")])
        if BAD.search(names) or BADLINK.search(el.get("href", "") or ""):
            drop.append(el)
    for el in drop:
        if el.getparent() is not None: el.getparent().remove(el)
    return lxml.html.tostring(doc, encoding="utf-8", doctype="<!DOCTYPE html>")
