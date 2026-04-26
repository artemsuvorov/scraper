import pytest
from src.core.filters import FilterConfig, FilterResult, KeywordMatch, infer_seniority
from src.models.job import Job


# --- Seniority inference ---
def test_infer_seniority_explicit():
    assert infer_seniority("Junior Programmer") == "junior"
    assert infer_seniority("Senior Artist") == "senior"
    assert infer_seniority("Lead Engineer") == "senior"
    assert infer_seniority("Technical Director") == "director"

def test_infer_seniority_none():
    assert infer_seniority("Programmer") is None

def test_infer_seniority_case_insensitive():
    assert infer_seniority("JUNIOR dev") == "junior"

# --- FilterConfig parsing ---
def test_parse_seniority_single_string():
    cfg = FilterConfig({"seniority": "junior"})
    assert cfg.seniority == ["junior"]

def test_parse_seniority_list():
    cfg = FilterConfig({"seniority": ["junior", "mid"]})
    assert cfg.seniority == ["junior", "mid"]

def test_parse_seniority_alias():
    cfg = FilterConfig({"seniority": "middle"})
    assert cfg.seniority == ["mid"]

def test_parse_seniority_any_disables():
    cfg = FilterConfig({"seniority": "any"})
    assert cfg.seniority is None

def test_parse_seniority_none():
    cfg = FilterConfig({})
    assert cfg.seniority is None

def test_parse_seniority_unknown_included():
    cfg = FilterConfig({"seniority": ["unknown", "intern"]})
    assert "unknown" in cfg.seniority
    assert "intern" in cfg.seniority

# --- Include logic ---
def test_include_matches_substring(sample_job, include_filter_config):
    result = include_filter_config.evaluate(sample_job)
    assert result.passed
    assert any(m.keyword == "c++" for m in result.include_matches)

def test_include_matches_whole_word(sample_job, include_filter_config):
    result = include_filter_config.evaluate(sample_job)
    assert any(m.keyword == "engine" and m.match_type == "whole_word" for m in result.include_matches)

def test_include_fails_when_no_match(sample_job2, include_filter_config):
    result = include_filter_config.evaluate(sample_job2)
    assert not result.passed

# --- Exclude logic ---
def test_exclude_triggers(sample_job2, exclude_filter_config):
    result = exclude_filter_config.evaluate(sample_job2)
    assert not result.passed
    assert any(m.keyword == "lead" for m in result.exclude_triggers)

def test_exclude_does_not_trigger_on_irrelevant(sample_job, exclude_filter_config):
    result = exclude_filter_config.evaluate(sample_job)
    assert result.passed

# --- Location ---
def test_location_filter_matches():
    cfg = FilterConfig({"locations": ["stockholm"]})
    job = Job(title="Dev", company="EA", location="Stockholm, se", url="http://x.com")
    assert cfg.evaluate(job).passed

def test_location_filter_rejects():
    cfg = FilterConfig({"locations": ["paris"]})
    job = Job(title="Dev", company="EA", location="Stockholm, se", url="http://x.com")
    assert not cfg.evaluate(job).passed

# --- Seniority filtering with "unknown" ---
def test_seniority_accepts_unknown_when_listed(sample_job, seniority_filter_config):
    # sample_job title = "Junior Gameplay Programmer" → inferred "junior"
    result = seniority_filter_config.evaluate(sample_job)
    assert result.passed

def test_seniority_rejects_explicit_mid_when_only_junior_and_unknown():
    cfg = FilterConfig({"seniority": ["junior", "unknown"]})
    job = Job(title="Mid Level Dev", company="Ubi", location="X", url="http://x.com")
    result = cfg.evaluate(job)
    assert not result.passed  # inferred "mid", not in list

def test_seniority_unknown_passes_without_explicit_keyword():
    cfg = FilterConfig({"seniority": ["unknown"]})
    job = Job(title="Programmer", company="Ubi", location="X", url="http://x.com")
    result = cfg.evaluate(job)
    assert result.passed
    assert result.seniority_inferred == "unknown"

# --- FilterResult structure ---
def test_include_matches_has_correct_fields(sample_job, include_filter_config):
    result = include_filter_config.evaluate(sample_job)
    for m in result.include_matches:
        assert isinstance(m, KeywordMatch)
        assert m.keyword
        assert m.match_type in ("substring", "whole_word")
        assert m.source in ("title", "description", "tags")
        assert "in " in m.location

# --- Apply method (list filter) ---
def test_apply_returns_filtered_list(sample_job, sample_job2, include_filter_config):
    passed = include_filter_config.apply([sample_job, sample_job2])
    assert len(passed) == 1
    assert passed[0] is sample_job

# --- Seniority aliases completeness ---
@pytest.mark.parametrize("alias, canonical", [
    ("middle", "mid"), ("entry", "junior"), ("associate", "junior"),
    ("sr.", "senior"), ("lead", "senior"), ("principal", "senior"),
    ("staff", "senior"), ("head of", "director"), ("director", "director"),
])
def test_seniority_alias_normalisation(alias, canonical):
    cfg = FilterConfig({"seniority": alias})
    assert cfg.seniority == [canonical]

def test_seniority_unknown_normalisation():
    cfg = FilterConfig({"seniority": "unknown"})
    assert cfg.seniority == ["unknown"]

def test_seniority_any_in_list_disable_filtering():
    """If 'any' appears anywhere in the list, filtering is disabled entirely."""
    cfg = FilterConfig({"seniority": ["junior", "any"]})
    assert cfg.seniority is None

def test_seniority_empty_list_parses_correctly():
    cfg = FilterConfig({"seniority": []})
    assert cfg.seniority == []   # no allowed levels → nothing passes (but no crash)

def test_no_filters_everything_passes(sample_job, minimal_filter_config):
    result = minimal_filter_config.evaluate(sample_job)
    assert result.passed
    assert result.include_matches == []
    assert result.exclude_triggers == []
    assert result.seniority_inferred is None

# --- Edge‑case: empty description, no tags ---
def test_include_matches_despite_empty_description_and_tags():
    job = Job(title="C++ Engineer", company="A", location="L", url="...", description="", tags=[])
    cfg = FilterConfig({"include_keywords": ["c++"]})
    result = cfg.evaluate(job)
    assert result.passed
    # match should be in title
    assert any(m.source == "title" for m in result.include_matches)

# --- Multiple includes: OR logic ---
def test_multiple_includes_matches_any():
    job = Job(title="Game Designer", company="A", location="L", url="...", description="")
    cfg = FilterConfig({"include_full_keywords": ["game", "designer"]})
    result = cfg.evaluate(job)
    assert result.passed

# --- Exclude takes precedence over include ---
def test_exclude_overrides_include_even_both_present():
    job = Job(title="C++ Lead Developer", company="A", location="L", url="...", description="")
    cfg = FilterConfig({
        "include_keywords": ["c++"],
        "exclude_full_keywords": ["lead"]
    })
    result = cfg.evaluate(job)
    assert not result.passed

# --- Location filter with multiple locations ---
def test_location_filter_multiple_locations():
    cfg = FilterConfig({"locations": ["paris", "berlin"]})
    job_paris = Job(title="Dev", company="A", location="Paris, fr", url="...")
    job_london = Job(title="Dev", company="A", location="London, uk", url="...")
    assert cfg.evaluate(job_paris).passed
    assert not cfg.evaluate(job_london).passed

# --- Seniority: "intern" keywords detection ---
def test_infer_seniority_intern():
    assert infer_seniority("Intern Game Designer") == "intern"
    assert infer_seniority("Stage en développement") == "intern"   # French keyword

# --- Mid‑level keywords detection ---
def test_infer_seniority_mid():
    assert infer_seniority("Mid-Level Artist") == "mid"
    assert infer_seniority("Intermediate Programmer") == "mid"

# --- FilterResult.exclude_triggers has correct fields ---
def test_exclude_triggers_are_KeywordMatch_instances(sample_job2, exclude_filter_config):
    result = exclude_filter_config.evaluate(sample_job2)
    for m in result.exclude_triggers:
        assert isinstance(m, KeywordMatch)
        assert m.keyword
        assert m.source in ("title", "description", "tags")

# --- Apply attaches filter_result to passed jobs ---
def test_apply_attaches_filter_result(sample_job, include_filter_config):
    passed = include_filter_config.apply([sample_job])
    assert len(passed) == 1
    assert hasattr(passed[0], "filter_result")
    assert isinstance(passed[0].filter_result, FilterResult)

# --- Seniority accepted is False when rejected ---
def test_seniority_rejected_recorded(sample_job2):
    """sample_job2 is 'Senior Level Designer' → inferred 'senior'."""
    cfg = FilterConfig({"seniority": ["junior"]})
    result = cfg.evaluate(sample_job2)
    assert not result.passed
    assert result.seniority_inferred == "senior"
    assert result.seniority_accepted == False

def test_include_keywords_ignores_empty():
    cfg = FilterConfig({"include_keywords": ["c++", "", "  "]})
    job = Job(title="C++ Dev", company="A", location="L", url="...")
    assert cfg.evaluate(job).passed

def test_exclude_only_lets_all_untagged_pass():
    cfg = FilterConfig({"exclude_keywords": ["lead"]})
    job = Job(title="Programmer", company="A", location="L", url="...")
    assert cfg.evaluate(job).passed

def test_seniority_uses_pre_set_value():
    cfg = FilterConfig({"seniority": ["senior"]})
    job = Job(title="Programmer", company="A", location="L", url="...", seniority="senior")
    result = cfg.evaluate(job)
    assert result.passed