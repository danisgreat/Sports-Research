import sys, urllib.request, urllib.parse
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
class PostOpener:
    def __init__(self, op): self.op = op
    def open(self, req, timeout=60):
        u = req.full_url
        if "comp_ajax_page.php?" in u:
            base, q = u.split("?", 1)
            r2 = urllib.request.Request(base, data=q.encode(), headers=dict(req.header_items()), method="POST")
            r2.add_header("Content-Type", "application/x-www-form-urlencoded")
            return self.op.open(r2, timeout=timeout)
        return self.op.open(req, timeout=timeout)
f = gapx.Fetcher("baseball_r2", "probe_1212", delay=2.2); f.opener = PostOpener(f.opener)
for u in sys.argv[1:]:
    st, b, cur = f.get(u); print(st, len(b)); print(b[:1500].decode("utf8","replace"))
