> **Superseded:** M6 validation is implemented in `src/validate.py`; results are in `validation_report.md`. This file is kept as history.

# Validation handoff (for M6)

**No validation has been performed or signed off by M1-M5.** This file lists what M6 can validate, with the baseline values measured on the current candidate file `data/final/laureates_dataset.csv` (1,005 rows, one per individual prize). The "baseline" column comes from `reports/data_quality_report.md`, `data/interim/integration_stats.json` and the per-stage summaries; M6 must re-measure with its own code.

| # | Suggested check (M6 implements it) | Baseline today | Notes for the failing-rows list |
|---|---|---|---|
| 1 | `prize_id` unique; no duplicate (`laureate_id`, `award_year`, `category`) | 0 duplicates | key columns |
| 2 | Schema/types match `data_dictionary.csv` (`schema.validate`) | passes | note: it is a DRAFT dictionary |
| 3 | `award_year` in 1901-2026 and `decade` = `award_year // 10 * 10` | 0 violations | |
| 4 | `age_at_award` in a plausible range (e.g. 15-100) | min 17, max 97, 0 outside | decide the bounds |
| 5 | `birth_date` <= `award_date`; `death_date` >= `birth_date` | 0 / 0 violations | |
| 6 | `prize_share` in {1, 1/2, 1/3, 1/4} | 0 violations | |
| 7 | Every `country_code` exists in the population file; empty only for reviewed cases | 5 rows empty (Gurnah, Robinson, Martinis, Lee, Perse) | list is in `m4_country_review.csv` |
| 8 | `population` > 0 and never 0-filled; matched `population_year` = `award_year` | 0 violations; 676 filled | |
| 9 | `population` empty only with an explained `population_match_status` | 329 empty: 314 before 1960, 10 in 2026, 5 no country | reasons in `unmatched_nobel_rows.csv` |
| 10 | `laureates_per_10m_ref` = `country_laureates` / `population_ref` * 10^7, single `population_ref_year` | 2025 for all countries | |
| 11 | Row reconciliation: raw 1,036 prize rows = 1,005 + 31 organization rows + 0 rejected | reconciles | `reports/row_counts.csv` |
| 12 | Every rejected row has `reject_reason` and a source reference | holds for all 4 rejected files | `data/rejected/` |
| 13 | Manifest: every raw hash matches; no unmanifested raw file | 15/15 match | `provenance.verify_all` |
| 14 | Traceability: `source_file` + `source_row` + `source_prize_index` point at the right raw record | 40 random rows checked in tests | |

## Data anomalies M6 should expect (not errors in the pipeline)
* 3 prize rows (2022 Economic Sciences) carry `dateAwarded` 2011-10-10 in the source. The date was not trusted; award year used; age flagged approximate.
* 44 prize rows have `dateAwarded` in the year after `awardYear` (accepted as legitimate).
* 23 laureates have a year-only birth date (age approximate).
* 304 rows have no death date (living or unknown).
* A laureate with two prizes appears as two rows (Marie Curie, Linus Pauling, John Bardeen, Frederick Sanger, K. Barry Sharpless).

## What is intentionally outside M1-M5
Report of pass/fail with failing rows, publishing, final reconciliation of the published file, schedule, fresh-copy run.
