# Supplemental scored evidence

The revised pass recovered 6,901 source rows in 15 of the 107 scopes previously lacking dated evidence. This adds 66 competition-year cells and leaves 92 scopes open before other passes. These counts measure evidence availability. They do not establish season completeness or predictive skill.

[Scope totals](summary.csv) · [Outstanding year slices](remaining.csv) · [Access decisions](source_decisions.csv) · [Admitted download](sources.csv) · [Private output hashes](files.csv)

## Access correction and reproduction

The original downloader made requests before running the repository access checks. Its full inputs and derived tables were removed from use and preserved separately under ~/sports_private_data/audit_20261216/quarantine_expanded_unchecked. The revised audit checked 209 paths. It excluded 28 blocked paths on Football-Data and Tennis-Data and 38 unknown paths on TennisExplorer. The only new download retained was a fresh copy of [international results](https://github.com/martj42/international_results) using ml.source_access.fetch, which checks the URL and redirect destinations. The previous expanded counts and derived files are superseded.

Run fetch.py, build.py and check.py in order. The private expanded directory contains source_paths.txt for re-auditing previously observed URLs. The builder admits only positively checked source URLs and verifies the newly downloaded file against its receipt. The checker verifies all retained score URLs, identifiers, calendar limits, output counts and child table keys. All scored files and derived data stay in ~/sports_private_data/audit_20261216/expanded.

## Interpretation and gaps

- Published international football scores may include extra time. AFF Championship and ASEAN Championship are grouped together. The repository v30.1 qualifying stage supplies two UEFA qualifying subsets. The full build runs ml.bulk.derived.features on those subsets, generating 1,348 team rows using earlier dates within the competition and season. Home designation follows the schedule without neutral-site corrections.
- The bulk_stats Cricsheet records include 512 regulation innings, 4,442 batting rows and 3,137 bowling rows. The additional rates use source legal balls, dots, conceded runs and batter balls faced. ODI tri-series is a broad format group. The source series is retained in detail. Runs are innings totals in batting order and are unsuitable as a generic winner label after target revisions.
- AHL coverage consists of Calder Cup playoff box scores from ice_hockey_r2, with team order as printed. Bledisloe coverage is a partial Australia–New Zealand Rugby Championship subset from RugbyPass. NFL and NBA preseason rows require an explicit away designation with a score consistent with the recorded win or loss. NHL rows failed that requirement. Wikipedia source URLs are preserved for attribution under CC BY-SA.
- Calendar evidence is restricted to 17 December 2011 through 14 December 2026 inclusive. Both requested boundary days are held out here because calendar labels alone cannot resolve exact AEDT availability. The files are historical research only. No release was refitted.
