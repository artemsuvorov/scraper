import asyncio
import logging
from typing import Callable, Optional, Dict
import aiohttp

from .stage import Stage
from src.core.filters import FilterConfig
from src.models.job import Job
from src.scrapers.loader import load_scraper


logger = logging.getLogger(__name__)


class ScrapingStage(Stage):
    def __init__(
        self,
        scraper_configs: list[dict],
        prefilter_configs: FilterConfig = None,
        try_fetch_descriptions: bool = True,
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ):
        self.scrapers = []
        self.last_counts: Dict[str, int] = {}
        self.try_fetch_descriptions = try_fetch_descriptions
        self.progress_callback = progress_callback
        for cfg in scraper_configs:
            scraper = load_scraper(cfg["class"], cfg.get("config", {}))
            scraper.try_fetch_descriptions = try_fetch_descriptions
            scraper.progress_callback = progress_callback
            self.scrapers.append(scraper)
        if prefilter_configs:
            for scraper in self.scrapers:
                if hasattr(scraper, "apply_prefilter"):
                    scraper.apply_prefilter(prefilter_configs)

    async def run(self, jobs: list[Job] = None) -> list[Job]:
        """Fetch jobs from all configured scrapers. Ignores incoming jobs."""
        async with aiohttp.ClientSession() as session:
            tasks = [self._scrape_one(s, session) for s in self.scrapers]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        all_jobs = []
        for scraper, res in zip(self.scrapers, results):
            if isinstance(res, list):
                self.last_counts[scraper.company_name] = len(res)
                all_jobs.extend(res)
            else:
                self.last_counts[scraper.company_name] = 0
                logger.error(f"Scraper {scraper.company_name} failed: {res}")
        return all_jobs

    async def _scrape_one(self, scraper, session: aiohttp.ClientSession) -> list[Job]:
        jobs = await scraper.scrape(session)
        if callable(self.progress_callback):
            await self.progress_callback(scraper.company_name, len(jobs))
        return jobs

    def get_summary(self) -> Optional[Dict[str, str]]:
        items = []
        for scraper in self.scrapers:
            count = self.last_counts.get(scraper.company_name, "?")
            items.append(f"{scraper.company_name} ({count} jobs)")
        return {"Scrapers": ", ".join(items)}