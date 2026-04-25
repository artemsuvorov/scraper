from src.models.job import Job
from src.pipeline.deduping import deduplicate


def test_deduplicate_by_source_id():
    # Two jobs with same source_id → duplicates
    j1 = Job(title="Dev", company="Ubi", location="A", url="http://a.com", source_id="ID1")
    j2 = Job(title="Dev", company="Ubi", location="A", url="http://b.com", source_id="ID1")  # same source_id
    j3 = Job(title="QA", company="Ubi", location="A", url="http://c.com", source_id="ID2")
    unique = deduplicate([j1, j2, j3])
    assert len(unique) == 2
    # j1 is kept (first encountered), j2 removed
    assert j1 in unique
    assert j2 not in unique
    assert j3 in unique

def test_deduplicate_by_url_fallback():
    # No source_id → uses URL
    j1 = Job(title="Dev", company="A", location="L1", url="http://x.com/a")
    j2 = Job(title="Dev", company="B", location="L2", url="http://x.com/a")  # same URL
    j3 = Job(title="Dev", company="C", location="L3", url="http://x.com/b")
    unique = deduplicate([j1, j2, j3])
    assert len(unique) == 2
    # Only one of the duplicate URLs survives
    urls = {j.url for j in unique}
    assert urls == {"http://x.com/a", "http://x.com/b"}

def test_deduplicate_all_unique():
    jobs = [
        Job(title="A", company="X", location="L", url="http://u1", source_id="1"),
        Job(title="B", company="X", location="L", url="http://u2", source_id="2"),
        Job(title="C", company="X", location="L", url="http://u3", source_id="3"),
    ]
    assert len(deduplicate(jobs)) == 3

def test_deduplicate_uses_only_source_id_when_present():
    # source_id overrides URL, so same source_id = duplicate even if URLs differ
    j1 = Job(title="X", company="A", location="L", url="a", source_id="ID")
    j2 = Job(title="Y", company="B", location="L", url="b", source_id="ID")
    result = deduplicate([j1, j2])
    assert len(result) == 1

def test_deduplicate_mixed_source_ids():
    j1 = Job(title="X", company="A", location="L", url="a", source_id="1")
    j2 = Job(title="X", company="A", location="L", url="b", source_id=None)   # fallback to URL
    j3 = Job(title="X", company="A", location="L", url="a", source_id=None)   # URL duplicate of j2? Actually j2 url b, j3 url a, so different.
    # This tests that mixing IDs and non‑IDs works: j1 unique by source_id, j2/j3 unique by URL.
    result = deduplicate([j1, j2, j3])
    assert len(result) == 3   # all different

def test_dedup_mixed_id_url_unique():
    j1 = Job(title="X", company="A", location="L", url="http://a", source_id="ID1")
    j2 = Job(title="X", company="A", location="L", url="http://a", source_id=None)
    result = deduplicate([j1, j2])
    assert len(result) == 2  # both are kept