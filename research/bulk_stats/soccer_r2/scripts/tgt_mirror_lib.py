"""Whitelist helpers (copied from tgt_mirror.py, which runs on import and cannot be imported)."""
import csv, io
XG_KEEP = {"division", "matchdate", "matchtime", "hometeam", "awayteam", "fthome", "ftaway", "ftresult", "hthome", "htaway", "htresult", "homeshots", "awayshots", "hometarget", "awaytarget",
           "homefouls", "awayfouls", "homecorners", "awaycorners", "homeyellow", "awayyellow", "homered", "awayred"}
def whitelist(keep):
    def f(body):
        try: text = body.decode("utf-8")
        except UnicodeDecodeError: text = body.decode("latin-1")
        rd = csv.reader(io.StringIO(text)); hdr = next(rd)
        idx = [i for i, h in enumerate(hdr) if h.strip().lower().lstrip("﻿") in keep]
        out = io.StringIO(); w = csv.writer(out, lineterminator="\n")
        w.writerow([hdr[i] for i in idx])
        for row in rd:
            if row: w.writerow([row[i] if i < len(row) else "" for i in idx])
        return out.getvalue().encode("utf-8")
    return f
