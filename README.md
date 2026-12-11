# Nobel Prizes & Laureates — Data Wrangling Project 4

## 1. Question

Who wins Nobel Prizes, and how do laureates compare by birth country, current country name, gender, age at award, and prize share?

This project builds one dataset containing one row per individual prize and connects laureate information with World Bank population data to compare countries.

## 2. Sources

The project uses three public data sources:

| Source | Data collected | Main defects |
|---|---|---|
| [Nobel Prize API v2.1](https://www.nobelprize.org/about/developer-zone-2/) | Laureates, prizes, dates, birthplaces and prize motivations. | Nested records, multiple prizes per laureate, organizations mixed with people, and historical country names. |
| [Wikipedia – Nobel laureates by country](https://en.wikipedia.org/wiki/List_of_Nobel_laureates_by_country) | Laureate counts by country. | Footnote markers, repeated laureates across countries, and historical country names. |
| [World Bank – Population (SP.POP.TOTL)](https://data.worldbank.org/indicator/SP.POP.TOTL) | Country population by year. | Four metadata lines before the header, separate columns for each year, and regional totals mixed with countries. |

The Nobel API provides the main laureate and prize records. Wikipedia is used for country-count comparison, while World Bank provides population data.

All collected source snapshots are stored in `data/raw/`. Their retrieval information and SHA256 hashes are recorded in `data/raw/MANIFEST.csv`.

Further source details are available in `reports/source_evaluation.md`.

## 3. How to run

**Requirements:** Python 3.12. No API key is required.

Open the project folder in VS Code and run the following commands in the terminal.

Create and activate a virtual environment:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
```

Install the required libraries:

```powershell
python -m pip install -r requirements.txt
```

Run the complete pipeline:

```powershell
python src/pipeline.py
```

The pipeline processes saved raw data in offline mode without downloading the sources again.

Run the automated tests:

```powershell
python -m pytest
```

The project includes six Jupyter Notebooks in `notebooks/`, one for each team member. They are used for exploration and analysis; the main pipeline does not depend on them.

Configuration settings are stored in `config.yaml`, and execution logs are saved in `logs/pipeline.log` with UTC timestamps.

Live source downloads are separate from normal offline execution and require a valid team contact email.

## 4. Row counts

The following counts are generated from the project's processing and publishing reports.

**Final dataset:** `data/final/laureates_dataset.csv`

<!-- AUTO:ROWS -->

**Final size:** 1,005 rows × 48 columns.

| Source | Unit | Raw | Retained | Kept separately | Rejected |
|---|---|---:|---:|---:|---:|
| Nobel API | Laureate records | 1,028 | 1,000 | 28 | 0 |
| Nobel API | Prize rows | 1,036 | 1,005 | 31 | 0 |
| Wikipedia | Country table rows | 84 | 83 | 0 | 1 |
| World Bank | Country rows (wide) | 266 | 217 | 0 | 49 |
| World Bank | Country-year cells | 17,556 | 14,322 | 0 | 3,234 |
| World Bank | Country metadata records | 265 | 265 | 0 | 0 |
| Integrated dataset | Prize rows | 1,005 | 1,005 | 0 | 0 |

<!-- /AUTO:ROWS -->

Organizations are stored separately and are not treated as rejected records.

Rejected records are stored in `data/rejected/` with rejection reasons. Detailed row counts are available in `reports/row_counts.csv`.

Column names, data types, meanings and sources are documented in `data/final/data_dictionary.csv`.

<!-- AUTO:COLUMNS -->

## Dataset columns

`prize_id`, `laureate_id`, `laureate`, `gender`, `birth_date`, `birth_date_raw`, `birth_date_precision`, `death_date`, `death_date_raw`, `death_date_precision`, `birth_city`, `birth_country_original`, `current_country`, `world_bank_country`, `country_code`, `country_review_status`, `award_year`, `decade`, `category`, `award_date`, `award_date_raw`, `award_date_precision`, `award_date_status`, `age_at_award`, `age_precision`, `age_date_source`, `age_approx_reason`, `prize_share`, `prize_share_numeric`, `motivation`, `source_file`, `source_row`, `source_prize_index`, `identity_source_file`, `identity_source_row`, `matching_method`, `similarity_score`, `mapping_review_reason`, `field_keywords`, `n_field_keywords`, `motivation_normalized`, `population`, `population_year`, `population_match_status`, `country_laureates`, `population_ref`, `population_ref_year`, `laureates_per_10m_ref`

<!-- /AUTO:COLUMNS -->

## 5. Key cleaning decisions

1. **People and organizations:** Records containing `orgName` are classified as organizations. Their 31 prize rows are stored separately in `data/interim/organizations.csv`.

2. **Country mapping:** Historical country names are mapped to current country names using reviewed aliases and World Bank country codes. Original country names are preserved in `data/final/historical_country_mapping.csv`.

3. **Fuzzy matching:** A similarity threshold of 0.90 is used. Fuzzy matches are suggestions only and are not automatically approved. Uncertain matches are reviewed manually. The decisions are recorded in `reports/fuzzy_match_review.csv`.

4. **Regional totals:** Regional and income-group records are removed from the country population dataset and saved in `data/rejected/` with reasons.

5. **Missing values:** Missing information is not invented. Gender is not guessed, missing death dates remain empty, and missing population values are not replaced with zero.

6. **Date handling:** Dates are parsed using the explicit format `%Y-%m-%d`. Birth dates known only by year are represented using January 1 with `birth_date_precision = year`. Their calculated ages are marked as approximate. Invalid dates are recorded and logged.

7. **Award dates:** When an award date conflicts with its award year, the award year is used as the fallback.

8. **Deduplication:** The deduplication key is `(laureate_id, award_year, category)`. Marie Curie has two rows because she received two Nobel Prizes. Cleaning operations are documented in `reports/cleaning_changelog.csv`.

## 6. Figures

The pipeline generates six pandas-based visualizations and saves them in `reports/figures/`.

<!-- AUTO:FIGURES -->

| Figure | Visualization | Main finding |
|---|---|---|
| 1 (M3) | Laureates per decade by category | The 2000s had the highest number of laureates, with 119 records. |
| 2 (M5) | Age at award by category | Median award age varies across categories, ranging from 56 to 67 years. |
| 3 (M2) | Top 15 countries by laureates per 10 million people | Faroe Islands ranks first, showing how small populations can affect per-capita rankings. |
| 4 (M1) | Missing values before and after cleaning | Missing values are compared across selected columns before and after cleaning. |
| 5 (M4) | Age at award before and after cleaning | The mean age changes from 60.61 to 60.48 years after cleaning. |
| 6 (M2) | Matched and unmatched rows in the main merge | 676 prize rows matched population records, while 329 had no population match. |

<!-- /AUTO:FIGURES -->

Each figure has a title, axis labels and a corresponding finding in `reports/visualization_notes.md`.

## 7. Limitations

- Some prize records have no matching population data because World Bank population data does not cover every award year or country.
- Five laureates have no country mapping.
- Historical country names may not correspond directly to modern country borders.
- Population comparisons use a common reference year rather than the population at the actual award date.
- Per-capita rankings can be affected by countries with very small populations and should be interpreted alongside actual laureate counts.
- Wikipedia counts may differ because some laureates are counted under more than one country.
- Historical country mapping decisions, including uncertain cases such as Charpak, require review by the team.
- Live downloads must be tested on a team computer because the integration environment used saved raw snapshots for offline processing.

## 8. Team roles

The project was divided among six members:

| Member | Role | Main responsibilities |
|---|---|---|
| Abdelrahman (M1) | Files & Profiling Lead | Source evaluation, raw snapshots, manifest, World Bank file loading, profiling and data quality report. |
| Rawan (M2) | API & Integration Lead | Nobel API pagination, integration, population merge, country comparison and Figures 3 and 6. |
| Mayada (M3) | Scraping & Text Lead | Ethical Wikipedia scraping, table parsing, motivation keywords, text tests and Figure 1. |
| Walaa (M4) | Cleaning Lead | Missing-value policy, people and organizations separation, country mapping, deduplication, rejected records and Figure 5. |
| Menna (M5) | Dates & Transformation Lead | Date parsing, age calculation, one-row-per-prize transformation, population reshaping and Figure 2. |
| Mariam (M6) | Validation & Publishing Lead | Configuration, logging, pipeline, validation, final dataset, README, schedule and publishing. |

Each member is responsible for their assigned files and contributes to the project through their own GitHub account.
