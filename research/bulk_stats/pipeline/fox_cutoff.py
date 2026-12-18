"""Remove rows of games dated after the cutoff from every Fox table (by game_id). Backups in /tmp/fox_cutoff_bak."""
import csv, gzip, os, shutil, sys
B = sys.argv[1]; CUT = '2026-12-09'
def op(p, m='rt'): return gzip.open(p, m, newline='') if p.endswith('.gz') else open(p, m, newline='')
root = os.path.join(B, 'fox_r2', 'data')
for sp in sorted(os.listdir(root)):
    d = os.path.join(root, sp)
    gp = [os.path.join(d, n) for n in ('games.csv', 'games.csv.gz') if os.path.exists(os.path.join(d, n))]
    if not gp: continue
    rows = list(csv.DictReader(op(gp[0])))
    bad = {r['game_id'] for r in rows if r.get('date', '') > CUT}
    if not bad: continue
    print(sp, 'post-cutoff games', len(bad))
    for f in sorted(os.listdir(d)):
        if not (f.endswith('.csv') or f.endswith('.csv.gz')): continue
        p = os.path.join(d, f)
        with op(p) as fh:
            rd = csv.reader(fh); hdr = next(rd)
            if 'game_id' not in hdr: continue
            gi = hdr.index('game_id'); keep = []; drop = 0
            for r in rd:
                if r[gi] in bad: drop += 1
                else: keep.append(r)
        if drop:
            os.makedirs('/tmp/fox_cutoff_bak/' + sp, exist_ok=True); shutil.copy(p, '/tmp/fox_cutoff_bak/' + sp + '/' + f)
            with op(p, 'wt') as fo:
                w = csv.writer(fo, lineterminator='\n'); w.writerow(hdr); w.writerows(keep)
            print('  ', f, 'dropped', drop)
