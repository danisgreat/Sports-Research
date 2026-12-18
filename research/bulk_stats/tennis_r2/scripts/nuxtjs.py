"""Minimal, non-executing parser for the Nuxt 2 payload `window.__NUXT__=(function(a,b,...){return {...}}(arg,...));`.
Only literals are understood (objects with bare or quoted keys, arrays, strings, numbers, true/false/null/void 0, !0/!1 and the
function's parameters as identifiers). Nothing is evaluated; any other syntax raises ValueError."""
import re

_WS = re.compile(r"\s+")
_ID = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
_NUM = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0", "/": "/", "\\": "\\", '"': '"', "'": "'"}


class P:
    def __init__(self, s, env=None):
        self.s, self.i, self.env = s, 0, env or {}

    def ws(self):
        m = _WS.match(self.s, self.i)
        if m:
            self.i = m.end()

    def peek(self):
        self.ws()
        return self.s[self.i:self.i + 1]

    def expect(self, c):
        self.ws()
        if self.s[self.i:self.i + len(c)] != c:
            raise ValueError("expected %r at %d: %r" % (c, self.i, self.s[self.i:self.i + 40]))
        self.i += len(c)

    def string(self):
        q = self.s[self.i]; self.i += 1
        out = []
        while True:
            c = self.s[self.i]
            if c == q:
                self.i += 1; return "".join(out)
            if c == "\\":
                n = self.s[self.i + 1]
                if n == "u":
                    out.append(chr(int(self.s[self.i + 2:self.i + 6], 16))); self.i += 6
                elif n == "x":
                    out.append(chr(int(self.s[self.i + 2:self.i + 4], 16))); self.i += 4
                else:
                    out.append(_ESC.get(n, n)); self.i += 2
            else:
                out.append(c); self.i += 1

    def value(self):
        c = self.peek()
        if c == "{":
            self.i += 1; d = {}
            while self.peek() != "}":
                self.ws()
                if self.s[self.i] in "\"'":
                    k = self.string()
                else:
                    m = _ID.match(self.s, self.i) or _NUM.match(self.s, self.i)
                    if not m: raise ValueError("bad key at %d: %r" % (self.i, self.s[self.i:self.i + 40]))
                    k = m.group(); self.i = m.end()
                self.expect(":"); d[k] = self.value()
                if self.peek() == ",": self.i += 1
            self.i += 1; return d
        if c == "[":
            self.i += 1; a = []
            while self.peek() != "]":
                a.append(self.value())
                if self.peek() == ",": self.i += 1
            self.i += 1; return a
        if c in "\"'":
            self.ws(); return self.string()
        if c == "!":
            self.i += 1; self.ws(); m = _NUM.match(self.s, self.i)
            if not m: raise ValueError("bad ! at %d" % self.i)
            self.i = m.end(); return not int(m.group())
        m = _NUM.match(self.s, self.i)
        if m:
            self.i = m.end(); t = m.group(); return float(t) if re.search(r"[.eE]", t) else int(t)
        m = _ID.match(self.s, self.i)
        if m:
            w = m.group(); self.i = m.end()
            if w == "true": return True
            if w == "false": return False
            if w == "null": return None
            if w == "void":
                self.ws(); self.value(); return None
            if w == "undefined": return None
            if w in self.env: return self.env[w]
            raise ValueError("unknown identifier %r at %d" % (w, self.i))
        raise ValueError("unexpected %r at %d" % (self.s[self.i:self.i + 40], self.i))


def parse_nuxt(html):
    """Return the payload object of `window.__NUXT__=(function(params){return OBJ}(args))` or `window.__NUXT__=OBJ`."""
    k = html.find("window.__NUXT__=")
    if k < 0:
        raise ValueError("no __NUXT__")
    s = html[k + len("window.__NUXT__="):]
    if s.startswith("(function("):
        j = s.index(")", 10)
        params = [p.strip() for p in s[10:j].split(",") if p.strip()]
        j = s.index("{return", j) + len("{return")
        # args follow the matching close of the return object; parse the object lazily after args, so find args by scanning
        # the object once with an empty env (identifiers deferred) is not possible: locate `}(` closing by brace matching.
        depth, i, n, instr = 0, j, len(s), None
        while i < n:
            c = s[i]
            if instr:
                if c == "\\": i += 2; continue
                if c == instr: instr = None
            elif c in "\"'": instr = c
            elif c in "{[": depth += 1
            elif c in "}]":
                depth -= 1
                if depth == 0 and s[i + 1:i + 3] == "}(":  # end of return object, then end of function, then args
                    break
            i += 1
        # i is the closing } of the return object... depth hits 0 after the object's own close
        obj_end = i + 1
        pa = P(s, {})
        pa.i = s.index("(", obj_end + 1) + 1
        args = []
        while pa.peek() != ")":
            args.append(pa.value())
            if pa.peek() == ",": pa.i += 1
        env = dict(zip(params, args))
        po = P(s, env); po.i = j
        return po.value()
    po = P(s, {}); po.i = 0
    return po.value()
