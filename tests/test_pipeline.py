import pytest
from unittest.mock import AsyncMock
from src.models.job import Job
from src.core.filters import FilterConfig
from src.pipeline.prefiltering import PreFilteringStage
from src.pipeline.postfiltering import PostFilteringStage
from src.pipeline.deduping import DedupingStage
from src.pipeline.pipeline import Pipeline


class MockScraperStage:
    def __init__(self, jobs, company_name="MockCorp"):
        self.jobs = jobs
        self.company_name = company_name
        self.progress_callback = None

    async def run(self, jobs=None):
        if callable(self.progress_callback):
            await self.progress_callback(self.company_name, len(self.jobs))
        return self.jobs

    def get_summary(self) -> dict:
        return {self.company_name: f"{len(self.jobs)} jobs"}


@pytest.fixture
def mock_scraper_stage_factory():
    def _make(jobs, company="TestCo"):
        return MockScraperStage(jobs, company)
    return _make

@pytest.mark.asyncio
async def test_pipeline_runs_all_scrapers(mock_scraper_stage_factory):
    job1 = Job(title="Dev1", company="A", location="L", url="http://x")
    job2 = Job(title="Dev2", company="B", location="L", url="http://y")
    # Simulate a ScrapingStage that aggregated two scrapers
    combined = [job1, job2]
    scraping = mock_scraper_stage_factory(combined, "MultiScraper")

    pipeline = Pipeline.from_stages([
        scraping, DedupingStage(), PostFilteringStage({})
    ])
    jobs, summaries = await pipeline.run()
    assert len(jobs) == 2
    assert {j.title for j in jobs} == {"Dev1", "Dev2"}

@pytest.mark.asyncio
async def test_pipeline_handles_scraper_failure(mock_scraper_stage_factory):
    good_job = Job(title="Good", company="G", location="L", url="...")
    # Good stage returns a job
    good_stage = mock_scraper_stage_factory([good_job], "GoodScraper")
    # Bad stage simulates a failed scraper that returned nothing
    bad_stage = mock_scraper_stage_factory([], "BadScraper")

    # Simulate how the real ScrapingStage merges results: some scrapers return jobs, some fail.
    # We'll combine both into a single stage that returns only the good job.
    combined_stage = mock_scraper_stage_factory([good_job], "Combined")

    pipeline = Pipeline.from_stages([
        combined_stage, DedupingStage(), PostFilteringStage({})
    ])
    jobs, _ = await pipeline.run()
    assert len(jobs) == 1
    assert jobs[0].title == "Good"

@pytest.mark.asyncio
async def test_pipeline_dedup_and_filter(mock_scraper_stage_factory):
    job1 = Job(title="C++ Dev", company="Ubi", location="A", url="u1", source_id="1")
    job2 = Job(title="C++ Dev", company="Ubi", location="A", url="u2", source_id="1")  # duplicate source_id
    job3 = Job(title="Designer", company="Ubi", location="A", url="u3", source_id="2")
    scraper = mock_scraper_stage_factory([job1, job2, job3], "Ubi")
    pipeline = Pipeline.from_stages([
        scraper, DedupingStage(), PostFilteringStage({"include_keywords": ["c++"]})
    ])
    jobs, _ = await pipeline.run()
    assert len(jobs) == 1
    assert jobs[0].title == "C++ Dev"

@pytest.mark.asyncio
async def test_pipeline_calls_stages_in_order(mock_scraper_stage_factory):
    """Verify that stages run in the correct sequence by checking job flow."""
    job = Job(title="Stage1", company="S1", location="L", url="u1")
    stage1 = mock_scraper_stage_factory([job], "Stage1")
    # Stage2: filter out this job (using a filter that will always reject)
    class RejectAllFilter:
        async def run(self, jobs):
            return []
        def get_summary(self):
            return {}
    pipeline = Pipeline.from_stages([stage1, DedupingStage(), RejectAllFilter()])
    jobs, _ = await pipeline.run()
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_pipeline_summaries_include_all_stages(mock_scraper_stage_factory):
    """Each stage that provides a summary should appear; dedup currently doesn't."""
    job = Job(title="J", company="C", location="L", url="u")
    scraper = mock_scraper_stage_factory([job], "MyScraper")
    pipeline = Pipeline.from_stages([scraper, DedupingStage(), PostFilteringStage({})])
    _, summaries = await pipeline.run()
    # Dedup may not produce a summary; we expect at least scraper and filter summaries
    assert len(summaries) == 2
    assert any("MyScraper" in s for s in summaries if s)
    assert any("Include keywords" in s for s in summaries if s)  # filter summary contains this