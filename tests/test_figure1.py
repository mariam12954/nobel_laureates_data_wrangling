"""Tests for src/make_figure1.py (M3, Task 6). Uses small made-up tables, no real data needed."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import make_figure1 as f1   # noqa: E402
import pytest               # noqa: E402


def fake_prizes():
    return pd.DataFrame({
        "award_year": [1901, 1905, 1911, 1999, 2000, 2001],
        "category": ["Physics", "Peace", "Physics", "Physics", "Peace", "Peace"],
        "is_org": [False, False, False, False, True, False],
    })


def test_decade_is_derived_from_award_year(tmp_path):
    p = tmp_path / "x.csv"
    fake_prizes().to_csv(p, index=False)
    df, source = f1.load_prizes(str(p))
    assert df["decade"].tolist() == [1900, 1900, 1910, 1990, 2000, 2000]
    assert "derived" in source


def test_existing_decade_column_from_m5_is_used(tmp_path):
    p = tmp_path / "x.csv"
    d = fake_prizes(); d["decade"] = 1234
    d.to_csv(p, index=False)
    df, source = f1.load_prizes(str(p))
    assert set(df["decade"]) == {1234} and "M5" in source


def test_counts_exclude_organizations_and_fill_zeros():
    d = fake_prizes(); d["decade"] = d["award_year"] // 10 * 10
    table, n_orgs = f1.count_per_decade(d)
    assert n_orgs == 1
    assert table.loc[2000, "Peace"] == 1 and table.loc[1910, "Peace"] == 0     # org not counted, missing -> 0
    assert table.index.is_monotonic_increasing


def test_notes_section_is_replaced_not_duplicated(tmp_path):
    notes = tmp_path / "n.md"
    notes.write_text("### Figure 4 — other\ntext\n", encoding="utf-8")
    f1.update_notes(str(notes), f"{f1.NOTES_HEADING}\nfirst\n")
    f1.update_notes(str(notes), f"{f1.NOTES_HEADING}\nsecond\n")
    out = notes.read_text(encoding="utf-8")
    assert out.count(f1.NOTES_HEADING) == 1 and "second" in out and "first" not in out
    assert "Figure 4" in out                                                     # M1's section kept


def test_preliminary_preview_file_is_refused():
    with pytest.raises(ValueError):
        f1.check_input_allowed("data/interim/nobel_prize_preview.csv")
    with pytest.raises(SystemExit):                      # --input is required, no silent default
        f1.main([])
    with pytest.raises(ValueError):
        f1.main(["--input", "data/interim/Nobel_Prize_Preview.csv"])
    f1.check_input_allowed("data/final/nobel_laureates.csv")   # a final file name passes
