"""Zenodo open datasets (robots: /records and /records/<id>/files allowed; /api and /search disallowed, so record ids come from public web search; Crawl-delay 10 s respected).
source_type=workaround, provider/licence recorded in SOURCES_TRIED.csv + data/targets_index_zenodo.csv."""
import sys,time,csv,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import off_lib
from off_lib import *
off_lib.F.delay = 10.5
items = [("https://zenodo.org/records/20185375/files/dataposesion.xlsx?download=1","official/zenodo/20185375_dataposesion.xlsx","20185375","CC-BY-4.0","Spanish professional leagues possession/effective playing time (match-level?, to be checked)"),
         ("https://zenodo.org/records/12785087","official/zenodo/record_12785087.html","12785087","?","record page"),
         ("https://zenodo.org/records/24588453","official/zenodo/record_24588453.html","24588453","?","record page")]
idx = os.path.join(ROOT,"data","targets_index_zenodo.csv")
for u,n,rid,lic,what in items:
    try:
        st,b=get(u,n); print(time.strftime("%H:%M:%S"),st,len(b or b''),u,flush=True)
        new=not os.path.exists(idx)
        with open(idx,"a",newline="") as f:
            w=csv.writer(f)
            if new: w.writerow(["source_type","provider","record_url","file_url","licence","retrieved_at","http_status","raw_path","note"])
            w.writerow(["workaround","Zenodo record "+rid,"https://zenodo.org/records/"+rid,u,lic,time.strftime("%Y-%m-%dT%H:%M:%S+00:00",time.gmtime()),st,"raw/"+n+".gz",what])
    except HostStopped as e: print("STOP",e); break
    except Exception as e: print("ERR",u,e,flush=True)
