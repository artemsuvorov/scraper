"""
Concrete scrapers implementations so they can fail if public API changes.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from aiohttp import ClientSession
from aioresponses import aioresponses

from src.models.job import Job
from src.scrapers.ubisoft import UbisoftScraper
from src.scrapers.ea import EAScraper


@pytest.mark.integration
@pytest.mark.asyncio
async def test_ubisoft_live_api_returns_valid_data():
    """Verify the real API still returns the fields our scraper expects."""
    async with ClientSession() as session:
        scraper = UbisoftScraper(config={})
        jobs = await scraper.scrape(session)
        assert len(jobs) > 0, "No jobs returned - API may have changed"
        for job in jobs:
            assert job.title, f"Missing title on {job.url}"
            assert job.company == "Ubisoft"
            assert job.location
            assert job.url.startswith("https://jobs.smartrecruiters.com/Ubisoft2")

@pytest.mark.integration
@pytest.mark.asyncio
async def test_ubisoft_scraper_parses_list():
    mock_resp = {
        "totalFound": 1,
        "content": [{
            "id": "123",
            "name": "C++ Dev",
            "location": {"city": "Paris", "country": "France"},
            "ref": "https://apply/123",
            "department": {"label": "Engineering"},
        }]
    }
    with aioresponses() as m:
        m.get("https://api.smartrecruiters.com/v1/companies/Ubisoft2/postings?limit=100&offset=0",
              payload=mock_resp)
        async with ClientSession() as session:
            scraper = UbisoftScraper(config={})
            jobs = await scraper.scrape(session)
            assert len(jobs) == 1
            assert jobs[0].title == "C++ Dev"
            assert "Paris" in jobs[0].location

def _mock_element(inner_text: str, attributes: dict = None):
    el = MagicMock()
    el.inner_text = AsyncMock(return_value=inner_text)
    el.get_attribute = AsyncMock(side_effect=lambda attr: (attributes or {}).get(attr))
    el.query_selector = AsyncMock(return_value=None)
    el.evaluate = AsyncMock(return_value=inner_text)
    return el

def _mock_page(job_cards: list[dict]):
    """
    Build a mock Playwright page that returns the given job cards.
    Each card dict must have:
        - title: str
        - url_href: str (the href attribute of the <a> element)
        - full_text: str (the full text inside the h3's parent, often title + metadata)
    """
    h3_elements = []
    for card in job_cards:
        link_el = _mock_element(card["title"], {"href": card["url_href"]})
        h3_el = _mock_element(card["title"], {"href": card["url_href"]})
        # When query_selector is called on h3, return the mocked link
        h3_el.query_selector = AsyncMock(return_value=link_el)
        # parentElement?.innerText returns the full card text
        h3_el.evaluate = AsyncMock(return_value=card["full_text"])
        h3_elements.append(h3_el)

    page = MagicMock()
    page.query_selector_all = AsyncMock(return_value=h3_elements)
    return page

@pytest.mark.asyncio
async def test_ea_parse_single_job_card():
    """Mocked EA job card parsing - no network needed."""
    cards = [
        {
            "title": "Software Engineer, C++ - EA SPORTS™ FC",
            "url_href": "/en_US/careers/JobDetail/Software-Engineer-C-EA-SPORTS-FC/213819",
            "full_text": (
                "Software Engineer, C++ - EA SPORTS™ FC\n"
                "Bucharest, Romania • Role ID 213819 • Regular Employee • EA Studios - SPORTS"
            ),
        }
    ]
    page = _mock_page(cards)
    scraper = EAScraper(config={})
    jobs = await scraper._extract_page_jobs(page)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Software Engineer, C++ - EA SPORTS™ FC"
    assert job.company == "EA"
    assert "Bucharest" in job.location
    assert "Regular Employee" in job.tags
    assert "EA Studios - SPORTS" in job.tags
    assert job.url == "https://jobs.ea.com/en_US/careers/JobDetail/Software-Engineer-C-EA-SPORTS-FC/213819"

@pytest.mark.asyncio
async def test_ea_parse_intern_job_card():
    """Verify that intern worker type is captured."""
    cards = [
        {
            "title": "Software Engineer Intern (Fall - 4 months)",
            "url_href": "/en_US/careers/JobDetail/Software-Engineer-Intern/210840",
            "full_text": (
                "Software Engineer Intern (Fall - 4 months)\n"
                "Vancouver, Canada • Role ID 210840 • "
                "Intern - Temporary Employee • CT - Infrastructure & Platform"
            ),
        }
    ]
    page = _mock_page(cards)
    scraper = EAScraper(config={})
    jobs = await scraper._extract_page_jobs(page)

    assert len(jobs) == 1
    assert "Intern - Temporary Employee" in jobs[0].tags
    assert "Vancouver" in jobs[0].location

@pytest.mark.asyncio
async def test_ea_skip_cards_without_link():
    """Non‑job <h3> elements are ignored."""
    h3_el = _mock_element("Not a job", {"href": "/JobDetail/none"})
    h3_el.query_selector = AsyncMock(return_value=None)  # no <a> with job link
    page = MagicMock()
    page.query_selector_all = AsyncMock(return_value=[h3_el])
    scraper = EAScraper(config={})
    jobs = await scraper._extract_page_jobs(page)
    assert len(jobs) == 0

@pytest.mark.integration
@pytest.mark.asyncio
async def test_ea_live_api_returns_valid_data():
    """Hit the real EA careers page with a pre-filter and verify basic structure."""
    scraper = EAScraper(
        config={
            "search_params": {"keywords": "C++"},
            "max_detail_concurrency": 1,
            "max_pages": 2, 
        },
        try_fetch_descriptions=False,
        progress_callback=None,
    )
    # Playwright scraper uses its own browser; session is not needed.
    jobs = await scraper.scrape(session=None)

    assert len(jobs) > 0, "No jobs returned - EA job listing structure may have changed."
    for job in jobs:
        assert job.title, f"Missing title on {job.url}"
        assert job.company == "EA"
        assert job.location, f"Missing location on {job.url}"
        assert job.url.startswith("https://jobs.ea.com")