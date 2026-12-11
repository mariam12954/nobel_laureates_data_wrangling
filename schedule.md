# Schedule and retry plan

## What runs when
| Job | When | Command | Network |
|---|---|---|---|
| Rebuild and validate from saved raw data | weekly, Monday 06:00 | `scripts/run_pipeline.sh` / `scripts\run_pipeline.bat` | none |
| 10-record API check | manually, before a refresh | `python src/pipeline.py --download` | Nobel API |
| New raw snapshot | once a year, after the December ceremony | manual, reviewed by M2, M3, M1 (see below) | all three sources |

The sources change rarely (prizes are announced in October; population is yearly), so downloading is not automated.

## Linux / macOS (cron)
`crontab -e`, then (replace the path; cron uses the machine's local time, so set the machine or `CRON_TZ` to UTC):

```
CRON_TZ=UTC
0 6 * * 1 /path/to/Nobel-Prizes-Data-Wrangling/scripts/run_pipeline.sh
```
`CRON_TZ` is supported by cronie; on other cron versions remove it and convert the hour yourself. Make the script executable once: `chmod +x scripts/run_pipeline.sh`.

## Windows (Task Scheduler)
```
schtasks /Create /TN "NobelPipeline" /SC WEEKLY /D MON /ST 06:00 /TR "\"C:\path\to\project\scripts\run_pipeline.bat\""
```
Test it with `schtasks /Run /TN "NobelPipeline"`. Both scripts use `.venv` inside the project if it exists.

## Retry plan
| Level | Failure | Action |
|---|---|---|
| One HTTP request | timeout or HTTP error | `http.retries` attempts (3), timeout 30 s, wait `backoff_s × attempt` (2, 4, 6 s); at least 1 s between requests |
| Whole run | exit code 2 (crash, locked file, disk) | wrapper script retries: 3 attempts, 5 minutes apart |
| Validation | exit code 1 | **no retry**: same data gives the same result. M6 reads `reports/validation_report.md`, the owner of the stage fixes it, then re-run |
| Raw hash mismatch | file changed | stop; restore the raw file from Git; never edit the manifest to hide it |
| Source gone | permanent 404 | use an equivalent source and document it in `reports/source_evaluation.md` and the README |

Environment variables `RETRIES` and `WAIT_SECONDS` change the wrapper's values. Every attempt is logged in `logs/pipeline.log` (UTC).

## Yearly refresh
1. Create a branch. Set the real `contact_email`.
2. Download into a new, empty raw folder (point `paths.raw` and `paths.manifest` there and set `offline: false`), then run `fetch_api`, `ingest_files.download_worldbank` and `scrape`. Old snapshots are never overwritten.
3. Update `validation.max_award_year`, run the pipeline, review the differences, then update the README text and merge.
