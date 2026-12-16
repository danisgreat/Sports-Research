# Detail recovery and verification

[Coverage](coverage.csv) counts games in the installed private tables. Each denominator counts distinct eligible results captured in that schedule. The SHA-256 value identifies the exact private `tables/SHA256.json`. A receipt alone does not count as a usable game.

- KBL detail rows must sum to both final scores. The team and player endpoints are separate. The overlap is the number of games with both sets of statistics.
- J1 match cards must agree with the schedule date and score. Half-time and second-half goals must sum to the final. Corner counts require two numeric values. Two starting lineups require eleven entries per side. Player names by themselves do not establish cross-season identity.
- The 15 December AEDT cutoff applies to match history. Detail pages fetched later are historical observations. They cannot prove what was available to an analyst before kickoff.

The first collectors stopped after source admission failures. A missing-only recovery started on 17 December. The private `resume_0036.log` records its progress and `finish_recovery_0036.log` records the follow-up build. Both are under `~/sports_private_data/audit_20261216`. Coverage changes only when a snapshot passes the build, reconciliation, replay and readback checks. Failed requests and incomplete pages remain gaps.

When no collector or build is running, the reproducible recovery command from the repository root is `python -c "from ml.bulk.audit_capture import recover; recover()"` followed by `python -m ml.bulk.audit_refresh`. The collector deduplicates URLs, skips existing receipts and stops work on a provider after a batch with no success. It respects the repository's source admission checks.
