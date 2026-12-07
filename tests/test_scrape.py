"""Tests for src/scrape.py (M3, Task 1).

IMPORTANT: every test below runs WITHOUT real network. Live downloading is simulated with mocks
("MOCKED"). Tests marked "REAL CACHE" read M1's actual cached HTML file, read-only.
"""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import scrape                                   # noqa: E402
from provenance import save_raw, sha256_file, verify_all   # noqa: E402

PAGE_URL = "https://en.wikipedia.org/wiki/List_of_Nobel_laureates_by_country"
ROBOTS_URL = "https://en.wikipedia.org/robots.txt"
FAKE_HTML = b"<html><body><h1>Nobel</h1><table><tr><td>x</td></tr></table></body></html>"
ROBOTS_ALLOW = "User-agent: *\nDisallow: /w/\n"
ROBOTS_BLOCK = "User-agent: *\nDisallow: /\n"


class FakeResponse:
    def __init__(self, content, url=""):
        self.content = content if isinstance(content, bytes) else content.encode("utf-8")
        self.text = self.content.decode("utf-8")
        self.url = url


def make_config(tmp_path, min_wait=1, email="team@test.org"):
    """A throw-away config whose paths point inside tmp_path, so tests never touch real data/raw."""
    return {
        "contact_email": email,
        "sources": {"wikipedia": PAGE_URL},
        "paths": {"raw": str(tmp_path / "raw"), "manifest": str(tmp_path / "raw" / "MANIFEST.csv")},
        "http": {"timeout_s": 5, "retries": 1, "backoff_s": 0, "min_wait_s": min_wait},
    }


class FakeNetwork:
    """MOCKED network: records every URL requested and answers robots.txt / the page."""
    def __init__(self, robots=ROBOTS_ALLOW, page=FAKE_HTML, error=None):
        self.calls, self.robots, self.page, self.error = [], robots, page, error

    def __call__(self, url, config=None, **kw):
        self.calls.append(url)
        if self.error:
            raise self.error
        if url == ROBOTS_URL:
            return FakeResponse(self.robots, url)
        return FakeResponse(self.page, url)


@pytest.fixture(autouse=True)
def block_real_network(monkeypatch):
    """Safety net: if any test accidentally reaches the real requests library, it fails loudly."""
    import requests

    def boom(*a, **k):
        raise AssertionError("REAL NETWORK REQUEST ATTEMPTED")
    monkeypatch.setattr(requests.sessions.Session, "request", boom)


@pytest.fixture
def sleeps(monkeypatch):
    """Replace time.sleep inside scrape.py with a recorder (tests stay fast)."""
    recorded = []
    monkeypatch.setattr(scrape.time, "sleep", lambda s: recorded.append(s))
    return recorded


# ----------------------------------------------------------------- User-Agent
def test_user_agent_uses_email_from_config(tmp_path):
    ua = scrape.build_user_agent(make_config(tmp_path, email="m3.team@uni.edu"))
    assert "m3.team@uni.edu" in ua
    assert ua.startswith("DataWranglingCourse/1.0 (student project;")


# ----------------------------------------------------------------- robots.txt
def test_robots_allows_page(tmp_path, monkeypatch):                       # MOCKED
    monkeypatch.setattr(scrape, "get_with_retries", FakeNetwork(robots=ROBOTS_ALLOW))
    assert scrape.robots_allows(PAGE_URL, make_config(tmp_path)) is True


def test_robots_disallow_blocks_everything(tmp_path, monkeypatch, sleeps):  # MOCKED
    net = FakeNetwork(robots=ROBOTS_BLOCK)
    monkeypatch.setattr(scrape, "get_with_retries", net)
    config = make_config(tmp_path)
    with pytest.raises(PermissionError):
        scrape.get_wikipedia_html(config)
    assert net.calls == [ROBOTS_URL]                 # the page itself was never requested
    assert not os.path.exists(config["paths"]["manifest"])   # nothing saved


# ----------------------------------------------------------------- live download (MOCKED)
def test_live_download_order_wait_and_manifest(tmp_path, monkeypatch, sleeps):   # MOCKED
    net = FakeNetwork()
    monkeypatch.setattr(scrape, "get_with_retries", net)
    config = make_config(tmp_path)

    path, html, from_cache = scrape.get_wikipedia_html(config)

    assert from_cache is False
    assert net.calls == [ROBOTS_URL, PAGE_URL]       # robots.txt FIRST, then the page
    assert sleeps and all(s >= 1 for s in sleeps)    # waited >= 1 second between the 2 requests
    assert os.path.basename(path).startswith("wikipedia_laureates_by_country_")
    assert open(path, "rb").read() == FAKE_HTML
    manifest = open(config["paths"]["manifest"], encoding="utf-8").read()
    assert os.path.basename(path) in manifest and sha256_file(path) in manifest


def test_wait_is_at_least_one_second_even_if_config_says_zero(tmp_path, monkeypatch, sleeps):  # MOCKED
    monkeypatch.setattr(scrape, "get_with_retries", FakeNetwork())
    scrape.get_wikipedia_html(make_config(tmp_path, min_wait=0))
    assert min(sleeps) >= 1.0


def test_second_run_makes_zero_requests(tmp_path, monkeypatch, sleeps):   # MOCKED first run, then cache
    net = FakeNetwork()
    monkeypatch.setattr(scrape, "get_with_retries", net)
    config = make_config(tmp_path)

    scrape.get_wikipedia_html(config)                # run 1: live (mocked) -> 2 requests
    assert len(net.calls) == 2
    manifest_before = open(config["paths"]["manifest"], "rb").read()

    path, html, from_cache = scrape.get_wikipedia_html(config)   # run 2: must read the cache
    assert from_cache is True
    assert len(net.calls) == 2                       # still 2 -> ZERO new requests
    assert open(config["paths"]["manifest"], "rb").read() == manifest_before   # no new manifest row


def test_failed_download_saves_nothing(tmp_path, monkeypatch, sleeps):    # MOCKED
    monkeypatch.setattr(scrape, "get_with_retries", FakeNetwork(error=RuntimeError("giving up")))
    config = make_config(tmp_path)
    with pytest.raises(RuntimeError):
        scrape.get_wikipedia_html(config)
    assert scrape.find_cached_html(config) is None


def test_error_page_is_rejected_not_cached(tmp_path, monkeypatch, sleeps):   # MOCKED
    monkeypatch.setattr(scrape, "get_with_retries", FakeNetwork(page=b"<html>Service unavailable</html>"))
    config = make_config(tmp_path)
    with pytest.raises(ValueError):
        scrape.get_wikipedia_html(config)
    assert scrape.find_cached_html(config) is None


# ----------------------------------------------------------------- cache integrity
def test_tampered_cache_is_detected_not_silently_redownloaded(tmp_path, monkeypatch):   # MOCKED
    config = make_config(tmp_path)
    p = save_raw(FAKE_HTML, scrape.WIKI_NAME, PAGE_URL, ext="html", config=config)
    with open(p, "ab") as f:
        f.write(b"<!-- edited -->")
    net = FakeNetwork()
    monkeypatch.setattr(scrape, "get_with_retries", net)
    with pytest.raises(ValueError, match="HASH MISMATCH"):
        scrape.get_wikipedia_html(config)
    assert net.calls == []


# ----------------------------------------------------------------- REAL CACHE (M1's file, read-only)
def test_real_m1_cache_zero_requests_and_file_untouched(monkeypatch):     # REAL CACHE
    monkeypatch.chdir(ROOT)                          # config.yaml paths are relative to project root
    config = scrape.cfg()
    cached = scrape.find_cached_html(config)
    assert cached is not None and "20261121T191328Z" in cached      # M1's original file

    sha_before = sha256_file(cached)
    manifest_before = open(config["paths"]["manifest"], "rb").read()
    net = FakeNetwork()
    monkeypatch.setattr(scrape, "get_with_retries", net)

    path, html, from_cache = scrape.get_wikipedia_html(config)

    assert from_cache is True and path == cached
    assert net.calls == []                                           # zero live requests
    assert "<table" in html and "Nobel" in html
    assert sha256_file(cached) == sha_before                         # M1's file not modified
    assert open(config["paths"]["manifest"], "rb").read() == manifest_before   # manifest not modified
    assert verify_all(config)["match"].all()                         # every raw file still matches its hash
