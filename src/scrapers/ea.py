"""
EA careers scraper (Avature-powered, Playwright-rendered).
"""

from __future__ import annotations

import asyncio, aiohttp, logging, re
from typing import Optional
from urllib.parse import urljoin
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

from src.core.filters import FilterConfig
from src.scrapers.base import BaseScraper
from src.models.job import Job


logger = logging.getLogger(__name__)


DEFAULT_BASE_URL = "https://jobs.ea.com/en_US/careers/SearchJobs"
DETAIL_BASE = "https://jobs.ea.com"
PAGE_SIZE_HINT = 20          # Avature shows 20 results per page
PAGE_DELAY = 1.5             # seconds between page requests
DETAIL_DELAY = 0.3           # extra delay between detail fetches
PLAYWRIGHT_TIMEOUT = 30_000  # ms for page-level waits


class EAScraper(BaseScraper):
    """
    Scrape EA job listings from the Avature-powered careers portal.
    Uses Playwright for the search listing (JavaScript-rendered) and
    optionally fetches full job descriptions via aiohttp detail requests.
    """

    company_name = "EA"

    def __init__(self, config: Optional[dict] = None, try_fetch_descriptions: bool = True, progress_callback=None):
        super().__init__(config, progress_callback, try_fetch_descriptions)
        self.base_url = self.config.get("base_url", DEFAULT_BASE_URL)
        self.max_pages = self.config.get("max_pages")  # None -> unlimited
        self.max_detail_concurrency = self.config.get("max_detail_concurrency", 5)
        self.try_fetch_descriptions = getattr(self, 'try_fetch_descriptions', False)
        self._search_keywords = []

    def apply_prefilter(self, filter: FilterConfig) -> None:
        """Transform filter keywords into Avature search parameters."""
        if not filter: return
        self._search_keywords = filter.include_substrings

    def _build_page_url(self, page_num: int) -> str:
        """Build the URL for a given result page, including search params."""
        url = self.base_url
        params = []
        if page_num >= 1:
            params.append(f"jobRecordsPerPage={PAGE_SIZE_HINT}&jobOffset={page_num*PAGE_SIZE_HINT}")
        if self._search_keywords:
            url += f"/{'%20'.join(self._search_keywords)}"
        if params:
            url += f"?{'&'.join(params)}"
        return url

    async def scrape(self, session: aiohttp.ClientSession) -> list[Job]:
        """
        Launch a headless Chromium browser, paginate through all search
        result pages, extract job cards, and optionally fetch descriptions.
        """
        jobs: list[Job] = []
        page_num = 0

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/125.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()
            page.set_default_timeout(PLAYWRIGHT_TIMEOUT)

            try:
                while True:
                    url = self._build_page_url(page_num)
                    logger.info(f"Navigating to {url}")

                    try:
                        await page.goto(url, wait_until="networkidle")
                    except PlaywrightTimeout:
                        logger.warning(
                            f"Timeout loading page {page_num}, stopping."
                        )
                        break

                    # Wait for job cards to appear (or confirm empty page).
                    cards_present = await self._wait_for_job_cards(page)
                    if not cards_present:
                        logger.info(f"No job cards on page {page_num} - pagination done.")
                        break

                    # Extract jobs from current page.
                    page_jobs = await self._extract_page_jobs(page)
                    jobs.extend(page_jobs)
                    logger.info(
                        f"Page {page_num}: extracted {len(page_jobs)} jobs "
                        f"(total so far: {len(jobs)})."
                    )

                    if callable(self.progress_callback):
                        await self.progress_callback(self.company_name, len(jobs))

                    # Stop if this page had fewer jobs than expected.
                    if len(page_jobs) < PAGE_SIZE_HINT:
                        logger.info("Last page reached (incomplete page).")
                        break

                    page_num += 1
                    if self.max_pages and page_num >= self.max_pages:
                        logger.info(f"Reached max_pages ({self.max_pages}), stopping.")
                        break
                    await asyncio.sleep(PAGE_DELAY)

            finally:
                await browser.close()

        # Phase 2: fetch descriptions
        if self.try_fetch_descriptions and jobs:
            await self._fetch_descriptions(session, jobs)

        logger.info(f"EA: scraped {len(jobs)} jobs total.")
        return jobs

    async def _wait_for_job_cards(self, page) -> bool:
        """Wait for at least one job-link to appear. Returns True if cards are present, False otherwise."""
        try:
            await page.wait_for_selector(
                'h3 a[href*="/JobDetail/"]',
                state="attached",
                timeout=15_000,
            )
            return True
        except PlaywrightTimeout:
            return False

    async def _extract_page_jobs(self, page) -> list[Job]:
        """Parse all job cards from the current page."""
        jobs: list[Job] = []

        # Avature renders each job as an <h3> that contains an <a>.
        headings = await page.query_selector_all("h3")
        for h3 in headings:
            try:
                job = await self._parse_h3_element(h3, page)
                if job:
                    jobs.append(job)
            except Exception:
                logger.info("Skipping a job card that failed to parse.", exc_info=True)
        return jobs

    async def _parse_h3_element(self, h3, page) -> Optional[Job]:
        """Extract a single Job from an <h3> job-card element."""
        # --- title + url ---
        link = await h3.query_selector('a[href*="/JobDetail/"]')
        if not link: return None

        title = (await link.inner_text()).strip()
        href = await link.get_attribute("href")
        if not href: return None

        url = urljoin(DETAIL_BASE, href)

        # --- metadata text (location, worker type, department) ---
        # The text immediately after the <h3> contains location • id • type • dept.
        full_text = (await h3.evaluate("el => el.parentElement?.innerText || ''")).strip()
        metadata = self._extract_metadata(full_text)

        return Job(
            title=title,
            company=self.company_name,
            location=metadata.get("location", ""),
            url=url,
            tags=metadata.get("tags", []),
        )

    @staticmethod
    def _extract_metadata(text: str) -> dict:
        # Remove the title line (everything before the first newline).
        text = text.replace('\xa0', ' ')
        lines = text.split("\n")
        meta_line = " ".join(lines[1:]) if len(lines) > 1 else text

        # Split on "• Role ID NNNNN" to separate location(s) from tags.
        role_id_parts = re.split(r"\s*•\s*Role\s+ID\s+\d+", meta_line, maxsplit=1)
        if len(role_id_parts) == 2:
            location_section = role_id_parts[0].strip()
            tags_section = role_id_parts[1].strip()
        else:
            location_section = meta_line.strip()
            tags_section = ""

        # Keep only the first location when multiple are listed.
        location = location_section.split("•")[0].strip()

        # Extract tags (Worker Type, Department, …) from after "Role ID".
        tags = [part.strip() for part in tags_section.split("•") if part.strip()]
        return {"location": location, "tags": tags}

    async def _fetch_descriptions(self, session: aiohttp.ClientSession, jobs: list[Job]) -> None:
        """
        Fetch job descriptions by navigating to detail pages with Playwright.
        A separate browser instance is used to avoid interfering with the listing scrape.
        """
        if not jobs:
            return

        logger.info(f"Fetching descriptions for {len(jobs)} EA jobs...")
        semaphore = asyncio.Semaphore(self.max_detail_concurrency)

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/125.0.0.0 Safari/537.36"
                )
            )
            tasks = [self._fetch_one_description_playwright(context, job, semaphore) for job in jobs]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for res, job in zip(results, jobs):
                if isinstance(res, Exception):
                    logger.warning(f"Description fetch failed for {job.title}: {res}")
            await browser.close()

    async def _fetch_one_description_playwright(
        self,
        context,
        job: Job,
        semaphore: asyncio.Semaphore,
    ) -> None:
        """Open a single job detail page in a new tab, extract the description, and attach it to the Job object."""
        async with semaphore:
            page = await context.new_page()
            try:
                await page.goto(str(job.url), wait_until="domcontentloaded", timeout=PLAYWRIGHT_TIMEOUT)
                # Wait for the description container - Avature uses '.job-description' or similar.
                # Fallback: just grab the whole page text if not found.
                desc_selector = "div.job-description, div.job-detail-description, div[class*='description']"
                try:
                    await page.wait_for_selector(desc_selector, timeout=15_000)
                    desc = await page.inner_text(desc_selector)
                except PlaywrightTimeout:
                    # Try to get the entire page body text as a last resort.
                    logger.debug(f"No dedicated description container for {job.title}, using full page text.")
                    desc = await page.inner_text("body")
                job.description = desc.strip() or None
            except Exception as e:
                logger.error(f"Failed to get description for {job.title}: {e}")
                raise
            finally:
                await page.close()
            logger.info(f"Done fetching description for: {job.title}")
            await asyncio.sleep(DETAIL_DELAY)