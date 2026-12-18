"""gzip every data/*.csv above 3 MB atomically (tmp name, verify, rename)."""
import os, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
D = os.path.join(common.ROOT, "data")
for p in glob.glob(os.path.join(D, "*.csv")):
    if os.path.getsize(p) > 3_000_000: common.gz_commit(p, p + ".gz")
