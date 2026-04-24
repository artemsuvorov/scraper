from .stage import Stage
from src.core.filters import FilterConfig
from src.core.models import Job
from typing import Dict, Optional


class FilteringStage(Stage):
    def __init__(self, filter_config: dict):
        self.filter = FilterConfig(filter_config)

    async def run(self, jobs: list[Job]) -> list[Job]:
        return self.filter.apply(jobs)

    def get_summary(self) -> Optional[Dict[str, str]]:
        return self.filter.to_dict()