"""AUDIT-METRICS-v1: the descriptive audit tables are computed as documented."""
import csv

import pytest

from ml import audit_metrics as A

HEAD = ("row_id", "card", "rank", "date", "week", "era", "sport", "family", "direction", "contract", "p", "grade")


def rows_file(tmp_path, rows):
    path = tmp_path / "ROWS.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEAD)
        writer.writerows(rows)
    return path


def soccer(i, card, rank, direction, p, grade):
    return (f"R{i:05d}", card, rank, f"2026-10-{1 + i // 2:02d}", "2026-W40", "E4", "Soccer", "TOTAL", direction,
            f"Total {direction.title()} 2.5 [CHAT-G{i:04d}]", p, grade)


def test_only_decisive_rows_are_loaded_and_ranks_are_tallied(tmp_path):
    path = rows_file(tmp_path, [soccer(0, "P-700", 1, "OVER", 0.6, "WIN"), soccer(1, "P-700", 2, "UNDER", 0.4, "LOSS"),
                                soccer(2, "P-701", 1, "OVER", "", "PUSH"), soccer(3, "P-701", 2, "UNDER", "", "WIN")])
    rows = A.load(path)
    assert len(rows) == 3
    table = {(r["group"], r["value"], r["slot"]): r for r in A.top2_by_group(rows)}
    assert table[("ALL", "ALL", "RANK_1")]["wins"] == 1 and table[("ALL", "ALL", "RANK_1")]["rows"] == 1
    assert table[("ALL", "ALL", "TOP_TWO")]["rows"] == 3 and table[("ALL", "ALL", "TOP_TWO")]["wins"] == 2
    assert table[("ALL", "ALL", "TOP_TWO")]["rows_with_p"] == 2


def test_wilson_interval_and_bands():
    lo, hi = A.wilson(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-4) and hi == pytest.approx(0.7634, abs=1e-4)
    assert A.band_of(0.55) == "0.55-0.60" and A.band_of(0.5499) == "0.50-0.55" and A.band_of(0.95) == "0.90-1.00"


def test_line_base_rate_uses_earlier_cards_only(tmp_path):
    # Forty cards, each with the Over 2.5 winning: the base rate of card k is (k + 1) / (k + 2) from the k earlier cards.
    data = [soccer(i, f"P-{600 + i}", 1, "OVER", 0.5, "WIN") for i in range(40)]
    table = A.line_base_rate(A.load(rows_file(tmp_path, data)), min_prior=10)
    assert table[0]["scope"] == "ALL" and table[0]["rows"] == 30 and table[0]["card_brier"] == 0.25
    expected = sum((1 - (k + 1) / (k + 2)) ** 2 for k in range(10, 40)) / 30
    assert table[0]["line_base_rate_brier"] == pytest.approx(expected, abs=1e-4)


def test_two_rows_of_one_card_never_inform_each_other(tmp_path):
    data = []
    for i in range(12):
        data += [soccer(2 * i, f"P-{600 + i}", 1, "OVER", 0.5, "WIN"), soccer(2 * i + 1, f"P-{600 + i}", 0, "OVER", 0.5, "WIN")]
    lined = A.line_base_rate(A.load(rows_file(tmp_path, data)), min_prior=20)
    assert lined == []  # only two cards (four rows) have 20 earlier same-line rows: below the 30-row reporting floor


def test_facts_missing_share(tmp_path):
    path = tmp_path / "FACTS.csv"
    path.write_text("card_key,game_id,side,field,value,source,observed_at,status\n"
                    "K,G,HOME,opponent_strength,MISSING,no figure,,\nK,G,AWAY,opponent_strength,missing,no figure,,\n"
                    "K,G,HOME,rest_days,2,https://x,2026-11-20T15:20:00+11:00,\n", encoding="utf-8")
    table = {r["field"]: r for r in A.facts_missing(path)}
    assert table["opponent_strength"]["missing_share"] == 1.0 and table["rest_days"]["missing_share"] == 0.0
    assert table["ALL_FIELDS"]["missing"] == 2 and table["ALL_FIELDS"]["rows"] == 3


def test_an_existing_output_folder_is_refused(tmp_path):
    path = rows_file(tmp_path, [soccer(0, "P-700", 1, "OVER", 0.6, "WIN")])
    with pytest.raises(SystemExit):
        A.main(["--rows", str(path), "--out", str(tmp_path)])
