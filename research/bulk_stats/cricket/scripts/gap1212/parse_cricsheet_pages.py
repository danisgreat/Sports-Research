"""Parse saved Cricsheet pages (raw/gap_1212) -> data_gap_1212/cricsheet_stated_coverage.csv (coverage page: matches held / known per competition,
team, gender) and cricsheet_withheld_by_year.csv (downloads page: matches per year + 'withheld' count, Afghanistan restriction)."""
import gzip, re, csv, hashlib, sys, os
root = sys.argv[1]
def text(name):
    b = gzip.open(f"{root}/raw/gap_1212/{name}.gz").read()
    t = b.decode("utf8", "replace"); t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t); t = re.sub(r"&nbsp;", " ", t); t = re.sub(r"&#39;|&rsquo;", "'", t); t = re.sub(r"\s+", " ", t)
    return t, hashlib.sha256(b).hexdigest()
t, sha = text("cricsheet.org_coverage")
i = t.find("The numbers")
t = t[i:]
rows = []
sections = [("By Competition", "all"), ("Women’s matches", "female"), ("Men’s matches", "male"), ("By Team", "team")]
pos = []
for name, g in sections:
    j = t.find(name)
    pos.append((j, name, g))
pos.sort()
for k, (j, name, g) in enumerate(pos):
    end = pos[k + 1][0] if k + 1 < len(pos) else len(t)
    seg = t[j + len(name): end]
    for m in re.finditer(r"([A-Za-z0-9'’\-\.&\(\) ]+?) (\d+) of (\d+) ([\d\.]+|NaN)", seg):
        nm = m.group(1).replace("Competition Coverage %", "").strip()
        rows.append(dict(scope="team" if g == "team" else "competition", gender=g if g != "team" else "", name=nm, matches_held=m.group(2), matches_known=m.group(3), coverage_pct=m.group(4)))
with open(f"{root}/data_gap_1212/cricsheet_stated_coverage.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["scope", "gender", "name", "matches_held", "matches_known", "coverage_pct", "source_url", "retrieved_at", "source_type", "raw_sha256"]); w.writeheader()
    for r in rows: w.writerow({**r, "source_url": "https://cricsheet.org/coverage/", "retrieved_at": "2026-12-12", "source_type": "original", "raw_sha256": sha})
print("coverage rows", len(rows))
t, sha = text("cricsheet.org_downloads")
i = t.find("By Year"); j = t.find("By Country")
seg = t[i:j]
out = []
for m in re.finditer(r"(20\d\d) (?:(\d+) match(?:es)? withheld \(\?\) )?([\d,]+) JSON YAML (?:([\d,]+) JSON YAML )?(?:([\d,]+) JSON YAML)?", seg):
    out.append(dict(year=m.group(1), withheld=m.group(2) or "0", all_matches_available=m.group(3).replace(",", ""),
                    women_matches=(m.group(4) or "").replace(",", ""), men_matches=(m.group(5) or "").replace(",", "")))
with open(f"{root}/data_gap_1212/cricsheet_withheld_by_year.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["year", "withheld", "all_matches_available", "women_matches", "men_matches", "source_url", "retrieved_at", "source_type", "raw_sha256"]); w.writeheader()
    for r in out: w.writerow({**r, "source_url": "https://cricsheet.org/downloads/", "retrieved_at": "2026-12-12", "source_type": "original", "raw_sha256": sha})
print("year rows", len(out), [(r['year'], r['withheld'], r['all_matches_available']) for r in out if r['year'] >= '2021'])
