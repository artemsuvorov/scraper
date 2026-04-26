"""
Scraper for Ubisoft careers (SmartRecruiters public API).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
import aiohttp

from .base import BaseScraper
from src.models.job import Job


logger = logging.getLogger(__name__)


UBISOFT_COMPANY_ID = "Ubisoft2"
PAGE_SIZE = 100
RATE_LIMIT = 1.0  # seconds between requests


class UbisoftScraper(BaseScraper):
    company_name = "Ubisoft"

    def __init__(self, config: Optional[dict] = None, try_fetch_descriptions: bool = True, progress_callback=None):
        super().__init__(config)
        # default to known working ID, allow override via config
        self.company_id = self.config.get("company_id", UBISOFT_COMPANY_ID)
        self.base_url = f"https://api.smartrecruiters.com/v1/companies/{self.company_id}/postings"
        self.max_detail_concurrency = self.config.get("max_detail_concurrency", 5)
        self.try_fetch_descriptions = getattr(self, 'try_fetch_descriptions', False)

    async def scrape(self, session: aiohttp.ClientSession) -> list[Job]:
        jobs = []
        offset = 0
        total = None

        # Phase 1: fetch all postings
        while True:
            url = f"{self.base_url}?limit={PAGE_SIZE}&offset={offset}"
            logger.info(f"Fetching {url}")
            resp = await self._retry_get(session, url)
            data = await resp.json()

            if total is None:
                total = data.get("totalFound", 0)
                logger.info(f"Total Ubisoft postings: {total}")

            for item in data.get("content", []):
                job = self._parse_posting(item)
                if job:
                    jobs.append(job)

            offset += PAGE_SIZE
            if offset >= total:
                break

            await asyncio.sleep(RATE_LIMIT)  # be polite

        # Phase 2: optionally fetch descriptions
        if self.try_fetch_descriptions and jobs:
            logger.info(f"Fetching descriptions for {len(jobs)} jobs...")
            company_id = self.company_id
            semaphore = asyncio.Semaphore(self.max_detail_concurrency)
            tasks = []

            for job in jobs:
                tasks.append(self._fetch_and_set_description(session, job, company_id, semaphore))

            # Optionally notify progress (description fetches as sub-tasks)
            if callable(self.progress_callback):
                await self.progress_callback(f"{self.company_name}: descriptions starting", len(jobs))

            # Run concurrently, handle per-task failures
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for res in results:
                if isinstance(res, Exception):
                    logger.warning(f"Description fetch failed: {res}")

            if callable(self.progress_callback):
                await self.progress_callback(f"{self.company_name}: descriptions done", len(jobs))

        logger.info(f"Ubisoft: scraped {len(jobs)} jobs")
        return jobs

    async def _fetch_and_set_description(self, session, job: Job, company_id: str, semaphore: asyncio.Semaphore):
        detail_url = f"https://api.smartrecruiters.com/v1/companies/{company_id}/postings/{job.url.rsplit('/', 1)[-1]}"
        async with semaphore:
            try:
                resp = await self._retry_get(session, detail_url)
                text = await resp.text()
                detail = await resp.json(content_type=None)  # parse even if not application/json
            except Exception as e:
                logger.warning(f"Failed to get description for {job.title}: {e}")
                return

            # detail should be a dict, but guard
            if not isinstance(detail, dict):
                logger.warning(f"Unexpected response for {job.title}: {type(detail)}")
                return

            sections = detail.get("jobAd", {}).get("sections", {})
            if sections:
                job.description = "\n".join(
                    f"{s.get('title','')}: {s.get('text','')}" for s in sections.values()
                )

    def _parse_posting(self, raw: dict[str, Any]) -> Job | None:
        try:
            title = raw["name"]
            location = f"{raw['location']['city']}, {raw['location']['country']}"
            posting_id = raw["id"]
            url = f"https://jobs.smartrecruiters.com/{UBISOFT_COMPANY_ID}/{posting_id}"  # full apply URL
            department = raw.get("department", {}).get("label", "")
            tags = [department] if department else []
            # SmartRecruiters provides 'customField' array with values
            for field in raw.get("customField", []):
                tags.append(field.get("valueLabel", field.get("value", "")))

            return Job(
                title=title,
                company=self.company_name,
                location=location,
                url=url,
                source_id=posting_id,
                tags=tags,
            )
        except Exception as e:
            logger.warning(f"Failed to parse posting {raw.get('id')}: {e}")
            return None