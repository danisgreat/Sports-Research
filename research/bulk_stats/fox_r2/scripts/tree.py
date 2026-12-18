import json,sys
d=json.load(open(sys.argv[1]))
ev=d['data']['options:asyncdata:event-page']['event']
maxd=int(sys.argv[2]) if len(sys.argv)>2 else 6
def tree(o,dep=0):
    if dep>maxd: return
    if isinstance(o,dict):
        for k,v in o.items():
            t=type(v).__name__; n=len(v) if isinstance(v,(list,dict)) else ''
            s=(' = '+repr(v)[:60]) if isinstance(v,(str,int,float,bool)) else ''
            print('  '*dep+f'{k}: {t} {n}{s}')
            tree(v,dep+1)
    elif isinstance(o,list) and o:
        print('  '*dep+'[0]:'); tree(o[0],dep+1)
tree(ev)
