from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class KeywordMatch:
    keyword: str
    match_type: str          # "substring" or "whole_word"
    source: str              # "title", "description", "tags", or combination
    location: str            # e.g., "title", "in description", "in tags: ..."


@dataclass
class FilterResult:
    passed: bool
    include_matches: List[KeywordMatch] = field(default_factory=list)
    exclude_triggers: List[KeywordMatch] = field(default_factory=list)
    seniority_inferred: Optional[str] = None   # canonical level or None
    seniority_accepted: bool = True
    location_matched: bool = True