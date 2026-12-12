"""Build the tables for matches that are in the 12 Dec 2026 Cricsheet archive but not in the 9 Dec archive (the one the main
tables were built from), restricted to start date <= 2026-12-09. Uses the unmodified cricket/build.py logic (exec'd with two
substitutions: member filter + archive sha of the FULL 12 Dec archive) so columns are identical to the main tables.
usage: python3 -I build_delta_1212.py <cricket dir> <all_json_1212.zip> <old zip>"""
import sys, os, zipfile, json, hashlib, re
root, newzip, oldzip = sys.argv[1:4]
cut = "2026-12-09"
a, b = zipfile.ZipFile(newzip), zipfile.ZipFile(oldzip)
old = {n for n in b.namelist() if n.endswith(".json")}
keep = []
for n in sorted(a.namelist()):
    if n.endswith(".json") and n not in old:
        d = json.loads(a.read(n)); dates = d["info"].get("dates", [])
        if dates and dates[0] <= cut: keep.append(n)
print("delta members:", len(keep), keep)
sha = hashlib.sha256(open(newzip, "rb").read()).hexdigest()
out = os.path.join(root, "data_gap_1212/delta_20261212"); os.makedirs(out + "/data", exist_ok=True)
src = open(os.path.join(root, "build.py")).read()
src = src.replace("zsha=hashlib.sha256(open(ZP,'rb').read()).hexdigest()", f"zsha={sha!r}")
src = src.replace("for name in sorted(x for x in z.namelist() if x.endswith('.json')):", f"for name in sorted(x for x in z.namelist() if x in KEEP):")
assert "KEEP" in src and sha in src
src = src.replace("import shutil; shutil.copy(PEOPLE+'/people.csv','data/people.csv'); shutil.copy(PEOPLE+'/names.csv','data/people_name_variants.csv')", "")
os.chdir(out)
sys.argv = ["build.py", newzip, "."]
exec(compile(src, "build.py(delta)", "exec"), {"KEEP": set(keep), "__name__": "__main__"})
open("MEMBERS.txt", "w").write("\n".join(keep) + "\n")
