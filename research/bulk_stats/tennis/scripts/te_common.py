import re
ODDS_TD = re.compile(r'<t([dh])\b[^>]*class="[^"]*(?:course|bet|odd|bookm)[^"]*"[^>]*>.*?</t\1>', re.S | re.I)
ODDS_ANY = re.compile(r'<(span|div|a)\b[^>]*class="[^"]*(?:course|betrate|odds|bookm)[^"]*"[^>]*>.*?</\1>', re.S | re.I)
REDIRECT = re.compile(r'<a\b[^>]*href="/redirect/[^"]*"[^>]*>.*?</a>', re.S | re.I)
SCRIPT_ODDS = re.compile(r'<script\b[^>]*>(?:(?!</script>).)*?(?:odds|course|bookmaker)(?:(?!</script>).)*?</script>', re.S | re.I)


def sanitize(body: bytes) -> bytes:
    t = body.decode("utf-8", "replace")
    for rx in (ODDS_TD, ODDS_ANY, REDIRECT, SCRIPT_ODDS):
        t = rx.sub("", t)
    return t.encode("utf-8")
