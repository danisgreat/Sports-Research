# Same forecast every time? Prices each fresh game with both models. Run with different PYTHONHASHSEED values and orders, then compare the files.
# python harness/repeat_check.py Ice_Hockey out.json 0        (last number 1 = reverse order; a fourth number n = every nth game)
import sys; sys.path[:0]=['.','harness']
import warnings; warnings.filterwarnings('ignore')
import exam,json
from ml.boost import schedule
from pathlib import Path
sport,out,rev=sys.argv[1].replace('_',' '),sys.argv[2],sys.argv[3]=='1'
rs=list(exam.fresh(sport).itertuples()); 
if len(sys.argv)>4: rs=rs[::int(sys.argv[4])]
rs=rs[::-1] if rev else rs
res={}
for r in rs:
    base,tpl=exam.template(sport,50 if r.endpoint.startswith('ODI') else 20)
    comp=r.comp_model.split("/",1)[1] if isinstance(r.comp_model,str) and "/" in r.comp_model else r.competition
    g=dict(sport=sport,home=r.home,away=r.away,competition=comp,scheduled_start=r.start_utc)
    g,_=schedule.fill(g)
    line={'Basketball':'160.5','Ice Hockey':'5.5','Baseball':'8.5','American Football':'45.5','Rugby Union':'48.5','Soccer':'2.5','Tennis':'21.5','Cricket':'160.5'}.get(sport,'45.5')
    C=[]
    for c in tpl:
        c={**c,'line':line if c['family']!='WINNER' else ''}
        if c['family']=='HANDICAP': c['line']='-1.5'
        if sport=='Cricket': c['period']=c['period'].replace('ALPHA',exam.b_slug(r.home)).replace('BETA',exam.b_slug(r.away)); c['request_excerpt']=c['request_excerpt'].replace('Alpha',r.home).replace('Beta',r.away)
        C.append(c)
    for route in ('base','free'):
        m=exam.b.model(sport,route)
        try:
            with exam.b._folder(Path(m.__file__).parent): o=[x['p'] for x in m.predict(dict(g),[dict(c) for c in C])]
        except Exception as e: o=type(e).__name__+str(e)[:80]
        res[f'{route}|{r.start_utc}|{r.home}|{r.away}|{r.competition}']=o
json.dump(res,open(out,'w'))
