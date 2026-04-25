import pytest
from src.models.job import Job


def test_job_dedup_key(sample_job):
    # By default sample_job has no source_id, so it uses the URL.
    # We set source_id explicitly to test.
    sample_job.source_id = "JOB-123"
    key = sample_job.dedup_key()
    assert key == "JOB-123"

def test_job_dedup_key_falls_back_to_url(sample_job):
    # No source_id - falls back to URL
    sample_job.source_id = None
    key = sample_job.dedup_key()
    assert key == sample_job.url

def test_job_default_tags():
    job = Job(title="Test", company="A", location="X", url="http://x.com")
    assert job.tags == []

def test_job_tags_default_factory():
    job1 = Job(title="A", company="B", location="C", url="http://x.com")
    job2 = Job(title="A", company="B", location="C", url="http://x.com")
    assert job1.tags is not job2.tags  # different list instances

def test_job_source_id_dedup_key():
    """source_id takes absolute priority when set."""
    job = Job(title="X", company="Y", location="Z", url="http://u", source_id="SRC-1")
    assert job.dedup_key() == "SRC-1"

def test_job_dedup_key_url_fallback_when_source_id_none():
    """If source_id is None, the URL is used as the dedup key."""
    job = Job(title="X", company="Y", location="Z", url="http://u", source_id=None)
    assert job.dedup_key() == "http://u"

def test_job_dedup_key_url_fallback_when_source_id_empty_string():
    """Empty source_id falls back to URL (treat empty as missing)."""
    job = Job(title="X", company="Y", location="Z", url="http://u", source_id="")
    assert job.dedup_key() == "http://u"   # depends on your implementation – check

def test_job_description_default_none():
    job = Job(title="T", company="C", location="L", url="http://x")
    assert job.description is None

def test_job_seniority_default_none():
    job = Job(title="T", company="C", location="L", url="http://x")
    assert job.seniority is None