import tempfile
import json
import yaml
from typer.testing import CliRunner
from src.cli.ui import app
from src.models.filterresult import KeywordMatch


runner = CliRunner()


BASIC_CONFIG = {
    "filters": {},
    "pipeline": {
        "stages": [
            {"type": "scrape", "scrapers": []},
            {"type": "deduplicate"},
            {"type": "postfilter", "filter": {}},
        ]
    }
}


def test_search_no_jobs():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(BASIC_CONFIG, f)
        config_path = f.name
    result = runner.invoke(app, ["search", "--config", config_path])
    assert result.exit_code == 0
    assert "Total unique jobs after filtering: 0" in result.stdout

def test_search_output_json():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(BASIC_CONFIG, f)
        config_path = f.name
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as out_f:
        output_file = out_f.name
    result = runner.invoke(app, ["search", "--config", config_path, "--output", output_file])
    assert result.exit_code == 0
    with open(output_file) as f:
        data = json.load(f)
    assert data == []  # empty list

def test_search_explain_flag():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(BASIC_CONFIG, f)
        config_path = f.name
    result = runner.invoke(app, ["search", "--config", config_path, "--explain"])
    assert result.exit_code == 0
    # With zero jobs, explanation is skipped, but no crash.
    assert "Why these jobs?" not in result.stdout  # since list empty, it doesn't print

def test_search_verbose_flag():
    """--verbose should still exit cleanly and maybe show more logs in stderr."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(BASIC_CONFIG, f)
        config_path = f.name
    result = runner.invoke(app, ["search", "--config", config_path, "--verbose"])
    assert result.exit_code == 0

def test_search_csv_output():
    """CSV output should write a file with header and empty rows when no jobs."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(BASIC_CONFIG, f)
        config_path = f.name
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as out_f:
        output_file = out_f.name
    result = runner.invoke(app, ["search", "--config", config_path, "--output", output_file, "--format", "csv"])
    assert result.exit_code == 0
    with open(output_file) as f:
        lines = f.readlines()
    assert len(lines) == 1   # header only
    assert "title,company,location,url,tags" in lines[0]

def test_search_explain_with_single_job(monkeypatch, tmp_path):
    """Mock the Pipeline to return one job and verify --explain prints details."""
    from src.models.job import Job
    from src.pipeline.pipeline import Pipeline
    from src.core.filters import FilterConfig, FilterResult

    # Mock Pipeline.run to return a job with filter_result for explanation.
    async def mock_run(self):
        job = Job(title="Test Job", company="TestCo", location="Remote", url="http://x")
        result = FilterResult(passed=True)
        result.include_matches.append(KeywordMatch("c++", "substring", "title", "in title"))
        result.seniority_inferred = "unknown"
        job.filter_result = result
        return [job], [{"Scrapers": "1 jobs"}, {"Dedup": "1 unique"}, {"Filter": "1 passed"}]
    monkeypatch.setattr(Pipeline, "run", mock_run)

    config = {
        "filters": {},
        "pipeline": {"stages": [
            {"type": "scrape", "scrapers": []},  # not used due to mock
            {"type": "deduplicate"},
            {"type": "postfilter", "filter": {}}
        ]}
    }
    config_file = tmp_path / "config.yaml"
    config_file.write_text(yaml.dump(config))
    result = runner.invoke(app, ["search", "--config", str(config_file), "--explain"])
    assert result.exit_code == 0
    assert "Test Job" in result.stdout
    assert "c++" in result.stdout
    assert "Why these jobs?" in result.stdout