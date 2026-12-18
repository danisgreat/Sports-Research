"""Wikitext helpers for normalize.py (no network). Deterministic."""
import re, datetime
MONTHS = {m.lower(): i for i, m in enumerate(
    ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
     'December'], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS['sept'] = 9

def find_templates(text, names):
    """Yield (start, name, body) for every {{name ...}} whose lower-cased name is in names. Brace-matched."""
    low = text.lower()
    pat = re.compile(r'\{\{\s*(' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r')\s*(?=[|}\n<])', re.I)
    for m in pat.finditer(text):
        i, depth = m.start(), 0
        j = i
        n = len(text)
        while j < n:
            if text.startswith('{{', j):
                depth += 1; j += 2
            elif text.startswith('}}', j):
                depth -= 1; j += 2
                if depth == 0:
                    break
            else:
                j += 1
        if depth == 0:
            yield i, m.group(1).lower(), text[m.end():j - 2]

def split_params(body):
    """Split a template body on top-level pipes. Returns dict (named, lower-cased keys) with positional as '1','2',..."""
    parts, cur, d1, d2, i, n = [], [], 0, 0, 0, len(body)
    while i < n:
        two = body[i:i + 2]
        if two == '{{': d1 += 1; cur.append(two); i += 2; continue
        if two == '}}': d1 -= 1; cur.append(two); i += 2; continue
        if two == '[[': d2 += 1; cur.append(two); i += 2; continue
        if two == ']]': d2 -= 1; cur.append(two); i += 2; continue
        c = body[i]
        if c == '|' and d1 == 0 and d2 == 0:
            parts.append(''.join(cur)); cur = []
        else:
            cur.append(c)
        i += 1
    parts.append(''.join(cur))
    out, pos = {}, 0
    for p in parts[1:] if parts and parts[0].strip() == '' else parts:
        m = re.match(r'\s*([A-Za-z0-9_ -]+?)\s*=(.*)$', p, re.S)
        if m:
            out[m.group(1).strip().lower()] = m.group(2).strip()
        else:
            pos += 1; out[str(pos)] = p.strip()
    return out

CODES = {}
def load_codes(path):
    import csv
    with open(path, encoding='utf-8') as f:
        for r in csv.reader(f):
            if len(r) >= 2 and not r[0].startswith('#'):
                CODES[r[0]] = r[1]

UNKNOWN_CODES = set()
def _nat(m):
    a = m.group(1).split('|')[0].strip()
    if re.fullmatch(r'[A-Z]{3}', a):
        if a in CODES:
            return CODES[a]
        UNKNOWN_CODES.add(a)
        return a
    return a

def strip_refs(s):
    s = re.sub(r'<ref[^>]*/>', '', s)
    s = re.sub(r'<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    return s

def clean_team(s):
    s = strip_refs(s)
    s = re.sub(r'\{\{\s*(?:bk|bkw|bk-rt|bkw-rt|bk-big|bkw-big|bk3x3|basketball|bb|bbw|bb-rt|bbw-rt)\s*\|([^{}]*)\}\}', _nat, s, flags=re.I)
    s = re.sub(r'\{\{\s*(?:flagicon|flagdeco|flagicon image|flagg)[^{}]*\}\}', '', s, flags=re.I)
    s = re.sub(r'\{\{\s*(?:nowrap|nobr|small|nobold)\s*\|([^{}]*)\}\}', r'\1', s, flags=re.I)
    s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'\[\[(?:File|Image):[^\]]*\]\]', '', s, flags=re.I)
    s = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[\[([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'<small>.*?</small>', '', s, flags=re.S)
    s = re.sub(r'<sup>.*?</sup>', '', s, flags=re.S)
    s = re.sub(r'<[^>]+>', '', s)
    s = s.replace("'''", '').replace("''", '').replace('&nbsp;', ' ').replace('\u00a0', ' ')
    s = re.sub(r'\s+', ' ', s).strip(' \t*#:')
    s = re.sub(r'\s*\(\d+\)$', '', s)     # seed marks like "Team (3)"
    return s.strip()

def clean_score(s):
    """Return int or None. Accepts 99, '''99''', '99 (OT)'. Rejects anything else."""
    s = strip_refs(s)
    s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'<[^>]+>', '', s).replace("'", '').replace('&nbsp;', ' ').strip()
    m = re.fullmatch(r'(\d{1,3})\s*(?:\(?\s*(?:\d?\s*OT|a\.?e\.?t\.?|ot)\s*\)?)?', s, re.I)
    return int(m.group(1)) if m else None

def parse_date(s, default_year=None):
    """Return (iso, how) or (None, reason). how in {'full','year_from_page'}."""
    s = strip_refs(s)
    m = re.search(r'\{\{\s*(?:dts|start date|start date and age|date|sort|dtsh)[^|{}]*\|(?:format=[a-z]+\|)?(?:df=[a-z]+\|)?\s*(\d{4})\s*\|\s*([A-Za-z0-9]+)\s*\|\s*(\d{1,2})', s, re.I)
    if m:
        mo = m.group(2)
        mo = int(mo) if mo.isdigit() else MONTHS.get(mo.lower()[:3])
        try:
            return datetime.date(int(m.group(1)), mo, int(m.group(3))).isoformat(), 'full'
        except Exception:
            return None, 'bad_date'
    s = re.sub(r'\{\{\s*(?:nowrap|small|nobr)\s*\|([^{}]*)\}\}', r'\1', s, flags=re.I)
    s = re.sub(r'\{\{[^{}]*\}\}', ' ', s)
    s = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[\[([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'<[^>]+>', ' ', s).replace("'", '').replace('&nbsp;', ' ').replace('\u00a0', ' ')
    s = re.sub(r'\s+', ' ', s).strip()
    m = re.search(r'\b(\d{4})-(\d{2})-(\d{2})\b', s)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat(), 'full'
        except Exception:
            return None, 'bad_date'
    m = re.search(r'\b(\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]{3,9})\.?,? (\d{4})\b', s)
    if m and m.group(2).lower() in MONTHS:
        d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()], int(m.group(3))
    else:
        m = re.search(r'\b([A-Za-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})\b', s)
        if m and m.group(1).lower() in MONTHS:
            d, mo, y = int(m.group(2)), MONTHS[m.group(1).lower()], int(m.group(3))
        else:
            m1 = re.fullmatch(r'(?:[A-Za-z]+,? )?(\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]{3,9})\.?', s)
            m2 = re.fullmatch(r'(?:[A-Za-z]+,? )?([A-Za-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?', s)
            if m1 and m1.group(2).lower() in MONTHS and default_year:
                d, mo, y = int(m1.group(1)), MONTHS[m1.group(2).lower()], default_year
            elif m2 and m2.group(1).lower() in MONTHS and default_year:
                d, mo, y = int(m2.group(2)), MONTHS[m2.group(1).lower()], default_year
            else:
                return None, 'no_year' if (m1 or m2) else 'unparsed'
            try:
                return datetime.date(y, mo, d).isoformat(), 'year_from_page'
            except Exception:
                return None, 'bad_date'
    try:
        return datetime.date(y, mo, d).isoformat(), 'full'
    except Exception:
        return None, 'bad_date'

HEAD = re.compile(r'^(={2,6})\s*(.*?)\s*\1\s*$', re.M)
def headings(text):
    """List of (pos, level, title)."""
    return [(m.start(), len(m.group(1)), clean_team(m.group(2))) for m in HEAD.finditer(text)]

def heading_path(heads, pos):
    path = {}
    for p, lvl, t in heads:
        if p > pos:
            break
        path[lvl] = t
        for k in [k for k in path if k > lvl]:
            del path[k]
    return ' > '.join(path[k] for k in sorted(path))
