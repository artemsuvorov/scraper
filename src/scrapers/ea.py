"""
Placeholder for EA careers (Workday - requires Playwright).
"""

from __future__ import annotations

import logging
from typing import Optional
import aiohttp

from .base import BaseScraper
from src.core.models import Job


logger = logging.getLogger(__name__)


class EAScraper(BaseScraper):
    company_name = "EA"

    def __init__(self, config: Optional[dict] = None):
        super().__init__(config)
        self.use_playwright = self.config.get("use_playwright", False)

    async def scrape(self, session: aiohttp.ClientSession) -> list[Job]:
        if not self.use_playwright:
            logger.info("EA scraper disabled (set use_playwright: true to enable).")
            return []

        # Future implementation using Playwright async API
        # Example: navigate to ea.gr8people.com or ea.com/careers,
        # wait for dynamic content, extract job cards.
        logger.warning("Playwright scraping for EA not yet implemented.")
        return []