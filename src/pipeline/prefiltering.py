from .stage import Stage
from src.core.filters import FilterConfig
from src.models.job import Job
from typing import Union, Dict, Optional


class PreFilteringStage(Stage):
    """Stores a filter config that can be forwarded to scrapers."""
    def __init__(self, filter_config: Union[FilterConfig, dict]):
        if isinstance(filter_config, FilterConfig):
            self.filter = filter_config
        else:
            self.filter = FilterConfig(filter_config)

    async def run(self, _):
        # Nothing to do - the scraping stage will query it
        return []

    def get_summary(self) -> dict:
        return self.filter.to_dict()