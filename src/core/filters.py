"""
Rule-based filtering of job postings.
"""

from __future__ import annotations

import re
from typing import Optional
from src.models.job import Job
from src.models.filterresult import FilterResult, KeywordMatch


SENIORITY_KEYWORDS = {
    "intern": ["intern", "internship", "trainee", "stage"],
    "junior": ["junior", "jr.", "associate", "entry"],
    "mid": ["mid", "middle", "mid-level", "intermediate"],
    "senior": ["senior", "sr.", "lead", "principal", "staff"],
    "director": ["director", "head of"],
}


SENIORITY_ALIASES = {
    "trainee": "intern",
    "internship": "intern",
    "entry": "junior",
    "associate": "junior",
    "middle": "mid",
    "sr.": "senior",
    "lead": "senior",
    "principal": "senior",
    "staff": "senior",
    "head of": "director",
    "director": "director",
    "any": "any",                     # special alias
    "unknown": "unknown",             # special sentinel
}


def infer_seniority(title: str) -> str:
    """Return the first matching seniority level, or None if no markers found."""
    title_lower = title.lower()
    for level, keywords in SENIORITY_KEYWORDS.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", title_lower):
                return level
    return None


def normalise_seniority(value: str) -> str:
    """Map common synonyms to canonical keys, including special 'unknown'."""
    canonical = value.strip().lower()
    if canonical in SENIORITY_ALIASES:
        return SENIORITY_ALIASES[canonical]
    if canonical in ("junior", "mid", "senior", "director", "unknown"):
        return canonical
    # Unexpected value - keep as is for transparency, but it will likely not match any job
    return canonical


def parse_seniority(raw: Optional[Union[str, List[str]]]) -> Optional[List[str]]:
    """
    Parse the seniority config into a list of canonical levels.
    Returns None if filtering should be disabled.
    Accepts:
        - None / "any" → disable
        - string → single value (alias normalised)
        - list → list of values (alias normalised)
    Supports special value "unknown" for jobs without explicit seniority.
    """
    if raw is None or (isinstance(raw, str) and raw.strip().lower() == "any"):
            return None

    if isinstance(raw, str):
        values = [raw]
    elif isinstance(raw, list):
        values = raw
    else:
        raise ValueError(f"Invalid seniority config: {raw}")

    normalised = [normalise_seniority(s) for s in values]
    if "any" in normalised:
        return None
    return normalised


class FilterConfig:
    def __init__(self, config: dict):
        self.include_substrings = [k.lower() for k in config.get("include_keywords", [])]
        self.include_whole_words = [k.lower() for k in config.get("include_full_keywords", [])]
        self.exclude_substrings = [k.lower() for k in config.get("exclude_keywords", [])]
        self.exclude_whole_words = [k.lower() for k in config.get("exclude_full_keywords", [])]
        self.locations = [loc.lower() for loc in config.get("locations", [])]
        self.seniority = parse_seniority(config.get("seniority"))

    def apply(self, jobs: list[Job]) -> list[Job]:
        """Return passing jobs paired with their structured explanation."""
        passed = []
        for job in jobs:
            result = self.evaluate(job)
            if result.passed:
                job.filter_result = result
                passed.append(job)
        return passed

    def evaluate(self, job: Job) -> Optional[Dict[str, Any]]:
        """
        Evaluate a job against all filters.
        Returns None if the job is rejected, otherwise a dict with
        the reason for acceptance (include matches, seniority info, etc.).
        """
        result = FilterResult(passed=True)

        # ---------- helper to check each field ----------
        fields = {
            "title": job.title.lower(),
            "description": (job.description or "").lower(),
            "tags": " ".join(job.tags).lower(),
        }

        # ---------- include checks ----------
        if self.include_substrings or self.include_whole_words:
            has_include = False
            # Substrings
            for kw in self.include_substrings:
                for field_name, text in fields.items():
                    if kw in text:
                        result.include_matches.append(
                            KeywordMatch(kw, "substring", field_name, f"in {field_name}")
                        )
                        has_include = True
            # Whole words
            for kw in self.include_whole_words:
                for field_name, text in fields.items():
                    if re.search(rf"\b{re.escape(kw)}\b", text):
                        result.include_matches.append(
                            KeywordMatch(kw, "whole_word", field_name, f"in {field_name}")
                        )
                        has_include = True
            if not has_include:
                result.passed = False
                return result

        # ---------- exclude checks ----------
        for kw in self.exclude_substrings:
            for field_name, text in fields.items():
                if kw in text:
                    result.exclude_triggers.append(
                        KeywordMatch(kw, "substring", field_name, f"in {field_name}")
                    )
                    result.passed = False
        for kw in self.exclude_whole_words:
            for field_name, text in fields.items():
                if re.search(rf"\b{re.escape(kw)}\b", text):
                    result.exclude_triggers.append(
                        KeywordMatch(kw, "whole_word", field_name, f"in {field_name}")
                    )
                    result.passed = False

        # ---------- location ----------
        if self.locations:
            job_loc = job.location.lower()
            if not any(loc in job_loc for loc in self.locations):
                result.location_matched = False
                result.passed = False

        # ---------- seniority ----------
        if self.seniority:
            inferred = job.seniority or infer_seniority(job.title)
            # Map None -> "unknown" for user‑friendly display
            result.seniority_inferred = inferred if inferred else "unknown"
            if inferred is None and "unknown" not in self.seniority:
                result.seniority_accepted = False
                result.passed = False
            elif inferred is not None and inferred not in self.seniority:
                result.seniority_accepted = False
                result.passed = False

        return result

    def to_dict(self) -> dict:
        return {
            "Include keywords": ", ".join(self.include_substrings) or "none",
            "Include full keywords": ", ".join(self.include_whole_words) or "none",
            "Exclude keywords": ", ".join(self.exclude_substrings) or "none",
            "Exclude full keywords": ", ".join(self.exclude_whole_words) or "none",
            "Locations": ", ".join(self.locations) or "any",
            "Seniority": self.seniority if self.seniority else "any",
        }