"""Light per-source index of the Cricsheet archive (info block only): one row per match. No derived stats."""
import zipfile, json, csv, sys
z = zipfile.ZipFile(sys.argv[1]); out = sys.argv[2]
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["match_id","start_date","match_type","gender","team_type","competition","season","team1","team2","venue","source_member","n_innings","has_deliveries"])
    for n in z.namelist():
        if not n.endswith(".json"): continue
        d = json.loads(z.read(n)); i = d["info"]; t = i.get("teams", ["",""])
        ev = i.get("event", {}) or {}
        w.writerow([n[:-5], (i.get("dates") or [""])[0], i.get("match_type",""), i.get("gender",""), i.get("team_type",""),
                    ev.get("name",""), i.get("season",""), t[0] if t else "", t[1] if len(t)>1 else "", i.get("venue",""), n,
                    len(d.get("innings",[])), any(o.get("deliveries") for inn in d.get("innings",[]) for o in inn.get("overs",[]))])
