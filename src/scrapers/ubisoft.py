"""
Scraper for Ubisoft careers (SmartRecruiters public API).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
import aiohttp

from .base import BaseScraper
from src.core.models import Job


logger = logging.getLogger(__name__)


UBISOFT_COMPANY_ID = "Ubisoft2"
PAGE_SIZE = 100
RATE_LIMIT = 1.0  # seconds between requests


class UbisoftScraper(BaseScraper):
    company_name = "Ubisoft"

    def __init__(self, config: Optional[dict] = None):
        super().__init__(config)
        # default to known working ID, allow override via config
        self.company_id = self.config.get("company_id", UBISOFT_COMPANY_ID)
        self.base_url = f"https://api.smartrecruiters.com/v1/companies/{self.company_id}/postings"

    async def scrape(self, session: aiohttp.ClientSession) -> list[Job]:
        jobs = []
        offset = 0
        total = None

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

        logger.info(f"Ubisoft: scraped {len(jobs)} jobs")
        return jobs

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