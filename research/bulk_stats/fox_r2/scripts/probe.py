import sys, re, time
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import foxget
for url in sys.argv[1:]:
    name = re.sub(r'[^a-zA-Z0-9]+','_', url.split('foxsports.com/')[1])[:120]
    t=time.time(); st, b = foxget.fetch(url, 'probe', name); h = b.decode('utf-8','replace')
    chips = re.findall(r'<a href="(/[a-z-]+/[a-z0-9-]+-game-boxscore-\d+)" class="score-chip ([a-z ]+)"', h)
    print(st, len(b), f'{time.time()-t:.1f}s', url, 'chips', len(chips))
    for c in chips[:40]: print('   ', c[0][:110], c[1])
    # week/season selectors on scoreboard (only anchors with scores in path)
    sel = sorted(set(re.findall(r'href="(/[a-z-]+(?:/[a-z-]+)?/scores\?[^"]+)"', h)))
    print('   selectors', len(sel), sel[:30])
