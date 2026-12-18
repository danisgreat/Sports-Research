import re, csv, sys, hashlib, json, glob, collections, os
REPO='/home/user/Sports-Research'
def chips(html):
    out=[]
    for m in re.finditer(r'<a href="(/(nba|nhl|soccer)/([a-z0-9-]+)-game-boxscore-(\d+))" class="score-chip ([a-z ]+)">',html):
        start=m.end(); end=html.find('<div class="status-text"',start); nxt=html.find('<a href=',start)
        if end<0 or (nxt>0 and nxt<end): end=nxt
        seg=html[start:end]
        rows=re.findall(r'class="score-team-name team"><span[^>]*title="([^"]+)">[^<]*</span>\s*<sup class="scores-team-record[^"]*">([0-9-]+)</sup></div>\s*<div class="score-team-name abbreviation"><span[^>]*title="([^"]+)">.*?<div class="score-team-score"><span class="scores-text">(?:<!--\[-->)?(?:<!---->\s*)*(?:<span class=\"scores-team-pk[^\"]*\">\d+</span>\s*)?(\d+)',seg,re.S)
        st=re.search(r'<div class="score-game-status"><div class="score-game-info[^"]*"><span class="secondary-text[^"]*">([^<]+)</span>',seg)
        AB={'NJ':'NJD','SJ':'SJS','TB':'TBL','LA':'LAK'}
        rows=[(a,b,AB.get(c,c),d) for a,b,c,d in rows]
        out.append(dict(href=m.group(1),slug=m.group(3),fid=m.group(4),chip=m.group(5),rows=rows,status=(st.group(1).strip() if st else '')))
    return out
if __name__=='__main__':
    for f in sorted(glob.glob(sys.argv[1]+'/raw/*.html')):
        for c in chips(open(f,encoding='utf-8').read()): print(os.path.basename(f),c['fid'],c['chip'],c['status'],[(r[0],r[1],r[2],r[3]) for r in c['rows']])
