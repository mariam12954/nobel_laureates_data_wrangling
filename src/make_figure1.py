"""M3 - Task 6: Figure 1, laureates per decade by category (grouped bars, pandas plotting).

STATUS: READY BUT NOT RUN. Figure 1 must only be made from the FINAL validated prize table
(M2 prize rows + M4 cleaning + M5 decade column + M6 validation). M2's preview file is refused.

Input : --input <final prize table CSV>  (one row per laureate-prize; needs award_year, category;
        optional is_org and decade). If it has a 'decade' column (M5) that is used; otherwise the
        decade is derived from award_year (documented fallback).
Output: reports/figures/fig1_laureates_per_decade_by_category.png
        reports/visualization_notes.md  (the "Figure 1" section is added or replaced; other sections are kept)

Run from the project root (only when the final table exists):
    python src/make_figure1.py --input data/final/<final_prize_table>.csv
"""
import argparse
import logging
import os
import re

import matplotlib
matplotlib.use("Agg")                        # no window needed, we only save a file
import matplotlib.pyplot as plt
import pandas as pd

from provenance import cfg

log = logging.getLogger("pipeline")
FIG_NAME = "fig1_laureates_per_decade_by_category.png"
NOTES_HEADING = "### Figure 1 — Laureates per decade by category"


def check_input_allowed(path):
    """Refuse preliminary data: the approved figure must come from the final validated dataset."""
    if "preview" in os.path.basename(path).lower():
        raise ValueError(f"{path} is a preliminary file. Figure 1 waits for the final validated dataset.")


def load_prizes(path):
    df = pd.read_csv(path)
    df["award_year"] = pd.to_numeric(df["award_year"], errors="coerce")
    df = df.dropna(subset=["award_year", "category"]).copy()
    if "decade" in df.columns:               # M5's column, if it exists
        source = "decade column from M5"
    else:                                    # temporary replacement, same meaning: 1987 -> 1980
        df["decade"] = (df["award_year"] // 10 * 10).astype(int)
        source = "decade derived from award_year (M5 column not available)"
    return df, source


def count_per_decade(df):
    """Rows = decades (sorted), columns = categories (sorted), values = number of laureates.
    Organizations (all Peace prizes) are left out: they are not people. One row per laureate-prize,
    so a person who won twice is counted twice (once per prize)."""
    people = df[~df["is_org"].astype(bool)] if "is_org" in df.columns else df
    table = people.groupby(["decade", "category"]).size().unstack("category", fill_value=0)
    return table.sort_index().sort_index(axis=1), len(df) - len(people)


def draw(table, out_path, last_year):
    labels = [f"{d}s" for d in table.index]
    labels[-1] += "*"                                     # last decade is not finished
    plot_df = table.copy()
    plot_df.index = labels
    ax = plot_df.plot.bar(figsize=(12, 6), width=0.85)    # one bar per category inside each decade = grouped bars
    ax.set_title("Nobel laureates per decade by category (1901–%d)" % last_year)
    ax.set_xlabel("Decade of award year  (* = decade not complete)")
    ax.set_ylabel("Number of laureates (prize rows, people only)")
    ax.legend(title="Category", ncol=2)
    ax.grid(axis="y", alpha=0.3)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    plt.savefig(out_path, dpi=150)
    plt.close()


def make_note(table, source, n_orgs, last_year):
    """1-2 sentence finding, built from the numbers (never typed by hand)."""
    totals = table.sum(axis=1)
    top_dec = int(totals.idxmax())
    top_cat = table.loc[top_dec].idxmax()
    first = table.iloc[0].sum()
    full = table.iloc[:-1]                                # ignore the unfinished last decade for the "growth" claim
    return (f"{NOTES_HEADING}\n"
            f"The busiest decade is the {top_dec}s with {int(totals.max())} laureates (most in {top_cat}: "
            f"{int(table.loc[top_dec, top_cat])}), compared with {int(first)} in the {int(table.index[0])}s; "
            f"{full.sum(axis=1).idxmin()}s is the quietest complete decade ({int(full.sum(axis=1).min())}). "
            f"Economic Sciences only starts in {int(table['Economic Sciences'].replace(0, pd.NA).first_valid_index())}s, "
            f"and the last decade is incomplete (awards up to {last_year}).\n\n"
            f"_Data: final prize table, {source}. {n_orgs} organization rows excluded. Figure: reports/figures/{FIG_NAME}_\n")


def update_notes(path, note):
    """Replace the Figure 1 section if it exists, otherwise append. Other figures' notes stay untouched."""
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    pattern = re.compile(re.escape(NOTES_HEADING) + r".*?(?=\n### |\Z)", re.DOTALL)
    if pattern.search(old):
        new = pattern.sub(lambda m: note, old)
    else:
        new = (old.rstrip() + "\n\n" if old.strip() else "") + note
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Figure 1: laureates per decade by category (final data only)")
    parser.add_argument("--input", required=True, help="final validated prize table (CSV)")
    args = parser.parse_args(argv)
    check_input_allowed(args.input)
    config = cfg()
    df, source = load_prizes(args.input)
    table, n_orgs = count_per_decade(df)
    last_year = int(df["award_year"].max())
    out_path = os.path.join(config["paths"]["figures"], FIG_NAME)
    draw(table, out_path, last_year)
    note = make_note(table, source, n_orgs, last_year)
    update_notes(os.path.join(config["paths"]["reports"], "visualization_notes.md"), note)
    print(table.to_string())
    print("\nSaved:", out_path, "| Source of decade:", source)


if __name__ == "__main__":
    main()
