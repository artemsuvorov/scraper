import pytest
from src.models.job import Job
from src.models.filterresult import FilterResult, KeywordMatch


def pytest_addoption(parser):
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help="Run integration tests that hit live APIs",
    )

def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: mark test as integration (slow, depends on external APIs)",
    )

def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-integration"):
        skip_integration = pytest.mark.skip(reason="need --run-integration option to run")
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(skip_integration)


@pytest.fixture
def sample_job():
    return Job(
        title="Junior Gameplay Programmer",
        company="Ubisoft",
        location="Montreal, ca",
        url="https://example.com/job1",
        description="We need a C++ developer with Unreal Engine experience.",
        tags=["gameplay", "engine"],
    )

@pytest.fixture
def sample_job2():
    return Job(
        title="Senior Level Designer",
        company="EA",
        location="Stockholm, se",
        url="https://example.com/job2",
        description="Lead the design team.",
        tags=["design"],
    )

@pytest.fixture
def sample_jobs(sample_job, sample_job2):
    return [sample_job, sample_job2]

@pytest.fixture
def minimal_filter_config():
    """A FilterConfig with no active filters."""
    from src.core.filters import FilterConfig
    return FilterConfig({})

@pytest.fixture
def include_filter_config():
    from src.core.filters import FilterConfig
    return FilterConfig({
        "include_keywords": ["c++"],
        "include_full_keywords": ["engine"],
    })

@pytest.fixture
def exclude_filter_config():
    from src.core.filters import FilterConfig
    return FilterConfig({
        "exclude_keywords": ["lead"],
    })

@pytest.fixture
def seniority_filter_config():
    from src.core.filters import FilterConfig
    return FilterConfig({
        "seniority": ["junior", "unknown"],
    })