from .stage import Stage
from src.core.dedup import deduplicate
from src.core.models import Job
from typing import Optional, Dict


class DedupingStage(Stage):
    async def run(self, jobs: list[Job]) -> list[Job]:
        return deduplicate(jobs)

    def summarize(self) -> Optional[Dict[str, str]]:
        return {"Deduplication": "by posting ID"}