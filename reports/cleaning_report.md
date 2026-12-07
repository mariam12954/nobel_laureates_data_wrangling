# M4 — Cleaning report

## Scope and upstream audit
The source of truth is the supplied M1 and M3 ZIPs, merged without changing their Python modules, tests, raw files or manifest. M1 loaders and 68 original tests ran successfully. All 15 manifest entries passed verification. The M1 loader silently deduplicates by ID; M4 reads the verified pages before that deduplication. M2 and M5 implementations and M6 pipeline were not supplied, so integration with their actual code cannot be certified. `config.yaml` retains the instructor's `CHANGE_ME` value.

## Results (actual run)
| Unit | Raw | Individuals / economies | Organizations | Rejected |
|---|---:|---:|---:|---:|
| Laureate records | 1028 | 1000 | 28 | 0 |
| Prize records | 1036 | 1005 | 31 | 0 |
| World Bank wide records | 266 | 217 | — | 49 |

All three totals reconcile. The 49 population exclusions consist of 48 aggregate records identified by missing Region metadata and INX (Not classified), a non-economy with no matching metadata. This differs by one from M1's provisional count; INX must not be used for country joins. Preserve the M1 provisional rejection files for audit, but do not aggregate their counts with M4 rejection files.

## Cleaning decisions (README section 5 contribution)
1. Classify by organization name versus personal name, birth or gender fields; missing gender alone never means organization. Archive ambiguous entities rather than guessing. Organizations are preserved in a separate CSV and full nested JSONL.
2. Use laureate ID plus birthplace context; preserve original historical country and Nobel current country. Map current country to World Bank codes using exact names and documented aliases. Scotland and Northern Ireland use the UK population economy; Faroe Islands uses its own World Bank code. This is an economy mapping, not a change to nationality or source birthplace.
3. The mapping has 598 exact and 397 alias matches (995/1000). Five are unresolved: missing country for IDs 1004, 1046 and 1052; no matching WB economy for ID 631 (Guadeloupe) and ID 265 (Taiwan). No population proxy was assigned. M3 historical hints are joined by exact normalized laureate name and included as evidence; unflagged, unambiguous hints can be used when API current country is unavailable. All 48 M3-flagged hints are preserved separately for team review; they are not claimed to have been manually approved.
4. Fuzzy matching uses Python SequenceMatcher on normalized names, threshold 0.90 by default. This is a conservative heuristic, not a calibrated probability. A fuzzy candidate is always a suggestion and needs review before assigning a code. No fuzzy matches were needed for this real snapshot; synthetic tests exercise high/low scores. Historical territories are never globally mapped to a single current country. The threshold can be changed via `cleaning.fuzzy_threshold` in config.yaml.
5. Missing-value policy: empty/unknown gender and dates are retained; never infer gender or fabricate dates. Missing death date does not imply an error (may mean living or unknown). Partial dates are preserved for M5. Original and current country fields remain distinct; unresolved codes stay empty. Population nulls remain null, not zero; 30 missing cells remain in retained WB years 1960–2025. Years before 1960 require an explicit unmatched population policy in M2. Organizations do not have a personal birth date, gender or age. No individual rows are removed simply for missing optional attributes.
6. Deduplication: first identity in sorted page/row order is canonical; identical repeated IDs are archived and conflicting identities are flagged. Keep distinct prize keys (ID, award year, category); archive duplicate/conflicting prize keys with reasons and full source JSON. Marie Curie (ID 6) retains two prizes. Current snapshot has zero repeated IDs and zero duplicate prize keys; rejection files are header-only by design. Synthetic tests verify duplicates and conflicts. Conflicting canonical identity data requires manual review if encountered.
7. Every archived record has a reason; row-level events and source file/row/prize indexes allow replay from the raw snapshot. Population rejection source_row is the one-based data row after the CSV header (not physical line number). Preserve both identity and prize provenance when repeated pages contribute distinct prizes.
8. Figure 5 is provisional only: 959 valid ages before and after; 46 individual prize records have differing awardYear and dateAwarded year and are excluded from the provisional plot, not deleted from cleaned data. Partial birth dates use year difference. M5 must decide the final date policy, including delayed awards or inconsistent dates, then regenerate the final plot using its calculated age columns.

## Deliverable status
| M4 requirement | Status | Evidence |
|---|---|---|
| Separate people/organizations | PASS | organizations.csv + nested JSONL; 28 organizations, 31 prizes |
| Historical/current mapping | PARTIAL | country_mapping.csv, five unresolved rows; 48 upstream review flags preserved |
| Regional totals | PASS | m4_population_rejected.csv; 49 exclusions |
| Missing-value policy | PASS | above; changelog and event file |
| Deduplication | PASS | clean.py; raw and synthetic tests |
| Changelog and rejection | PASS | cleaning_changelog.csv, m4_record_changes.csv, m4_row_counts.csv |
| Figure 5 | PARTIAL | real-data provisional PNG; final M5 ages absent |

## Verification
84 tests passed (68 original + 16 M4). A test reruns M4 with requests and socket connections blocked, compares hashes of core outputs and verifies the original manifest. One initial offline test was affected by the execution environment's optional Matplotlib telemetry; disabling that environment-only telemetry and rerunning produced 84 passes. No external data was fetched. See `m4_test_results.txt`. Actual M2/M5/M6 integration is untested because those modules were not supplied.
