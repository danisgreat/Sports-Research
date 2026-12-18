"""Counts per new table family x competition class x year (rows, rows with serve stats) -> data/coverage_new_sources_1212.csv. Offline."""
import csv, gzip, glob, os, re, collections
csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
def rd(p): return csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline=""))
def cls(fam, r):
    lv, n = r["tourney_level"], r["tourney_name"]
    if "challenger" in fam: return "ATP Challenger"
    if "futures" in fam: return "ITF men (M15/M25)" if lv in ("15", "25") else "ITF men other (" + lv + ")"
    if "quali" in fam and fam.startswith("tml_site_atp"): return "ATP qualifying (" + {"G": "Grand Slam", "M": "Masters 1000", "500": "ATP 500", "250": "ATP 250", "A": "ATP other"}.get(lv, lv) + ")"
    if fam.startswith("sackmann_wta_qual_itf"):
        return {"C": "WTA 125 / challenger-level", "I": "WTA qualifying/other", "F": "WTA Finals", "G": "Slam qualifying", "P": "WTA premier qual", "PM": "WTA mandatory qual", "W": "ITF women $60k+"}.get(lv, "ITF women / qualifying (" + lv + ")")
    atp = {"G": "Grand Slam", "M": "ATP Masters 1000", "F": "ATP Finals", "A": "ATP other (United Cup/Laver/Next Gen)", "250": "ATP 250", "500": "ATP 500", "D": "Davis Cup", "O": "Olympics"}
    wta = {"G": "Grand Slam", "1000": "WTA 1000", "F": "WTA Finals", "500": "WTA 500", "250": "WTA 250", "D": "Billie Jean King Cup", "O": "Olympics", "W": "WTA 125"}
    base = (wta if "wta" in fam else atp).get(lv, lv)
    if "United Cup" in n: return "United Cup"
    if "Laver" in n: return "Laver Cup"
    if "Next" in n and "Gen" in n: return "Next Gen ATP Finals"
    return base
out = collections.Counter(); outs = collections.Counter()
for p in sorted(glob.glob(D + "/tml_site_*_20*.csv.gz") + glob.glob(D + "/sackmann_atp_*_20*.csv.gz") + glob.glob(D + "/sackmann_wta_*_20*.csv.gz")):
    fam = re.sub(r"_(20\d\d)\.csv\.gz", "", os.path.basename(p)); y = re.search(r"_(20\d\d)\.csv", p).group(1)
    for r in rd(p):
        k = (fam, cls(fam, r), y); out[k] += 1; outs[k] += bool(r["w_svpt"])
with open(D + "/coverage_new_sources_1212.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["table_family", "competition_class", "file_year", "matches", "matches_with_serve_stats"])
    for k in sorted(out): w.writerow(list(k) + [out[k], outs[k]])
print(len(out), "rows written")
