"""Scoreboard chip parser: score fields only (team names, abbreviations, record, score, status text). Odds blocks are never read."""
import re
CHIP = re.compile(r'<a href="(/([a-z-]+)/([a-z0-9-]+)-game-boxscore-(\d+))" class="score-chip ([a-z ]+)">')
ROW = re.compile(r'class="score-team-name team"><span[^>]*title="([^"]+)">[^<]*</span>\s*(?:<sup class="scores-team-record[^"]*">([0-9-]+)</sup>)?</div>\s*<div class="score-team-name abbreviation"><span[^>]*title="([^"]+)">.*?<div class="score-team-score"><span class="scores-text">(?:<!--\[-->)?(?:<!---->\s*)*(?:<span class="scores-team-pk[^"]*">(\d+)</span>\s*)?(\d+)', re.S)
STATUS = re.compile(r'<div class="score-game-status"><div class="score-game-info[^"]*"><span class="secondary-text[^"]*">([^<]+)</span>')
def chips(html):
    out = []
    ms = list(CHIP.finditer(html))
    for i, m in enumerate(ms):
        start = m.end(); end = ms[i+1].start() if i+1 < len(ms) else len(html)
        seg = html[start:end]
        cut = seg.find('class="odds'); 
        if cut > 0: seg = seg[:cut]          # never look past the start of an odds block
        rows = ROW.findall(seg)
        st = STATUS.search(seg)
        out.append(dict(href=m.group(1), sport=m.group(2), slug=m.group(3), fid=m.group(4), chip=m.group(5).strip(),
                        rows=[dict(name=a, record=b, abbr=c, pk=d, score=e) for a, b, c, d, e in rows],
                        status=(st.group(1).strip() if st else '')))
    return out
