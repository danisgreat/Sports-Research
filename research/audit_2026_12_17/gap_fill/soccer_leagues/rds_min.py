"""Minimal pure-Python reader for R .rds files holding a data.frame (XDR serialisation, v2/v3).
Only what is needed for worldfootballR_data match_results files. Standard library only."""
import gzip, bz2, lzma, struct

NA_INT = -2147483648


class _R:
    def __init__(self, b):
        self.b = b
        self.p = 0
        self.refs = []

    def i(self):
        v = struct.unpack_from(">i", self.b, self.p)[0]
        self.p += 4
        return v

    def length(self):
        n = self.i()
        if n == -1:
            hi, lo = self.i(), self.i()
            n = (hi << 32) + lo
        return n

    def item(self):
        flags = self.i()
        t = flags & 0xFF
        has_attr = bool(flags & 0x200)
        has_tag = bool(flags & 0x400)
        if t in (254, 253, 252, 251, 250, 249, 248, 242, 241):  # NIL, globalenv, etc.
            return None
        if t == 255:  # REFSXP
            idx = flags >> 8
            if idx == 0:
                idx = self.i()
            return self.refs[idx - 1]
        if t == 1:  # SYMSXP
            s = self.item()
            self.refs.append(s)
            return s
        if t in (2, 6):  # pairlist / language
            out = []
            while True:
                attr = self.item() if has_attr else None
                tag = self.item() if has_tag else None
                car = self.item()
                out.append((tag, car))
                flags = self.i()
                t2 = flags & 0xFF
                if t2 == 254:
                    break
                if t2 not in (2, 6):
                    raise ValueError("unexpected cdr type %d" % t2)
                has_attr = bool(flags & 0x200)
                has_tag = bool(flags & 0x400)
            return out
        if t == 9:  # CHARSXP
            n = self.i()
            if n == -1:
                return None
            s = self.b[self.p:self.p + n]
            self.p += n
            enc = "latin-1" if (flags >> 12) & 4 else "utf-8"
            return s.decode(enc, "replace")
        if t == 10 or t == 13:
            n = self.length()
            v = list(struct.unpack_from(">%di" % n, self.b, self.p))
            self.p += 4 * n
            v = [None if x == NA_INT else x for x in v]
        elif t == 14:
            n = self.length()
            v = list(struct.unpack_from(">%dd" % n, self.b, self.p))
            raw = struct.unpack_from(">%dQ" % n, self.b, self.p)
            self.p += 8 * n
            v = [None if (r == 0x7FF00000000007A2 or x != x) else x for x, r in zip(v, raw)]
        elif t == 16 or t == 19 or t == 20:
            n = self.length()
            v = [self.item() for _ in range(n)]
        elif t == 24:  # RAWSXP
            n = self.length()
            v = self.b[self.p:self.p + n]
            self.p += n
        elif t == 238:  # ALTREP
            info = self.item()
            state = self.item()
            attr = self.item()
            cls = info[0][1]
            if cls in ("compact_intseq", "compact_realseq"):
                n, start, inc = int(state[0]), state[1], state[2]
                v = [start + k * inc for k in range(n)]
                if cls == "compact_intseq":
                    v = [int(x) for x in v]
            elif cls == "deferred_string":
                src = state[0][1] if isinstance(state, list) and isinstance(state[0], tuple) else state
                v = [None if x is None else (str(int(x)) if isinstance(x, float) and x == int(x) else str(x)) for x in _val(src)]
            elif cls.startswith("wrap_"):
                v = state[0][1] if isinstance(state[0], tuple) else state[0]
            else:
                raise ValueError("unsupported ALTREP " + str(cls))
            return _wrap(v, attr)
        else:
            raise ValueError("unsupported SEXP type %d at %d" % (t, self.p))
        attr = self.item() if has_attr else None
        return _wrap(v, attr)


class RObj(list):
    attr = None


def _val(x):
    return x


def _wrap(v, attr):
    if attr:
        o = RObj(v) if not isinstance(v, RObj) else v
        o.attr = dict((k, a) for k, a in attr)
        return o
    return v


def read_rds_dataframe(path):
    """Return (column_names, list_of_columns). Factors are expanded to strings."""
    raw = open(path, "rb").read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    elif raw[:3] == b"BZh":
        raw = bz2.decompress(raw)
    elif raw[:6] == b"\xfd7zXZ\x00":
        raw = lzma.decompress(raw)
    if raw[:2] != b"X\n":
        raise ValueError("not XDR rds")
    r = _R(raw)
    r.p = 2
    ver = r.i(); r.i(); r.i()
    if ver == 3:
        n = r.i()
        r.p += n
    obj = r.item()
    names = list(obj.attr["names"])
    cols = []
    for c in obj:
        a = getattr(c, "attr", None) or {}
        if "levels" in a:
            lev = list(a["levels"])
            c = [None if x is None else lev[x - 1] for x in c]
        elif "class" in a and "Date" in list(a["class"]):
            import datetime
            e = datetime.date(1970, 1, 1)
            c = [None if x is None else (e + datetime.timedelta(days=int(x))).isoformat() for x in c]
        cols.append(list(c))
    return names, cols
