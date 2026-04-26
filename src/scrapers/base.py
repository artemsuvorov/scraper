"""
Abstract base for all scrapers.
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Optional
import aiohttp

from src.models.job import Job
from src.core.filters import FilterConfig


logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    company_name: str = ""

    def __init__(self, config: Optional[dict] = None, try_fetch_descriptions: bool = True, progress_callback=None):
        self.config = config or {}
        self.progress_callback = progress_callback
        self.try_fetch_descriptions = try_fetch_descriptions
        self.max_retries = 3
        self.retry_delay = 2  # seconds

    @abstractmethod
    async def scrape(self, session: aiohttp.ClientSession) -> list[Job]:
        """Fetch and parse job listings. Must be implemented."""
        ...

    def apply_prefilter(self, filter: dict) -> None:
        """Optional: convert filter criteria into search parameters for the scraper."""
        pass

    @property
    def requires_session(self) -> bool:
        """Return True if the scraper needs an aiohttp.ClientSession (default)."""
        return True

    @property
    def default_headers(self):
        return {
            "User-Agent": "Mozilla/5.0 (compatible; GameJobAggregator/1.0)",
            "Accept": "application/json, text/plain, */*"
        }

    async def _retry_get(self, session: aiohttp.ClientSession, url: str, **kwargs) -> aiohttp.ClientResponse:
        """GET with retry logic."""
        last_exc = None
        kwargs.setdefault("headers", self.default_headers)
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = await session.get(url, **kwargs)
                resp.raise_for_status()
                return resp
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                last_exc = exc
                logger.warning(f"Attempt {attempt}/{self.max_retries} for {url} failed: {exc}")
                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay * attempt)
        raise last_exc  # type: ignore