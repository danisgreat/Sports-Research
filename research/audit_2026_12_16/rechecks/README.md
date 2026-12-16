# Historical sporting rechecks on 17 December AEDT

All 84 recorded grades agreed with fresh recomputation. They cover 17 cards and 80 distinct card, label and side combinations. Four Djurgården–Timrå sides appear in both the original and replacement evidence batches. They count once for analysis. The later outcome batch is documented in the [6 December follow-up](../../verification/audit_2026-12-06-2/REPORT.md).

[Grades](grades.csv) links each original source digest to the new [evidence receipts](evidence.csv) through the source key. The rebuilt receipts use only directly admitted responses via `ml.source_access.fetch`. The first round used generic HTTP before source admission was checked. Its downloaded bytes are excluded from this replay. StatMuse supplies the NHL and NBA scores. The Futbol24 full-time and half-time headings supply soccer scores. For Augsburg the commentary contains nine explicit corner awards, excluding descriptions of shots into a corner of the goal. This is a commentary count with no operator confirmation. Liiga supplies both Finnish scores. Inside the Rink supplies AHL results and HockeyNews displays both SHL finals. Some secondary sources may rely on common upstream data. Cricket totals use the first batting team and sum delivery runs from Cricsheet, including extras. Australia made 40 after six overs and 164 in total. Perth made 50 and 123. Team scores on the cricket rows use batting order.

This check does not recover the original capture bytes. None of the 12 earlier redownloads matched a missing original digest. The 17 cards retain their existing admission, timing, settlement and exclusion status. These checks cannot establish first play, source availability at forecast time or prospective performance. These are retrospective records excluded from training.

## Remaining ZIP identity conflicts

- The Limoges candidate in the supplied archive lists 15 December 2026. The request specifies 16 November AEDT. A time-zone conversion cannot explain a one-month gap. No merge or grade.
- [Sri Lanka chose to field](https://www.rediff.com/sports/commentary/2026/dec/16/ind-vs-sl-2nd-odi-live-sri-lanka-opt-to-field-siraj-returns/c7de9a4254a9fe2f871992b0eed43e8b) in the India–Sri Lanka ODI. India batted first. Both supplied markets specify Strikers, who were not a participant. No substitution or grade.

## Replay

Run `python audit.py` here with beautifulsoup4 installed. It checks the SHA-256 of each private source response in `../one_chat_captures/2026-12-17-rechecks-admitted` relative to the repository root and reads the existing intake and outcomes. The original rows remain unchanged. The two CSVs are derived outputs. The optional collector `python capture.py` only fetches sources without metadata. Responses obtained later may differ. The source archives from [Cricsheet](https://cricsheet.org/downloads/) and the scoreboard feeds can contain other dates. Only the specified event IDs were used.
