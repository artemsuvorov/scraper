from .stage import Stage
from src.core.filters import FilterConfig
from src.models.job import Job
from typing import Union, Dict, Optional


def resolve_filter(config: dict, filter_name: str) -> dict:
    """Return the filter dict by name from the global 'filters' section."""
    filters = config.get("filters", {})
    if filter_name not in filters:
        raise ValueError(f"Filter '{filter_name}' not found in config.filters")
    return filters[filter_name]


class PostFilteringStage(Stage):
    def __init__(self, filter_config: Union[FilterConfig, dict]):
        if isinstance(filter_config, FilterConfig):
            self.filter = filter_config
        else:
            self.filter = FilterConfig(filter_config)

    async def run(self, jobs: list[Job]) -> list[Job]:
        return self.filter.apply(jobs)

    def get_summary(self) -> Optional[Dict[str, str]]:
        return self.filter.to_dict()