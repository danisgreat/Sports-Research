import gzip,json,numpy as np,pandas as pd,collections
f="/root/sports_private_data/model_boost_2026_12_17/basketball/edge/odds/espn_core_odds.jsonl.gz"
rows=[];keys=collections.Counter()
def num(s):
    try: return float(str(s).lstrip("ou").replace("½",".5"))
    except: return np.nan
with gzip.open(f,"rt") as fh:
  try:
    for line in fh:
        try: r=json.loads(line)
        except: continue
        if r.get("league")!="nba": continue
        for it in (r.get("body") or {}).get("items") or []:
            pn=it.get("provider",{}).get("name","")
            keys.update([k for k in it.keys()])
            h=it.get("homeTeamOdds") or {}
            rec={"event":r["event"],"provider":pn,"fetched":r.get("fetched_utc")}
            for w in ("open","close","current"):
                tt=it.get(w) or {}
                rec["to_"+w]=num((tt.get("total") or {}).get("american"))
                rec["do_"+w]=num((tt.get("over") or {}).get("american"))
                rec["du_"+w]=num((tt.get("under") or {}).get("american"))
                hp=((h.get(w) or {}).get("pointSpread") or {}).get("american")
                rec["sp_"+w]=num(hp)
                rec["mlh_"+w]=num(((h.get(w) or {}).get("moneyLine") or {}).get("american"))
            rec["overUnder"]=it.get("overUnder")
            rows.append(rec)
  except EOFError: print("EOF")
d=pd.DataFrame(rows)
print(keys.most_common(40))
d.to_parquet("/tmp/claude-0/s/040641852826/scratchpad/verify_nba_opener/core_items.parquet")
print(d.provider.value_counts())
