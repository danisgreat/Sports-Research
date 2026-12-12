"""Run the repository access check and append every result to audit/AUDIT.csv. Usage: python audit.py url ..."""
import csv, os, sys
sys.path.insert(0, "/home/user/Sports-Research")
import ml.source_audit as s
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audit", "AUDIT.csv")
rows = s.audit(sys.argv[1:])
new = not os.path.exists(OUT)
with open(OUT, "a", newline="") as f:
    w = csv.writer(f)
    if new: w.writerow(["host", "url", "script", "claude_agent", "robots_http", "agents_blocked", "content_signal", "checked_at", "verdict"])
    for r in rows:
        v = r["script"]
        if v not in ("ALLOWED", "NO_RULES_FILE") and "URLError" in str(r.get("robots_http")): v = "NETWORK_UNREACHABLE"
        w.writerow([r["host"], r["url"], r["script"], r["claude_agent"], r.get("robots_http"), r.get("agents_blocked", ""), r.get("content_signal", ""), r.get("checked_at", ""), v])
        print(v, r["script"], r.get("robots_http"), r["host"], r.get("agents_blocked", ""), r["url"])
