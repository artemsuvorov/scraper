import logging

from typing import Optional, Tuple, List, Dict, Callable, Any
from src.core.filters import FilterConfig
from src.models.job import Job
from src.pipeline.stage import Stage
from src.pipeline.scraping import ScrapingStage
from src.pipeline.deduping import DedupingStage
from src.pipeline.prefiltering import PreFilteringStage
from src.pipeline.postfiltering import PostFilteringStage


logger = logging.getLogger(__name__)


class Pipeline:
    def __init__(
        self,
        pipeline_config: dict,
        global_filters: Optional[Dict[str, Any]] = None,
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ):
        self.global_filters = global_filters or {}
        self.stages = self._build_stages(pipeline_config, progress_callback)
        self.progress_callback = progress_callback

    @classmethod
    def from_stages(
        cls, stages: List[Stage],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> "Pipeline":
        """Create a Pipeline directly from a list of Stage objects (useful for testing)."""
        instance = cls.__new__(cls)
        instance.global_filters = None
        instance.stages = stages
        instance.progress_callback = progress_callback
        return instance

    def _build_stages(
        self,
        config: list[dict],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> List[Stage]:
        stages = []
        pending_prefilter = None
        for stage_cfg in config["stages"]:
            stage_type = stage_cfg["type"]
            if stage_type == "prefilter":
                pending_prefilter = self._resolve_filter(stage_cfg)
                stages.append(PreFilteringStage(pending_prefilter))
            elif stage_type == "scrape":
                scraper_configs = stage_cfg.get("scrapers", [])
                try_fetch_descriptions = stage_cfg.get("try_fetch_descriptions", True)
                stages.append(
                    ScrapingStage(
                        scraper_configs=scraper_configs,
                        prefilter_configs=pending_prefilter,
                        try_fetch_descriptions=try_fetch_descriptions,
                        progress_callback=progress_callback
                    )
                )
                pending_prefilter = None
            elif stage_type == "deduplicate":
                stages.append(DedupingStage())
            elif stage_type == "postfilter":
                filter_cfg = self._resolve_filter(stage_cfg)
                stages.append(PostFilteringStage(filter_cfg))
            elif stage_type == "llm_score":
                # Future: import and instantiate LLMScoreStage
                raise NotImplementedError("LLM scoring not yet implemented")
            else:
                raise ValueError(f"Unknown stage type: {stage_type}")
        return stages

    def _resolve_filter(self, stage_cfg: dict) -> FilterConfig:
        if "filter" not in stage_cfg:
            raise ValueError(f"Invalid filter config for stage: `filter` declaration expected.")
        filter_cfg = stage_cfg["filter"]
        if isinstance(filter_cfg, str): # ref to a globally declared filter
            if filter_cfg not in self.global_filters:
                raise ValueError(f"Unknown filter '{filter_cfg}' in filter stage. Available filters: {list(self.global_filters.keys())}")
            return FilterConfig(self.global_filters[filter_cfg])
        else:
            return FilterConfig(filter_cfg)

    async def run(self, progress_callback=None) -> Tuple[List[Job], List[Dict[str, str]]]:
        """Execute all stages in order, returning filtered jobs and summaries."""
        jobs, summaries = [], []
        for stage in self.stages:
            jobs = await stage.run(jobs)
            summary = stage.get_summary()
            if summary: summaries.append(summary)
        return jobs, summaries