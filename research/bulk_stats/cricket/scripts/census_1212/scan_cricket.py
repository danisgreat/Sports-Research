import zipfile, json, collections, sys
z=zipfile.ZipFile(sys.argv[1])
paths=collections.Counter(); ex={}
def walk(o,p):
    if isinstance(o,dict):
        for k,v in o.items():
            q=p+'.'+k
            # normalise dynamic keys
            if p.endswith('info.registry.people') or p.endswith('info.registry.venues') or p.endswith('info.players') or p.endswith('info.registry.teams') or p.endswith('info.registry') and False: q=p+'.*'
            if p.endswith('info.outcome.by') : q=p+'.'+k
            walk(v,q)
    elif isinstance(o,list):
        for v in o: walk(v,p+'[]')
    else:
        paths[p]+=1
        if p not in ex: ex[p]=o
n=0;since=0
for name in z.namelist():
    if not name.endswith('.json'): continue
    d=json.loads(z.read(name)); dates=d['info'].get('dates',[])
    if not dates or dates[0]<'2021-01-01': continue
    n+=1
    seen=set()
    walk(d,'')
print(n)
for p,c in sorted(paths.items()):
    print(c,p,repr(ex[p])[:60])
