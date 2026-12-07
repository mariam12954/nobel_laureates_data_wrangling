"""Tests for M1's get_with_retries() as used by M3's scraper.

- MOCKED test : time.sleep and requests.get are replaced, we only look at the delays requested.
- LOCAL HTTP  : a real HTTP server on 127.0.0.1 records the User-Agent and the arrival time of every
                request (no internet needed, nothing is sent to Wikipedia).
"""
import copy
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import ingest_files                      # noqa: E402
from provenance import cfg              # noqa: E402

PROJECT_EMAIL = "nobelprizes.project@gmail.com"


def real_config():
    """The project's real config.yaml (paths in it are relative to the project root)."""
    return cfg(str(ROOT / "config.yaml"))


# ------------------------------------------------------------------ MOCKED: delay values
def test_retry_sleep_is_never_below_one_second_with_small_backoff(monkeypatch):    # MOCKED
    sleeps = []
    monkeypatch.setattr(ingest_files.time, "sleep", lambda s: sleeps.append(s))

    def always_fails(*a, **k):
        raise requests.ConnectionError("simulated failure")
    monkeypatch.setattr(ingest_files.requests, "get", always_fails)

    config = real_config()
    config["http"].update(backoff_s=0.3, retries=4)
    with pytest.raises(RuntimeError):
        ingest_files.get_with_retries("http://example.invalid/x", config)

    assert len(sleeps) == 4                       # one wait after each failed attempt
    assert min(sleeps) >= 1                       # 0.3*1, 0.3*2 ... are lifted to 1 second
    # with a big backoff the original growing delay is kept (it is not flattened to 1)
    sleeps.clear()
    config["http"].update(backoff_s=2, retries=3)
    with pytest.raises(RuntimeError):
        ingest_files.get_with_retries("http://example.invalid/x", config)
    assert sleeps == [2, 4, 6]


# ------------------------------------------------------------------ LOCAL HTTP server
@pytest.fixture
def local_server(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    log = []                                        # (arrival time, path, User-Agent)
    state = {"hits": 0}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            log.append((time.monotonic(), self.path, self.headers.get("User-Agent")))
            if self.path == "/flaky":
                state["hits"] += 1
                if state["hits"] <= 2:              # fail the first two attempts
                    self.send_response(500)
                    self.end_headers()
                    return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", log
    server.shutdown()


def test_real_retry_gaps_with_backoff_0_3_are_at_least_one_second(local_server):    # LOCAL HTTP
    base, log = local_server
    config = copy.deepcopy(real_config())
    config["http"].update(backoff_s=0.3, retries=3)

    response = ingest_files.get_with_retries(base + "/flaky", config)

    assert response.status_code == 200
    times = [t for t, _, _ in log]
    assert len(times) == 3                          # 2 failures + 1 success really reached the server
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert all(g >= 1.0 for g in gaps), gaps
    assert {ua for _, _, ua in log} == {f"DataWranglingCourse/1.0 (student project; {PROJECT_EMAIL})"}


def test_user_agent_header_contains_project_email(local_server):                    # LOCAL HTTP
    base, log = local_server
    config = real_config()
    assert config["contact_email"] == PROJECT_EMAIL
    ingest_files.get_with_retries(base + "/ok", config)
    assert PROJECT_EMAIL in log[0][2]
