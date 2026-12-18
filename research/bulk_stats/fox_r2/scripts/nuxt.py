"""Decode Nuxt 3 __NUXT_DATA__ (devalue) payloads from Fox Sports pages."""
import json, re, sys
BAD = re.compile(r'odds|line|spread|total|moneyline|bet|wager|pick|predict|fantasy|token|apikey|api_key|key$', re.I)
OK_KEYS = {'lineup','lineups','lineScore','linescore','linescores','lineScores','headline','byline','startingLineup','totals','total'}

def payload(html):
    m = re.search(r'<script type="application/json"[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else None

def decode(arr):
    memo = {}
    def rev(i):
        if isinstance(i, int) and i < 0:
            return {-1: None, -2: None, -3: float('nan'), -4: float('inf'), -5: float('-inf'), -6: 0}.get(i)
        if i in memo: return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in ('Reactive','ShallowReactive','Ref','ShallowRef','EmptyRef','EmptyShallowRef','Set','Map','Date','RegExp','BigInt','NuxtError','Island','null'):
                t = v[0]
                if t in ('Reactive','ShallowReactive','Ref','ShallowRef'):
                    r = rev(v[1]); memo[i] = r; return r
                if t in ('EmptyRef','EmptyShallowRef'): memo[i]=None; return None
                if t == 'Set': r = [rev(x) for x in v[1:]]; memo[i]=r; return r
                if t == 'Map':
                    r = {}; memo[i]=r
                    for k, x in zip(v[1::2], v[2::2]): r[str(rev(k))] = rev(x)
                    return r
                if t == 'Date': memo[i]=v[1]; return v[1]
                if t == 'null':
                    r={}; memo[i]=r
                    for k,x in zip(v[1::2],v[2::2]): r[k]=rev(x)
                    return r
                memo[i]=None; return None
            r = []; memo[i] = r
            r.extend(rev(x) for x in v); return r
        if isinstance(v, dict):
            r = {}; memo[i] = r
            for k, x in v.items(): r[k] = rev(x)
            return r
        memo[i] = v; return v
    return rev(0)

def scrub(o, depth=0):
    """Drop betting/odds keys by NAME (never looking at their values)."""
    if depth > 60: return None
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k not in OK_KEYS and BAD.search(k) and not re.search(r'lineup|linescore|headline|byline|online|deadline|airline|outline|underline|startingline', k, re.I):
                continue
            out[k] = scrub(v, depth+1)
        return out
    if isinstance(o, list): return [scrub(x, depth+1) for x in o]
    return o

if __name__ == '__main__':
    d = scrub(decode(payload(open(sys.argv[1], encoding='utf-8').read())))
    json.dump(d, open(sys.argv[2], 'w'), indent=1, default=str)
