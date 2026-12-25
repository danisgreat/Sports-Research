# The 420-game benchmark, rebuilt on 23 December 2026

**It reproduces.** Rebuilding all six methods from the selector package's own code gave the same two picks and the same chances on every one of the 420 games.

| Method | At least one win | Both win | Choices that differ from the archive |
|---|---:|---:|---:|
| main | 354 | 138 | 0 |
| previous challenger | 354 | 141 | 0 |
| primary selector | 353 | 142 | 0 |
| uncalibrated | 354 | 139 | 0 |
| lag42 | 353 | 139 | 0 |
| weighted | 340 | 144 | 0 |

- `verify.py` itself stops, because it compares files byte for byte. This computer writes Windows line endings and has newer library versions than the pinned ones. The six replays above were run directly from `original/run.py` and `replay.py`.
- `check.py` stops at an exact comparison of the refitted settings. The largest gap is 1 in 10^17, which is rounding. With that line replaced by a measurement, its remaining checks pass.
- The input was this morning's release of the project, not the older commit the package names.
- These games have been studied many times. They show whether the code still works, not how good the method is on new games.
