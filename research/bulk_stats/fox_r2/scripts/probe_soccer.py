import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import crawl, foxget
done=crawl.load_index()
for a in sys.argv[1:]:
    fid=int(a)
    if ('soccer',str(fid)) not in done:
        # 3.5 s gap
        import re
        orig=foxget.fetch
        foxget.fetch=lambda *k,**kw: orig(*k,**{**kw,'gap':3.5})
        c=crawl.box('soccer',fid,None,'probe',done); foxget.fetch=orig
    r=done[('soccer',str(fid))]
    print(fid,r['http'],r['slug_date'],r['canonical'].split('/')[-1][:70],flush=True)
