"""
Rule-based filtering of job postings.
"""

from __future__ import annotations

import re
from typing import Optional
from .models import Job


SENIORITY_KEYWORDS = {
    "junior": ["junior", "jr.", "associate", "entry"],
    "mid": [],   # default
    "senior": ["senior", "sr.", "lead", "principal", "staff"],
    "director": ["director", "head of"],
}


def infer_seniority(title: str) -> Optional[str]:
    """Return the first matching seniority level or None."""
    title_lower = title.lower()
    for level, keywords in SENIORITY_KEYWORDS.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", title_lower):
                return level
    return None


class FilterConfig:
    def __init__(self, config: dict):
        self.include_keywords = [k.lower() for k in config.get("include_keywords", [])]
        self.exclude_keywords = [k.lower() for k in config.get("exclude_keywords", [])]
        self.locations = [loc.lower() for loc in config.get("locations", [])]
        self.seniority = config.get("seniority")  # None, "junior", "mid", etc.

    def apply(self, jobs: list[Job]) -> list[Job]:
        result = []
        for job in jobs:
            if self._matches(job):
                result.append(job)
        return result

    def _matches(self, job: Job) -> bool:
        # Include keywords: at least one must be present in title (or tags/description)
        if self.include_keywords:
            search_space = (job.title + " " + " ".join(job.tags)).lower()
            if not any(kw in search_space for kw in self.include_keywords):
                return False

        # Exclude keywords: none should be present
        if self.exclude_keywords:
            search_space = (job.title + " " + " ".join(job.tags)).lower()
            if any(kw in search_space for kw in self.exclude_keywords):
                return False

        # Location filter (partial substring match)
        if self.locations:
            job_loc = job.location.lower()
            if not any(loc in job_loc for loc in self.locations):
                return False

        # Seniority filter (if set)
        if self.seniority:
            inferred = job.seniority or infer_seniority(job.title)
            if inferred != self.seniority:
                return False

        return True

    def to_dict(self) -> dict:
        return {
            "Include keywords": ", ".join(self.include_keywords) or "none",
            "Exclude keywords": ", ".join(self.exclude_keywords) or "none",
            "Locations": ", ".join(self.locations) or "any",
            "Seniority": self.seniority or "any",
        }