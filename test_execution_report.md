# Test execution report

All results below were produced by actually running the commands in this sandbox (Python 3.12.3). Nothing is copied from the member submissions.
Tested package versions: pandas 3.0.6, numpy 2.5.4, matplotlib 3.11.2, requests 2.34.2, beautifulsoup4 4.15.0, lxml 6.1.3, PyYAML 6.0.3, tabulate 0.10.0, pytest 9.2.0.

## 1. Full test suite (main environment)

Command (from the project root): `python -m pytest tests -q`

```
........................................................................ [ 39%]
........................................................................ [ 79%]
.....................................                                    [100%]
181 passed in 15.74s
```

Collected tests per file:
```
7 tests/test_api.py
     16 tests/test_cleaning.py
      6 tests/test_country_mapping.py
     19 tests/test_dates.py
      5 tests/test_ingestion.py
     31 tests/test_integration.py
     12 tests/test_provenance.py
     10 tests/test_scrape.py
     63 tests/test_text.py
     12 tests/test_transform.py
```

## 2. Same suite in a clean virtualenv with pandas 2.x (M4's declared range)

Command: `python -m pytest tests -q` on a copy of the project inside a venv created with `pandas>=2.2,<3`

```
........................................................................ [ 79%]
.....................................                                    [100%]
181 passed in 20.70s
pandas 2.3.3 matplotlib 3.11.2
```

## 3. Manifest and hash verification (after all runs and tests)

Command: `python -c "from provenance import *; verify_all()"`
```
manifest files: 15 all hashes match: True unmanifested raw files: []
```

## 4. End-to-end runs

| Check | Command | Result |
|---|---|---|
| Offline run, zero requests, raw untouched | `python src/run_m1_m5.py` | stage `raw`: 0 Nobel requests, no World Bank download, Wikipedia from cache; `raw_unchanged: true` |
| Idempotency (run twice, 14 outputs + 6 figures + all raw files hashed) | `test_full_pipeline_offline_twice_is_idempotent_and_raw_is_untouched` (sockets and `requests` blocked) | passed: every hash identical after the 2nd run |
| Rebuild from raw only | copied only `src/`, `config.yaml`, `data/raw/` to an empty folder, ran with `socket.connect` blocked | final dataset, mapping, changelogs, reports and all 6 figures byte-identical to the main run |

## 5. What the tests cover (by requirement)

| Requirement | Test file |
|---|---|
| M1: save_raw/manifest/SHA-256/UTC/no overwrite, hash check before read, CSV-record vs line count (283 vs 265), loaders offline, no silent dedup | test_provenance.py |
| M2: pagination, last-page detection, per-page save_raw, sample mode from config, zero requests when snapshot exists, merge cardinality/indicators/unmatched reasons | test_api.py, test_integration.py |
| M3: footnotes, counts, keywords, regex edge cases, hints, Arabic normalization (diacritics, tatweel, alef variants, digits, presentation forms, edge cases), hint-name audit, scraper cache, second run = zero requests, robots.txt, User-Agent, retry back-off | test_text.py, test_scrape.py, test_ingestion.py |
| M4: classification, dedup, aggregates removed (+INX), country mapping, fuzzy never auto-approved, hint review, rejected reasons, changelog fields | test_cleaning.py, test_country_mapping.py, test_integration.py |
| M5: date formats, year-only, invalid, award-date conflicts (incl. year-only births), age provenance, Marie Curie = 2 rows, population reshape, nulls kept, one common population year | test_dates.py, test_transform.py |
| Cross-member: data contracts for 4 stages, row-count reconciliation recomputed from files, duplicates, organizations not leaked, 40 random final rows traced to raw JSON, 6 figures + 1 note each | test_integration.py |

## 6. Tests changed during integration (disclosed, none weakened)

* `test_ingestion.py` (M3's retry tests): they asserted that the real `config.yaml` contains `nobelprizes.project@gmail.com`. The submitted M1/M5 config files hold a placeholder, so the email assertion now runs against a test-local config and two new tests prove that the real config refuses live requests (offline mode and placeholder email).
* `test_cleaning.py` (M4): `provisional_age()` was removed (its job is done by M5's `dates.py`); its three cases now run against `dates.parse_date/reconcile_award_date/age_at_award`. File names of changelog/row-count outputs were updated.
* M3's `test_figure1.py` was retired: it tested the derived-decade fallback and organization exclusion of the old input format; Figure 1 now reads the final dataset (individuals only, M5's `decade`). Equivalent checks are in `test_integration.py` (`test_figure1_equals_aggregate_definition`, `test_figure1_refuses_preview_files`).

## 7. Bugs found by the new tests / review and fixed
* Outer merge turned integer columns (`award_year`, `decade`, `source_row` ...) into floats, so the dataset wrote `1960.0`. Fixed in `integrate.py`; `schema.validate` now rejects integer columns with a decimal point.
* Country comparison grouped the 3 laureates with no country into one blank group, and Figure 5's note contained a hardcoded phrase. Both fixed; regression tests added (`test_country_comparison_has_no_blank_country...`, `test_figure5_note_is_computed_not_hardcoded`).

## 8. NOT tested / limits
* No live network access: the Nobel API client, World Bank download and Wikipedia scraper are tested with mocks and a local HTTP server only. **The live paths have never run against the real sites in this integration** (M3 reported the same for Wikipedia).
* Not run on Windows (the team's pyc files show Python 3.13 on their machines; this run used Python 3.12.3).
