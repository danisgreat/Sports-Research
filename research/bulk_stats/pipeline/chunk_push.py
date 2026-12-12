"""Commit and push the working-tree changes under research/bulk_stats (plus CHANGELOG.md) in chunks of <= LIMIT MB, with retries.
usage: chunk_push.py REPO BRANCH MESSAGE_TITLE [LIMIT_MB]"""
import subprocess, os, sys, time
repo, branch, title = sys.argv[1:4]; LIMIT = float(sys.argv[4]) * 1e6 if len(sys.argv) > 4 else 350e6
TRAIL = ("\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\n"
         "Claude-Session: https://claude.ai/code/session_01EECzdWqAV1xSxCFK61QYTi\n")
def git(*a, **k): return subprocess.run(['git', *a], cwd=repo, capture_output=True, text=True, **k)
out = git('status', '--porcelain=v1', '-z', '--no-renames', '-uall').stdout.split('\0')
items = [(l[3:], os.path.getsize(os.path.join(repo, l[3:])) if os.path.isfile(os.path.join(repo, l[3:])) else 0) for l in out if len(l) > 3]
items.sort()
chunks, cur, sz = [], [], 0
for p, s in items:
    if cur and sz + s > LIMIT: chunks.append(cur); cur, sz = [], 0
    cur.append(p); sz += s
if cur: chunks.append(cur)
print('changed paths', len(items), 'chunks', len(chunks), flush=True)
for i, ch in enumerate(chunks, 1):
    subprocess.run(['git', 'add', '-A', '--', *ch], cwd=repo, check=True)
    msg = f"{title} (part {i} of {len(chunks)})\n{TRAIL}"
    r = git('commit', '-q', '-m', msg)
    if r.returncode: print(r.stdout, r.stderr); sys.exit(2)
    for a in range(5):
        r = git('push', '-q', '-u', 'origin', branch)
        if r.returncode == 0: break
        print('push retry', a, r.stderr[-300:], flush=True); time.sleep(10 * (a + 1))
    else: sys.exit(3)
    print('pushed part', i, flush=True)
head = git('rev-parse', 'HEAD').stdout.strip()
remote = git('ls-remote', 'origin', branch).stdout.split()[0]
print('HEAD', head[:8], 'remote', remote[:8]); sys.exit(0 if head == remote else 4)
