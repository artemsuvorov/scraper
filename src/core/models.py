"""
Standardised job posting model.
"""

from __future__ import annotations

from pydantic import BaseModel, HttpUrl, Field
from typing import Optional


class Job(BaseModel):
    title: str
    company: str
    location: str                               # free text: "Montreal, QC, Canada"
    url: str | HttpUrl
    source_id: str | None = None
    description: Optional[str] = None
    seniority: Optional[str] = None             # e.g. "junior", "mid", "senior"
    tags: list[str] = Field(default_factory=list)
    relevance_score: Optional[float] = None     # Future: LLM relevance score

    def dedup_key(self) -> str:
        return self.source_id or self.url