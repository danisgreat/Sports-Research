# Book-line corrections through 15 December 2026 AEDT

Rebuild from the repository root without network access.

```sh
python research/model_boost_2026_12_17/book_lines/build.py
python -m pytest -q research/model_boost_2026_12_17/book_lines/test_exam.py
```

The starting snapshot at commit `57ca2e955702385f4e298dc88707f5816e2aceec` reproduced the original 3,666-row exam byte for byte before corrections. Its BOOK_LINES.csv SHA-256 is `4e85e4dd56f8dd1026928ed8f3ad64af076534bde7042ed33d314ac70b55d6e8`. Original requests, outcomes, register lines and MATCHES.csv are unchanged.

| Disposition | Rows |
|---|---:|
| Original | 3,666 |
| Synthetic rows removed after correcting youth markers | −3 |
| Started after 15 December in Sydney | −100 |
| Finish by cutoff unverified | −4 |
| Corrected exam | 3,559 |

There are 716 cards with 714 game keys, spanning 29 July through 14 December by venue date. Of the 3,559 sides, 2,781 are logged and 778 are synthetic. Results comprise 1,786 wins, 1,752 losses, 12 pushes and nine voids. These counts include complementary sides and overlapping lines. They do not measure predictive skill.

## Contracts

- P-655 has two logged opposite sides of one line. Motor U20 −1.5 is home and Liberec U20 +1.5 is away. The previous parser read both as under 20 and generated two redundant complements. The corrected parser resolves Motor from the original club name when the provider omits the sponsor and verifies unchanged orientation.
- P-702 has two distinct lines. Aktobe U20 +4.5 is home and Torpedo U20 −3.5 is away. Only the −4.5 and +3.5 complements are synthetic. All four logged hockey handicaps retain the recorded grade. The other two totals on each card retain their original thresholds.
- P-074 Maccabi Herzliya U19 ML is a soccer winner, with no synthetic opposite side because of draws. This removes the third redundant complement. Standalone U20, U20.5 and O20 still parse as totals.

## Dates and consecutive games

The [early schedule](../../audit_2026_12_16/improve/early/joins.csv) and [late schedule](../../audit_2026_12_16/improve/late/forecast_order.csv) supersede a reporting date, neighbouring card date, series lower bound or four UTC date rollovers where a reviewed local schedule exists. 76 cards covering 360 retained rows changed calendar dates. For example, P-219 through P-224 move from the September 16 report to the August 31 MLB fixtures.

[AHL_SCHEDULE.csv](AHL_SCHEDULE.csv) records the original fixture identities for seven included games and one held game. P-528 is the October 2 Cleveland season opener 1029073, not the October 5 report. P-644 in Abbotsford starts November 10 local and November 11 UTC. P-673 in Rochester identifies November 14 game 1029315, distinct from 1029304 on the previous night.

The hockey validator now uses the venue date of the provider's UTC start and both teams in their scheduled order. Missing or ambiguous candidates leave the result unmatched. The matcher never inspects scores or grades. Tests construct adjacent games around each included AHL fixture without any outcome columns and check that missing and duplicate matches remain unresolved. The earlier report did not name the two originally misjoined cards, so this audit covers every AHL fixture. The original private Flashscore table is unavailable here. The historical 284-row hockey metrics have not been recomputed on the corrected 250-row hockey subset.

## Cutoff and limitations

[HELD_OUT.csv](HELD_OUT.csv) preserves all 25 held games. A North American December 15 date can fall on December 16 AEDT. The China NBL game scheduled at 22:30 AEDT on December 15 lacks a verified finish before midnight. Neither it nor the post-cutoff games enters this exam.

The older match ledger still uses score agreement to select some dates outside the revised schedule joins. 858 retained rows have a MATCHED_ date basis, including 21 series lower bounds. Another 244 use a reporting date. Treat these as historical diagnostics. A strict pregame comparison should independently establish the schedule and pre-start data availability first. This exam must stay separate from fitting and model selection.
