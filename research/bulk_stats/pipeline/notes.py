"""Append an automated snapshot note to ROUND2.md and CHANGELOG.md. usage: notes.py REPO ROUND NFILES"""
import sys, datetime, re
repo, rnd, n = sys.argv[1:4]; d = datetime.datetime.utcnow().strftime('%-d %B %Y')
r2 = f'{repo}/research/bulk_stats/ROUND2.md'
open(r2, 'a').write(f"\n## Update of {d} (automated snapshot, {rnd})\n\nTables extracted offline from the raw downloads that had finished, rebuilt player-by-year tables for the sources with builders, checked (price/secret/header scans, source audit at fetch time, full tests) and pushed by `research/bulk_stats/pipeline/pipeline.sh` at the owner's request ({n} changed files). Values as recorded; per-folder READMEs and `GAPS_1212.md` list sources, licences, checks and gaps.\n")
cl = f'{repo}/CHANGELOG.md'; t = open(cl).read()
entry = (f"## {d} (automated snapshot, {rnd}) — bulk statistics (owner request; no version change)\n\n"
         "Owner: push the finished data in rounds. [Index](research/bulk_stats/ROUND2.md).\n"
         f"- Automated extraction, checks and push of {n} changed files; sources audited, values as recorded.\n"
         "- FREEZE-v2 holds: no statistical, selection or kit change.\n\n")
m = re.search(r'^## ', t, re.M)
open(cl, 'w').write(t[:m.start()] + entry + t[m.start():])
