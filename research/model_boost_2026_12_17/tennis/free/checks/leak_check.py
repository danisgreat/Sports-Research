"""Does a result known 'before' a match come from a later round of the same event, or from the same match twice?"""
import sys
from pathlib import Path as _P
F=str(_P(__file__).resolve().parents[1]); sys.path[:0]=[F,F+"/.."]
import numpy as np, pandas as pd
from train_free import load, OUT
R={"Q1":0,"Q2":1,"Q3":2,"Q4":3,"Q":2,"RR":5,"R256":3.5,"R128":4,"R64":5,"R32":6,"R16":7,"QF":8,"SF":9,"BR":9.5,"F":10}
for exact in (False,True):
    t=load(exact)
    t["i"]=np.arange(len(t)); t["r"]=t["round"].map(R); t["td"]=pd.to_datetime(t.tdate).map(pd.Timestamp.toordinal)
    a=t[["i","tour","pa","pb","r","td","day_ord","known_ord","a_won","date_kind","source","level"]]
    L=pd.concat([a.rename(columns={"pa":"k","pb":"o"}),a.rename(columns={"pb":"k","pa":"o"}).assign(a_won=1-a.a_won)]); L["k"]=L.tour+"|"+L.k
    L=L[L.day_ord>=pd.Timestamp("2016-01-01").toordinal()-30].sort_values(["k","day_ord"],kind="stable")
    rec=[]
    for lag in range(-12,13):  # neighbours in each player's playing order
        if lag==0: continue
        M=L.groupby("k",sort=False)[["i","o","r","td","day_ord","known_ord","source"]].shift(lag)
        ok=(M.known_ord<=L.day_ord)&(M.day_ord>=L.td-1)&(M.day_ord<=L.day_ord)
        x=L[ok].assign(r2=M.r[ok],o2=M.o[ok],i2=M.i[ok],td2=M.td[ok],s2=M.source[ok]); rec.append(x)
    x=pd.concat(rec).drop_duplicates(["i","k","i2"])
    same=x[(x.o==x.o2)]; late=x[(x.r2>x.r)&(x.o!=x.o2)&(x.td2>=x.td-3)&((x.r2>=4)==(x.r>=4))|(x.r2>=4)&(x.r<4)&(x.o!=x.o2)&(x.td2>=x.td-3)]
    y=pd.to_datetime([pd.Timestamp.fromordinal(int(d)) for d in late.day_ord]).year
    print("exact" if exact else "base","rows",(t.day_ord>=pd.Timestamp("2016-01-01").toordinal()).sum(),"| same pair already known:",same.i.nunique(),"win rate consistent n/a | later round already known:",late.i.nunique(),"win rate of that player",round(late.a_won.mean(),3))
    print(late.groupby([y,"date_kind"]).i.nunique().unstack().T.to_string()); print(late.groupby("level").i.nunique().to_dict(), late.groupby(["source","s2"]).i.nunique().to_dict())
    np.savez(OUT/f"leak{'_exact' if exact else ''}.npz",late=late.i.unique(),same=same.i.unique(),row_late=t.row_id.to_numpy()[late.i.unique()],row_same=t.row_id.to_numpy()[same.i.unique()])
import score_free as S, score as H
for tag,ref in (("","B0"),("_exact","C3")):
    z=np.load(OUT/f"leak{tag}.npz"); bad=set(z["row_late"])|set(z["row_same"])
    for old,new,yr in ((("B0","C5",(2018,2022)),("B0","C5",(2023,2026)),("C2nr","C2",(2018,2022))) if not tag else (("C3","C3_exact",(2025,2026)),("C5","C5_exact",(2025,2026)))):
        Z={k:S.pred(k) for k in {ref,old,new}}
        for nm,keep in (("suspect rows",lambda g:g.index.isin(bad)),("clean rows",lambda g:~g.index.isin(bad))):
            for fam in ("HANDICAP","WINNER"):
                mi,y,P,_,_=S.rows(Z,ref,fam,yr,keep=keep); r=H.paired(P[new],P[old],y,mi,reps=300)
                print(tag or "base",old,new,yr,nm,fam,r["games"],{k:round(r[k],5) for k in("old","new","diff","lo","hi")},flush=True)
