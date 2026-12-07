"""M3 - Ethical Wikipedia scraper (Task 1).

Rules this module follows (project "Ethics" rule):
  1. Check the CACHE first. If a cached HTML file exists, read it and make ZERO network requests.
  2. Only when there is no cache: read robots.txt, and stop if the page is disallowed.
  3. Send a descriptive User-Agent that contains the team's contact email (from config.yaml).
  4. Wait at least 1 second between live requests.
  5. Save the page ONCE through M1's save_raw() (dated name + sha256 row in MANIFEST.csv).
  6. Every read of the cache goes through M1's verify_raw() ("raw is sacred").

Run from the project root:   python src/scrape.py
"""
import glob
import logging
import os
import time
import urllib.robotparser as robotparser
from urllib.parse import urlsplit

from provenance import cfg, save_raw, verify_raw      # M1
from ingest_files import get_with_retries             # M1 (timeout + retries + backoff)

log = logging.getLogger("pipeline")

# Same prefix that M1's load_raw.load_wiki_tables() searches for.
WIKI_NAME = "wikipedia_laureates_by_country"
MIN_WAIT_FLOOR_S = 1.0        # the project says "at least 1 second", config cannot go below it


# --------------------------------------------------------------------------- helpers
def build_user_agent(config):
    """Same User-Agent format as M1's get_with_retries(): name + project + contact email."""
    email = config["contact_email"]
    if "example.com" in str(email):
        log.warning("contact_email in config.yaml is still a placeholder: %s", email)
    return f"DataWranglingCourse/1.0 (student project; {email})"


def find_cached_html(config):
    """Return the path of the newest cached Wikipedia HTML in data/raw, or None if there is none."""
    pattern = os.path.join(config["paths"]["raw"], f"{WIKI_NAME}_*.html")
    files = sorted(glob.glob(pattern))        # names contain a UTC timestamp -> last = newest
    return files[-1] if files else None


def robots_url_for(page_url):
    parts = urlsplit(page_url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"


def robots_allows(page_url, config):
    """Download robots.txt (live request) and ask: may OUR User-Agent fetch page_url?

    If robots.txt cannot be read at all we stop (fail closed): we do not scrape without permission.
    """
    response = get_with_retries(robots_url_for(page_url), config)
    parser = robotparser.RobotFileParser()
    parser.parse(response.text.splitlines())
    allowed = parser.can_fetch(build_user_agent(config), page_url)
    log.info("robots.txt check for %s -> allowed=%s", page_url, allowed)
    return allowed


# --------------------------------------------------------------------------- live download
def download_and_cache(config):
    """LIVE path (only used when the cache is empty). Returns the path of the saved raw file."""
    url = config["sources"]["wikipedia"]

    if not robots_allows(url, config):
        raise PermissionError(f"robots.txt does not allow fetching {url}")

    # polite wait between the robots.txt request and the page request
    wait = max(float(config["http"].get("min_wait_s", 1)), MIN_WAIT_FLOOR_S)
    time.sleep(wait)

    response = get_with_retries(url, config)
    content = response.content

    # basic sanity check BEFORE saving: is this really the Nobel page and not an error page?
    if b"<table" not in content or b"Nobel" not in content:
        raise ValueError(f"Unexpected content from {url}: not the Nobel laureates page")

    path = save_raw(content, WIKI_NAME, url, ext="html", rows="",
                    notes="downloaded by M3 scrape.py after robots.txt check; all later runs read this file",
                    config=config)
    verify_raw(path, config)      # immediately prove the saved file matches its manifest hash
    log.info("Wikipedia page downloaded and cached: %s", path)
    return path


# --------------------------------------------------------------------------- public entry point
def get_wikipedia_html(config=None):
    """Main function used by the rest of M3's code.

    Returns (path, html_text, from_cache).
    Cache first: if a cached file exists -> verify its hash and read it, no network at all.
    """
    config = config or cfg()
    path = find_cached_html(config)
    from_cache = path is not None

    if from_cache:
        log.info("Cache hit, no network request: %s", path)
        verify_raw(path, config)          # raises if the file is not in the manifest or was changed
    else:
        log.info("No cached Wikipedia page found, starting ethical live download")
        path = download_and_cache(config)

    with open(path, encoding="utf-8") as f:
        html = f.read()
    return path, html, from_cache


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = cfg()
    path, html, from_cache = get_wikipedia_html(config)
    print("\nScraper summary")
    print("---------------")
    print("File        :", path)
    print("From cache  :", from_cache)
    print("HTML size   :", len(html), "characters")
    print("Tables found:", html.count("<table"))


if __name__ == "__main__":
    main()
