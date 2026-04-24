from abc import ABC, abstractmethod
from src.core.models import Job
from typing import Optional, Dict


class Stage(ABC):
    """A processing step that receives a list of jobs and returns a transformed list."""
    
    @abstractmethod
    async def run(self, jobs: list[Job]) -> list[Job]:
        ...

    def get_summary(self) -> Optional[Dict[str, str]]:
        """Return a human-readable summary of this stage's configuration.
        Return None or empty dict if nothing to show.
        """
        return None