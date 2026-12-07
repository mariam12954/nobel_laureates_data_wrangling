# M4 — Nobel data cleaning

This contribution extends the supplied M1 and M3 project. It does not replace the team pipeline or final dataset.

## Run from repository root
Install existing team dependencies first. If the team has not yet published requirements.txt, use `python -m pip install -r requirements-m4.txt`.

```bash
python src/clean.py
PYTHONPATH=src python -m pytest tests -q
```

Windows PowerShell:
```powershell
python src/clean.py
$env:PYTHONPATH = 'src'
python -m pytest tests -q
```

Optional configuration: add the following to the existing config.yaml without replacing other settings:
```yaml
cleaning:
  fuzzy_threshold: 0.90
```

Default is 0.90 without any config edit. All relative paths are resolved from the repository root. No download is necessary. M4 never writes to data/raw. M4-only ZIP is a patch, not a standalone project; place its contents at the repository root alongside the M1/M3 files.

## Handover
- M5: `data/interim/laureates_clean_m4.jsonl` is the canonical nested individual input, one object per laureate. Each line has `laureate` (original API shape, cleaned `nobelPrizes` list), `source_file`, `source_row`, `prize_sources` (parallel array of source file/row/prize index), and `country_mapping`. IDs are strings. Dates are raw strings; no final age conversion performed.
- M5 can use `data/interim/laureate_prizes_clean_m4.csv` as a convenience audit table (one row per unique ID + award_year + category), not as a substitute for its own transformation implementation. `birth_date`, `death_date`, `award_date` are raw dates; `prize_share` is the original fraction string, `award_year` is year, motivation is raw English. `identity_source_file`/`identity_source_row` trace the canonical personal data and `source_file`/`source_row`/`source_prize_index` trace the prize. Read IDs as strings, use `keep_default_na=False` for raw text if desired.
- M5: `data/interim/population_clean_m4.csv` retains World Bank wide schema; key `Country Code` (string); annual values numeric/null, 1960–2025. Melt into country-year, preserve nulls.
- M2: `data/final/country_mapping.csv` has a unique string `laureate_id`; join many-to-one on that key to prize rows. Use `world_bank_country_code` + `award_year` to join M5's long population, with many-to-one validation. `current_country` is the source/context name; `world_bank_country` is the matched WB label. Unresolved codes are missing, not zero. Do not join only on historical country name. Do not use organization data as personal birthplace counts.
- M6: `clean.run(config=None) -> dict`; call after M1 raw snapshots and M3 historical hints are available. `config` is the existing config dictionary. Python modules follow M1's top-level import style; set `PYTHONPATH=src` when importing from repository root. `reports/m4_row_counts.csv` contains separate reconciled units. Use actual M4 rejected files, not M1 provisional check files, in final reconciliation.
- M5/M6: final Figure 5 requires comparable before/after tables with numeric `age_at_award` (one row per individual prize). Call `python src/make_figure5.py BEFORE.csv AFTER.csv reports/figures/fig5_age_before_after.png`. Update final visualization findings with actual sample counts. Existing provisional figure excludes inconsistent date-year records; it is not final.
- M6: merge the cleaning decisions from `reports/cleaning_report.md` into README §5, and append `reports/m4_visualization_note.md` to shared `reports/visualization_notes.md` after confirming team edits. Complete ZIP includes this appended provisional note; M4-only ZIP deliberately includes the standalone note rather than overwriting the shared notes file.
- Review queue: `data/interim/m4_country_review.csv` (5 cases), `data/interim/m4_m3_flagged_hints.csv` (48 source flags). No fake manual approvals. Team should document evidence and any accepted changes in the mapping logic and regenerate outputs.

## Upload
Use the M4-only ZIP. Extract it, copy the contained `src`, `tests`, `data`, `reports` directories and the M4 README/dependency file into your cloned project, preserving relative paths. Do not replace the whole repository or any raw files. Review `git status` before committing. If any path already exists from another teammate, inspect the diff first.

Suggested commits:
- `Add auditable M4 cleaning and country mapping`
- `Add M4 cleaning outputs, rejection logs and reconciliation`
- `Add M4 tests and provisional Figure 5 handover`

## Remaining dependencies
M2/M5/M6 code not supplied. Final Figure 5 and country review decisions remain open. Do not label the full project as final. See cleaning report for all results and limitations.
