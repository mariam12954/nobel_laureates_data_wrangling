"""M3 - Task 2 and Task 3 outputs: parse the CACHED Wikipedia page (no network if the cache exists).

Writes
  data/interim/wiki_country_counts.csv      the country table, cleaned (Task 2)
  data/interim/wiki_historical_hints.csv    historical names and "now ..." notes for M4 (Task 3)

Run from the project root:   python src/parse_wiki.py
"""
import logging
import os
import re
import pandas as pd
from bs4 import BeautifulSoup

from scrape import get_wikipedia_html
from provenance import cfg
from text_features import strip_footnotes, get_note_ids, parse_count_text, hints_table

log = logging.getLogger("pipeline")

COUNT_HEADER = "Number of Nobel laureates"     # header text of the summary table
COLUMNS = ["country", "laureates_min", "laureates_max", "prizes", "prizes_stated", "is_range",
           "has_footnote", "note_ids", "raw_count_text"]


def find_country_table(soup):
    """The summary table is the one whose header contains 'Number of Nobel laureates'."""
    for table in soup.find_all("table"):
        first_row = table.find("tr")
        if first_row and COUNT_HEADER in first_row.get_text():
            return table
    raise ValueError("Country summary table not found: the Wikipedia layout may have changed")


def parse_country_table(html):
    """Return (clean DataFrame, list of skipped rows). Nothing is dropped silently."""
    table = find_country_table(BeautifulSoup(html, "lxml"))
    rows, skipped = [], []
    for tr in table.find_all("tr")[1:]:                       # [1:] = skip the header row
        cells = tr.find_all(["td", "th"])
        if len(cells) < 2:
            skipped.append({"row": tr.get_text(strip=True), "reason": "fewer than 2 cells (empty spacer row)"})
            continue
        country = strip_footnotes(cells[0].get_text(" "))
        raw_count = cells[1].get_text("")                     # keep [Note n] here, parse_count_text strips it
        try:
            numbers = parse_count_text(raw_count)
        except ValueError as err:
            skipped.append({"row": country, "reason": str(err)})
            continue
        note_ids = get_note_ids(raw_count)
        rows.append({"country": country, **numbers,
                     "has_footnote": bool(note_ids), "note_ids": ";".join(map(str, note_ids)),
                     "raw_count_text": re.sub(r"\s+", " ", raw_count).strip()})
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["prizes"] = df["prizes"].astype("Int64")               # allows an empty value (Taiwan range)
    return df, skipped


def listing_entries(html):
    """Every laureate line of the page, e.g. 'Gerhart Hauptmann , born in Prussia , now Poland , Literature, 1912'."""
    main = BeautifulSoup(html, "lxml").find("div", class_="mw-parser-output")
    entries = []
    for li in main.find_all("li"):
        if li.find("li"):                                     # skip parents of nested lists
            continue
        text = re.sub(r"\s+", " ", li.get_text(" ")).strip()
        name = text.split(",")[0].replace("*", "").strip()   # text before the first comma = laureate name
        entries.append((name, text))
    return entries


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = cfg()
    path, html, from_cache = get_wikipedia_html(config)       # cache first, hash verified
    os.makedirs(config["paths"]["interim"], exist_ok=True)

    df, skipped = parse_country_table(html)
    out = os.path.join(config["paths"]["interim"], "wiki_country_counts.csv")
    df.to_csv(out, index=False, encoding="utf-8")

    hints = hints_table(listing_entries(html))
    out_h = os.path.join(config["paths"]["interim"], "wiki_historical_hints.csv")
    hints.to_csv(out_h, index=False, encoding="utf-8")

    print("Source file      :", path, "(cache)" if from_cache else "(live)")
    print("Country rows     :", len(df), "->", out)
    print("Skipped rows     :", skipped)
    print("Ranges (multi)   :", df.loc[df.is_range, "country"].tolist())
    print("Prize != laureate:", df.loc[df.prizes_stated, "country"].tolist())
    print("Hint rows        :", len(hints), "->", out_h)
    print(hints.hint_type.value_counts().to_string())


if __name__ == "__main__":
    main()
