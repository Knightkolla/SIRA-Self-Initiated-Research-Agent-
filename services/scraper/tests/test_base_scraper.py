"""
Tests for the BaseScraper abstract class — rate limiting and retry logic.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
import pytest
from unittest.mock import patch, MagicMock

from clients.base import BaseScraper
from schemas.paper import PaperCreate


class _ConcreteScraper(BaseScraper):
    """Minimal concrete implementation for testing."""

    def __init__(self, results=None, fail_times=0):
        super().__init__("test_source")
        self._results = results or []
        self._fail_times = fail_times
        self._call_count = 0

    def get_source_name(self) -> str:
        return "test_source"

    def _search_impl(self, query: str, max_results: int):
        self._call_count += 1
        if self._call_count <= self._fail_times:
            raise RuntimeError("Simulated failure")
        return self._results


class TestRateLimiting:
    def test_rate_limit_enforces_wait(self):
        scraper = _ConcreteScraper()
        scraper.last_request_time = time.monotonic()  # just made a request
        start = time.monotonic()
        scraper._enforce_rate_limit(0.1)
        elapsed = time.monotonic() - start
        assert elapsed >= 0.05  # allow some tolerance

    def test_rate_limit_no_wait_when_enough_time_passed(self):
        scraper = _ConcreteScraper()
        scraper.last_request_time = time.monotonic() - 10  # 10s ago
        start = time.monotonic()
        scraper._enforce_rate_limit(0.5)
        elapsed = time.monotonic() - start
        assert elapsed < 0.1  # should not sleep

    def test_rate_limit_updates_last_request_time(self):
        scraper = _ConcreteScraper()
        scraper.last_request_time = 0.0
        scraper._enforce_rate_limit(0.0)
        assert scraper.last_request_time > 0.0


class TestRetryLogic:
    def test_search_succeeds_on_first_try(self):
        paper = MagicMock(spec=PaperCreate)
        scraper = _ConcreteScraper(results=[paper])
        with patch.object(scraper, "_enforce_rate_limit"):
            results = scraper.search_with_retry("test")
        assert results == [paper]

    def test_search_retries_on_failure(self):
        paper = MagicMock(spec=PaperCreate)
        scraper = _ConcreteScraper(results=[paper], fail_times=2)
        with patch.object(scraper, "_enforce_rate_limit"):
            results = scraper.search_with_retry("test")
        assert results == [paper]
        assert scraper._call_count == 3

    def test_search_raises_after_max_retries(self):
        from core.config import settings
        scraper = _ConcreteScraper(fail_times=999)
        with patch.object(scraper, "_enforce_rate_limit"):
            with pytest.raises(RuntimeError):
                scraper.search_with_retry("test")
        assert scraper._call_count == settings.MAX_RETRIES


class TestAbstractInterface:
    def test_cannot_instantiate_base_directly(self):
        with pytest.raises(TypeError):
            BaseScraper("test")  # type: ignore

    def test_source_name_stored(self):
        scraper = _ConcreteScraper()
        assert scraper.source_name == "test_source"
