"""Unit tests for src/text_features.py and src/parse_wiki.py (M3, Task 5).

No network, no raw files touched. Covers: footnote stripping, count parsing, hint extraction,
keyword extraction and edge cases.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from text_features import (strip_footnotes, get_note_ids, parse_count_text, extract_hints,
                           extract_keywords, add_keyword_columns, hints_table)   # noqa: E402
from parse_wiki import parse_country_table                                       # noqa: E402


# ---------------------------------------------------------------- footnote stripping
@pytest.mark.parametrize("raw, expected", [
    ("United States[Note 1]", "United States"),
    ("426 (429)[Note 1]", "426 (429)"),
    ("France[1][2]", "France"),                          # several markers in a row
    ("Poland [a] ", "Poland"),                           # letter marker + extra spaces
    ("Germany[citation needed]", "Germany"),
    ("Japan", "Japan"),                                  # nothing to remove
    ("", ""),
    (None, ""),                                          # edge: missing value
    (float("nan"), ""),                                  # edge: NaN from pandas
])
def test_strip_footnotes(raw, expected):
    assert strip_footnotes(raw) == expected


def test_strip_footnotes_keeps_normal_brackets_free_text():
    # round brackets are NOT footnotes and must survive
    assert strip_footnotes("426 (429)") == "426 (429)"


def test_get_note_ids():
    assert get_note_ids("426 (429)[Note 1]") == [1]
    assert get_note_ids("34") == []


# ---------------------------------------------------------------- count parsing
def test_laureates_and_prizes_are_kept_apart():
    r = parse_count_text("426 (429)[Note 1]")
    assert (r["laureates_min"], r["laureates_max"], r["prizes"]) == (426, 426, 429)
    assert r["prizes_stated"] is True and r["is_range"] is False


def test_plain_number_means_prizes_equal_laureates_but_not_stated():
    r = parse_count_text("116")
    assert r["laureates_min"] == 116 and r["prizes"] == 116 and r["prizes_stated"] is False


def test_range_is_preserved_not_collapsed():                 # Taiwan "1–6"
    r = parse_count_text("1–6[Note 4]")
    assert (r["laureates_min"], r["laureates_max"]) == (1, 6)
    assert r["is_range"] is True and r["prizes"] is None     # no invented prize number


def test_thousands_separator_and_hyphen_range():
    assert parse_count_text("1,234 (1,300)")["prizes"] == 1300
    assert parse_count_text("2-4")["laureates_max"] == 4


@pytest.mark.parametrize("bad", ["many", "", "n/a", "12 laureates"])
def test_bad_count_raises_instead_of_becoming_zero(bad):
    with pytest.raises(ValueError):
        parse_count_text(bad)


# ---------------------------------------------------------------- parse the table (small fake HTML)
TABLE_HTML = """<div class="mw-parser-output"><table>
<tr><th>Country</th><th>Number of Nobel laureates (number of Nobel Prizes)</th></tr>
<tr><td>United States</td><td>426 (429)<sup>[Note 1]</sup></td></tr>
<tr><td>Germany</td><td>116</td></tr>
<tr class="mw-empty-elt"></tr>
<tr><td>Taiwan</td><td>1–6<sup>[Note 4]</sup></td></tr>
<tr><td>Broken</td><td>unknown</td></tr>
</table></div>"""


def test_parse_country_table_keeps_good_rows_and_reports_skipped():
    df, skipped = parse_country_table(TABLE_HTML)
    assert df["country"].tolist() == ["United States", "Germany", "Taiwan"]
    assert bool(df.loc[df.country == "Taiwan", "is_range"].item())
    assert df.loc[0, "prizes"] == 429
    assert df.loc[0, "has_footnote"] and not df.loc[1, "has_footnote"]
    assert len(skipped) == 2                                  # empty spacer row + the unreadable "unknown"
    assert pd.isna(df.loc[df.country == "Taiwan", "prizes"]).item()


def test_parse_country_table_fails_loudly_if_layout_changes():
    with pytest.raises(ValueError):
        parse_country_table("<html><table><tr><th>Other</th></tr></table></html>")


# ---------------------------------------------------------------- historical names and "now" notes
def test_hint_historical_name_and_now_note():
    kinds = {(h["hint_type"], h["value"]) for h in
             extract_hints("Gerhart Hauptmann , born in Prussia , now Poland , Literature, 1912")}
    assert ("historical_name", "Prussia") in kinds and ("now_note", "Poland") in kinds


def test_hint_british_india_and_parenthesis_now():
    kinds = {(h["hint_type"], h["value"]) for h in
             extract_hints("Rudyard Kipling , born in British India (now in India), Literature, 1907")}
    assert ("historical_name", "British India") in kinds and ("now_note", "India") in kinds


def test_hint_longest_historical_name_wins():
    values = [h["value"] for h in extract_hints("born in the Kingdom of Prussia (now in Poland)")
              if h["hint_type"] == "historical_name"]
    assert values == ["Kingdom of Prussia"]                   # not also a second "Prussia"


def test_hint_then_note_and_modern_day():
    h = extract_hints("born in Ukraine, then a part of Soviet Union , Literature, 2015")
    assert ("then_note", "Soviet Union") in {(x["hint_type"], x["value"]) for x in h}
    h = extract_hints("born in Dolac , Austria-Hungary (modern-day Bosnia and Herzegovina ) , Literature, 1961")
    assert ("now_note", "Bosnia and Herzegovina") in {(x["hint_type"], x["value"]) for x in h}


def test_hint_footnote_inside_text_is_ignored():
    assert extract_hints("born in Prussia[3] , now Poland")[0]["value"] == "Prussia"


@pytest.mark.parametrize("text", ["", None, "Marie Curie , Physics, 1903", "knowing now is better"])
def test_no_hint_when_nothing_to_find(text):
    assert extract_hints(text) == []                          # lower-case 'now' is not a place


def test_hints_table_has_one_row_per_hint():
    t = hints_table([("A", "born in Prussia , now Poland"), ("B", "nothing here")])
    assert t["laureate"].tolist() == ["A", "A"] and list(t.columns)[:3] == ["laureate", "hint_type", "value"]


# ---------------------------------------------------------------- keyword extraction
def test_keywords_physics():
    got = extract_keywords("for the discovery of the quantum Hall effect using a laser", "Physics")
    assert "quantum" in got and "laser" in got


def test_keywords_are_category_specific():
    text = "for his work on cancer immunotherapy"
    assert "cancer" in extract_keywords(text, "Physiology or Medicine")
    assert extract_keywords(text, "Physics") == []            # same text, wrong field -> no medical keyword


def test_keyword_matching_ignores_case_and_matches_word_starts_only():
    assert "nuclear" in extract_keywords("NUCLEAR structure", "Physics")
    assert "genetics" not in extract_keywords("a general theory", "Physiology or Medicine")   # 'gene' inside 'general'
    assert "markets" in extract_keywords("analyses of Markets with asymmetric information", "Economic Sciences")


def test_keywords_edge_cases_never_crash():
    assert extract_keywords(None, "Physics") == []
    assert extract_keywords(float("nan"), "Physics") == []
    assert extract_keywords("", "Physics") == []
    assert extract_keywords("quantum", "Not a category") == []
    assert extract_keywords("quantum", None) == []


def test_several_keywords_in_one_motivation():
    got = extract_keywords("for the synthesis of protein using catalysis", "Chemistry")
    assert {"synthesis", "protein", "catalysis"} <= set(got)


def test_add_keyword_columns_one_column_per_prize_row():
    df = pd.DataFrame({"motivation": ["for the laser", None, "for peace work"],
                       "category": ["Physics", "Physics", "Peace"]})
    out = add_keyword_columns(df)
    assert len(out) == 3 and out["field_keywords"].tolist() == ["laser", "", "peace"]
    assert out["n_field_keywords"].tolist() == [1, 0, 1]
    assert "field_keywords" not in df.columns                 # input table not modified


# ---------------------------------------------------------------- REGRESSION tests for the corrected hint regex (Task 3)
def values(text, kind):
    return [h["value"] for h in extract_hints(text) if h["hint_type"] == kind]


def reviews(text, kind):
    return [h["review"] for h in extract_hints(text) if h["hint_type"] == kind]


@pytest.mark.parametrize("text, expected", [
    ("Lev Landau , born in Baku Governorate (Russian Empire), now Azerbaijan, Physics, 1962", "Azerbaijan"),
    ("Simon Kuznets , now Belarus, Economics, 1971", "Belarus"),
    ("X , born in Prussia, now Poland, Physiology or Medicine, 1950", "Poland"),
    ("X , born in Prussia, now Poland, Economic Sciences, 1990", "Poland"),
    ("Y , now the Czech Republic , Peace, 1905", "Czech Republic"),
    ("Lê Đức Thọ , born in French Indochina (now Vietnam) , Peace, 1973 (declined)", "Vietnam"),
])
def test_prize_category_never_leaks_into_now_value(text, expected):     # old bug: 'Azerbaijan, Physics'
    assert values(text, "now_note") == [expected]


def test_then_and_now_in_one_phrase_are_split():                       # old bug: 'Russian Empire now Ukraine'
    text = "Z , born in then Russian Empire now Ukraine , Physiology or Medicine, 1908"
    assert values(text, "then_note") == ["Russian Empire"]
    assert values(text, "now_note") == ["Ukraine"]


def test_city_and_country_is_kept_whole_and_flagged_for_m4():
    got = extract_hints("Fritz Pregl , born in Laibach , Austria-Hungary (modern-day Ljubljana , Slovenia ) , Chemistry, 1923")
    now = [h for h in got if h["hint_type"] == "now_note"]
    assert [h["value"] for h in now] == ["Ljubljana, Slovenia"]          # not cut at the comma, not reduced to Slovenia
    assert now[0]["review"] == "city_and_country"
    assert values("Andrew Schally , born in Vilnius, Poland (now Vilnius, Lithuania) , Medicine, 1977", "now_note") == ["Vilnius, Lithuania"]


def test_historical_name_without_now_note_is_flagged_not_guessed():
    got = extract_hints("Simon Kuznets , born in Belarus, then a part of Russian Empire , Economics, 1971")
    hist = [h for h in got if h["hint_type"] == "historical_name"]
    assert hist[0]["value"] == "Russian Empire" and "no_now_note" in hist[0]["review"]
    assert not [h for h in got if h["hint_type"] == "now_note"]           # nothing invented


def test_several_historical_names_and_citizenship_are_flagged():
    text = "Lev Landau , born in Baku Governorate (Russian Empire), now Azerbaijan, laureate when citizen of the Soviet Union , Physics, 1962"
    got = {h["value"]: h["review"] for h in extract_hints(text) if h["hint_type"] == "historical_name"}
    assert "several_historical_names" in got["Russian Empire"]
    assert "citizenship_not_birth" in got["Soviet Union"] and "citizenship_not_birth" not in got["Russian Empire"]


def test_unknown_then_value_is_kept_and_flagged():
    got = extract_hints("Serge Haroche , born in Morocco, then under French protectorate , Physics, 2012")
    assert got == [{"hint_type": "then_note", "value": "French protectorate", "review": "value_not_in_historical_list"}]


def test_hints_never_contain_a_country_mapping():
    # M4 owns the mapping: M3's table only holds the text found, plus review reasons
    t = hints_table([("A", "born in Prussia , now Poland , Literature, 1912")])
    assert list(t.columns) == ["laureate", "hint_type", "value", "review_reason", "source_text"]


def test_real_hints_file_has_no_category_words_in_values():
    path = ROOT / "data" / "interim" / "wiki_historical_hints.csv"
    if not path.exists():
        pytest.skip("run src/parse_wiki.py first")
    vals = pd.read_csv(path)["value"].astype(str)
    bad = vals.str.contains(r"Physics|Chemistry|Literature|Peace|Economics|Medicine", regex=True)
    assert not bad.any(), vals[bad].tolist()
