"""
Concrete scrapers implementations so they can fail if public API changes.
"""

import pytest
from aiohttp import ClientSession
from aioresponses import aioresponses

from src.scrapers.ubisoft import UbisoftScraper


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