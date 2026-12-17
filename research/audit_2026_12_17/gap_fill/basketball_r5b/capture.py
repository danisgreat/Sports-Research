#!/usr/bin/env python3
"""Re-runnable capture for basketball_r5b. Every fetch is cached in ~/sports_private_data/audit_20261217/gap_fill/basketball_r5b/raw/
and written to a receipts.csv beside it. Plain User-Agent sports-research-gapfill/1.0, one request every 3-5 s per host.
  1. capture_cbf.py  - cz.basketball women's 1. liga pages, seasons 2011/12-2023/24 (+2024/25, 2025/26 for cross-check)
  2. capture_nkl.py  - nkl.lt schedule pages, seasons 2011/12-2015/16 (+2016/17, 2024/25 for cross-check)
  3. Wikipedia evidence pages (en ELW 2011-12..2017-18, lt NKL 2013-14..2015-16 + main article, fi I-divisioona 2014-15, 2015-16)
     were fetched with curl into raw/wiki/ (listed in sources.csv); they give no rows except the team-882 name.
  capture_browser.js was used only to explore tulospalvelu.basket.fi (JS-only; seasons from 2021-22 only, no rows taken)."""
import subprocess, sys, os
here = os.path.dirname(os.path.abspath(__file__))
subprocess.run([sys.executable, '-I', os.path.join(here, 'capture_cbf.py'), *map(str, range(2011, 2026))], check=True)
subprocess.run([sys.executable, '-I', os.path.join(here, 'capture_nkl.py')], check=True)
