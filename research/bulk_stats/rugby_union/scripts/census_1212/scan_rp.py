import gzip,re,csv,sys,json,collections,os,random
from multiprocessing import Pool
sys.path.insert(0,sys.argv[1]+'/scripts')
from crawl_rugbypass_bfs import jsobj
ROOT=sys.argv[1]
def walk(o,p,paths,ex):
    if isinstance(o,dict):
        for k,v in o.items(): walk(v,p+'.'+k,paths,ex)
    elif isinstance(o,list):
        for v in o: walk(v,p+'[]',paths,ex)
    else:
        paths[p]+=1
        if p not in ex or (ex[p] in (None,'',0) and o not in (None,'',0)): ex[p]=o
def one(rp):
    t=gzip.open(ROOT+'/'+rp).read().decode('utf-8','replace')
    paths=collections.Counter(); ex={}
    g=jsobj(t,'game','{'); s=jsobj(t,'stats','{')
    if g: walk(g,'game',paths,ex)
    if s: walk(s,'stats',paths,ex)
    # all top-level objects named in page
    names=set(re.findall(r'[\s,{]([A-Za-z_]\w{2,30}):[\{\[]',t))
    for n in names: paths['_pagekey.'+n]+=1
    return paths,ex
if __name__=='__main__':
    rows=[r['raw_path'] for r in csv.DictReader(open(ROOT+'/RECEIPTS.csv')) if '/live/' in r['url'] and r['http_status']=='200']
    rows=sorted(set(rows))
    n=int(sys.argv[2]) if len(sys.argv)>2 else 0
    if n and n<len(rows): random.seed(5); rows=random.sample(rows,n)
    P=collections.Counter(); EX={}
    with Pool(4) as pool:
        for paths,ex in pool.imap_unordered(one,rows,chunksize=8):
            P.update(paths)
            for k,v in ex.items():
                if k not in EX or (EX[k] in (None,'',0) and v not in (None,'',0)): EX[k]=v
    print('pages',len(rows))
    for k in sorted(P): print(P[k],k,repr(EX.get(k))[:70])
