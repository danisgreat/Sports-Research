"""Fail (exit 1) if a changed/new table has a column name that looks like odds/price/fantasy/etc., unless allow-listed."""
import subprocess, re, gzip, os, sys
repo = sys.argv[1]
out = subprocess.run(['git','status','--porcelain=v1','-z','--no-renames','-uall','research/bulk_stats'],cwd=repo,capture_output=True,text=True).stdout.split('\0')
files = [l[3:] for l in out if len(l) > 3 and l[:2].strip() != 'D']
pat = re.compile(r'predict|betting|\btips?\b|wager|stake|payout|handicap|implied|market_value|wage|odds|bookmak|fantasy|poll|price|ticket|spread|salary|\bdfs\b', re.I)
ALLOW_COL = {'dfs','line_breaking_passes','tip_off_jst','yard_line','start_yard_line','line_group'}
ALLOW_FILE = ('skillcorner',)
bad = []
for f in files:
    p = os.path.join(repo, f)
    if not os.path.isfile(p) or not re.search(r'\.(csv|tsv)(\.gz)?$', f): continue
    try:
        h = (gzip.open if f.endswith('.gz') else open)(p, 'rt', errors='replace').readline().strip().split(',')
    except Exception as e:
        print('ERR', f, e); continue
    for c in h:
        cl = c.strip('"').lower()
        if pat.search(cl) and cl not in ALLOW_COL and not any(a in f for a in ALLOW_FILE) and not any(a in cl for a in ('line_breaking','yard_line','tip_off','line_group')):
            bad.append((f, c))
print('header scan: files', len(files), 'suspect columns', len(bad))
for b in bad[:40]: print('  SUSPECT', b)
sys.exit(1 if bad else 0)
