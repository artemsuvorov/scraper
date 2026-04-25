from src.models.job import Job
from src.models.filterresult import FilterResult, KeywordMatch
from src.cli.ui import brief_reason


def test_brief_reason_priority_title_over_tags():
    job = Job(title="C++ Developer", company="A", location="L", url="...", tags=["c++"])
    result = FilterResult(passed=True)
    result.include_matches = [
        KeywordMatch("c++", "substring", "tags", "in tags"),
        KeywordMatch("developer", "whole_word", "title", "in title"),
    ]
    job.filter_result = result
    reason = brief_reason(job)
    assert '"developer" in title' in reason

def test_brief_reason_fallback_to_description():
    job = Job(title="Programmer", company="A", location="L", url="...", description="We require Unreal Engine")
    result = FilterResult(passed=True)
    result.include_matches = [
        KeywordMatch("unreal", "whole_word", "description", "in description"),
    ]
    job.filter_result = result
    reason = brief_reason(job)
    assert '(desc) "unreal"' in reason

def test_brief_reason_shows_count():
    job = Job(title="C++ Programmer Unreal", company="A", location="L", url="...")
    result = FilterResult(passed=True)
    result.include_matches = [
        KeywordMatch("c++", "substring", "title", "in title"),
        KeywordMatch("programmer", "whole_word", "title", "in title"),
        KeywordMatch("unreal", "whole_word", "title", "in title"),
    ]
    job.filter_result = result
    reason = brief_reason(job)
    assert "+2 more" in reason