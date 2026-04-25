import logging

from typing import Optional, Tuple, List, Dict, Callable
from src.models.job import Job
from src.pipeline.stage import Stage
from src.pipeline.scraping import ScrapingStage
from src.pipeline.deduping import DedupingStage
from src.pipeline.filtering import FilteringStage


logger = logging.getLogger(__name__)


class Pipeline:
    def __init__(
        self,
        pipeline_config: list[dict],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ):
        self.stages = self._build_stages(pipeline_config, progress_callback)

    @classmethod
    def from_stages(
        cls, stages: List[Stage],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> "Pipeline":
        """Create a Pipeline directly from a list of Stage objects (useful for testing)."""
        instance = cls.__new__(cls)
        instance.stages = stages
        instance.progress_callback = progress_callback
        return instance

    def _build_stages(
        self,
        config: list[dict],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> List[Stage]:
        stages = []
        for stage_cfg in config:
            stage_type = stage_cfg["type"]
            if stage_type == "scrapers":
                scraper_configs = stage_cfg.get("scrapers", [])
                try_fetch_descriptions = stage_cfg.get("try_fetch_descriptions", True)
                stages.append(
                    ScrapingStage(
                        scraper_configs=scraper_configs,
                        try_fetch_descriptions=try_fetch_descriptions,
                        progress_callback=progress_callback
                    )
                )
            elif stage_type == "dedup":
                stages.append(DedupingStage())
            elif stage_type == "filter":
                filter_cfg = stage_cfg.get("config", {})
                stages.append(FilteringStage(filter_cfg))
            elif stage_type == "llm_score":
                # Future: import and instantiate LLMScoreStage
                raise NotImplementedError("LLM scoring not yet implemented")
            else:
                raise ValueError(f"Unknown stage type: {stage_type}")
        return stages

    async def run(self, progress_callback=None) -> Tuple[List[Job], List[Dict[str, str]]]:
        jobs, summaries = [], []
        for stage in self.stages:
            jobs = await stage.run(jobs)
            summary = stage.get_summary()
            if summary: summaries.append(summary)
        return jobs, summaries