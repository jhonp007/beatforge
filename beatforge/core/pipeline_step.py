"""Abstract base class for pipeline steps."""

from abc import ABC, abstractmethod
from typing import Any
import logging

from beatforge.models.project_state import BeatForgeProject

logger = logging.getLogger(__name__)


class PipelineStep(ABC):
    """Base class for all pipeline steps."""

    name: str = "base_step"

    def __init__(self, gpu_manager=None):
        self.gpu_manager = gpu_manager
        self._progress: float = 0.0

    @abstractmethod
    def execute(self, project: BeatForgeProject) -> Any:
        """Execute this pipeline step. Returns result to be stored in project."""
        ...

    def get_progress(self) -> float:
        """Return current progress (0.0 to 1.0)."""
        return self._progress

    def _set_progress(self, value: float):
        self._progress = min(max(value, 0.0), 1.0)

    def validate_input(self, project: BeatForgeProject) -> bool:
        """Validate that project has required data for this step."""
        return True
