
"""
M2 - Nobel API Fetcher
Uses M1's provenance.py and ingest_files.py.

Downloads Nobel laureate API pages and saves every original
response through M1's save_raw() function.
"""

import argparse
import logging
import time

from provenance import cfg, save_raw
from ingest_files import get_with_retries


log = logging.getLogger("pipeline")


def fetch_all_laureates(sample_size=None, limit=100, config=None):
    """
    Fetch Nobel laureates using API pagination.

    Parameters
    ----------
    sample_size : int or None
        If provided, download only enough records for the sample.
        None means download all available records.

    limit : int
        Maximum number of records requested per API page.

    config : dict or None
        Project configuration loaded from config.yaml.

    Returns
    -------
    list
        Combined list of laureate dictionaries.
    """

    config = config or cfg()
    url = config["sources"]["nobel_api"]

    timeout = config["http"]["timeout_s"]
    min_wait = config["http"]["min_wait_s"]

    offset = 0
    all_laureates = []

    log.info("Starting Nobel API download")

    while True:

        # In sample mode, do not request more than the remaining
        # number of records needed.
        current_limit = limit

        if sample_size is not None:
            remaining = sample_size - len(all_laureates)

            if remaining <= 0:
                break

            current_limit = min(limit, remaining)

        params = {
            "offset": offset,
            "limit": current_limit
        }

        log.info(
            "Requesting Nobel API page: offset=%s, limit=%s",
            offset,
            current_limit
        )

        # M1's retry function handles timeouts and HTTP errors.
        response = get_with_retries(
            url,
            config,
            params=params
        )

        data = response.json()

        laureates = data.get("laureates", [])

        if not laureates:
            log.info("No more laureates returned. Stopping.")
            break

        # Save the ORIGINAL API response using M1's provenance system.
        # The filename follows M1's load_raw.py pattern:
        # nobel_laureates_p*.json
        saved_path = save_raw(
            content=response.content,
            name=f"nobel_laureates_p{offset:05d}",
            source_url=response.url,
            ext="json",
            rows=len(laureates),
            notes=f"offset={offset}, limit={current_limit}",
            config=config
        )

        log.info("Raw API response saved: %s", saved_path)

        all_laureates.extend(laureates)

        # Move forward by the number of records actually received.
        offset += len(laureates)

        # Stop if the requested sample has been collected.
        if sample_size is not None and len(all_laureates) >= sample_size:
            break

        # Stop when the API's reported total has been reached.
        total = data.get("meta", {}).get("count")

        if total is not None and offset >= int(total):
            break

        # Respect the configured minimum delay between requests.
        time.sleep(min_wait)

    log.info(
        "Download completed. Total laureate records fetched: %s",
        len(all_laureates)
    )

    return all_laureates


def main():

    parser = argparse.ArgumentParser(
        description="Download Nobel laureate data from Nobel API."
    )

    parser.add_argument(
        "--sample",
        action="store_true",
        help="Download only 10 records for testing."
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    config = cfg()

    if args.sample:
        laureates = fetch_all_laureates(
            sample_size=10,
            limit=10,
            config=config
        )
    else:
        laureates = fetch_all_laureates(
            sample_size=None,
            limit=100,
            config=config
        )

    print("\nDownload summary")
    print("----------------")
    print("Laureates fetched:", len(laureates))


if __name__ == "__main__":
    main()