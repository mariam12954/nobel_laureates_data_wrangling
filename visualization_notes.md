# Visualization notes

Assembled by `src/publish.py`; every finding is computed by the figure owner's code.

### Figure 1 — Laureates per decade by category
The busiest decade is the 2000s with 119 laureates (most in Physics: 28), compared with 56 in the 1900s; the quietest complete decade is the 1910s (38). Economic Sciences first appears in the 1960s, and the last decade is incomplete (awards up to 2026).

![Figure 1](figures/fig1_laureates_per_decade.png)

_Owner: M3. File: reports/figures/fig1_laureates_per_decade.png_

### Figure 2 — Age at award by category
Median age at award rises from 56 years in Physics to 67 in Literature (medians: Physics 56, Chemistry 58, Physiology or Medicine 58, Peace 62, Economic Sciences 67, Literature 67). Economic Sciences has the narrowest interquartile range (11 years) and Physics the widest (22); the youngest laureate in the data is Malala Yousafzai (Peace), aged 17.

_Note: n = 1005 prize rows; 26 ages are approximate (year difference)._

![Figure 2](figures/fig2_age_by_category.png)

_Owner: M5. File: reports/figures/fig2_age_by_category.png_

### Figure 3 — Top 15 countries by laureates per 10 million people
Faroe Islands ranks first with 182.1 laureates per 10 million people (1 laureates), and 5 of the 15 countries shown have only 1-2 laureates, so small populations dominate the ranking. United States has the most laureates (299) but 8.7 per 10 million.

_Note: Population is the 2025 World Bank value for every country (current snapshot, not award-year population)._

![Figure 3](figures/fig3_top15_countries_per10m.png)

_Owner: M2. File: reports/figures/fig3_top15_countries_per10m.png_

### Figure 4 — Share of missing values per column, before vs after cleaning
'death_date' has the highest share of missing values before cleaning (32.3% of 1036 raw prize rows); the average across the 10 compared columns falls from 4.5% to 3.1% (-1.4 points). Most of this drop comes from moving organizations (which have no gender, birth or death data) into a separate file, not from filling values: restricted to individuals the average before is 3.1%.

_Note: Largest remaining gap after cleaning: death_date (30.2%), kept missing on purpose (no values are invented)._

![Figure 4](figures/fig4_missing_values.png)

_Owner: M1. File: reports/figures/fig4_missing_values.png_

### Figure 5 — Age at award before vs after cleaning
Before = raw year difference (n=1005); after = parsed dates (n=1005); no rows were dropped and every prize row pairs one-to-one. The median is 61 before and 61 after, and the mean moves from 60.61 to 60.48; 206 rows changed (range of change -1 to 1 years): 170 are one year lower because the birthday had not yet been reached.

_Note: 23 year-only birth dates keep an approximate age; for them the award date is now also checked against awardYear (1 of these have a dateAwarded in the following calendar year and use that year; 3 rows in total had an inconsistent dateAwarded (2022 Economic Sciences) and fall back to awardYear)._

![Figure 5](figures/fig5_age_before_after.png)

_Owner: M4. File: reports/figures/fig5_age_before_after.png_

### Figure 6 — Rows matched vs found in only one source
676 of 1005 prize rows matched a population row; 329 are Nobel-only (largest reason: award_year_before_worldbank_range, 314 rows) and are kept with empty population. 13,909 of 14,322 World Bank country-years match no prize row, mostly because 8,910 of them belong to countries without any laureate.

_Note: The merge never changed the 1005 prize rows._

![Figure 6](figures/fig6_merge_matches.png)

_Owner: M2. File: reports/figures/fig6_merge_matches.png_
