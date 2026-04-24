from .stage import Stage
from src.core.models import Job


class ScoringStage(Stage):
    def __init__(self, user_profile: dict):
        self.profile = user_profile

    async def run(self, jobs: list[Job]) -> list[Job]:
        # Will call LLM with job data + profile, update job.relevance_score
        raise NotImplementedError()